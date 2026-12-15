# Handling Bidirectional Text with Bidi When Needed

When a piece of text mixes left-to-right (LTR) scripts with right-to-left (RTL) scripts, the storage order in the string does not necessarily match the visual order seen on screen. For example, an Arabic or Hebrew sentence can contain Latin product names, order numbers, parentheses, and punctuation. If you manually reverse the string for display, the order of numbers, punctuation, and letter runs can break.

Java provides **java.text.Bidi** to analyze display direction according to the Unicode Bidirectional Algorithm (UBA). This API reports the base direction, runs, and directional levels (embedding levels) so the presentation layer can lay out content. **Bidi is not a new Java 26 API**: the class has been stable since Java 1.4, belongs to the `java.base` module, and continues to be available in JDK 26 and JDK 27. No preview flags or external dependencies are needed.

Use Bidi directly only when your application builds its own text layout engine, editor, run layout, or needs directional metadata to position inline components. If your goal is simply displaying text in Swing/Java2D, prefer components or layout APIs that already handle bidi, such as `TextLayout`; do not reimplement the algorithm yourself.

## 1. Logical Order and Visual Order

Unicode stores text in **logical order**: the order in which characters are typed, read, and processed. The bidi algorithm only changes how characters are arranged for display; it does not require changing storage order.

For example, an RTL paragraph can contain:

- Arabic or Hebrew letters running right to left.
- Latin brand names or product codes running left to right.
- Digits and numeric separators with their own directional rules.
- Parentheses, punctuation, and spaces, which are neutral or weak characters needing context to determine placement.

Therefore, the same string can consist of multiple segments displayed in different directions. The direction of the whole paragraph is called the **base direction**; each sub-segment with its own direction is called a **directional run**.

Conceptual example:

    Logical order (string stored in Java):
    "رقم الطلب AB-1234 تم الشحن"

    Visual layout:
    [runs laid out according to base direction and embedding levels]

Do not use visual order as stored data, search content, API payloads, or parser input. Converting logical order to visual order can lose information and has no safe general inverse transformation. Perform visual layout only at the display layer.

## 2. What Problem Does the Unicode Bidirectional Algorithm Solve?

**Unicode Standard Annex #9 (UAX #9)** defines the bidi algorithm. The algorithm inspects the directional properties of each character, determines directional levels, and orders characters within each line for display.

There are three main directional groups:

| Group | Meaning | Examples |
|---|---|---|
| Strong | Has a clear script direction | Latin letters LTR, Arabic/Hebrew letters RTL |
| Weak | Direction depends on rules and context | Digits, numeric separators |
| Neutral | Has no strong intrinsic direction | Whitespace, most punctuation, parentheses |

The algorithm does not merely reverse an entire RTL sentence. It determines the base direction, resolves weak/neutral characters, processes nested regions, and finally reorders runs within each line.

Embedding levels are represented by integers:

- Even levels: LTR direction.
- Odd levels: RTL direction.
- Level 0 is normally LTR in a paragraph with an LTR base direction.
- Level 1 is normally RTL in a paragraph with an RTL base direction.
- Level 2 is LTR nested inside an RTL region; higher levels continue to represent nested directionality.

A directional run is a contiguous region with the same embedding level. Runs are accessed in logical order; when rendering, the layout layer uses levels to arrange them in visual order.

## 3. Choosing the Right Base Direction

Java constructs a Bidi object from a paragraph and one of four direction flags:

| Flag | Behavior |
|---|---|
| `Bidi.DIRECTION_LEFT_TO_RIGHT` | Fixes base direction to LTR |
| `Bidi.DIRECTION_RIGHT_TO_LEFT` | Fixes base direction to RTL |
| `Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT` | Chooses from the first strong directional character; defaults to LTR if none exists |
| `Bidi.DIRECTION_DEFAULT_RIGHT_TO_LEFT` | Chooses from the first strong directional character; defaults to RTL if none exists |

Example:

    import java.text.Bidi;

    String paragraph = "رقم الطلب AB-1234 تم الشحن";

    Bidi bidi = new Bidi(
            paragraph,
            Bidi.DIRECTION_RIGHT_TO_LEFT
    );

    System.out.println("Base level: " + bidi.getBaseLevel());
    System.out.println("Base is LTR: " + bidi.baseIsLeftToRight());
    System.out.println("Mixed: " + bidi.isMixed());

