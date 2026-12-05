# Unicode, Character Width, and Vietnamese Text

A line of text can look very short yet take up many storage units, or vice versa. When displaying Vietnamese in a terminal, you need to distinguish UTF-8 bytes, Java UTF-16 code units, Unicode code points, grapheme clusters, and terminal display cells. Each concept answers a different question.

For example, the character **ệ** can be encoded as a single precomposed code point or as the letter **e** combined with diacritical marks. Users see one character in both cases. Java may count them as different numbers of units, yet terminals usually display them in the same single cell. If you use **String.length()** to align columns, truncate strings, or measure UI length, tables can misalign and Vietnamese tone/diacritic marks can be separated from their base letters.

This lesson explains how Java and terminals represent Unicode, how to measure display width with JLine, how to handle NFC/NFD normalization, and what to test when developing a Spring Shell CLI with a Vietnamese interface.

## 1. Five Concepts to Distinguish

| Concept | Unit Counted | Question It Answers |
|---|---|---|
| UTF-8 byte | Byte in the encoded string | How many bytes does the data occupy when transmitted or stored? |
| UTF-16 code unit | 16-bit unit in a Java String | How many Java index units does the String have? |
| Unicode code point | Unicode code value | How many code points does the string contain? |
| Grapheme cluster | Group of code points perceived by the user as one character | How many character units can the user move the cursor across or delete? |
| Terminal cell | Column cell in the terminal grid | How many columns does the text occupy when displayed? |

These measurements are not interchangeable. Byte count is for I/O; UTF-16 code units are for String indexing; code points are for Unicode processing; grapheme clusters are for operations on user-perceived characters; terminal cells are for alignment and line wrapping.

Illustrative examples:

| Content | UTF-16 code units | Code points | Grapheme clusters | Typical terminal columns |
|---|---:|---:|---:|---:|
| A | 1 | 1 | 1 | 1 |
| ệ in NFC form | 1 | 1 | 1 | 1 |
| e + combining marks in NFD form | 3 | 3 | 1 | 1 |
| 中 | 1 | 1 | 1 | 2 |
| 😀 | 2 | 1 | 1 | Usually 2 |
| 🇻🇳 | 4 | 2 | 1 | Usually 2, depends on terminal |

The terminal widths in the table are typical values, not a guarantee across all terminals, fonts, and Unicode algorithms.

## 2. Java String Counts UTF-16 Code Units

Java stores **String** content in UTF-16. The **length()** method returns the number of 16-bit code units, not the number of UTF-8 bytes, code points, or characters visible to the user.

Unicode characters in the Basic Multilingual Plane normally use one code unit. Code points outside this plane, such as many emoji, use a surrogate pair consisting of two code units.

~~~java
String vietnamese = "Tiếng Việt";
String emoji = "😀";

System.out.println(vietnamese.length()); // 10
System.out.println(emoji.length());      // 2
~~~

If you need the number of code points, use **codePointCount()**:

~~~java
int codePoints = emoji.codePointCount(0, emoji.length());
System.out.println(codePoints); // 1
~~~

If you need the byte count when UTF-8 encoded, specify the charset explicitly:

~~~java
import java.nio.charset.StandardCharsets;

String text = "Tiếng Việt";
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length;
~~~

Do not use **length()** to calculate transmission size, and do not use byte counts to align terminal columns. One character can take multiple UTF-8 bytes while occupying only one display cell.

## 3. A Code Point Is Not Always One User-Perceived Character

An accented character can consist of a precomposed code point or a base letter plus combining marks. Unicode calls the unit closest to what a user perceives as a character a **grapheme cluster**.

For example, the character **ệ**:

- NFC form usually uses a single precomposed code point.
- NFD form is decomposed into the letter e and combining marks.
- Both representations are canonically equivalent and readers see the exact same character.

Java provides **Normalizer** to convert between Unicode normalization forms:

~~~java
import java.text.Normalizer;

String composed = "\u1EC7"; // ệ, precomposed form
String decomposed =
        Normalizer.normalize(composed, Normalizer.Form.NFD);
String normalizedAgain =
        Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.equals(normalizedAgain)); // true
