# Testing Multilingual Data, Combining Characters, and New Characters

A Java `String` is not a simple sequence of "visible characters". `String` stores text as UTF-16 code units; a Unicode character can occupy one or two code units, a grapheme perceived by a user as one character can consist of multiple code points, and the same letter can have multiple equivalent Unicode encodings. If testing only uses String.length(), charAt(), or raw string comparison, an application can easily split characters in half, miscount length, reject valid data, or mishandle multilingual names.

JDK 26 upgrades the Unicode data supported by Java to **Unicode 17.0**. This upgrade adds 4,803 characters, brings the total number of encoded characters to 159,801, introduces four new scripts, and updates algorithms for text directionality, normalization, and grapheme segmentation. This lesson builds a practical test suite for Vietnamese, characters outside the BMP, combining marks, emoji, RTL text, and new code points.

All APIs used are standard Java SE APIs, not preview features, and do not require `--enable-preview`. Run on JDK 26 or JDK 27 to test Unicode 17.0 data.

## 1. Key Unicode Changes in JDK 26

JDK 26 upgrades the Unicode version used by Character and related APIs from Unicode 16.0 to Unicode 17.0. Key updated components:

| Java Component | Updated Content |
|---|---|
| java.lang.Character | Unicode Character Database 17.0 data: names, categories, scripts, casing, digits, and character properties |
| java.text.Bidi | Updated to Unicode Standard Annex #9 for the bidirectional text algorithm |
| java.text.Normalizer | Updated to Unicode Standard Annex #15 for Unicode normalization |
| java.util.regex | Updated Extended Grapheme Cluster data and rules per Unicode Standard Annex #29 |

Unicode 17.0 adds 4,803 new characters, raising the total number of encoded characters to 159,801. The four new scripts are:

- **Sidetic**: an ancient script used in Anatolia.
- **Tolong Siki**: a modern script used by the Kurukh community in northeastern India.
- **Beria Erfe**: a modern script used by the Zaghawa community in Central Africa.
- **Tai Yo**: a traditional script of the Tai Yo community in northern Vietnam.

Unicode 17.0 also adds CJK Unified Ideographs Extension J with 4,298 new ideographs and adds many characters to existing blocks. These changes matter for validating personal names, place names, research data, multilingual profiles, and user-entered content.

Note: Unicode support in the JDK means only that APIs recognize properties and process code points according to the new Unicode data. It does not automatically provide fonts with glyphs, input keyboards, shaping engines, or accurate rendering across every operating system.

## 2. Distinguishing Code Units, Code Points, and Grapheme Clusters

These are three distinct units, each serving a different purpose.

| Unit | Meaning | Common Java API |
|---|---|---|
| UTF-16 code unit | A 16-bit value in a String or char[] | String.length(), charAt(), chars() |
| Unicode code point | A Unicode value from U+0000 to U+10FFFF | codePointAt(), codePoints(), Character |
| Extended grapheme cluster | A sequence of code points segmented into a unit close to a user-perceived character | BreakIterator, regex \X |

Java stores String as a UTF-16 sequence. Code points in the Basic Multilingual Plane (BMP), from U+0000 to U+FFFF, usually occupy one char. Supplementary code points, greater than U+FFFF, occupy a surrogate pair consisting of a high surrogate and a low surrogate.

A grapheme cluster can consist of multiple code points. For example:

| Text | UTF-16 code units | Code points | Grapheme clusters |
|---|---:|---:|---:|
| A | 1 | 1 | 1 |
| ắ (U+1EAF) | 1 | 1 | 1 |
| a + combining breve + combining acute | 3 | 3 | 1 |
| Woman emoji + ZWJ + laptop | 5 | 3 | 1 |
| Vietnam flag formed by two Regional Indicators | 4 | 2 | 1 |

Therefore, String.length() is not the number of characters a user sees. String.codePointCount() counts code points yet still does not count grapheme clusters. When limiting character count in an input field, cursor positioning, or slicing strings for UI display, choose the unit that matches display requirements.

## 3. Do Not Iterate Unicode by Individual char

A common mistake is iterating char by char and calling Character.isLetter(char). This fails to handle supplementary code points properly because each surrogate half is seen as a separate char value.

