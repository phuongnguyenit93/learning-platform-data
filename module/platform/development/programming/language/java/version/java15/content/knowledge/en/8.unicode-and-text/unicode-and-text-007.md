# Testing Vietnamese Diacritics, Emoji, and Supplementary Characters in Java

## 1. Goal and Scope

A Java text-processing program must read, store, compare, slice, and transmit data **without losing Vietnamese diacritics, splitting emoji, or corrupting Unicode characters**. Testing only with `"abc"` misses many bugs because each ASCII letter typically occupies exactly one UTF-8 byte, one UTF-16 `char`, one Unicode code point, and one visible character cluster. Vietnamese text and emoji demonstrate that these quantities **are not always equal**.

The tests in this lesson focus on:

1. **Vietnamese diacritics:** preserving UTF-8 text and properly comparing precomposed (*precomposed*) vs. combining (*decomposed*) accented strings when normalization is required.
2. **Emoji and supplementary characters:** counting, iterating, and slicing strings by UTF-16/code points and detecting valid surrogate pairs.
3. **User-visible character clusters:** emoji with `zero-width joiner` (ZWJ) and national flags can contain multiple code points while rendering as one cluster.
4. **Input/output:** testing UTF-8 round-trips and rejecting invalid UTF-8 byte sequences when business logic requires strict well-formed data.

The APIs used here are **currently supported** Java SE APIs running on **JDK 17 or later**, requiring no preview mode. This provides a practical testing baseline for Java 15+ applications.

## 2. Distinguishing Bytes, `char`s, Code Points, and Grapheme Clusters

| Unit | Meaning | Java API / Check |
| --- | --- | --- |
| **UTF-8 byte** | Byte count when encoding text to UTF-8. Non-ASCII characters can take multiple bytes. | `s.getBytes(StandardCharsets.UTF_8).length` |
| **UTF-16 code unit** | Each 16-bit `char` element of a `String`; characters outside the BMP take **two** code units (a surrogate pair). | `s.length()`, `s.charAt(i)`, `s.chars()` |
| **Unicode code point** | A single Unicode value, either inside or outside the BMP. A code point outside the BMP takes two UTF-16 `char`s. | `s.codePointCount(0, s.length())`, `s.codePoints()`, `s.codePointAt(i)` |
| **Extended grapheme cluster** | A text cluster typically perceived by users as one character; may consist of multiple code points for diacritics or ZWJ-joined emoji. | `Pattern.compile("\\X")` and `matcher(...).results().count()` |

**Do not use `String.length()` to count user-visible letters.** It returns UTF-16 code unit count. Counting code points also does not always equal the number of visible clusters: Vietnamese letters with combining marks, national flags formed from two regional indicators, and ZWJ emoji are clear examples.

### Typical Test Case Suite

| Value | UTF-16 `length()` | Code points | `\X` clusters | Explanation |
| --- | ---: | ---: | ---: | --- |
| `"A"` | 1 | 1 | 1 | Simple ASCII |
| `"ắ"` (U+1EAF) | 1 | 1 | 1 | Precomposed Vietnamese letter in BMP |
| `"a\u0306\u0301"` | 3 | 3 | 1 | `a` + breve + acute accent, visually equivalent to `ắ` |
| `"🙂"` (U+1F642) | 2 | 1 | 1 | Emoji is a **supplementary** code point using one surrogate pair |
| `"👩‍💻"` | 5 | 3 | 1 | Woman + ZWJ + laptop, one emoji cluster |
| `"🇻🇳"` | 4 | 2 | 1 | Two regional indicators forming one flag |

These counts can be verified directly with the program in Section 7. `\X` segmentation follows the Unicode rules used by the running JDK. Unicode and character classification databases can be updated across JDK versions; for new emoji or strict display requirements, re-test on the **target JDK**.

## 3. Testing Vietnamese Diacritics: NFC and NFD

Unicode allows certain accented letters to be represented by multiple **canonically equivalent** code point sequences. For example:

- `"ắ"` can use the single precomposed code point **U+1EAF**.
- `"a\u0306\u0301"` has three code points: `a`, combining breve (U+0306), and combining acute accent (U+0301).

Both strings typically look like the same letter, yet **`String.equals()` returns `false`** because their code units differ. Java does not normalize `String` automatically during comparison.

~~~java
import java.text.Normalizer;

String composed = "ắ";
String decomposed = "a\u0306\u0301";

boolean rawSame = composed.equals(decomposed); // false

String left = Normalizer.normalize(composed, Normalizer.Form.NFC);
String right = Normalizer.normalize(decomposed, Normalizer.Form.NFC);

boolean canonicalSame = left.equals(right); // true
~~~

The snippet above is **illustrative**, not a standalone file with `main`. The complete program in Section 7 tests both cases.

`java.text.Normalizer` supports:

- **NFC:** canonical decomposition followed by canonical composition; usually appropriate when unifying natural text for comparison/storage.
- **NFD:** canonical decomposition; useful for deliberate mark-level processing.
- **NFKC/NFKD:** compatibility normalization, which can discard formatting and semantic distinctions. Do not apply automatically to all user data unless business rules require it.

**Minimal test coverage:** assert that the raw strings differ, become equal after NFC, and that precomposed `ắ` has `length()==1` while the combining-mark variant has `length()==3`. Both forms can still produce **one visible cluster**.

Note: **Unicode normalization is not accent stripping or case-insensitivity**. When implementing Vietnamese search, specify the exact requirement: exact match, NFC-normalized match, accent-insensitive search, or locale-aware collation. Never strip accents automatically, as `ma`, `má`, and `mà` carry completely different meanings.

## 4. Testing Emoji and Supplementary Characters

### 4.1. Non-BMP Emoji Form a Surrogate Pair

`"🙂"` is Unicode code point **U+1F642**, lying outside the **Basic Multilingual Plane (BMP)**. Java `String` uses UTF-16 for representation, so:

~~~java
String emoji = "🙂";

emoji.length();                        // 2 UTF-16 code units
emoji.codePointCount(0, emoji.length()); // 1 Unicode code point
emoji.codePointAt(0);                  // 0x1F642

Character.isHighSurrogate(emoji.charAt(0)); // true
Character.isLowSurrogate(emoji.charAt(1));  // true
emoji.getBytes(StandardCharsets.UTF_8).length; // 4 bytes
~~~

This is an **illustrative snippet**; the standalone class in Section 7 contains runnable assertions. Methods taking a single `char` do not receive complete information for supplementary characters.

**Do not write `assertEquals(1, emoji.length())`**: the right value is 2. If your goal is counting code points, use `codePointCount(...)` or `codePoints().count()`. If you need visible cluster count, use an appropriate grapheme segmentation algorithm.

### 4.2. Safe Slicing by Code Point

For `String mixed = "A🙂B";`, the emoji starts at UTF-16 index 1 and occupies **two** positions. `mixed.substring(1, 2)` slices only the **high surrogate**, producing a string without a valid pair. To slice exactly **one code point**:

~~~java
String mixed = "A🙂B";
int start = mixed.offsetByCodePoints(0, 1);
int end = mixed.offsetByCodePoints(start, 1);
String safeEmoji = mixed.substring(start, end); // "🙂"
~~~

`offsetByCodePoints` steps by code points, yet **does not guarantee keeping a full grapheme cluster intact**. If a string contains combining marks or ZWJ-joined emoji, slicing one code point can still break a visible cluster. For UI-facing edits (deleting one user-visible character, cursor movement), operate on grapheme boundaries.

### 4.3. Detecting Split Surrogates

A `String` can contain **unpaired surrogates**. `String.codePointCount` is not a UTF-16 validator: it still counts an unpaired surrogate as one element. When data must be valid, verify that every high surrogate is followed by a low surrogate and that no low surrogate appears standalone.

