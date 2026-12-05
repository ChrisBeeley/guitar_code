import xml.etree.ElementTree as ET

# Standard tuning open string MIDI pitches
STRINGS = {'e': 64, 'B': 59, 'G': 55, 'D': 50, 'A': 45, 'E': 40}

# MusicXML string numbers (1 = high e, 6 = low E)
STRING_NUMBERS = {'e': 1, 'B': 2, 'G': 3, 'D': 4, 'A': 5, 'E': 6}

# Pitch spelling lookup (pitch class -> (Step, Alter))
PITCH_MAP = {
    0: ('C', 0),  1: ('D', -1), 2: ('D', 0),  3: ('E', -1),
    4: ('E', 0),  5: ('F', 0),  6: ('G', -1), 7: ('G', 0),
    8: ('A', -1), 9: ('A', 0),  10: ('B', -1), 11: ('B', 0),
}

STRING_SETS = [
    ("Set 1: G-B-e", ['G', 'B', 'e']),
    ("Set 2: D-G-B", ['D', 'G', 'B']),
    ("Set 3: A-D-G", ['A', 'D', 'G']),
    ("Set 4: E-A-D", ['E', 'A', 'D']),
]

CIRCLE_OF_FOURTHS = [
    ("C Major",  0),  ("F Major",  5),  ("Bb Major", 10), ("Eb Major", 3),
    ("Ab Major", 8),  ("Db Major", 1),  ("Gb Major", 6),  ("B Major",  11),
    ("E Major",  4),  ("A Major",  9),  ("D Major",  2),  ("G Major",  7),
]

TRIAD_INTERVALS = [0, 4, 7]
INVERSION_NAMES = ["Root", "1st Inv", "2nd Inv"]


def get_triad_frets(string_list, root_pc, inversion, intervals=TRIAD_INTERVALS, max_span=5):
    """Find the lowest-fret closed-position voicing for a given string set and inversion."""
    target_pcs = [(root_pc + intervals[(inversion + i) % 3]) % 12 for i in range(3)]

    for f0 in range(0, 16):
        note0 = STRINGS[string_list[0]] + f0
        if note0 % 12 != target_pcs[0]:
            continue

        f1 = next(
            (c for c in range(0, 22)
             if (STRINGS[string_list[1]] + c) % 12 == target_pcs[1]
             and (STRINGS[string_list[1]] + c) > note0),
            None
        )
        if f1 is None:
            continue
        note1 = STRINGS[string_list[1]] + f1

        f2 = next(
            (c for c in range(0, 22)
             if (STRINGS[string_list[2]] + c) % 12 == target_pcs[2]
             and (STRINGS[string_list[2]] + c) > note1),
            None
        )
        if f2 is None:
            continue

        if max(f0, f1, f2) - min(f0, f1, f2) <= max_span:
            return (f0, f1, f2)

    return None


def get_sorted_shapes_with_octave(string_list, root_pc):
    """Return 4 ascending shapes: the 3 inversions lowest-to-highest plus the octave of the first."""
    shapes = []
    for inv in range(3):
        frets = get_triad_frets(string_list, root_pc, inv)
        shapes.append((INVERSION_NAMES[inv], frets))

    # Sort by lowest fret in the shape, breaking ties by average fret height
    shapes.sort(key=lambda item: (min(item[1]), sum(item[1])))

    # Append the octave (+12 frets) of the lowest shape to complete the neck climb
    first_label, first_frets = shapes[0]
    octave_frets = tuple(f + 12 for f in first_frets)
    shapes.append((f"{first_label} (8va)", octave_frets))

    return shapes