For example:

~~~java
String text = "A𠀀B"; // U+20000 is a CJK supplementary code point

for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    System.out.println(Character.isLetter(ch));
}
~~~

The loop above sees the two surrogate code units of U+20000. Neither code unit by itself represents the complete supplementary letter.

Iterate by code point instead:

~~~java
String text = "A𠀀B";

text.codePoints().forEach(codePoint -> {
    System.out.printf(
            "U+%04X %s letter=%s%n",
            codePoint,
            Character.getName(codePoint),
            Character.isLetter(codePoint));
});
~~~

`Character` overloads accepting `int` support supplementary code points. For multilingual data, prefer:

- Character.isLetter(int codePoint).
- Character.isDigit(int codePoint).
- Character.isWhitespace(int codePoint).
- Character.getType(int codePoint).
- Character.UnicodeScript.of(int codePoint).
- Character.getName(int codePoint).

String.chars() returns individual UTF-16 code units without combining surrogate pairs. String.codePoints() combines valid surrogate pairs into code points; unpaired surrogates are still emitted as code unit values. If data must consist of valid Unicode scalar values, check that the UTF-16 string contains no lone surrogates.

## 4. Testing Length Across All Three Units

The following example creates a string containing Vietnamese, a ZWJ emoji, a modifier emoji, and a country flag:

~~~java
import java.text.BreakIterator;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class UnicodeLengthCheck {

    static int countGraphemesWithBreakIterator(String text) {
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

    static int countGraphemesWithRegex(String text) {
        Matcher matcher = Pattern.compile("\\X").matcher(text);

        int count = 0;
        while (matcher.find()) {
            count++;
        }

        return count;
    }

    public static void main(String[] args) {
        String text =
                "\u1EAF"                       // ắ
                + "\uD83D\uDC69\u200D\uD83D\uDCBB" // woman technologist
                + "\uD83D\uDC4D\uD83C\uDFFD"       // thumbs up, medium skin tone
                + "\uD83C\uDDFB\uD83C\uDDF3";      // flag Vietnam

        System.out.println("UTF-16 units: " + text.length());
        System.out.println(
                "Code points: " +
                text.codePointCount(0, text.length()));

        System.out.println(
                "Graphemes (BreakIterator): " +
                countGraphemesWithBreakIterator(text));

        System.out.println(
                "Graphemes (regex): " +
                countGraphemesWithRegex(text));
    }
}
~~~

With the sample string in the example, the expected output is:

~~~text
UTF-16 units: 14
Code points: 8
Graphemes (BreakIterator): 4
Graphemes (regex): 4
~~~

BreakIterator.getCharacterInstance() segments character boundaries by Extended Grapheme Cluster in JDK 26's default implementation. The regex matcher `\X` also matches one Extended Grapheme Cluster. Both follow UAX #29 rules updated to Unicode 17.0 in JDK 26.

Do not use codePointCount() as a substitute for grapheme count when checking user-perceived length. A family emoji or a letter with multiple combining marks can be one grapheme while containing multiple code points.

## 5. Using BreakIterator to Slice Strings Safely

When truncating strings for the UI, do not take a fixed number of `char`s and call `substring()` if the cut point might fall inside a surrogate pair or a grapheme cluster.

Example of taking at most three graphemes:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

static String firstGraphemes(String text, int maximum) {
    if (maximum < 0) {
        throw new IllegalArgumentException("maximum must be non-negative");
    }

    BreakIterator iterator =
            BreakIterator.getCharacterInstance(Locale.ROOT);

    iterator.setText(text);

    int boundary = iterator.first();

    for (int count = 0; count < maximum; count++) {
        int next = iterator.next();

        if (next == BreakIterator.DONE) {
            return text;
        }

        boundary = next;
    }

    return text.substring(0, boundary);
}
~~~

This method returns a string not exceeding the requested number of grapheme clusters. If `text` is shorter than the limit, it returns the entire `text`.

For storage data limits, also verify the byte count after UTF-8 encoding and database column limits. A limit of 20 graphemes does not mean the data occupies at most 20 bytes or 20 UTF-16 code units.

## 6. Normalizing Combining Characters with NFC and NFD

An accented letter can be represented by a precomposed code point or by a base letter plus combining marks. Two strings can look identical while String.equals() returns false because their code point sequences differ.

Vietnamese example:

~~~java
import java.text.Normalizer;

String composed = "\u1EAF";       // ắ: one code point
String decomposed = "a\u0306\u0301"; // a + breve + acute

System.out.println(composed.equals(decomposed)); // false

String composedNfc =
        Normalizer.normalize(composed, Normalizer.Form.NFC);

String decomposedNfc =
        Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(composedNfc.equals(decomposedNfc)); // true
~~~

NFC performs canonical composition, combining composable sequences into precomposed forms. NFD performs canonical decomposition, breaking characters into equivalent components.

Four normalization forms:

| Form | Behavior | Common use case |
|---|---|---|
| NFC | Canonical decomposition then composition | Storing and comparing text in a consistent precomposed form |
| NFD | Canonical decomposition | Processing or analyzing combining marks |
| NFKC | Compatibility decomposition then composition | Compatibility normalization for certain search/identifier flows |
| NFKD | Compatibility decomposition | Analyzing compatibility forms |

Example of checking normalization:

~~~java
String input = "a\u0306\u0301";

if (!Normalizer.isNormalized(input, Normalizer.Form.NFC)) {
    input = Normalizer.normalize(input, Normalizer.Form.NFC);
}
~~~

NFC/NFD handle canonical equivalence. NFKC/NFKD can also discard certain compatibility differences such as ligatures or full-width forms. Do not apply NFKC to all display text arbitrarily because it can alter distinctions the application needs to keep.

Choose a consistent normalization policy for data that is compared, searched, or used as keys. If changing the policy of already stored data, plan a migration and check for post-normalization collisions.

## 7. Normalization Does Not Replace Security Validation

Two visually similar strings are not necessarily the same Unicode string. For example, Latin `a` and Cyrillic `а` are two different code points; NFC does not turn them into the same character.

For usernames, internal domains, account names, or security-sensitive identifiers:

- Explicitly specify allowed scripts.
- Consider a single-script policy or an explicitly permitted combination of scripts.
- Check for invisible characters, control characters, and bidirectional formatting characters.
- Use Unicode Security Mechanisms / UTS #39 to detect confusables and identifier risks.
- Do not treat Character.isUnicodeIdentifierStart() or regex `\p{L}` as a complete security filter.
- Do not conclude that two strings are safe or represent the same identity simply because they share the same NFC form.

Unicode 17.0 updates Identifier_Type data and identifier recommendations in UTS #39. If an application needs to govern multilingual login names, adopt a product-appropriate security policy instead of hand-rolling an allowlist based on a few Unicode blocks.

## 8. Testing New Unicode 17.0 Characters

JDK 26 updates Character to recognize Unicode 17.0 characters. The four new script blocks have these code point ranges:

| Script | Block range |
|---|---|
| Sidetic | U+10940–U+1095F |
| Tolong Siki | U+11DB0–U+11DEF |
| Beria Erfe | U+16EA0–U+16EDF |
| Tai Yo | U+1E6C0–U+1E6FF |

Not every position within a block has an assigned character. Check Character.isDefined(codePoint), Character.getName(codePoint), and Character.UnicodeScript.of(codePoint) instead of assuming every value in the range is assigned.

~~~java
import java.util.stream.IntStream;

public class Unicode17ScriptCheck {

    record ScriptRange(String name, int start, int end) {}

    static void inspect(ScriptRange range) {
        int firstAssigned = IntStream.rangeClosed(
                        range.start(), range.end())
                .filter(Character::isDefined)
                .findFirst()
                .orElseThrow(() -> new AssertionError(
                        "No assigned code point in " + range.name()));

        System.out.printf(
                "%s: U+%X, %s, script=%s%n",
                range.name(),
                firstAssigned,
                Character.getName(firstAssigned),
                Character.UnicodeScript.of(firstAssigned));
    }

    public static void main(String[] args) {
        inspect(new ScriptRange("Sidetic", 0x10940, 0x1095F));
        inspect(new ScriptRange("Tolong Siki", 0x11DB0, 0x11DEF));
        inspect(new ScriptRange("Beria Erfe", 0x16EA0, 0x16EDF));
        inspect(new ScriptRange("Tai Yo", 0x1E6C0, 0x1E6FF));
    }
}
~~~

This test suite confirms that the JDK recognizes at least one assigned code point in each block and returns its corresponding name and script. When you need to verify the full dataset, compare against Unicode Character Database 17.0 rather than testing a single code point.

Unicode 17.0 also adds CJK Unified Ideographs Extension J. For supplementary CJK characters, continue using `int`-accepting APIs and String.codePoints(); do not fall back to iterating individual `char`s.

## 9. Testing New Characters Is Not the Same as Testing Rendering

A code point can be recognized by the JDK yet lack a corresponding glyph in the font on a user's machine. In that case, Character.isDefined() may return true while the UI still displays a box or replacement glyph.

Separate testing into three layers:

1. **Unicode data:** Character recognizes the code point, name, category, and script.
2. **Text processing:** normalization, grapheme segmentation, regex, Bidi, and encoding/decoding behave correctly.
3. **Rendering:** fonts have glyphs, shaping is correct, RTL order is right, combining marks are positioned properly, and the OS supports input.

Particularly with Tai Yo, Unicode confirms the script is encoded, yet display depends on fonts having suitable glyphs and shaping. Do not conclude an application fully supports Tai Yo merely because Character.UnicodeScript recognizes the code point.

## 10. Testing UTF-8 and Invalid Byte Data

When receiving data from HTTP, files, databases, or message brokers, also test encoding at the byte boundary. UTF-8 can represent all Unicode scalar values, but an invalid byte sequence is not valid UTF-8 text.

When malformed data must be rejected, use CharsetDecoder with CodingErrorAction.REPORT:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
~~~

If an application accepts replacing invalid bytes with U+FFFD REPLACEMENT CHARACTER, that is a different data policy decision from rejecting them. Do not silently drop bad bytes when data is used as keys, signatures, identifiers, or financial values.

Test an encode/decode round-trip:

~~~java
import java.nio.charset.StandardCharsets;

String original = "Tiếng Việt: ắ, ộ, ữ; Tai Yo: test";
byte[] bytes = original.getBytes(StandardCharsets.UTF_8);
String decoded = decodeUtf8Strict(bytes);

if (!original.equals(decoded)) {
    throw new AssertionError("UTF-8 round-trip failed");
}
~~~

For external byte inputs, verify:

- Protocol Content-Type and charset.
- Actual charset of the file or stream.
- Whether the UTF-8 byte sequence is valid.
- Whether data was truncated mid-multi-byte sequence.
- Whether any intermediate transcoding step drops data.
- Whether the database, driver, and storage column support all required characters.

Do not assume every byte source is UTF-8 merely because most modern systems use UTF-8.

## 11. Detecting Unpaired Surrogates in a String

A Java String can contain a high surrogate without a trailing low surrogate or a low surrogate without a preceding high surrogate. These values do not form valid Unicode scalar values.

You can check using a CharsetEncoder configured with REPORT:

~~~java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static void validateUtf16ForUtf8(String text)
        throws CharacterCodingException {

    StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(text));
}
~~~

