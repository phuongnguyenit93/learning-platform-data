# Testing Vietnamese Strings, Supplementary Characters, and Empty Data

## 1. Why ASCII Strings Are Not Enough to Test Encoding

A string-processing function may work fine with `"Hello"` yet fail on the name `"Đặng"`, characters with combining diacritics, or a character outside the range of a single `char`.

Those inputs expose hidden assumptions that often go unnoticed:

- One character always occupies one byte.
- One `char` always represents a complete Unicode character.
- Two strings that look identical always have the same data.
- Empty string, whitespace, and null are all the same case.
- Encoding and then decoding back to the original result is enough to prove everything is correct.

This lesson builds a small but purposeful test set for three groups: **Vietnamese, supplementary characters, and empty data**. The concepts apply to modern Java; APIs associated with Java 6 such as `String.isEmpty()`, `Charset`-taking constructors, and `Normalizer` can still be studied using a modern JDK.

Runnable examples use JDK 17+; certain utilities like `StandardCharsets` or `isBlank()` were added after Java 6. Do not treat the entire sample code as using only Java 6 APIs.

## 2. Before Writing a Test, Identify Which Unit You Are Measuring

| Quantity | Example API | Meaning |
| --- | --- | --- |
| UTF-8 byte count | `text.getBytes(UTF_8).length` | Representation size in UTF-8 |
| UTF-16 code unit count | `text.length()` | Number of `char` slots in the String |
| Code point count | `text.codePointCount(0, text.length())` | Number of Unicode values recognized in the range |
| Visible character cluster count | Segmentation mechanism per requirement | Closer to user-perceived units; not automatically equal to the three numbers above |

Example with `U+1F600`:

```text
UTF-8: 4 bytes
String.length(): 2 UTF-16 code units
Code point count: 1
```

With the letter `ế`:

```text
Precomposed form: U+1EBF
Decomposed form:  U+0065 U+0302 U+0301
```

Both forms can render as the same letter visually, yet have different code point counts and code unit sequences.

Therefore, naming a test "correct length" is not enough. State explicitly whether you are checking byte count, `char` count, code point count, or a limit based on displayed characters.

Counting code points also does not verify valid UTF-16 data: a `String` containing an unpaired surrogate can still exist. If you need to confirm it encodes strictly to UTF-8, check with an appropriate mechanism.

## 3. Building an Input Table That Catches Bugs

A useful input table:

| Group | Data | Bug to Catch |
| --- | --- | --- |
| Baseline | `"abc"` | General processing bugs |
| Vietnamese | `"Tiếng Việt"` | Lost accents, wrong charset, confusing bytes with chars |
| Letter Đ | `"Đặng"` | Broken filters/mappings for Vietnamese characters |
| Precomposed accent | `U+1EBF` | Accented-character handling path |
| Decomposed accent | `U+0065 U+0302 U+0301` | Assuming "looks alike means equals" or splitting between accents |
| Supplementary character | `U+1F600` | Splitting surrogate pairs or counting by char |
| Mixed string | `A + U+1F600 + B` | Off-by-one indices at BMP/supplementary boundaries |
| Empty | `""`, `byte[0]` | Boundary errors, attempting to access the first element |
| Whitespace | space, tab, newline | Confusing empty with blank |
| Missing value | `null` | Unclear null contract |
| Malformed bytes | Invalid UTF-8 | Silent replacement or broken error validation |
| Malformed UTF-16 | Unpaired surrogate | String slicing corrupting data |

You do not need to duplicate hundreds of samples differing only in ordinary letters. Include at least one sample for each likely failure mechanism.

Invalid data in the table is not data that "must be accepted". Tests must assert the exact policy: controlled replacement, error reporting, or rejection at a defined boundary.

## 4. Testing Vietnamese Needs at Least Two Types of Comparison

### 4.1. Exact Comparison for Data Preservation

If a function's job is to encode/decode or forward verbatim, the expectation is usually:

```text
received string equals original string
```

Do not automatically normalize, trim, or strip accents inside tests just to make them pass. Those operations can mask unauthorized data alterations.

In particular, include a known UTF-8 byte array as an independent reference. If an encode function and a decode function share the same flawed assumption, a round-trip test can still pass.

For example, `ế` has known UTF-8 bytes:

```text
U+1EBF → E1 BA BF
```

Tests should verify both directions:

- Bytes `E1 BA BF` decode to `U+1EBF`.
- `U+1EBF` encodes to those exact three bytes.

### 4.2. Equivalence Comparison After Normalization When Required

Two values:

```text
U+1EBF
U+0065 U+0302 U+0301
```

are not equal under `String.equals` because their code unit sequences differ. If business logic requires treating canonical equivalents as equal, normalize both to NFC before comparing.

Illustrative example:

```java
boolean equivalent = Normalizer.normalize(left, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(right, Normalizer.Form.NFC));
```

This snippet assumes valid `left`, `right`, and importing `java.text.Normalizer`.

What must be tested is the **business rule**, not a blanket "normalize everything just to be safe" rule. Signed content, verbatim preservation data, or byte comparisons may require keeping the original representation intact.

Unicode normalization is also not the same as accent stripping, case folding, or locale-sensitive collation. Those are separate requirements.

### 4.3. Do Not Overlook the Letter Đ

Testing only a few accented vowels can miss logic that mishandles `Đ`/`đ`. A Vietnamese sample set should include this letter pair if the system must support full Vietnamese names or text.

In the example, the name `Đặng` has four UTF-16 code units yet seven UTF-8 bytes:

```text
Đ: C4 90
ặ: E1 BA B7
n: 6E
g: 67
```

This is also an independent reference to detect choosing the wrong charset.

## 5. Testing Supplementary Characters and Slicing Boundaries

A supplementary character is one with a code point greater than `U+FFFF`. In a `String`, it is represented by a surrogate pair consisting of two `char`s.

Consequently, a function of the form:

```java
String first = value.substring(0, 1);
```

can extract a complete BMP character yet only take the first half of a surrogate pair when the string starts with a supplementary character. This snippet does not necessarily throw an error; it can create a `String` containing invalid UTF-16 data.

A good test does not only check `first.length()==1`. Check the actual expectation:

- If you want one code point, calculate boundaries by code point.
- If you want one displayed character, use appropriate segmentation rules; code points alone may not suffice.
- If the output must encode to valid UTF-8, run a strict encoder to catch unpaired surrogates.

Example with a mixed string:

```text
A + U+1F600 + B

char indices:
0: A
1: high surrogate
2: low surrogate
3: B
```

To extract the second code point, the char boundaries are 1 and 3, not 1 and 2.

You can compute indices with `offsetByCodePoints` and then call `substring`. This avoids splitting a surrogate pair for the chosen code point, though it does not guarantee preserving multi-code-point display clusters.

## 6. Distinguishing empty, blank, and null

### Empty Strings and Byte Arrays

`""` is a valid `String` of length 0. `new byte[0]` is a valid byte array with no elements.

With UTF-8:

```text
Empty String → 0 bytes
0 bytes → Empty String
```

Tests should verify that empty-handling code does not attempt to access `charAt(0)`, the first byte, or nonexistent boundaries.

### Whitespace

`" "` is not empty. It contains one space code point. A string composed of space, tab, and newline can be blank by `String.isBlank()`'s definition.

Do not turn a "non-empty" requirement into "non-blank" unless business logic demands it; the two conditions accept different data.

When extending beyond ASCII space, read the API's whitespace definition. "Looks blank on screen" is not enough to conclude a code point is considered whitespace by `isBlank()`.

### Null

Null means no reference to a String/array object; it is not a String of length 0.

Before testing, choose the contract:

| Contract | Test Expectation |
| --- | --- |
| Disallows null | Fails clearly at the boundary |
| Accepts null and preserves "missing" meaning | Result preserves distinction from empty |
| Actively converts null to empty | Test verifies this policy is intentional, not a side effect |

The lesson's example chooses to **reject null arrays** in the strict decode helper while accepting empty byte arrays. Do not substitute one case for the other.

## 7. Standalone Java Test Suite Without External Libraries

File `UnicodeStringChecks.java`:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.Objects;

public final class UnicodeStringChecks {
    private static int checks;