def midi_to_pitch_elements(midi_note):
    """Convert a MIDI note number into MusicXML step, alter, and octave."""
    pc = midi_note % 12
    octave = (midi_note // 12) - 1
    step, alter = PITCH_MAP[pc]
    return step, alter, octave


def add_note(measure, midi_note, string_name, fret, duration=1, note_type="quarter", is_chord=False):
    """Append a <note> with explicit string and fret tablature metadata."""
    note = ET.SubElement(measure, "note")
    if is_chord:
        ET.SubElement(note, "chord")

    step, alter, octave = midi_to_pitch_elements(midi_note)
    pitch = ET.SubElement(note, "pitch")
    ET.SubElement(pitch, "step").text = step
    if alter != 0:
        ET.SubElement(pitch, "alter").text = str(alter)
    ET.SubElement(pitch, "octave").text = str(octave)

    ET.SubElement(note, "duration").text = str(duration)
    ET.SubElement(note, "type").text = note_type

    notations = ET.SubElement(note, "notations")
    technical = ET.SubElement(notations, "technical")
    ET.SubElement(technical, "string").text = str(STRING_NUMBERS[string_name])
    ET.SubElement(technical, "fret").text = str(fret)


def add_direction_text(measure, text, rehearsal=False):
    """Add a rehearsal mark or text annotation above the measure."""
    direction = ET.SubElement(measure, "direction", placement="above")
    dir_type = ET.SubElement(direction, "direction-type")
    if rehearsal:
        ET.SubElement(dir_type, "rehearsal").text = text
    else:
        ET.SubElement(dir_type, "words").text = text


def export_musicxml(filename="circle_of_fourths_triads_192.musicxml"):
    """Build and write a MusicXML score with 4 ascending triads per string set (192 total)."""
    score = ET.Element("score-partwise", version="3.1")
    part_list = ET.SubElement(score, "part-list")
    score_part = ET.SubElement(part_list, "score-part", id="P1")
    ET.SubElement(score_part, "part-name").text = "Electric Guitar"

    part = ET.SubElement(score, "part", id="P1")
    measure_num = 1

    tuning_order = [('E', 40), ('A', 45), ('D', 50), ('G', 55), ('B', 59), ('e', 64)]

    for key_name, root_pc in CIRCLE_OF_FOURTHS:
        for set_idx, (set_label, s_list) in enumerate(STRING_SETS):
            # 1 whole-note triad per measure: 3 ascending inversions + 1 octave shape above fret 12
            shapes = get_sorted_shapes_with_octave(s_list, root_pc)

            for shape_idx, (inv_label, frets) in enumerate(shapes):
                measure = ET.SubElement(part, "measure", number=str(measure_num))

                if measure_num == 1:
                    attrs = ET.SubElement(measure, "attributes")
                    ET.SubElement(attrs, "divisions").text = "1"
                    time = ET.SubElement(attrs, "time")
                    ET.SubElement(time, "beats").text = "4"
                    ET.SubElement(time, "beat-type").text = "4"
                    clef = ET.SubElement(attrs, "clef")
                    ET.SubElement(clef, "sign").text = "TAB"
                    ET.SubElement(clef, "line").text = "5"

                    staff_details = ET.SubElement(attrs, "staff-details")
                    ET.SubElement(staff_details, "staff-lines").text = "6"
                    for line_num, (s_char, midi_val) in enumerate(tuning_order, 1):
                        s_tuning = ET.SubElement(staff_details, "staff-tuning", line=str(line_num))
                        step, alter, octave = midi_to_pitch_elements(midi_val)
                        ET.SubElement(s_tuning, "tuning-step").text = step
                        if alter != 0:
                            ET.SubElement(s_tuning, "tuning-alter").text = str(alter)
                        ET.SubElement(s_tuning, "tuning-octave").text = str(octave)

                if set_idx == 0 and shape_idx == 0:
                    add_direction_text(measure, key_name, rehearsal=True)
                if shape_idx == 0:
                    add_direction_text(measure, set_label, rehearsal=False)
                add_direction_text(measure, inv_label, rehearsal=False)

                for i, (s_name, fret) in enumerate(zip(s_list, frets)):
                    midi_pitch = STRINGS[s_name] + fret
                    add_note(
                        measure,
                        midi_pitch,
                        s_name,
                        fret,
                        duration=4,
                        note_type="whole",
                        is_chord=(i > 0),
                    )

                measure_num += 1

    tree = ET.ElementTree(score)
    ET.indent(tree, space="  ")
    tree.write(filename, encoding="utf-8", xml_declaration=True)
    print(f"Exported {measure_num - 1} measures (192 triads) to {filename}")


if __name__ == "__main__":
    export_musicxml()