If `text` contains an unpaired surrogate, the encoder reports a malformed input error. This is helpful when data is constructed from `char[]` APIs, string concatenation, parsers, or sources that do not guarantee well-formed UTF-16.

Do not treat String.codePoints() as scalar value validation. That API combines valid surrogate pairs; unpaired surrogates are still emitted as `int` values corresponding to the code unit.

## 12. Testing RTL Text and the Bidi Algorithm

Arabic and Hebrew have right-to-left display direction. A paragraph can mix RTL characters, Latin letters, digits, and punctuation. Storage order in a String is logical order; display order is determined by the Bidirectional algorithm.

Do not manually reverse a String to display RTL text. Reversing strings can break surrogate pairs, combining marks, ZWJ emoji, and Bidi algorithm logic.

JDK 26 updates java.text.Bidi to Unicode 17.0/UAX #9. When testing:

- Use strings containing Arabic/Hebrew together with Latin and digits.
- Check layout in actual UI components.
- Check parentheses, punctuation, and digits inside RTL passages.
- Check copy/paste behavior and logical order when storing.
- Check bidirectional control characters and data protection policies.

You can use Bidi to inspect directional runs:

~~~java
import java.text.Bidi;

String text = "Order رقم 123 - ABC";

Bidi bidi = new Bidi(
        text,
        Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT);