    private static void check(boolean condition, String label) {
        checks++;
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    private static String decodeStrict(byte[] bytes)
            throws CharacterCodingException {
        Objects.requireNonNull(bytes, "bytes");
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes)).toString();
    }

    private static byte[] encodeStrict(String value)
            throws CharacterCodingException {
        ByteBuffer buffer = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));
        byte[] result = new byte[buffer.remaining()];
        buffer.get(result);
        return result;
    }

    public static void main(String[] args) throws Exception {
        String vietnamese = "Ti\u1EBFng Vi\u1EC7t";
        check(vietnamese.length() == 10, "Vietnamese UTF-16 units");
        check(vietnamese.getBytes(StandardCharsets.UTF_8).length == 14,
                "Vietnamese UTF-8 bytes");

        String composed = "\u1EBF";
        String decomposed = "e\u0302\u0301";
        check(!composed.equals(decomposed), "exact equality is different");
        check(composed.length() == 1 && decomposed.length() == 3,
                "normalization forms have different lengths");
        check(Normalizer.normalize(decomposed, Normalizer.Form.NFC)
                .equals(composed), "NFC equality");
        byte[] known = {(byte) 0xE1, (byte) 0xBA, (byte) 0xBF};
        check(decodeStrict(known).equals(composed), "known UTF-8 bytes");
        check(Arrays.equals(encodeStrict(composed), known),
                "known UTF-8 encoding");
        String name = "\u0110\u1EB7ng";
        byte[] nameBytes = {
                (byte) 0xC4, (byte) 0x90,
                (byte) 0xE1, (byte) 0xBA, (byte) 0xB7, 0x6E, 0x67
        };
        check(name.length() == 4, "Vietnamese D with stroke");
        check(name.getBytes(StandardCharsets.UTF_8).length == 7,
                "Vietnamese name UTF-8 bytes");
        check(decodeStrict(nameBytes).equals(name),
                "Vietnamese name known UTF-8 bytes");
        System.out.println("PASS vietnamese");

        String emoji = new String(Character.toChars(0x1F600));
        check(emoji.length() == 2, "supplementary UTF-16 units");
        check(emoji.codePointCount(0, emoji.length()) == 1,
                "supplementary code point");
        check(emoji.getBytes(StandardCharsets.UTF_8).length == 4,
                "supplementary UTF-8 bytes");
        check(Character.isSurrogatePair(emoji.charAt(0), emoji.charAt(1)),
                "surrogate pair");
        String mixed = "A" + emoji + "B";
        int start = mixed.offsetByCodePoints(0, 1);
        int end = mixed.offsetByCodePoints(start, 1);
        check(mixed.substring(start, end).equals(emoji),
                "slice one complete code point");

        String broken = emoji.substring(0, 1);
        check(broken.length() == 1
                && Character.isHighSurrogate(broken.charAt(0)),
                "broken slice contains high surrogate");
        boolean rejectedBroken = false;
        try {
            encodeStrict(broken);
        } catch (CharacterCodingException expected) {
            rejectedBroken = true;
        }
        check(rejectedBroken, "strict encoder rejects unpaired surrogate");
        System.out.println("PASS supplementary");

        check("".isEmpty(), "empty string");
        check("".length() == 0, "empty UTF-16 length");
        check("".codePointCount(0, 0) == 0, "empty code point count");
        check(encodeStrict("").length == 0, "empty encoding");
        check(decodeStrict(new byte[0]).isEmpty(), "empty decoding");
        check(!" ".isEmpty(), "space is not empty");
        check(" \t\n".isBlank(), "ASCII whitespace is blank");
        check(!"a".isBlank(), "letter is not blank");
        boolean rejectedNull = false;
        try {
            decodeStrict(null);
        } catch (NullPointerException expected) {
            rejectedNull = true;
        }
        check(rejectedNull, "null differs from empty input");
        System.out.println("PASS empty-and-null");

        String[] samples = {
                "", vietnamese, composed, decomposed, emoji, mixed
        };
        for (String sample : samples) {
            check(decodeStrict(encodeStrict(sample)).equals(sample),
                    "exact UTF-8 round trip");
        }
        System.out.println("PASS round-trip");

        byte[] invalid = {(byte) 0xC3, 0x28};
        boolean rejectedBytes = false;
        try {
            decodeStrict(invalid);
        } catch (CharacterCodingException expected) {
            rejectedBytes = true;
        }
        check(rejectedBytes, "strict decoder rejects malformed UTF-8");
        check(new String(invalid, StandardCharsets.UTF_8)
                .equals("\uFFFD("), "constructor replacement policy");
        System.out.println("PASS malformed");
        System.out.println("checks=" + checks);
    }
}
```

### Why Does the Code Use Unicode Escapes?

Literals such as `"Ti\u1EBFng Vi\u1EC7t"` in a Java file represent `Tiếng Việt` without depending on whether the editor preserves those characters when saving source code.

Escapes are a source-code notation; they do not mean the runtime data literally contains backslashes, the letter u, and digits.

In integration tests, you still need real Vietnamese data stored in fixtures/files/requests with the exact charset to test the full transmission path and actual read configuration. Escapes in source code are no substitute for testing decoding of an external file.

### Why Not Use the assert Keyword?

The `check` method throws `AssertionError` directly on failure, so checks always execute without needing to enable `-ea`.

When moving to JUnit, you can split them into tests/parameterized tests and use JUnit assertions. This standalone suite lets you run directly with `javac`/`java` without setting up dependencies first.

### Why Have REPORT Encoder and Decoder?

Convenience APIs like the `String` constructor taking `Charset` can replace malformed data. If a test only checks that "a String was created", bugs can slip through.

The two strict helpers in the example make the error-rejection policy explicit and create separate encoder/decoder instances per operation. Do not share a single stateful instance across multiple threads.

## 8. Compile, Run, and Stdout

From the directory containing the file, using JDK 17+:

```powershell
javac --release 17 -d out UnicodeStringChecks.java
java -cp out UnicodeStringChecks
```

Run the second command only if compilation succeeds.

Stdout:

```text
PASS vietnamese
PASS supplementary
PASS empty-and-null
PASS round-trip
PASS malformed
checks=34
```

The example was compiled with `--release 17` and verified on JDK 24.0.2.

If a check fails, the program throws `AssertionError` with the check's label and does not print `PASS` lines for uncompleted groups. Do not catch the assertion failure and still print a generic success line.

### What Do the 34 Checks Prove?

| Group | Key Evidence |
| --- | --- |
| Vietnamese | Length, known UTF-8 bytes, precomposed/decomposed forms, NFC, and the letter Đ |
| Supplementary | Surrogate pair, byte/code point counts, proper boundary slicing, and rejecting a half-pair |
| Empty-and-null | Valid empty, whitespace differs from empty, null rejected |
| Round-trip | Six samples preserved verbatim under strict UTF-8 encoding/decoding |
| Malformed | Malformed bytes rejected in strict mode; constructor replaces per contract |

The number 34 only describes the provided test code, not a metric claiming that 34 tests are sufficient for every system.

## 9. Understanding Round-Trip Testing and Its Limits

A useful property is:

```text
decodeUTF8(encodeUTF8(text)) equals text
```

The precondition in this example suite is that the input samples have valid UTF-16 representations and both directions use strict UTF-8.

For decomposed data, the expectation is to preserve the decomposed string intact when the job is verbatim conversion. Looking visually like the precomposed form is not enough; `equals` checks the exact data.

However, round-trip testing alone is insufficient because:

1. Both directions could share the same wrong charset relative to an external protocol.
2. It does not compare against an independent reference byte array.
3. It does not test actual file, HTTP, or database read/write paths.
4. It does not test slicing, trimming, normalization, or other mappings outside those two functions.

That is why the example uses round-trips alongside known bytes for `ế` and `Đặng`, as well as intentionally malformed data.

Do not generate expected values by calling the very function under test. If a buggy function is used to produce both expected and actual values, tests can pass without providing independent evidence.

## 10. Extending to a Real Processing Pipeline

The example suite verifies string/encoding properties. If your application has a real pipeline, place these cases at the exact boundaries to verify:

```text
External bytes
    ↓