Choose the flag based on UI context:

- If the paragraph resides in a known RTL content frame, choose `DIRECTION_RIGHT_TO_LEFT`.
- If the paragraph resides in a known LTR content frame, choose `DIRECTION_LEFT_TO_RIGHT`.
- If content determines its own direction and the application accepts the first-strong rule, use one of the two DEFAULT flags.
- If the text has no strong character, the DEFAULT flag decides the fallback direction.

Do not default to first-strong for every UI element. For example, an order code field starting with digits may need LTR even when placed inside an RTL page. Base direction is a presentation and business decision, not merely language guessing from a string.

## 4. Quick Checking and Avoiding Unnecessary Analysis

If you only need to know whether a paragraph requires bidi analysis, you can use `Bidi.requiresBidi(char[], start, limit)`:

    String text = "Invoice رقم 12345";
    char[] chars = text.toCharArray();

    if (Bidi.requiresBidi(chars, 0, chars.length)) {
        Bidi bidi = new Bidi(
                text,
                Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT
        );

        System.out.println("Runs: " + bidi.getRunCount());
    } else {
        System.out.println("Paragraph does not require bidi analysis");
    }

This method returns true if the character range needs bidi analysis under the API's rules. If false, the client can skip creating a Bidi instance and display the text LTR.

There is an important limitation in the API contract: characters in the **Arabic Presentation Forms** blocks are assumed to be already shaped and ordered for display, so they do not make `requiresBidi` return true. Do not use this method as a comprehensive check for whether a string contains Arabic characters. With modern Unicode text, store nominal characters and let text layout perform shaping.

`requiresBidi` is solely an optimization to skip analysis when unnecessary; it does not check safety, validate the string, or replace layout processing.

## 5. Reading Directional Runs and Embedding Levels

After creating a Bidi object, use `getRunCount()`, `getRunStart()`, `getRunLimit()`, and `getRunLevel()` to inspect directional regions:

    import java.text.Bidi;

    public class InspectBidiRuns {
        public static void main(String[] args) {
            String paragraph = "رقم الطلب AB-1234 تم الشحن";

            Bidi bidi = new Bidi(
                    paragraph,
                    Bidi.DIRECTION_RIGHT_TO_LEFT
            );

            System.out.println("Base level: " + bidi.getBaseLevel());
            System.out.println("Run count: " + bidi.getRunCount());

            for (int run = 0; run < bidi.getRunCount(); run++) {
                int start = bidi.getRunStart(run);
                int limit = bidi.getRunLimit(run);
                int level = bidi.getRunLevel(run);

                String logicalRun = paragraph.substring(start, limit);
                String direction = (level & 1) == 0 ? "LTR" : "RTL";

                System.out.printf(
                        "run=%d start=%d limit=%d level=%d direction=%s text=%s%n",
                        run, start, limit, level, direction, logicalRun
                );
            }
        }
    }

Method meanings:

- `getRunCount()`: number of runs in the paragraph/line.
- `getRunStart(run)`: starting offset of the run in logical order.
- `getRunLimit(run)`: offset immediately after the last character of the run (exclusive).
- `getRunLevel(run)`: embedding level of the run.
- `getLevelAt(offset)`: embedding level at a character offset.
- `getBaseLevel()`: base directional level of the paragraph/line.

Runs are returned in logical order, not the left-to-right drawing order on screen. Use the level to determine layout. Do not assume a paragraph always has only two runs; digits, parentheses, punctuation, and nested directional regions can produce more runs.

### Bidi offsets are UTF-16 offsets

The start/limit indices and offsets that Bidi accepts are offsets in Java `char` units, i.e., UTF-16 code units. This is also the index unit of `String.substring`, so they can be used directly with the original string as in the example above.

Do not interpret these offsets as Unicode code point counts, grapheme cluster counts, or pixel positions. A supplementary character can occupy two UTF-16 code units; a displayed grapheme can consist of multiple code points. Do not split strings at arbitrary positions where a surrogate pair or combining mark sequence could be divided. For carets, selection, and hit testing, use text layout APIs that support graphemes/carets rather than computing positions directly from Bidi levels.