System.out.println("Mixed: " + bidi.isMixed());
System.out.println("Runs: " + bidi.getRunCount());
~~~

This checks directional structure. It does not replace rendering tests with the fonts and UI components the application actually uses.

## 13. Unicode Regex: Properties, Graphemes, and Word Classes

Java regex supports Unicode properties such as:

- `\p{L}`: letter group.
- `\p{M}`: combining mark group.
- `\p{N}`: number group.
- `\p{IsLatin}`: characters in the Latin script.
- `\p{IsArabic}`: characters in the Arabic script.
- `\X`: an Extended Grapheme Cluster.
- `\b{g}`: an Extended Grapheme Cluster boundary.

Example of matching Unicode letters and combining marks:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

String text = "Tiếng Việt ắ 𠀀";

Matcher matcher =
        Pattern.compile("[\\p{L}\\p{M}]+").matcher(text);

while (matcher.find()) {
    System.out.println(matcher.group());
}
~~~

Note: shorthand character classes such as `\w` default to ASCII scope unless `Pattern.UNICODE_CHARACTER_CLASS` is enabled. If you want Unicode behavior for `\w`, `\d`, `\s`, and corresponding POSIX classes, enable that flag or use explicit Unicode properties such as `\p{L}` and `\p{N}`.

For example:

~~~java
Pattern unicodeWord = Pattern.compile(
        "\\w+",
        Pattern.UNICODE_CHARACTER_CLASS);

Pattern explicitLettersAndMarks =
        Pattern.compile("[\\p{L}\\p{M}\\p{N}_]+");
~~~

Do not use a simple `\w` regex as a validator for multilingual personal names. Names with combining marks, hyphens, apostrophes, spaces, and multiple scripts require an explicit product policy.

## 14. Locale-Aware Text Comparison, Searching, and Sorting

String.equals() compares exact code unit sequences. String.compareTo() compares lexicographically by UTF-16 code units; neither API performs normalization or linguistic sorting.

When you need to compare text according to linguistic rules, use Collator with an appropriate locale:

~~~java
import java.text.Collator;
import java.util.Locale;

Collator vietnamese = Collator.getInstance(
        Locale.forLanguageTag("vi"));

int result = vietnamese.compare("a", "á");
~~~

Comparison rules depend on the Collator's locale and strength. For large lists sorted repeatedly, you can create CollationKeys from the same Collator to optimize comparisons, though keys must be regenerated if the locale or collation configuration changes.

Keep these operations distinct:

| Requirement | Approach |
|---|---|
| Exact string equality | String.equals() |
| Text comparison by canonical equivalence | Normalize to the same form, typically NFC, then compare |
| Sorting by linguistic rules | Collator with the appropriate Locale |
| Case-insensitive search | Specify locale and clear case-mapping policy |
| Detecting spoofed/confusable characters | Unicode Security Mechanisms / UTS #39 policy |

Do not use a generic lowercasing step across all languages as a substitute for Unicode case folding or collation. Locale can affect case conversion; for example, certain letters have language-specific rules.

## 15. What Should a Multilingual Test Dataset Include?

A Unicode test suite should not consist only of ASCII and a few accented letters. Maintain intentional fixtures covering the following data categories:

| Data group | Test examples | What to verify |
|---|---|---|
| Precomposed Vietnamese | ắ, ộ, ữ, ấ | Reading, writing, normalizing, and displaying correctly |
| Vietnamese with combining marks | a + U+0306 + U+0301 | NFC/NFD, grapheme count, and cursor boundaries |
| Supplementary characters | CJK U+20000 or other non-BMP code points | Code point iteration without splitting surrogates |
| Emoji modifier | 👍🏽 | Single grapheme cluster |
| ZWJ emoji | 👩‍💻 | Not slicing between code points in the sequence |
| Country flag | 🇻🇳 | Two Regional Indicators segmented together |
| RTL scripts | Arabic and Hebrew | Bidi, punctuation, digits, and logical order |
| Complex combining scripts | Devanagari or Thai | Combining marks and shaping |
| New Unicode 17 | Sidetic, Tolong Siki, Beria Erfe, Tai Yo | Character data, regex properties, and fonts |
| New CJK | Extension J | Supplementary code points and font fallback |
| Malformed strings | Malformed UTF-8 or lone surrogates | Decoder/encoder rejects per policy |
| Spoofed strings | Latin/Cyrillic look-alikes, directional controls | Identifier and security policies |