System.out.println(composed.length()); // 1
System.out.println(decomposed.length()); // 3
System.out.println(
        decomposed.codePointCount(0, decomposed.length())
); // 3
~~~

Two strings can look identical yet **String.equals()** still returns false if their Unicode representations differ. If business logic treats canonically equivalent representations as the same content, normalize them to a consistent form before comparing or storing.

### 3.1. Counting Grapheme Clusters with BreakIterator

**BreakIterator.getCharacterInstance()** determines character boundaries according to Java's text segmentation rules. On modern JDKs, character boundary analysis follows Unicode Extended Grapheme Clusters.

~~~java
import java.text.BreakIterator;
import java.util.Locale;

static int graphemeCount(String text) {
    BreakIterator iterator =
            BreakIterator.getCharacterInstance(Locale.ROOT);
    iterator.setText(text);

    int count = 0;
    iterator.first();
    while (iterator.next() != BreakIterator.DONE) {
        count++;
    }
    return count;
}
~~~

You can use the function above to count user-perceived characters:

~~~java
String composed = "\u1EC7";
String decomposed =
        Normalizer.normalize(composed, Normalizer.Form.NFD);

System.out.println(graphemeCount(composed));   // 1
System.out.println(graphemeCount(decomposed)); // 1
~~~

**BreakIterator** resolves character boundaries; it does not calculate terminal column count. A grapheme cluster can occupy one or two columns depending on its content and how the terminal renders it.

## 4. Why Does Vietnamese Text Easily Misalign Terminal Tables?

Vietnamese uses Latin letters combined with multiple tone and diacritical marks. Letters such as **ă**, **â**, **ê**, **ô**, **ơ**, **ư**, **đ** and their tone-marked forms can appear as precomposed code points or as a base letter followed by combining marks.

In a terminal using an appropriate font, a Vietnamese character typically occupies one column. In decomposed form, combining marks usually have zero width and are drawn onto the base letter. Therefore, an NFD string may have more code points without occupying extra columns.

For example, a table like the following can misalign if width is calculated using **String.length()**:

~~~text
Name                 Status
Nguyễn Thị Ánh      Active
Lê                   Pending
Trần Văn Bình        Active
~~~

If the data mixes NFC and NFD forms, the number of code units differs even when the visual content looks identical. Using **String.length()** or counting code points to pad spaces will not accurately reflect the columns used by the terminal.

Other causes of misaligned tables include:

- CJK characters typically occupy two columns.
- Emoji are typically two columns wide, but emoji sequences with ZWJ, flags, or variation selectors can contain many code points.
- Combining marks usually do not occupy their own columns.
- East Asian Ambiguous characters can be one or two columns wide depending on context and terminal.
- Tabs move the cursor to the next tab stop; their width depends on the current cursor position.
- ANSI escape sequences change color or font style without occupying display columns.

## 5. Display Width and East Asian Width

Unicode Standard Annex #11 defines the **East_Asian_Width** property with categories Wide, Fullwidth, Halfwidth, Narrow, Ambiguous, and Neutral. This property is useful for East Asian text processing, but it is not a direct column-measuring algorithm for every modern terminal.

Common rules in terminals:

| Character Type | Typical Width |
|---|---:|
| Latin letters, precomposed Vietnamese characters | 1 column |
| Combining marks | 0 columns |
| Han characters, Hiragana, Katakana, fullwidth Hangul | 2 columns |
| Emoji presentation | Usually 2 columns |
| Control characters | Not rendered as normal characters |
| Ambiguous characters | 1 or 2 columns depending on context |

Some punctuation marks, mathematical symbols, or Greek characters may be classified as ambiguous. Without contextual information, UAX #11 recommends resolving them as narrow; terminals may still apply their own rules.

Actual width also depends on:

- The terminal emulator and its `wcwidth` implementation.
- The active font and font fallback.
- Locale or East Asian display settings.
- Support for grapheme clusters and emoji sequences.
- The version of Unicode data used by the width-measuring library.

Therefore, you should not write a simplistic rule table such as "ASCII is 1, other characters are 2". That approach will miscalculate accented Vietnamese characters, combining marks, symbols, and emoji.

## 6. Measuring Width with JLine