## 6. Reordering Runs into Visual Order

If an application has objects representing runs (such as text segments, inline icons, placeholders, or UI components), you can use `Bidi.reorderVisually(...)` to reorder the objects according to their levels:

    import java.text.Bidi;

    static Object[] visualRunOrder(String paragraph, Bidi bidi) {
        int count = bidi.getRunCount();

        byte[] levels = new byte[count];
        Object[] runs = new Object[count];

        for (int i = 0; i < count; i++) {
            int start = bidi.getRunStart(i);
            int limit = bidi.getRunLimit(i);

            levels[i] = (byte) bidi.getRunLevel(i);
            runs[i] = paragraph.substring(start, limit);
        }

        Bidi.reorderVisually(
                levels,
                0,
                runs,
                0,
                count
        );

        return runs;
    }

This method reorders the objects in the array into visual order. It is useful when each object already represents a directionally uniform run.

**Do not misunderstand reorderVisually as reversing characters inside each String.** The method only reorders the objects/runs. An RTL run still needs RTL layout and shaping for glyphs to render properly. Do not concatenate runs back into a string and reverse characters to construct visual text; doing so breaks Arabic letters, combining marks, ligatures, and number ordering.

If the application only needs to draw text, use `TextLayout` or text components instead of assembling runs and drawing them yourself.

## 7. Paragraph Analysis and Line Wrapping

Bidi is applied paragraph by paragraph. Visual ordering also depends on line boundaries because end-of-line rules can change the levels of whitespace and formatting characters.

If a paragraph is displayed on a single line, you can use the Bidi instance created for the paragraph directly. If the paragraph wraps across multiple lines, use `createLineBidi(lineStart, lineLimit)` to create a Bidi object for each line based on the paragraph analysis:

    Bidi paragraphBidi = new Bidi(
            paragraph,
            Bidi.DIRECTION_DEFAULT_RIGHT_TO_LEFT
    );

    // The offsets below represent an example line boundary determined by layout.
    int lineStart = 0;
    int lineLimit = paragraph.length();

    Bidi lineBidi = paragraphBidi.createLineBidi(
            lineStart,
            lineLimit
    );

    System.out.println("Line runs: " + lineBidi.getRunCount());

`lineStart` and `lineLimit` are offsets within the paragraph; `lineLimit` is the position immediately after the last character on the line. When a paragraph actually spans multiple lines, create a line Bidi for each range determined by the line breaker.

Do not split lines by character count before layout analysis. Glyph widths, fonts, shaping, and run directions affect line breaks. In Java2D, `LineBreakMeasurer` together with `TextLayout` can perform line breaking and bidi layout with full context. If writing a custom renderer, preserve paragraph context and apply line-level processing per UAX #9.

For multi-paragraph text, split at paragraph boundaries before analyzing. Do not merge independent paragraphs into one Bidi object and assume characters in an earlier paragraph can affect the base direction of a later paragraph.

## 8. When to Use TextLayout Instead of Bidi Directly

`java.text.Bidi` provides directional and run metadata. It is not a complete engine for glyph selection, complex script shaping, advance measurement, caret placement, or rendering.

If the application displays text in Java desktop, consider these options:

| Requirement | Suitable API |
|---|---|
| Rendering a simple string that may contain bidi | `Graphics2D.drawString(...)` with Java2D text layout |
| Rendering and measuring a paragraph with multiple directions/fonts | `java.awt.font.TextLayout` |
| Wrapping a paragraph into lines fitting a width | `LineBreakMeasurer` combined with `TextLayout` |
| Building an editor needing carets, hit testing, and bidirectional selection | `TextLayout` and its caret/hit-test APIs |
| Custom layout of runs or inline objects by embedding level | `java.text.Bidi` combined with appropriate text shaping/rendering |
| Web applications | Use HTML `dir`, `<bdi>`, and CSS direction/unicode-bidi at the presentation layer |

Example of drawing a paragraph with TextLayout in a Java2D component:

    import java.awt.Font;
    import java.awt.Graphics2D;
    import java.awt.font.FontRenderContext;
    import java.awt.font.TextLayout;

    static void drawParagraph(
            Graphics2D graphics,
            String paragraph,
            float x,
            float baselineY
    ) {
        Font font = new Font("Dialog", Font.PLAIN, 18);
        FontRenderContext frc = graphics.getFontRenderContext();

        TextLayout layout = new TextLayout(
                paragraph,
                font,
                frc
        );

        layout.draw(graphics, x, baselineY);
    }