Decode with defined charset and error policy
    ↓
Validate/normalize per business contract
    ↓
Store or process
    ↓
Encode output per contract
```

For example:

- For file reading: fixtures must contain concrete UTF-8 bytes, not just an existing `String` inside the test.
- For HTTP: test charset metadata, body bytes, and the actual reading logic.
- For storage: test a full write/read cycle through the storage system, not an in-memory `String` variable.
- For length limits: test the exact unit specified by the protocol/data column.
- For display truncation: include combining marks and multi-code-point sequences forming one display cluster.

Do not normalize all data at every layer merely to make comparisons pass. Have a clear policy and a clear application point, and test the difference between raw data and normalized values if both must be kept.

### Do Not Conclude All Emoji Have Been Tested

`U+1F600` is a good sample to catch surrogate pair bugs, yet does not represent every emoji sequence.

A flag, an emoji with a skin-tone modifier, or a ZWJ sequence can consist of multiple code points. If a product has rules based on "user-perceived characters", test against appropriate grapheme cluster boundaries and the Unicode data version in use.

Do not replace `length()` with `codePointCount()` and claim all display operations are now correct. That change fixes one class of bugs, not all of text segmentation.

## 11. When a Test Fails, Diagnose from the Data

Do not rely solely on console screenshots, because fonts, fallbacks, replacement glyphs, or combining marks can make two different data values look identical.

Inspect:

1. Input bytes in hex.
2. Charset used.
3. Code points and UTF-16 length.
4. Normalization state if required.
5. Which step altered the data.

A useful sequence:

```text
Expected bytes differ from actual bytes?
    ↓