The program in Section 7 includes `wellFormedUtf16(String)` to verify this, and deliberately tests a string containing only `(char) 0xD83D` to assert it is **invalid**. Such validation is useful before exchanging text with encoders, protocols, or APIs that require well-formed Unicode.

## 5. Testing ZWJ-Joined Emoji and National Flags

A user-visible symbol does not necessarily correspond to a single code point:

- `"👩‍💻"` consists of **U+1F469** (woman), **U+200D** (zero-width joiner), and **U+1F4BB** (laptop). In UTF-16 it has **5 code units** and **3 code points**, yet `\X` can recognize it as **1 extended grapheme cluster**.
- `"🇻🇳"` consists of two **regional indicator symbols** (V and N). It takes **4 UTF-16 code units**, **2 code points**, and **1 grapheme cluster**.

In Java regex, `\X` denotes an *extended grapheme cluster*:

~~~java
import java.util.regex.Pattern;

Pattern grapheme = Pattern.compile("\\X");
long count = grapheme.matcher("👩‍💻").results().count(); // 1 on the tested JDK
~~~

Inside a **Java string**, two backslashes `"\\X"` are required to pass one literal backslash to the regular expression engine. `Matcher.results()` has been available since Java 9 and works on Java 17+.

**Set realistic expectations:** a grapheme cluster is a text segmentation unit under Unicode rules, not a guarantee that a UI will draw a single icon. Whether an emoji renders as one glyph or multiple glyphs depends on fonts, platforms, and rendering engines. If software requires consistent Unicode/emoji segmentation across versions, pin the JDK/algorithm version and include key Unicode cases in regression tests.

## 6. Testing UTF-8 Data at I/O Boundaries

Vietnamese diacritics and emoji are easily corrupted when reading/writing files or passing data through inconsistent encoding layers. Specify **UTF-8** explicitly:

~~~java
import java.nio.charset.StandardCharsets;

String value = "Tiếng Việt 🙂";
byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);

boolean roundTrip = value.equals(decoded); // true
~~~

For files, use `Files.readString(path, StandardCharsets.UTF_8)` and `Files.writeString(path, text, StandardCharsets.UTF_8)` where appropriate. When compiling source files containing Vietnamese text, pass `javac -encoding UTF-8` to avoid depending on the tool or machine default encoding.

**An encode-and-decode round-trip with the same encoding** is necessary but insufficient to test malformed input. Constructors such as `new String(bytes, charset)` may replace invalid byte sequences with the replacement character `U+FFFD` according to default error handling. If the application must **reject invalid UTF-8**, use `CharsetDecoder` with `CodingErrorAction.REPORT` to catch `CharacterCodingException`.

For example, the two bytes `C3 28` are not valid UTF-8 because `C3` requires a continuation byte, whereas `28` is not a continuation byte. The runnable program in Section 7 verifies that the decoder rejects this input.

**Distinguishing failure modes:**

- **Mojibake:** bytes are decoded using a different encoding than the source encoding (e.g., Vietnamese characters turn into garbled characters). Inspect raw bytes along with input and output charsets.
- **Normalization mismatch:** two strings look identical yet `equals` returns false due to NFC/NFD; changing charsets will not fix this.
- **Truncated surrogate:** operations on UTF-16 indices broke a supplementary code point; converting to UTF-8 afterward will not restore the damaged string accurately.

## 7. Complete Test Program in Java 17+

Create the file **`UnicodeVietnameseEmojiTests.java`** and save it as **UTF-8**. The program uses only Java SE APIs; any failing assertion throws `AssertionError` and halts. It does not depend on the JVM `-ea` flag required by standard `assert` statements.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.regex.Pattern;

public class UnicodeVietnameseEmojiTests {
    private static final Pattern GRAPHEME = Pattern.compile("\\X");
    private static int passed = 0;