This example assumes `paragraph` is a single paragraph. TextLayout handles bidi analysis, glyph selection, and glyph placement according to font/runtime capabilities. For long paragraphs requiring wrapping, use `LineBreakMeasurer` rather than creating a TextLayout from a multi-paragraph string.

If running in a headless or server environment that does not render UI, do not add AWT solely for string processing or data storage. Keep text in logical order; only display components need bidi layout.

## 9. Directional Controls: Isolates, Embeddings, and Overrides

Unicode defines directional control characters for situations where automatic rules are ambiguous. These characters affect display appearance; they do not change data semantics, equality comparisons, or numeric parsing.

| Group | Code points | Role |
|---|---|---|
| LRM / RLM / ALM | U+200E, U+200F, U+061C | Invisible LTR/RTL/Arabic directional marks |
| LRE / RLE | U+202A, U+202B | Open LTR/RTL embedding |
| PDF | U+202C | Terminate embedding/override |
| LRO / RLO | U+202D, U+202E | Force LTR/RTL direction, override character directionality |
| LRI / RLI / FSI | U+2066, U+2067, U+2068 | Open LTR/RTL/first-strong isolate |
| PDI | U+2069 | Terminate isolate |

For new content, Unicode recommends using **isolates** instead of embeddings when target platforms support them. Content inside an isolate does not alter external ordering and vice versa. Overrides such as RLO/LRO should be avoided except in very special cases because they can make visual order differ from logical content.

If you need to insert dynamic text inside an RTL paragraph, you can isolate that content at the presentation layer:

    String displayText =
            "رقم الطلب "
            + "\u2068" + externalOrderCode + "\u2069"
            + " تم الشحن";

FSI (U+2068) chooses the sub-segment's direction from the first strong character inside it; PDI (U+2069) closes the isolate. Use this approach when targeting plain text and you control the generation/maintenance of control characters. For HTML, prefer `<bdi>` markup or the `dir` attribute instead of embedding control characters in content.

Do not insert control characters into raw data, database keys, or values compared for equality unless there is an explicit formatting requirement. Insert them only at the display boundary to avoid introducing unintended invisible characters into stored data.

## 10. Security: Detecting Bidi Control Characters in Untrusted Data

Bidi control characters can make filenames, logs, source code, or displayed information appear in a misleading order. For example, RLO can make a file extension display in a different order from how it is stored. Therefore:

- Do not trust visual order as proof of a string's actual content.
- When logging untrusted data, consider displaying control characters as escaped code points such as `U+202E`.
- Disallow bidi controls in identifiers, filenames, or business fields if product requirements do not need them.
- Do not blindly strip all bidi controls from natural-language text; some legitimate RTL content needs isolates or marks to display properly.
- When reviewing source code, inspect for invisible control characters in strings, comments, and identifiers.
- Distinguish legitimate RTL support from display spoofing; do not block all Arabic/Hebrew characters merely because they are RTL.

You can check for Bidi_Control code points in incoming data by iterating by Unicode code point:

    static boolean isBidiControl(int codePoint) {
        return codePoint == 0x061C
                || codePoint == 0x200E
                || codePoint == 0x200F
                || (codePoint >= 0x202A && codePoint <= 0x202E)
                || (codePoint >= 0x2066 && codePoint <= 0x2069);
    }

    static void reportBidiControls(String text) {
        for (int offset = 0; offset < text.length();) {
            int codePoint = text.codePointAt(offset);

            if (isBidiControl(codePoint)) {
                System.out.printf(
                        "Bidi control U+%04X at UTF-16 offset %d%n",
                        codePoint,
                        offset
                );
            }

            offset += Character.charCount(codePoint);
        }
    }

The code above detects common directional control characters based on Unicode's Bidi_Control list. It does not judge whether a string is malicious or valid. Use the result to log, review, or enforce field-level policies. When safe display is needed, escape control characters in logs instead of letting the terminal reorder the entire message.