JLine provides **WCWidth** to determine the display width of Unicode characters and **AttributedString.columnLength()** to measure an entire string in terminal columns. AttributedString accounts for wide characters, zero-width combining marks, and hidden escape content.

In Spring Shell 4, the core module no longer depends on JLine. If your application needs the JLine console and JLine width-measurement APIs, add the **spring-shell-jline** dependency matching your Spring Shell version. A Spring Shell 4 application can still use the standard JDK console without JLine.

With Gradle, declare the JLine module provided by Spring Shell:

~~~gradle
dependencies {
    implementation("org.springframework.shell:spring-shell-jline")
}
~~~

To avoid version mismatches, use Spring Shell dependency management or your project's BOM rather than picking a JLine version different from the one Spring Shell was tested against.

Example of measuring width when the application already has a JLine Terminal:

~~~java
import org.jline.terminal.Terminal;
import org.jline.utils.AttributedString;

static int terminalColumns(String text, Terminal terminal) {
    return new AttributedString(text).columnLength(terminal);
}
~~~

Pass the terminal managed by the application into the measurement function. Do not create a second terminal inside Spring Shell just to compute widths, because a new terminal could read input or write output on a different device.

JLine can also measure strings without passing a terminal:

~~~java
int columns = new AttributedString("Nguyễn Thị Ánh").columnLength();
~~~

When passing a **Terminal**, JLine can use the terminal's grapheme-cluster mode information to measure multi-code-point sequences like ZWJ emoji or flags the way the terminal cursor moves. When the terminal does not support that mode, measurement still falls back to the character width rules implemented by JLine.

### 6.1. Aligning Columns Using Display Width

If building tables manually, compute the number of padding spaces using terminal display width:

~~~java
import org.jline.terminal.Terminal;
import org.jline.utils.AttributedString;

static String padRight(
        String value,
        int targetColumns,
        Terminal terminal) {

    int usedColumns =
            AttributedString.fromAnsi(value).columnLength(terminal);
    int spaces = Math.max(0, targetColumns - usedColumns);
    return value + " ".repeat(spaces);
}
~~~

Usage example:

~~~java
String header = padRight("Name", 24, terminal) + "Status";
String row = padRight("Nguyễn Thị Ánh", 24, terminal) + "Active";
~~~

This example assumes each cell is a single line of text without tabs or newline characters. **fromAnsi()** parses ANSI styles before measuring so escape sequences are not counted as columns. If tabs are present, expand them to tab stops before measuring.

### 6.2. Truncating Strings by Display Columns

Do not truncate strings with **substring(0, maxColumns)** when the goal is to limit the number of columns. Substring indices are UTF-16 offsets; they can split a surrogate pair in half or separate a combining mark from its base letter.

A safer approach is:

1. Use **BreakIterator** to find grapheme cluster boundaries.
2. Use JLine to measure the width of each cluster or accumulated prefix.
3. Only append the next cluster if the total column count remains within the limit.
4. If needed, reserve one column in advance for an ellipsis.

Grapheme boundaries prevent detaching Vietnamese diacritics from letters. JLine display width enforces limits by actual terminal columns. Both steps are necessary; relying on code point counts alone is still not enough.

## 7. Unicode Normalization for Vietnamese Text

Unicode allows certain accented letters to be represented in precomposed or decomposed forms. These two forms can be canonically equivalent while having different byte sequences and code points.

**NFC** is usually the right choice for general text exchange and storage. Java provides:

~~~java
import java.text.Normalizer;

String canonicalText =
        Normalizer.normalize(input, Normalizer.Form.NFC);
~~~

You should normalize when the data contract requires equivalent representations to share the same form, such as before comparing display names or generating search keys. There is no need to normalize repeatedly on every render if stored data already follows a clear convention.

Do not automatically strip Vietnamese accents to fix alignment bugs. **"Toàn"**, **"Toản"**, **"Toãn"**, and **"Toạn"** are distinct words. Stripping diacritics loses information and can create duplicate names.

Do not arbitrarily substitute **NFKC** for NFC. NFKC also folds compatibility distinctions and can alter content. Only use it when business requirements permit merging those compatibility forms.