    public static void main(String[] args) {
        String accented = "ắ";
        String decomposed = "a\u0306\u0301";
        String emoji = "🙂";
        String joinedEmoji = "👩‍💻";
        String flag = "🇻🇳";
        String sentence = "Tiếng Việt: Nguyễn, Trường, ắ, ộ";

        check("different raw encodings",
                !accented.equals(decomposed));
        check("NFC equivalence",
                Normalizer.normalize(accented, Normalizer.Form.NFC)
                        .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFC)));
        check("Vietnamese length",
                accented.length() == 1 && decomposed.length() == 3
                        && accented.codePointCount(0, accented.length()) == 1
                        && decomposed.codePointCount(0, decomposed.length()) == 3);
        check("Vietnamese grapheme",
                graphemeCount(accented) == 1 && graphemeCount(decomposed) == 1);

        check("supplementary emoji",
                emoji.length() == 2 && emoji.codePointCount(0, emoji.length()) == 1
                        && emoji.codePointAt(0) == 0x1F642
                        && Character.isSurrogatePair(emoji.charAt(0), emoji.charAt(1))
                        && emoji.getBytes(StandardCharsets.UTF_8).length == 4);
        String mixed = "A" + emoji + "B";
        int start = mixed.offsetByCodePoints(0, 1);
        int end = mixed.offsetByCodePoints(start, 1);
        check("safe substring by code point",
                mixed.substring(start, end).equals(emoji)
                        && !wellFormedUtf16(mixed.substring(start, start + 1)));
        check("joined emoji grapheme",
                joinedEmoji.length() == 5
                        && joinedEmoji.codePointCount(0, joinedEmoji.length()) == 3
                        && graphemeCount(joinedEmoji) == 1);
        check("flag grapheme",
                flag.length() == 4
                        && flag.codePointCount(0, flag.length()) == 2
                        && graphemeCount(flag) == 1);

        String payload = sentence + " | " + decomposed + " | " + emoji + joinedEmoji + flag;
        byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);
        check("UTF-8 round trip",
                payload.equals(new String(bytes, StandardCharsets.UTF_8)));
        check("well formed UTF-16",
                wellFormedUtf16(payload)
                        && !wellFormedUtf16(String.valueOf((char) 0xD83D)));

        boolean rejected = false;
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(new byte[]{(byte) 0xC3, (byte) 0x28}));
        } catch (CharacterCodingException ex) {
            rejected = true;
        }
        check("reject malformed UTF-8", rejected);
        System.out.println("TOTAL PASS=" + passed);
    }

    private static long graphemeCount(String input) {
        return GRAPHEME.matcher(input).results().count();
    }

    private static void check(String label, boolean condition) {
        if (!condition) {
            throw new AssertionError(label);
        }
        passed++;
        System.out.println("PASS " + label);
    }

    private static boolean wellFormedUtf16(String input) {
        for (int i = 0; i < input.length(); i++) {
            char ch = input.charAt(i);
            if (Character.isHighSurrogate(ch)) {
                if (i + 1 == input.length()
                        || !Character.isLowSurrogate(input.charAt(i + 1))) {
                    return false;
                }
                i++;
            } else if (Character.isLowSurrogate(ch)) {
                return false;
            }
        }
        return true;
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 UnicodeVietnameseEmojiTests.java
java UnicodeVietnameseEmojiTests
~~~

**Exact stdout**, verified on JDK 24 when compiled with `--release 17`:

~~~text
PASS different raw encodings
PASS NFC equivalence
PASS Vietnamese length
PASS Vietnamese grapheme
PASS supplementary emoji
PASS safe substring by code point
PASS joined emoji grapheme
PASS flag grapheme
PASS UTF-8 round trip
PASS well formed UTF-16
PASS reject malformed UTF-8
TOTAL PASS=11
~~~

The `PASS` labels show that every condition held. If any case fails, `check` throws `AssertionError` instead of printing `PASS`, ensuring failures are never silently skipped due to a missing `-ea` flag. Re-run on the **actual target runtime JDK** of your application, especially if Unicode versions or emoji segmentation directly impact product behavior.

## 8. Designing a Test Suite for Real-World Projects

Beyond the standalone example, organize test inputs by **case category**:

| Category | Suggested test input | Invariants to verify |
| --- | --- | --- |
| Precomposed Vietnamese letters | `"Tiếng Việt"`, `"Nguyễn"`, `"Trường"`, `"ắ"`, `"ộ"` | After UTF-8 read/write, accents remain intact without turning into `?` or `U+FFFD`. |
| Combining diacritics | `"ắ"` and `"a\u0306\u0301"` | Raw `equals` differs; after NFC normalization they are equal. |
| Single supplementary emoji | `"🙂"` | `length==2`, `codePointCount==1`, UTF-8 is 4 bytes; no surrogate splitting. |
| ZWJ emoji | `"👩‍💻"` | Three code points, one grapheme cluster on the tested JDK. |
| National flags | `"🇻🇳"` | Two regional indicators, one grapheme cluster on the tested JDK. |
| Malformed data | Bytes `C3 28`, or a `String` with a lone high surrogate | Explicit rejection or error handling; no silent data corruption. |
| Edge cases | `""`, combining-marks-only strings, newlines, mixed ASCII and emoji | No index exceptions; no assumption that every element is one `char` long. |

If your project already uses **JUnit 5**, convert the `check` calls into corresponding `assertTrue`/`assertEquals` assertions and configure your pipeline to run them on supported JDKs. Section 7 uses `main` so learners can run it immediately without installing a test framework.

When testing input handling, search, truncation, or database persistence, verify the **strings before and after operations**, **byte encoding across system boundaries**, and the **character units** used by your logic. Visual inspection on screen proves only how a font renders; it does not verify bytes, code points, or normalization.

## 9. Common Mistakes and Fixes

1. **Using `charAt` or `substring` assuming an emoji is one `char` long:** can split a surrogate pair. Use `codePointAt`/`offsetByCodePoints`; for visible clusters, segment graphemes.
2. **Using `length()` to cap user input "character count":** that limit actually measures UTF-16 code units. Explicitly define limits in UTF-8 bytes, code points, or grapheme clusters.
3. **Comparing two encodings of accented Vietnamese with `equals` and treating them as different text:** check NFC/NFD and normalize deliberately before comparison.
4. **Confusing UTF-8 with UTF-16:** Java `String` uses UTF-16 indices while transmitted/stored bytes may be UTF-8 encoded. The two encodings have different length rules.
5. **Assuming `codePointCount` validates well-formedness:** unpaired surrogates are still counted; check surrogate pairing explicitly if well-formed UTF-16 is required.
6. **Testing only single emoji and skipping ZWJ and flags:** correct code-point logic can still split a multi-code-point visible cluster.
7. **Relying on default encoding:** behavior can vary across environments; explicitly specify UTF-8 for compilation, file I/O, and byte exchange.
8. **Calling `new String(bytes, UTF_8)` and assuming all input is valid:** if malformed input must be detected, use `CharsetDecoder` with `REPORT`.
9. **Assuming Java automatically Unicode-normalizes strings:** `String` does not convert NFD to NFC automatically; invoke `Normalizer.normalize` when business rules require it.
10. **Equating a grapheme with a fixed glyph:** `\X` determines cluster boundaries per Unicode, yet rendering still depends on font/OS; expand UI testing when exact visual presentation matters.

## 10. Current Official Documentation

- [Java SE 27 — `String` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): `length`, `codePointCount`, `codePointAt`, `offsetByCodePoints`, and the UTF-16 model.
- [Java SE 27 — `Character` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html): Unicode code points, high/low surrogates, surrogate pairs, and `isSurrogatePair`.
- [Java SE 26 — `Pattern` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html): `\X` as Unicode extended grapheme cluster.
- [Java SE — `Normalizer` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): NFC, NFD, NFKC, NFKD.
- [Unicode Consortium — FAQ: Normalization](https://unicode.org/faq/normalization.html): why equivalent Unicode representations require normalization.

This test suite uses current Java SE Unicode/UTF-8 APIs, without relying on preview features or deprecated APIs.