## 11. Implementation Mistakes to Avoid

- **Reversing the entire RTL string:** breaks the order of digits, punctuation, combining marks, and embedded LTR segments.
- **Storing visual order:** makes searching, comparison, copy/paste, parsing, and data exchange inconsistent.
- **Treating run order as visual order:** `getRunStart/Limit/Level` return runs in logical order; lay them out according to level.
- **Reversing characters inside an RTL run:** Bidi does not require manually reversing a String; shaping and glyph layout require a proper engine.
- **Analyzing an entire document as one paragraph:** paragraph separators serve as boundaries of the algorithm; each paragraph must be processed independently.
- **Skipping line-level processing:** when text wraps across multiple lines, use `createLineBidi` or a line-aware layout engine.
- **Using Bidi to compute carets by simple offset:** UTF-16 offset is not a visual caret position; use TextLayout/hit-testing.
- **Using `requiresBidi` as an RTL detector:** the method has a special case for Arabic Presentation Forms and is not a validator.
- **Using RLO/LRO to fix every display issue:** overrides carry spoofing/misreading risks; prefer clear base direction and isolates.
- **Stripping control characters from all data:** can corrupt legitimate RTL content; apply policies per field type.

## 12. API Selection Workflow

1. Keep strings in logical order in databases, files, messages, and APIs.
2. Determine whether the display component knows the base direction or must use first-strong.
3. If only rendering, prefer Swing text components, Graphics2D, or TextLayout.
4. If laying out runs or inline objects manually, create a Bidi per paragraph.
5. Use `isMixed()`, `getRunCount()`, `getRunLevel()`, and offsets to analyze.
6. If visual order of objects/runs is needed, use `Bidi.reorderVisually`; do not reverse characters in Strings.
7. If the paragraph wraps, create a Bidi per line with `createLineBidi` or use LineBreakMeasurer/TextLayout.
8. Use a shaping engine/font supporting the target script; Bidi only resolves direction.
9. Inspect control characters in untrusted data and apply field-specific policies.
10. Test on mixed RTL/LTR passages containing digits, parentheses, punctuation, combining marks, emoji, and supplementary characters.

## 13. Compiling and Running on JDK 26

`java.text.Bidi` has been a stable API since Java 1.4, residing in the `java.base` module. The run-inspection example requires neither AWT nor preview flags:

    javac --release 26 -encoding UTF-8 -d out src/InspectBidiRuns.java
    java -cp out InspectBidiRuns

If using `TextLayout`, `Font`, or `Graphics2D`, the `java.desktop` module is required. For modular applications:

    module application.ui {
        requires java.desktop;
    }

Do not enable `--enable-preview`. When running on JDK 27, these APIs remain stable Java SE APIs. If the application must support older JDKs, `java.text.Bidi` has existed since Java 1.4; no external library is required solely for basic UBA analysis.

## Official Documentation

- [Java SE 26 API — java.text.Bidi](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Bidi.html): constructors, base direction, embedding levels, runs, line Bidi, requiresBidi, and reorderVisually.
- [Java SE 27 API — java.text.Bidi](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Bidi.html): confirms continued availability of Bidi APIs in JDK 27.
- [Java SE 26 API — java.awt.font.TextLayout](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/font/TextLayout.html): bidi analysis, glyph shaping/reordering, caret, hit testing, and rendering.
- [Java SE 26 API — java.awt.Font.layoutGlyphVector](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/Font.html): glyph layout for a directionally uniform run and scripts requiring shaping.
- [Unicode Standard Annex #9 — Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/): current specification of the Unicode Bidirectional Algorithm, paragraph/line processing, isolates, embeddings, overrides, and visual reordering.
- [Unicode FAQ — Writing Direction and Bidirectional Text](https://www.unicode.org/faq/bidi.html): explains strong, weak, and neutral directional types.
- [Oracle — Java 2D TextLayout API](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/font/package-summary.html): APIs for layout, line breaking, shaping, and text rendering.

`java.text.Bidi` is a stable API and continues to apply in JDK 26/27. Use it when you need run analysis or custom layout management; for ordinary rendering, let the text layout engine handle bidi, shaping, and glyph placement. Keep data in logical order, prefer isolates for embedded content, and check control characters at trust boundaries.