If you need to sort Vietnamese names according to linguistic rules, **String.compareTo()** does not sort according to the Vietnamese alphabet. Use **Collator** with the appropriate locale:

~~~java
import java.text.Collator;
import java.util.Locale;

Collator vietnameseCollator =
        Collator.getInstance(Locale.forLanguageTag("vi-VN"));
names.sort(vietnameseCollator);
~~~

Collation governs comparison and sorting rules; normalization governs representation standardization; display width measures columns. These three concerns need to be handled separately.

## 8. UTF-8 Encoding and Terminal Fonts

To display Vietnamese properly, the entire data path must use a consistent encoding:

1. Source files and configuration files are saved as UTF-8.
2. The JVM reads data from files, networks, or databases using the proper charset.
3. The terminal receives output using a compatible encoding, typically UTF-8.
4. The terminal font contains glyphs for Vietnamese letters and combining marks.

For applications creating a JLine Terminal directly, you can specify the encoding:

~~~java
import org.jline.terminal.Terminal;
import org.jline.terminal.TerminalBuilder;

Terminal terminal = TerminalBuilder.builder()
        .encoding("UTF-8")
        .build();
~~~

This is an example for applications managing their own terminal. In Spring Shell, configure the terminal used by the runner; do not create a second terminal solely to apply an encoding.

Proper encoding does not guarantee glyphs will render nicely. If the terminal displays boxes, question marks, or replacement characters, inspect the font and font fallback. If text appears as mojibake such as **Tiáº¿ng Viá»‡t**, check the encoding where data is read and written rather than stripping diacritics.

On Windows, PowerShell, Windows Terminal, Command Prompt, and IDE terminals may have different console configurations. Test directly in the environment where users will run the application. Do not assume Linux locale settings have the same meaning on Windows.

## 9. ANSI Colors and Control Characters

ANSI escape sequences can change colors, make text bold, underline, or move the cursor. These control bytes are not visible characters, yet if you measure raw string length, they still inflate **String.length()**.

When using JLine, construct **AttributedString** and **AttributedStyle** to separate content from presentation style. If receiving a string that already contains ANSI escapes, use JLine's ANSI parser before measuring or aligning columns.

Do not include raw escape sequences in data that scripts or consumers need to parse. Keep styles for interactive mode; for machine-readable output, disable colors and emit content strictly according to the schema.

Tabs and control characters also require dedicated rules:

- Tabs depend on cursor position and tab stops and do not have a fixed width.
- CR/LF ends a line rather than representing an ordinary text column.
- Backspace, bell, and escape can alter terminal behavior.
- Untrusted user input may contain control characters that corrupt layout or spoof messages.

If displaying user-provided names or descriptions, consider stripping or escaping control characters according to your display contract. Do not strip combining marks, as they are valid components of Vietnamese letters.

## 10. Common Errors

| Symptom | Cause | How to Fix |
|---|---|---|
| Table misaligns when names have accents | Using String.length() to align columns | Measure display width with JLine or a wcwidth library |
| Vietnamese diacritics separated from letters | Splitting strings between base character and combining mark | Slice along grapheme cluster boundaries |
| Emoji shifts the cursor position | Counting code points as one cell each | Use display width measurement and grapheme mode when supported |
| CJK characters make columns wider than expected | Assuming every code point takes one column | Handle wide characters that normally occupy two columns |
| Vietnamese text turns into garbled characters | Inconsistent read and write encodings | Use UTF-8 end-to-end and inspect console configuration |
| Characters appear as boxes | Font lacks glyphs or font fallback is unsuitable | Choose a font supporting Vietnamese and required Unicode |
| Two identical-looking strings return false in equals | Different NFC and NFD forms | Normalize before comparing if required by contract |
| Names sorted in wrong Vietnamese order | Using String.compareTo() | Use Collator with the vi-VN locale |
| Misalignment when ANSI colors are present | Measuring raw strings containing escape sequences | Use AttributedString or strip ANSI before measuring |
| Columns shift when tabs are present | Assuming tab is always one column wide | Expand tabs to tab stops before measuring |
| Characters lost after normalization | Improper use of NFKC or accent stripping | Choose normalization per data requirements and preserve Vietnamese accents |