Likely wrong encoding, source data, or conversion step.

Bytes right yet String wrong?
    ↓
Check charset, byte range, and error policy.

Strings fail equals yet look identical?
    ↓
Check code points, combining marks, and normalization.

String sliced and fails strict encode?
    ↓
Check whether a surrogate pair was split.
```

If logging data is needed, choose suitable test excerpts; there is no need to dump full real user content into logs just to inspect charsets.

### Environment-Induced Issues Must Also Be Isolated

An example printing `Tiếng Việt` directly can display incorrectly due to the console even when the `String` inside the JVM is right. Conversely, a console can render a string that lost data with replacement characters that are hard to notice.

Therefore, assert on content and code point/byte values when needed, and verify the display path as a separate layer.

## 12. Common Test Design Mistakes

| Mistake | Consequence |
| --- | --- |
| Using only unaccented ASCII letters | Fails to catch wrong charset or one-byte/one-char assumptions |
| Using only one accented form | Misses Unicode equivalence and decomposed marks |
| Checking only String.length | Misses unit mismatches and split surrogates |
| Counting code points and treating it as display character count | Can still split multi-code-point clusters |
| Converting null to empty inside test helpers | Hides the null contract of the code under test |
| Normalizing both expected and actual in every test | Can mask unauthorized data changes |
| Round-tripping with the same wrong charset assumption | Both sides are wrong yet tests still pass |
| Catching any Exception and treating it as "reported error properly" | Unrelated errors get accepted too |
| Checking only that a string looks right on screen | Ignores exact data and console settings |
| Using an error-replacing constructor to test "valid UTF-8" | Malformed data turns into a String instead of being rejected |

A good test must have a specific reason to fail when a concrete assumption is violated. Rich test data without clear expectations still does not form a reliable test suite.

## 13. Self-Verification Exercises

1. Replace `mixed.substring(start, end)` with `mixed.substring(1, 2)`. Which check group fails? What boundary bug did it catch?
2. Remove the NFC step from comparing the two forms of `ế`. Explain why `equals` fails even though both may display the same letter.
3. Change the decoder in a trial copy to another charset while keeping the reference UTF-8 bytes unchanged. Observe how independent reference bytes catch the bug.
4. Add a string consisting only of combining marks. Should an application's business rule accept or reject it? Do not use "non-empty" as the answer for every domain.
5. Write one test case enforcing an input limit in UTF-8 bytes and another enforcing a limit in code points. Use the same supplementary character to demonstrate that the two limits are not equivalent.
6. If an application function is specified to convert null to empty, update only that contract's test and explain what information gets merged; do not alter all helpers implicitly.
7. Add a real Vietnamese fixture on disk and test the application's read path, keeping byte/code point tests to distinguish fixture errors from processing errors.

The key takeaway is that **Unicode testing must choose both the right data and the right expected unit**. Accented Vietnamese, supplementary characters, and empty data are not decorative examples; each group exposes a distinct class of faulty assumptions.

## Reference Documentation

- [String — Java SE 27 Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): UTF-16, char indices, code points, equals, and string APIs.
- [Normalizer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Normalizer.html): Unicode normalization forms, API since 1.6.
- [CharsetEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetEncoder.html): malformed UTF-16 and the `REPORT` policy.
- [CharsetDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html): malformed bytes and decoding policies.
- [Unicode UAX #29 — Text Segmentation](https://www.unicode.org/reports/tr29/): distinguishing code points from user-perceived character clusters.
