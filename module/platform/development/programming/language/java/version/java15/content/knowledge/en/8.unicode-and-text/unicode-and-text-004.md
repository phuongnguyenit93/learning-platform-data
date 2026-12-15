# Bidi and Bidirectional Text in Java 15+

## 1. What Is Bidi, and Why Does It Matter?

**Bidi (bidirectional text)** is text that mixes segments written **left-to-right (LTR)** and **right-to-left (RTL)**. Vietnamese, English, and Latin scripts are generally read LTR; Hebrew and Arabic scripts are written RTL. A single sentence can contain an Arabic/Hebrew personal name, email address, phone number, date, monetary amount, and punctuation. In such cases, the **stored character order** does not necessarily match the **displayed character order**.

Example of a string in logical order:

```text
Invoice [space] שלום [space] 123
```

The word `שלום` is Hebrew. The sequence `123` consists of digits. When this string is passed to a renderer supporting the Unicode Bidirectional Algorithm (UBA), groups of characters may be laid out in different directions; punctuation and spaces also depend on the **paragraph's base direction**. You cannot deduce the visual layout simply by reversing the entire String.

**Lesson objectives:**

1. Distinguish between **logical order** (character code order in a String) and **visual order** (drawing order on screen).
2. Understand base direction, strong/weak/neutral character classes, **embedding levels**, and **directional runs** of the Unicode Bidirectional Algorithm.
3. Use the `java.text.Bidi` API in Java 15+ to inspect directionality and runs while understanding the API's limits.
4. Understand **directional isolation** when inserting names, labels, or multilingual data into UIs or plain text.
5. Avoid mistakes such as reversing Strings, splitting surrogate pairs, mishandling punctuation, mistakenly storing visual order, and overlooking invisible Bidi control characters.

`java.text.Bidi` and the Unicode Bidi rules are knowledge still used in modern Java; you do not need preview APIs, legacy workarounds, or an end-of-life Java 15 runtime to learn them.

## 2. Logical Order and Visual Order Are Two Different Concepts

### Logical Order

A Java `String` stores data as a sequence of **UTF-16 code units** in logical order. Operations like `equals()`, `indexOf()`, `startsWith()`, `substring()`, `codePoints()`, as well as most text storage and interchange protocols, operate on this order. When a renderer displays Hebrew right-to-left, it **does not reverse the underlying String data**.

A Java snippet:

```java
String text = "ABC \u05E9\u05DC\u05D5\u05DD";
boolean startsWithLatin = text.startsWith("ABC "); // true
```

This is an **illustrative snippet** that must be placed inside a method if you want to run it on its own. The four escapes `\u05E9\u05DC\u05D5\u05DD` represent the Hebrew letters of the word `שלום`. When rendered with an appropriate font and layout engine, the Hebrew letters run RTL, yet `text.startsWith("ABC ")` remains true.

### Visual Order

The Unicode Bidirectional Algorithm determines the display positions of **runs with different directions** when they appear together on a line. Visual output also depends on container width, base direction, line wrapping, brackets, punctuation, and renderer capabilities.

**Never store strings in visual order before comparing them.** When persisting to a database, JSON, or user content, keep logical order; let the UI layer render according to Bidi rules. Avoid `new StringBuilder(text).reverse().toString()` to "fix" RTL text: reversing UTF-16 units corrupts digits, combining marks, and surrogate pairs, and does not implement the Unicode Bidi Algorithm.

Bidi is **not** language translation, not language detection, and not an Arabic letter-joining algorithm. **Arabic shaping** and glyph selection are separate tasks handled by fonts and text layout engines.

## 3. Unicode Bidirectional Algorithm (UAX #9)

Unicode Standard Annex #9 specifies how bidirectional text is processed. Key concepts:

### 3.1. Bidi Class of Characters

| Type | Examples | Role |
| --- | --- | --- |
| **L** — strong LTR | Most Latin letters, such as `A`, `B` | Left-to-right directional signal |
| **R** — strong RTL | Many Hebrew letters | Right-to-left directional signal |
| **AL** — Arabic Letter | Many Arabic letters | RTL signal for the Arabic group |
| **EN** — European Number | `0` through `9` | **Weak** group; layout depends on context |
| **AN** — Arabic Number | Certain Arabic-Indic digit systems | **Weak** group with dedicated rules |
| **WS**, **ON**, and neutral classes | Spaces, punctuation, many symbols | Direction resolved from surrounding context |
| **Formatting / isolate controls** | LRM, RLM, LRI, RLI, FSI, PDI, RLO... | Controls how regions affect each other's direction |