## 11. Testing Terminal Interfaces with Unicode

Tests should use realistic strings rather than ASCII alone:

| Data Group | Example | What to Verify |
|---|---|---|
| NFC Vietnamese | Nguyễn Thị Ánh | Accents are displayed and columns align properly |
| NFD Vietnamese | Characters decomposed with Normalizer.Form.NFD | Diacritics are not detached and display width is accurate |
| Non-BMP characters | 😀 | Surrogate pairs are not split in half |
| Emoji sequences | 🇻🇳, 👨‍👩‍👧‍👦 | Cursor and column alignment match terminal capabilities |
| CJK | 中, 日, 한 | Wide characters occupy the right number of columns |
| Combining marks | e + combining marks | Marks are not counted as independent columns |
| Ambiguous width | Mathematical symbols, punctuation | Verify against target terminal and font |
| ANSI styles | Colored and bold line | Width measurement ignores escape sequences |
| Tabs and newlines | Multi-line content | Wrapping and alignment follow tab stops and line breaks |
| Terminal resize | Changing window width | Tables are recalculated instead of keeping stale widths |

Test at least on:

- Actual interactive terminals used by target users.
- Windows Terminal or currently supported Windows terminals.
- Linux/macOS terminals if the application is distributed cross-platform.
- Primary fonts and fallback fonts.
- JLine terminals with and without grapheme-cluster mode if the application uses JLine.

In automated tests, check code unit count, code point count, grapheme cluster count, and display width separately. Do not rely on a single assertion based on **String.length()** to conclude the UI is properly aligned.

## 12. Checklist Before Releasing a Vietnamese CLI

1. Sources, resources, and configuration files are saved in UTF-8.
2. Input and output use explicitly defined charsets.
3. NFC/NFD Vietnamese data follows a consistent convention.
4. String.length() or byte counts are never used to align terminal columns.
5. Strings are never sliced inside a surrogate pair or grapheme cluster.
6. CJK, combining mark, and emoji widths are calculated with an appropriate algorithm.
7. Tabs, ANSI escapes, and control characters have clear handling rules.
8. Terminal fonts support the required glyphs.
9. Vietnamese text sorting uses the proper locale when linguistic ordering is needed.
10. Tables and prompts are tested after terminal resizing.
11. JLine is explicitly declared if a Spring Shell 4 application needs JLine APIs.
12. Limitations of target terminals are documented and tested.

A Vietnamese terminal interface stays stable when the application respects both how Unicode is encoded and how terminals occupy columns. Use code points and grapheme clusters for text manipulation, use display width for alignment, and test encoding and fonts in real terminals.

## References

- [Java SE — String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html) — UTF-16 code units, codePointAt, codePointCount, and String indexing.
- [Java SE — BreakIterator](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/BreakIterator.html) — character, word, and sentence boundary analysis.
- [Java SE — Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html) — NFC, NFD, NFKC, and NFKD Unicode normalization.
- [Unicode Standard Annex #11 — East Asian Width](https://www.unicode.org/reports/tr11/) — Unicode width properties and considerations for terminal environments.
- [Unicode Standard Annex #29 — Text Segmentation](https://www.unicode.org/reports/tr29/) — grapheme clusters, word boundaries, and sentence boundaries.
- [Unicode FAQ — Normalization](https://www.unicode.org/faq/normalization.html) — canonical equivalence and choosing between NFC and NFD.
- [JLine — Unicode Support](https://jline.org/docs/advanced/unicode-support/) — terminal encoding, Unicode input/output, and character width.
- [JLine — Grapheme Cluster Mode](https://jline.org/docs/advanced/grapheme-cluster-mode/) — terminal mode 2027 and multi-code-point emoji sequences.
- [JLine API — WCWidth](https://javadoc.io/doc/org.jline/jline/3.30.17/org/jline/utils/WCWidth.html) — measuring Unicode character width in terminals.
- [JLine API — AttributedCharSequence](https://javadoc.io/doc/org.jline/jline/3.30.17/org/jline/utils/AttributedCharSequence.html) — measuring column display width and grapheme-cluster mode support.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — JLine separated from core and available via the spring-shell-jline module.