For each fixture, record explicit expectations: code unit count, code point count, grapheme cluster count, normalization output, script, category, UTF-8 byte length, and rendering capability. Do not keep screenshots alone, because images do not show whether strings share the same code points.

## 16. End-to-End Testing Across the Entire System

Unicode bugs frequently appear at component boundaries, not just inside Java Strings. Test along the actual data path:

~~~text
Input method / Browser / File
          |
          v
      UTF-8 bytes
          |
          v
 CharsetDecoder + validation
          |
          v
       Java String
          |
          +--> Code point validation
          |
          +--> NFC/NFD policy
          |
          +--> Grapheme segmentation
          |
          +--> Bidi / regex / locale
          |
          v
    JDBC / JSON / HTTP
          |
          v
    Database / Message Store
          |
          v
       Read back
          |
          v
   Decode + render + compare
~~~

Test checkpoints:

1. Enter text via keyboard or paste from a browser.
2. Send over HTTP with an explicit charset.
3. Parse JSON/form body and verify no accents are lost.
4. Validate by code point/grapheme as required.
5. Normalize at the proper layer and consistently.
6. Write via JDBC driver into a Unicode-capable column.
7. Read back and compare bytes/code points after decoding.
8. Render with actual fonts on Windows, macOS, Linux, and mobile if supported by the product.
9. Test copy/paste, searching, sorting, and pagination.
10. Check logs, tracing, and exports to ensure characters are neither lost nor altered.

Do not rely on a single Character unit test to conclude that the database or frontend supports Unicode 17. Test every boundary in the architecture.

## 17. Unicode Differences Across JDKs

| JDK | Unicode Character Database |
|---|---|
| JDK 25 | Unicode 16.0 |
| JDK 26 | Unicode 17.0 |
| JDK 27 | Unicode 17.0 |

When upgrading from JDK 25 to JDK 26, newly assigned code points in Unicode 17 can change the results of Character.isDefined(), Character.getType(), Character.isLetter(), regex properties, and related Unicode operations.

JDK 27 continues using Unicode 17.0 according to current API documentation. Do not assume every new JDK release changes the Unicode version.

If validation, classification, or indexing results depend on Unicode properties, include the JDK version in the compatibility matrix and rerun the test suite when upgrading. In distributed systems running multiple JDK versions, nodes may classify new code points differently if they use different Unicode data versions.

## 18. Common Issues and How to Handle Them

| Symptom | Cause | Resolution |
|---|---|---|
| String.length() exceeds visible character count | Counting UTF-16 code units | Use codePointCount or grapheme segmentation as required |
| Characters outside BMP get split in half | Iterating per char | Use codePoints() and `int`-accepting Character APIs |
| Display names look identical yet equals() is false | Strings differ in composed/decomposed form | Normalize to the same form if canonical equality is required |
| Truncation drops accents or emoji | Slicing by char index inside a grapheme cluster | Use BreakIterator or regex \X |
| New characters render as boxes | Font or shaping engine lacks glyphs | Check font fallback and rendering environment |
| Some code points treated as UNASSIGNED | Runtime uses older Unicode data or code point is unassigned | Check JDK and Unicode version; inspect Character.getName() |
| Regex fails to match Unicode letters | Using ASCII-default \w | Use Pattern.UNICODE_CHARACTER_CLASS or properties like \p{L} |
| RTL text appears reversed or punctuation is misplaced | Manually reversing String or not running Bidi/layout properly | Keep logical order and use Bidi-capable components |
| UTF-8 round-trip loses data | Wrong charset or invalid byte sequence | Use explicit UTF-8 and REPORT decoder when invalid input must be rejected |
| Identifiers look alike yet have different code points | Cross-script confusables or invisible characters | Apply UTS #39 policy and script restrictions |
| Large data truncated when saving to DB | Column limit measured in bytes/code units differs from graphemes | Check actual byte length, column type, and charset |