Digits inside an RTL sentence are generally **not** reversed digit by digit. Parentheses, colons, or periods can appear in surprising positions if you view text one character at a time, because the UBA evaluates the surrounding context.

`Character.getDirectionality(codePoint)` reports the **directional class of a single code point**. It differs from `Bidi.getLevelAt(offset)`, which returns the **resolved level within a paragraph context**. Do not deduce visual order solely from single-character classification.

### 3.2. Base Direction

The UBA analyzes text **by paragraph**. Each paragraph has a base direction:

- **LTR**: base level `0`.
- **RTL**: base level `1`.
- **Auto/default**: scans for the first **strong** character per UBA rules, falling back to a default direction if no strong character exists.

The base direction may be set explicitly by the UI, such as `dir="ltr"` or `dir="rtl"` in HTML, or by a plain-text reading policy. It does not force every character in the paragraph to run in the same direction: Hebrew/Arabic spans embedded in a Latin paragraph typically get RTL levels, and vice versa.

### 3.3. Embedding Levels and Directional Runs

The UBA processes explicit directional characters, resolves weak/neutral types, and then resolves **embedding levels** for positions and reorders runs when drawing each line.

- **Even** levels correspond to LTR in the reordering rules.
- **Odd** levels correspond to RTL.
- A **run** is a contiguous span in logical order sharing the same resolved level.
- Levels 0 and 1 are common, though nested constructs and digits inside RTL regions can produce higher levels.

A paragraph may contain a Latin run → Hebrew run → Latin run without altering storage order. Converting **logical runs** to visual order is the renderer's responsibility. Across line wraps, Bidi analysis also applies per-line reordering rules; you cannot arbitrarily reuse paragraph-wide order for every cursor position.

### 3.4. Bidi Does Not Replace Shaping and Text Rendering

`java.text.Bidi` returns information for **analyzing direction and runs**. It does not generate glyphs, position characters on screen, or join Arabic letter forms. Building a custom renderer also requires fonts, glyph shaping, line breaking, caret mapping, selection, and hit testing. If you already use a browser, OS text layout, Swing, or a Bidi-capable UI library, let the renderer handle it; avoid reversing Strings before passing them in.

## 4. The `java.text.Bidi` API Still Used in Modern Java

| Method / Constant | Purpose |
| --- | --- |
| `new Bidi(String paragraph, int flags)` | Analyzes a paragraph with a base-direction option |
| `Bidi.DIRECTION_LEFT_TO_RIGHT` | Forces LTR base direction |
| `Bidi.DIRECTION_RIGHT_TO_LEFT` | Forces RTL base direction |
| `Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT` | Infers direction from first strong character; LTR fallback |
| `Bidi.DIRECTION_DEFAULT_RIGHT_TO_LEFT` | Infers direction from first strong character; RTL fallback |
| `baseIsLeftToRight()` / `getBaseLevel()` | Reads the base direction and base level |
| `isLeftToRight()`, `isRightToLeft()`, `isMixed()` | Determines whether the analyzed result is unidirectional or mixed |
| `getRunCount()` | Number of runs by embedding level |
| `getRunStart(i)` / `getRunLimit(i)` | Start offset and **exclusive end limit** of logical run `i` |
| `getRunLevel(i)` | Level of run `i`, even/LTR or odd/RTL |
| `getLevelAt(offset)` | Level at an offset in the paragraph |
| `createLineBidi(lineStart, lineLimit)` | Analyzes levels for one line of an already analyzed paragraph |
| `Bidi.requiresBidi(char[], start, limit)` | Quick check for whether Bidi analysis is needed |
| `Bidi.reorderVisually(...)` | Reorders an array of **objects/runs** by level; not a `String` reversal or glyph generator |

Indices in Java `String`/`Bidi` are measured in **UTF-16 code units**, not Unicode code points or user-perceived graphemes. A code point outside the BMP can occupy two code units; a visible character cluster can span multiple code points.

**Use flags according to your data:**

1. If the paragraph has an **explicitly specified** LTR/RTL direction, pass the corresponding direction constant.
2. If you only have plain text without directional metadata, use a `DIRECTION_DEFAULT_*` matching the app's fallback so the algorithm infers from the first strong character.
3. For multilingual input, choose the **direction per paragraph or field**, rather than forcing every field to share the whole application's direction.
4. Do not use `isMixed()` to detect "multiple languages"; it reflects resolved **Bidi** properties, not a language classifier.

## 5. Complete, Runnable Java 15+ Example

Create the file **`BidiTextDemo.java`**:

```java
import java.text.Bidi;

public class BidiTextDemo {
    public static void main(String[] args) {
        String latin = "Hello";
        // U+05E9 U+05DC U+05D5 U+05DD: Hebrew "shalom".
        String hebrew = "\u05E9\u05DC\u05D5\u05DD";
        String mixed = latin + " " + hebrew + " 123";

        Bidi latinBidi = new Bidi(
                latin, Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT);
        Bidi hebrewBidi = new Bidi(
                hebrew, Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT);
        Bidi mixedBidi = new Bidi(
                mixed, Bidi.DIRECTION_LEFT_TO_RIGHT);

        System.out.println("latin base LTR="
                + latinBidi.baseIsLeftToRight());
        System.out.println("hebrew base RTL="
                + !hebrewBidi.baseIsLeftToRight());
        System.out.println("mixed base LTR="
                + mixedBidi.baseIsLeftToRight());
        System.out.println("mixed isMixed="
                + mixedBidi.isMixed());

        char[] characters = mixed.toCharArray();
        System.out.println("mixed requiresBidi="
                + Bidi.requiresBidi(characters, 0, characters.length));
        System.out.println("logical startsWith Hello="
                + mixed.startsWith("Hello "));
        System.out.println("hebrew UTF-16 length="
                + hebrew.length());
        System.out.println("hebrew first level odd="
                + ((hebrewBidi.getLevelAt(0) & 1) == 1));
        System.out.println("hebrew first direction R="
                + (Character.getDirectionality(hebrew.codePointAt(0))
                    == Character.DIRECTIONALITY_RIGHT_TO_LEFT));
    }
}
```

Use a supported JDK whose `javac` supports `--release 15` (such as JDK 21), then run from the directory containing the file:

```bash
javac --release 15 -encoding UTF-8 -d out BidiTextDemo.java
java -cp out BidiTextDemo
```

**Exact stdout (independent of how the terminal draws RTL text):**

```text
latin base LTR=true
hebrew base RTL=true
mixed base LTR=true
mixed isMixed=true
mixed requiresBidi=true
logical startsWith Hello=true
hebrew UTF-16 length=4
hebrew first level odd=true
hebrew first direction R=true
```

Explanation:

- `"Hello"` starts with a strong LTR character, so its base is LTR.
- The Hebrew string starts with a strong RTL character, so the `DIRECTION_DEFAULT_LEFT_TO_RIGHT` flag is only a **fallback**; its actual base remains RTL.
- The mixed string has an explicit LTR base and contains a Hebrew run, so `isMixed()` is true and `requiresBidi(...)` is true.
- `startsWith("Hello ")` remains true because `String` preserves **logical order**, even though visual positions may differ.
- The four Hebrew characters in the example belong to the BMP, so `length() == 4`. Do not generalize this rule to all Unicode characters.
- `getLevelAt(0)` on the Hebrew string yields an odd level; `Character.getDirectionality` on the first letter yields the RTL character class. One is the **resolved level**, while the other is a **character property**.

### Inspecting Runs in the Mixed String

Add the following snippet at the end of `main` to inspect the runs (this is an **additional snippet**, not a standalone class):

```java
for (int run = 0; run < mixedBidi.getRunCount(); run++) {
    int start = mixedBidi.getRunStart(run);
    int limit = mixedBidi.getRunLimit(run);
    int level = mixedBidi.getRunLevel(run);
    String direction = (level % 2 == 0) ? "LTR" : "RTL";
    String logicalSlice = mixed.substring(start, limit);

    System.out.printf(
            "run=%d, range=[%d,%d), level=%d, direction=%s, units=%d%n",
            run, start, limit, level, direction,
            logicalSlice.length());
}
```

`getRunLimit` returns the **position immediately after** the run. `substring(start, limit)` gives you the **logical** slice of the run, not a rendered string. Do not hard-code the number of runs for arbitrary input: it depends on the text, flags, and the JDK's Unicode data version.

## 6. Directional Control Characters and Isolation

Certain code points adjust directionality **without having a visible glyph**:

| Symbol | Unicode | Meaning |
| --- | --- | --- |
| LRM | U+200E | Left-to-Right Mark, local LTR directional signal |
| RLM | U+200F | Right-to-Left Mark, local RTL directional signal |
| ALM | U+061C | Arabic Letter Mark |
| LRI | U+2066 | Left-to-Right Isolate: opens an LTR isolated span |
| RLI | U+2067 | Right-to-Left Isolate: opens an RTL isolated span |
| FSI | U+2068 | First Strong Isolate: infers span direction from first strong character |
| PDI | U+2069 | Pop Directional Isolate: closes an isolate span |
| RLO | U+202E | Right-to-Left Override: forces RTL within a span |
| LRO | U+202D | Left-to-Right Override: forces LTR within a span |
| PDF | U+202C | Pop Directional Formatting: closes an embedding/override |

**Isolation** lets a text region have its direction resolved **independently of its surroundings**, especially when inserting user data from another language into a sentence. RLO/LRO are strong **overrides** that can make content look deceptive and should not be used casually.

### Prefer Markup in HTML UIs

Example of an LTR page displaying a Hebrew name:

```html
<p dir="ltr">
  Owner: <bdi dir="auto">שלום</bdi> (active)
</p>
```

`dir="ltr"` sets the base direction of the outer paragraph. `<bdi dir="auto">` isolates the inserted name and infers the appropriate direction. If an element's direction is already known, you can place `dir="rtl"` or `dir="ltr"` on its container. For input fields, HTML `dir="auto"` is also useful when supporting multiple languages.

### When Passing Plain Text

If you must pass **plain** text to a modern UBA-capable renderer without markup, you can represent an isolated span using **FSI + content + PDI**:

```java
static String isolateForPlainText(String value) {
    if (value == null) {
        throw new IllegalArgumentException("value must not be null");
    }
    char firstStrongIsolate = (char) 0x2068;
    char popDirectionalIsolate = (char) 0x2069;
    return firstStrongIsolate + value + popDirectionalIsolate;
}
```

This is an **illustrative method** to place inside a class. Both control characters remain characters in the String, so they affect `length()`, `equals()`, copy/paste, storage, and search. Insert them only when the **target format and renderer** genuinely require them, and verify the result in the display environment. When markup like HTML is available, use `dir`/`<bdi>` rather than embedding invisible controls in long-lived data.

Bidi isolation is **not** an escaping mechanism against HTML injection/XSS, SQL injection, or shell injection; those issues require protocol-appropriate encoders or parameterized queries.

## 7. Digits, Punctuation, and Multi-Directional Characters

When inserting phone numbers, addresses, URLs, product codes, or dates/times into an RTL sentence:

- Digits belong to weak directional classes and are normally still read in LTR order within the numeric span; do not reverse digits manually.
- Slashes, colons, parentheses, and currency symbols may take visual positions based on **neighboring runs and characters**.
- A Latin label like `Order ID: 123` inside an RTL container may need its own **LTR span**, especially if boundary punctuation appears unexpected.
- The direction of an entire page is not always the direction of every field: a Hebrew name in an LTR UI and an LTR email address in an RTL UI both require context-appropriate handling.

Testing in the actual renderer matters more than reading strings in a terminal: consoles, browsers, desktop applications, and PDF tools can use different fonts, layouts, or rendering logic. Inspect text **in the actual target UI**.

## 8. Caret Position, Selection, and UTF-16 Limits

### UTF-16 Is Not the Number of User-Visible Characters

`String.length()` counts **UTF-16 code units**. `String.codePoints()` iterates **Unicode code points**. A code point outside the BMP typically takes **two** UTF-16 code units (a *surrogate pair*). A **grapheme cluster** can contain multiple code points (base letter + combining marks, or a composite emoji sequence).

Offsets from `Bidi.getRunStart/getRunLimit/getLevelAt` index the analyzed text directly and **do not by themselves represent graphemes**. If you use them to slice data or position a caret, account for code point and grapheme boundaries along with text layout results.

### Cursor Movement Across RTL and LTR Runs

In mixed text, pressing the right or left arrow key may be interpreted in **visual order**, which differs from incrementing or decrementing a String index. A boundary between two runs can correspond to multiple visual caret positions for a single logical boundary depending on the renderer.

Do not write `cursorIndex++` and assume the cursor moves right by exactly one glyph. Use your framework's text layout/selection API. In Java2D, `java.awt.font.TextLayout` handles text layout; in browsers, let the browser engine handle Bidi and selection. **`Bidi` solves only one part of the rendering pipeline**, not full shaping and hit testing.

## 9. Security and Data with Invisible Bidi Controls

Because some Bidi controls are invisible, text that **appears in order A** on screen can be **stored in order B** inside the String. Situations to watch for:

- **Logs and admin UIs:** controls can visually shift punctuation, file extensions, or text segments when rendered.
- **Paths and filenames:** viewers may misread the position of `.`, `/`, or suffixes while software executes based on logical order.
- **Source code and code review:** Bidi controls in comments/literals can create a mismatch between what displays visually and what the parser interprets (a class of issue commonly known as *Trojan Source*).
- **String comparison:** `equals()` compares code unit data, not glyph appearance. A string containing invisible controls is not equal to one without them.

### Diagnosing with Unicode Code Points

When suspecting that data contains control characters, print the **code points** instead of only printing the text:

```java
String input = "A" + (char) 0x202E + "B";
input.codePoints().forEach(
        cp -> System.out.printf("U+%04X%n", cp));
```

Placing this inside `main` prints **exact stdout**:

```text
U+0041
U+202E
U+0042
```

`U+202E` is RIGHT-TO-LEFT OVERRIDE. Inspecting code points allows terminal-independent analysis. You can call `Character.getDirectionality(int)` on each code point, though understanding the final visual display still requires running the UBA over the **entire paragraph**.

When generating logs or audit views, consider rendering sensitive Bidi controls as `U+XXXX` or readable labels to avoid misleading reviewers. Apply checks/restrictions according to the **data type** (such as sensitive filenames, source code, or identifiers). **Do not ban all Hebrew/Arabic characters and do not mechanically strip every Unicode `Cf` character**: some invisible characters serve valid linguistic or layout purposes. When original text must be preserved, keep the logical version and sanitize only at the presentation layer.

## 10. Common Mistakes

| Mistake | Why it is wrong | Proper approach |
| --- | --- | --- |
| Calling `StringBuilder.reverse()` on Hebrew/Arabic | Reverses UTF-16 code units; breaks numbers, punctuation, and shaping | Keep logical order and use a UBA-compliant renderer |
| Thinking base RTL means reversing the whole sentence | UBA uses even/odd levels, weak/neutral rules, and runs | Choose the right base direction and let the algorithm handle it |
| Treating `isMixed()` as multi-language detection | The method only classifies resolved Bidi structure | Use Bidi for directionality; language detection is a separate task |
| Calling `Bidi.reorderVisually` to reverse a String | It reorders object/run arrays, not shaping or layout | Use a text rendering engine for final visuals |
| Treating `getRunLimit` as an inclusive end index | It returns an **exclusive end** | Use half-open ranges `[start, limit)` |
| Treating String indices as grapheme indices | One grapheme can span multiple code points/code units | Distinguish UTF-16, code points, graphemes, and layout |
| Using RLO/LRO to "fix" personal names | Forces direction across spans and can introduce display risks | Prefer isolation / `dir` / `<bdi>` with well-defined scope |
| Testing text only in a console | Terminals may differ in fonts and algorithms from the target UI | Test in the actual browser/desktop/PDF renderer in use |
| Unconditionally deleting all control characters | Can corrupt valid text and data that must be preserved verbatim | Enforce policies based on protocol and data role |

## 11. Multilingual Testing Checklist

An application supporting Unicode text should test:

1. Latin-only, Hebrew-only, Arabic-only, and **mixed Latin/RTL** paragraphs.
2. Cases with **numbers, parentheses, colons, periods, slashes, URLs, and emails** adjacent to RTL text.
3. Explicit LTR/RTL base direction as well as auto-inferred direction from the first strong character.
4. User-data insertion points using **`<bdi>`/`dir`** or plain-text isolation as appropriate.
5. Invisible Bidi control characters for code review checks and safe log rendering.
6. Supplementary characters, combining marks, emoji, long line wraps, and caret/selection placement at LTR–RTL boundaries.
7. Preservation of **logical** character order before/after database persistence, JSON export, and re-reading.
8. Real rendering comparison in the deployment environment: browser, OS, fonts, JDK Unicode data version, and text layout libraries can all affect segmentation and display.

**Rule of practice:** preserve logical order in data; specify base direction at display boundaries; isolate spans of unknown direction; use `java.text.Bidi` when run/level analysis is needed; delegate glyph drawing and caret placement to the text layout engine; and inspect invisible controls at high-risk boundaries.

## Still-Relevant Official Documentation

- **Unicode Standard Annex #9 — Unicode Bidirectional Algorithm**, paragraph rules, classes, embedding levels, runs, and isolates: https://www.unicode.org/reports/tr9/
- **Java SE 15 `java.text.Bidi`**, API and method semantics: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/text/Bidi.html
- **Java SE 25 `java.text.Bidi`**, modern Java API documentation: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Bidi.html
- **Java SE `Character.getDirectionality(int)`**, code point directionality information: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html
- **W3C Internationalization — Inline Markup and Bidirectional Text**, using direction and isolation in HTML: https://www.w3.org/International/articles/inline-bidi-markup/
- **Unicode UAX #29 — Text Segmentation**, grapheme cluster concepts: https://www.unicode.org/reports/tr29/

This knowledge about Unicode and Java SE APIs **still applies in modern Java**. For production systems, run on a supported JDK/JVM and verify behavior in the actual target renderer; do not install an end-of-life Java 15 runtime just to practice Bidi.