## 19. Comprehensive Hands-On Exercise

Perform using JDK 26 or JDK 27:

1. Create Vietnamese fixtures containing NFC and NFD forms of ắ, ộ, and ữ; verify equals before and after normalization.
2. Create a string with a CJK supplementary code point; compare String.length(), codePointCount(), and codePoints() output.
3. Use Character.isLetter(int), getType(int), getName(int), and UnicodeScript.of(int) to inspect characters outside the BMP.
4. Count grapheme clusters in a string containing combining marks, ZWJ emoji, skin-tone modifiers, and the Vietnam flag using BreakIterator.
5. Repeat the count using regex `\X` and compare results.
6. Slice strings by grapheme cluster; verify no cuts occur inside combining sequences or emoji sequences.
7. Apply Normalizer NFC/NFD/NFKC/NFKD on appropriate fixtures; document result differences.
8. Inspect code points in the four new Unicode 17 script blocks using Character.isDefined(), getName(), and UnicodeScript.of().
9. Decode a valid UTF-8 byte sequence and a malformed byte sequence with CodingErrorAction.REPORT.
10. Test a String containing an unpaired surrogate using a REPORT CharsetEncoder.
11. Test Arabic/Hebrew mixed with Latin and digits using Bidi and an actual UI.
12. Check fonts for glyphs supporting Tai Yo, Sidetic, Tolong Siki, Beria Erfe, and CJK Extension J.
13. Run an end-to-end flow from HTTP input through Java, JDBC, database, and read-back.
14. Run the same test suite on JDK 25 and JDK 26 to verify the Unicode 16.0 to 17.0 change; then verify on JDK 27.

**Completion criteria:** distinguish code units, code points, and grapheme clusters; iterate supplementary characters properly; normalize composed/decomposed Vietnamese; segment combining sequences and emoji; recognize Unicode 17 characters; detect malformed UTF-8 and unpaired surrogates; understand Bidi, Unicode regex, and locale collation; distinguish Unicode data support from font rendering capability; test end-to-end across database and HTTP; identify the impact of upgrading from JDK 25 to JDK 26/27.

## 20. Official References

- [JDK 26 Release Notes – Support for Unicode 17.0](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — updates to Character, Bidi, Normalizer, and regex per Unicode 17.0.
- [Java 26 Character API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html) — Unicode version, UTF-16 representation, code points, and character properties.
- [Java 26 String API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html) — length, codePointCount, chars, and codePoints.
- [Java 26 BreakIterator API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/BreakIterator.html) — character boundary segmentation by Extended Grapheme Cluster.
- [Java 26 Pattern API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html) — Unicode properties, \X, \b{g}, and UNICODE_CHARACTER_CLASS.
- [Java 26 Normalizer API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html) — NFC, NFD, NFKC, and NFKD forms.
- [Java 26 Bidi API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Bidi.html) — bidirectional text direction handling.
- [Java 26 CharsetDecoder API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html) — decoding byte sequences and handling malformed/unmappable input.
- [Unicode 17.0.0](https://www.unicode.org/versions/Unicode17.0.0/) — new characters, new blocks, new scripts, and Unicode Standard Annex updates.
- [Unicode Standard Annex #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/) — definitions of Unicode normalization forms.
- [Unicode Standard Annex #29: Unicode Text Segmentation](https://www.unicode.org/reports/tr29/) — grapheme, word, and sentence boundary rules.
- [Unicode Standard Annex #9: Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/) — algorithm for displaying mixed RTL/LTR text.
- [Unicode Technical Standard #39: Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/) — identifier profiles, mixed-script handling, and confusable detection.
- [Java 27 Character API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html) — confirms JDK 27 continues using Unicode 17.0.

Unicode 17.0 expands character recognition and updates text segmentation in JDK 26. To process multilingual data accurately, verify the right data unit at each step: bytes, UTF-16 code units, code points, grapheme clusters, and rendered glyphs.
