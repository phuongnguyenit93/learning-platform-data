# Testing Vietnamese Text, Supplementary Characters, and Special Whitespace in Java 11

## Learning objectives

When working with Unicode strings, testing with `"hello"` or `"abc"` is not enough. A text field that looks identical on screen can carry different Unicode code sequences; a symbol character can occupy two `char` units in Java; a non-breaking space can make `isBlank()` return `false`. These differences affect comparison, search, validation, slicing, and reading/writing data.

After this lesson, you will know how to build a **deterministic regression test suite** covering three input groups:

1. **Accented Vietnamese:** precomposed characters, combining-mark sequences, and comparisons before/after Unicode normalization.
2. **Supplementary characters (supplementary code points):** differences between UTF-16 `char`, Unicode code points, and user-perceived characters; surrogate pair boundaries.
3. **Special whitespace:** Java whitespace, non-breaking spaces, zero-width characters, and differences among `isBlank()`, `isEmpty()`, `strip()`, and `trim()`.

The APIs used (`String`, `Character`, `Normalizer`, `StandardCharsets.UTF_8`, and `Files.readString/writeString`) are public APIs that remain supported. The examples use **Java 11**, compile with `--release 11`, and apply on newer JDKs.

## 1. Identify the exact unit being tested

### 1.1. `char`, code point, and grapheme are not the same concept

Java `String` represents strings in **UTF-16**:

- `String.length()` returns the number of **UTF-16 code units**, not "visible letters".
- `String.charAt(index)` accesses a single `char` (16-bit); characters outside the BMP (`U+10000` to `U+10FFFF`) use a **surrogate pair** of two `char`s.
- `String.codePointCount(begin, end)` counts Unicode code points in a range (indices are still measured in `char`).
- `String.codePointAt(index)` reads a code point at a **UTF-16 code unit** index; `String.offsetByCodePoints(index, amount)` moves by code points without splitting a valid surrogate pair.
- A **grapheme cluster** (a text unit users typically perceive as one character) can contain **multiple code points**: letters with combining marks, or emoji sequences joined with `U+200D`. Thus `codePointCount()` is not a grapheme counter either.

Example with `"A" + U+1F642 + "B"`, where `U+1F642` is a non-BMP symbol character:

| Check | Result |
| --- | --- |
| `s.length()` | `4` code units: `A` (1) + symbol (2) + `B` (1). |
| `s.codePointCount(0, s.length())` | `3` code points. |
| `s.codePointAt(1)` | `0x1F642`. |
| `s.offsetByCodePoints(0, 2)` | `3` — the `char` index immediately before `B`. |
| `s.substring(1, 3)` | Returns the complete surrogate pair of the symbol. |

**Common mistake:** calling `substring(1, 2)` extracts only **half** of the surrogate pair, leaving a string with a lone surrogate. Do not mechanically use `charAt()` or `length()` to slice "one visible character". Furthermore, a Java `String` **can contain lone surrogates**; `codePointCount()` still counts them as elements. Counting code points does not itself prove a UTF-16 string is valid.

### 1.2. Vietnamese can have multiple valid encodings

For example, the letter **ắ** can be:

- **NFC / precomposed form:** `"\u1EAF"`, one code point `U+1EAF` (LATIN SMALL LETTER A WITH BREVE AND ACUTE).
- **NFD / decomposed form:** `"a\u0306\u0301"`, three code points `U+0061 U+0306 U+0301` (letter a, breve mark, acute accent).

Both forms may look alike, yet `String.equals()` compares code-unit sequences and therefore **does not consider them equal before normalization**. `java.text.Normalizer` provides `NFC` and `NFD` to bring text to a consistent normalized form:

- `Normalizer.normalize(text, Normalizer.Form.NFC)` produces canonical composition.
- `Normalizer.normalize(text, Normalizer.Form.NFD)` produces canonical decomposition.
- `Normalizer.isNormalized(text, form)` checks whether a string is already in the requested form.

**NFC/NFD does not mean stripping Vietnamese accents.** For example, `đ` (`U+0111`) is **not** canonically equivalent under NFC to `d`. Accent removal or folding distinct letters is a separate business rule and does not arise automatically from canonical normalization. If a system requires case-insensitive, accent-insensitive, or language-specific matching, define and test that policy separately; do not treat `equalsIgnoreCase()` or `Normalizer` as a full Vietnamese linguistic comparator.

## 2. Design a test matrix before writing code

A small, clear matrix of *input → expected behavior → bug class caught* is more effective than a random list of strings.

### 2.1. Vietnamese and normalization

| Input data | Expectation | What is being tested |
| --- | --- | --- |
| `"\u1EAF"` and `"a\u0306\u0301"` | `equals() == false` before normalization, equal after converting both to NFC. | Distinguishing visual equivalence from code-unit equality. |
| `"\u1EAF"` | `length() == 1`, `codePointCount() == 1`. | Precomposed Vietnamese character. |
| `"a\u0306\u0301"` | `length() == 3`, `codePointCount() == 3`. | Combining marks remain separate code points. |
| `"\u0111"` (đ) and `"d"` | Not equal after NFC. | Canonical normalization must not strip accents or alter letters. |
| `"Ti\u1EBFng Vi\u1EC7t"` | Preserved after UTF-8 round-trip. | Files containing Vietnamese do not lose accents. |

When comparing Unicode text keys, apply **the same normalization form and policy** to both incoming and stored values; if used for search or storage, establish the normalization step right at the data boundary. Do not convert `NFD` into `NFC` if the contract requires **exact preservation** of bytes or code points.

### 2.2. Supplementary characters, joiners, and surrogate pairs

| Data | Expectation | Bug class to catch |
| --- | --- | --- |
| `U+1F642` | `length() == 2`, `codePointCount() == 1`. | Assuming one character = one `char`. |
| `"A" + U+1F642 + "B"` | `length() == 4`, `codePointCount() == 3`. | Confusing UTF-16 indices with code-point indices. |
| The two `char`s of `U+1F642` | `Character.isSurrogatePair(high, low) == true`. | Slicing across a surrogate pair boundary. |
| A standalone high surrogate `char` | Not a complete surrogate pair, even though `String` can hold it. | Corrupted UTF-16 input requiring separate detection. |
| Emoji sequence joined with `U+200D` | May display as one grapheme despite multiple code points. | Equating code-point count with visual character count. |

`U+200D` (ZERO WIDTH JOINER) is not synonymous with whitespace; joiners can participate in valid emoji sequences. Do not automatically delete all invisible characters when cleaning strings.

### 2.3. Special whitespace

Under the `String.isBlank()` contract, a blank string is empty or has every code point satisfying `Character.isWhitespace(int)`. `Character.isSpaceChar(int)` uses Unicode separator categories and has a different result set. **Unicode White_Space** in the Unicode Standard is also not automatically identical to "Java whitespace".

| Java input | Unicode name | `isBlank()` | Point to remember |
| --- | --- | --- | --- |
| `""` | Empty string | `true` | An empty string is also blank. |
| `" \t\n"` | SPACE + TAB + LF | `true` | Not limited to ordinary spaces. |
| `"\u2003"` | EM SPACE | `true` | Removed by `strip()`; not by `trim()`. |
| `"\u3000"` | IDEOGRAPHIC SPACE | `true` | Unicode space inside the BMP. |
| `"\u2028"` | LINE SEPARATOR | `true` | Recognized by `Character.isWhitespace`. |
| `"\u00A0"` | NO-BREAK SPACE | **`false`** | Is `isSpaceChar` but not `isWhitespace`. |
| `"\u2007"` | FIGURE SPACE | **`false`** | One of the three non-breaking exceptions. |
| `"\u202F"` | NARROW NO-BREAK SPACE | **`false`** | One of the three non-breaking exceptions. |
| `"\u200B"` | ZERO WIDTH SPACE | **`false`** | Invisible does not mean Java blank. |
| `"\u0085"` | NEXT LINE (NEL) | **`false`** | Does not satisfy Java whitespace despite relation to Unicode White_Space. |
| `"\u0000"` | NULL control | **`false`** | `trim()` and `isBlank()` have different meanings. |
| `"A\u2003"` | Letter A + EM SPACE | **`false`** | Has content, not a whitespace-only string. |

The three non-breaking spaces `U+00A0`, `U+2007`, and `U+202F` are **explicitly excluded** by `Character.isWhitespace`. Do not write a test asserting "every Unicode separator is treated as blank by `isBlank`" because that expectation contradicts the Javadoc.

## 3. Self-contained test suite on Java 11, no extra libraries needed

Create the file **UnicodeRegressionTest.java** below. Important Unicode strings are written with `\uXXXX`, and supplementary characters are constructed via `Character.toChars(int)`. This fixes the **exact code points in the input**, even across different editors or display fonts.

The test suite uses a `check` helper that throws `AssertionError` on failure, so it takes effect when running normal `java` **without depending on `-ea`** (unlike Java's `assert` statement, which can be disabled by default).

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;
import java.util.Arrays;

public class UnicodeRegressionTest {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void testVietnamese() {
        String composed = "\u1EAF";       // a with breve and acute
        String decomposed = "a\u0306\u0301";
        String vietnamese = "Ti\u1EBFng Vi\u1EC7t";
        String dWithStroke = "\u0111";

        check(!composed.equals(decomposed), "raw equality differs");
        check(Normalizer.normalize(decomposed, Normalizer.Form.NFC)
                .equals(composed), "NFC equivalence");
        check(Normalizer.normalize(composed, Normalizer.Form.NFD)
                .equals(decomposed), "NFD equivalence");
        check(Normalizer.isNormalized(composed, Normalizer.Form.NFC),
                "composed string is NFC");
        check(!Normalizer.isNormalized(decomposed, Normalizer.Form.NFC),
                "decomposed string is not NFC");
        check(composed.length() == 1, "precomposed UTF-16 length");
        check(decomposed.length() == 3, "decomposed UTF-16 length");
        check(decomposed.codePointCount(0, decomposed.length()) == 3,
                "decomposed code point count");
        check(!Normalizer.normalize(dWithStroke, Normalizer.Form.NFC)
                .equals("d"), "NFC must not erase Vietnamese letters");
        check(vietnamese.contains("\u1EC7"), "Vietnamese phrase fixture");
    }

    private static void testSupplementary() {
        int emojiCodePoint = 0x1F642;
        String emoji = new String(Character.toChars(emojiCodePoint));
        String mixed = "A" + emoji + "B";

        check(Character.isSupplementaryCodePoint(emojiCodePoint),
                "supplementary code point");
        check(emoji.length() == 2, "emoji uses two UTF-16 code units");
        check(emoji.codePointCount(0, emoji.length()) == 1,
                "emoji represents one code point");
        check(Character.isSurrogatePair(emoji.charAt(0), emoji.charAt(1)),
                "valid surrogate pair");
        check(mixed.length() == 4, "mixed UTF-16 length");
        check(mixed.codePointCount(0, mixed.length()) == 3,
                "mixed code point count");
        check(mixed.codePointAt(1) == emojiCodePoint,
                "codePointAt begins at UTF-16 index");
        check(mixed.offsetByCodePoints(0, 2) == 3,
                "offsetByCodePoints returns UTF-16 index");
        check(mixed.substring(1, 3).equals(emoji),
                "substring uses complete surrogate pair");
        check(Arrays.equals(mixed.codePoints().toArray(),
                new int[] { 'A', emojiCodePoint, 'B' }),
                "code point traversal");

        String loneHigh = String.valueOf((char) 0xD83D);
        check(loneHigh.length() == 1, "unpaired high surrogate length");
        check(loneHigh.codePointCount(0, loneHigh.length()) == 1,
                "unpaired surrogate still counts");
        check(Character.isHighSurrogate(loneHigh.charAt(0)),
                "detect an unpaired surrogate");
    }

    private static void expectBlank(String input, boolean expected, String label) {
        check(input.isBlank() == expected, "isBlank: " + label);
    }

    private static void testSpecialWhitespace() {
        expectBlank("", true, "empty");
        expectBlank(" \t\n", true, "space-tab-newline");
        expectBlank("\u2003", true, "em-space");
        expectBlank("\u3000", true, "ideographic-space");
        expectBlank("\u2028", true, "line-separator");
        expectBlank("\u00A0", false, "no-break-space");
        expectBlank("\u2007", false, "figure-space");
        expectBlank("\u202F", false, "narrow-no-break-space");
        expectBlank("\u200B", false, "zero-width-space");
        expectBlank("\u0085", false, "next-line");
        expectBlank("\u0000", false, "null-control");
        expectBlank("A\u2003", false, "has-letter");

        for (int cp : new int[] { 0x00A0, 0x2007, 0x202F }) {
            check(Character.isSpaceChar(cp), "spaceChar: " + cp);
            check(!Character.isWhitespace(cp), "not Java whitespace: " + cp);
        }
        check("\u2003".strip().isEmpty(), "strip removes em-space");
        check(!"\u2003".trim().isEmpty(), "trim retains em-space");
        check(!"\u0000".isBlank() && "\u0000".trim().isEmpty(),
                "trim and isBlank have different contracts");
    }

    private static void testUtf8RoundTrip() throws IOException {
        String emoji = new String(Character.toChars(0x1F642));
        String original =
                "Ti\u1EBFng Vi\u1EC7t|\u1EAF|a\u0306\u0301|" + emoji + "|\u00A0";
        Path path = Files.createTempFile("unicode-regression-", ".txt");
        try {
            Files.writeString(path, original, StandardCharsets.UTF_8);
            String actual = Files.readString(path, StandardCharsets.UTF_8);

            check(original.equals(actual), "UTF-8 text round trip");
            check(Arrays.equals(original.getBytes(StandardCharsets.UTF_8),
                    Files.readAllBytes(path)), "exact UTF-8 bytes");
            check(actual.contains("a\u0306\u0301"),
                    "decomposed sequence preserved");
            check(actual.contains(emoji), "supplementary code point preserved");
            check(actual.endsWith("\u00A0"), "NBSP preserved in file");
        } finally {
            Files.deleteIfExists(path);
        }
    }

    public static void main(String[] args) throws IOException {
        testVietnamese();
        System.out.println("PASS Vietnamese NFC/NFD");

        testSupplementary();
        System.out.println("PASS supplementary code points");

        testSpecialWhitespace();
        System.out.println("PASS special whitespace");

        testUtf8RoundTrip();
        System.out.println("PASS UTF-8 round trip");

        System.out.println("ALL TESTS PASSED");
    }
}
~~~

### Running and reading the results

Use JDK 11 or a newer JDK supporting `--release 11`:

~~~bash
javac --release 11 -encoding UTF-8 UnicodeRegressionTest.java
java UnicodeRegressionTest
~~~

**Expected output when all tests pass:**

~~~text
PASS Vietnamese NFC/NFD
PASS supplementary code points
PASS special whitespace
PASS UTF-8 round trip
ALL TESTS PASSED
~~~

When any condition fails, `check` throws `AssertionError`, the program terminates with an error, and it does **not** print `ALL TESTS PASSED`. This is a simple approach for builds or CI without test-library dependencies. `--release 11` restricts syntax, class files, and public APIs to Java 11 even when you have a newer JDK installed; when a product genuinely deploys on Java 11, CI should also include a run on an **actual Java 11 runtime**.

The test suite creates a temporary system file, uses `Files.writeString`/`Files.readString` with `StandardCharsets.UTF_8`, and deletes it in `finally`. No file is written into the project source tree and it does not depend on the machine's default encoding. `Files.writeString` and `Files.readString` are APIs introduced in Java 11 and remain suitable for reading/writing small text files. For large files, a streaming read/write model is needed instead of loading everything into a single `String`.

### Why use comparisons like these?

- **Comparing before and after NFC:** proves the two representations of `ắ` are not equal as raw strings, yet become equal after canonical normalization.
- **Checking `length()` and `codePointCount()` independently:** forces tests to catch the bug of assuming `char == code point`.
- **Checking `offsetByCodePoints`:** guards against slicing substrings in the middle of a supplementary character's two `char`s.
- **Checking a lone surrogate:** proves `codePointCount()` does not automatically guarantee every code point is a valid Unicode scalar value.
- **`isBlank` table:** covers both `true` and `false` for characters resembling spaces, avoiding testing only ASCII space.
- **UTF-8 round-trip:** verifies preservation of **the exact code-unit sequence and output bytes**, including Vietnamese, NFD form, supplementary characters, and NBSP; without silently re-normalizing the data.

## 4. How to select additional test cases for real projects

### 4.1. Vietnamese data group

When a system handles personal names, street names, search fields, or data copied from multiple sources, include at a minimum:

- **Empty strings, `null`, and space-only strings:** check the active business contract; these cases are not identical.
- **Vietnamese combining marks:** `ắ` in `U+1EAF` form and `a + U+0306 + U+0301`; other vowels such as `ế`, `ệ`; the letter `đ/Đ`.
- **Combining-mark order and normalization:** verify standard NFC/NFD forms rather than assuming visually identical strings have `equals() == true`.
- **Case and accents:** test accent-insensitive, case-insensitive, or Vietnamese alphabetical sorting **only if business rules require it**; do not mix these criteria with NFC/NFD.
- **Inputs outside the editor:** UTF-8 fixtures from APIs, files, input forms, and copy/paste; inspect actual strings by code points when reporting bugs.

Keep a few fixtures with real Vietnamese literals to catch encoding configuration bugs in source files or test resources; at the same time, keep fixtures written with `\uXXXX` to lock down the exact expected code points. For the Java compiler, configure `-encoding UTF-8` explicitly instead of relying on the machine's default encoding.

### 4.2. Supplementary characters group

Beyond a single non-BMP code point, test at string **boundaries**:

- Supplementary characters at the start, middle, and end of the string; accessed via `codePointAt`.
- Slicing before/after emoji via `offsetByCodePoints` or proper UTF-16 index math; avoid splitting surrogate pairs.
- Sequences of multiple code points displayed as one cluster (accented letters, emoji with `U+200D`, modifiers): a requirement like "length = grapheme count" is a different rule from `codePointCount`.
- Lone surrogates from corrupted data or bad slicing. If a data path requires valid Unicode, choose how to **detect and handle** them per contract (reject, replace per spec, or report error), rather than treating `length()/codePointCount()` results as validity proof.

**Note:** basic Java string operations do not automatically implement full segmentation of the latest Unicode *extended grapheme clusters*. If the product has a "delete one user-visible character" operation, test against the applicable grapheme specification and choose a library/tool that provides matching guarantees.

### 4.3. Special whitespace group

A minimal test suite should include both **positive controls** and **negative samples**:

- SPACE, TAB, CR/LF, EM SPACE, IDEOGRAPHIC SPACE, LINE SEPARATOR → `isBlank() == true` when containing only those characters.
- NO-BREAK SPACE `U+00A0`, FIGURE SPACE `U+2007`, NARROW NO-BREAK SPACE `U+202F` → `isBlank() == false`, even though `Character.isSpaceChar` is `true`.
- ZERO WIDTH SPACE `U+200B`, NEXT LINE `U+0085`, and NULL control `U+0000` → `isBlank() == false`.
- Mixed real text with whitespace such as `"A\t"` → `false`.
- Verify `"\u2003".strip().isEmpty() == true` while `"\u2003".trim().isEmpty() == false`.

**Do not name a test case “removes all Unicode whitespace” if it only uses `strip` or `trim`.** Each API has a specific contract. For data containing NBSP, a custom policy may be needed based on input requirements; that rule must have its own test cases and must not be applied indiscriminately to all text data.

## 5. Debug Unicode by code point, not by eye

Two strings that look identical can have different lengths and code points. When a test fails, print the code list rather than only printing the rendered string.

The helper snippet below **goes inside a Java class** (not a standalone program):

~~~java
private static String codePointSequence(String text) {
    return text.codePoints()
            .mapToObj(cp -> String.format("U+%04X", cp))
            .collect(java.util.stream.Collectors.joining(" "));
}
~~~

For example, when called with `"\u1EAF"` and `"a\u0306\u0301"`, the returned strings are respectively:

~~~text
U+1EAF
U+0061 U+0306 U+0301
~~~

This method displays data for investigation, **not** as a normalization algorithm. When logging real data, log only non-sensitive test snippets and prefer code point values you constructed yourself; there is no need to log full user information.

Distinguish three classes of bugs during analysis:

1. **Different Unicode codes:** two code-point sequences differ despite looking alike; use `Normalizer` per policy if canonical comparison is needed.
2. **Different UTF-16 representations:** one supplementary code point is two `char`s; use code-point-based APIs when needed.
3. **Transcoding across I/O:** code points get altered during file encoding/decoding, API transmission, or database storage; specify `UTF-8` explicitly and test round-trip.

## 6. Integrating tests into CI and avoiding brittle tests

When moving from standalone programs to a testing framework like JUnit Jupiter, you can organize the three test groups into separate methods or parameterized tests driven by case tables. **Outputs with clear contracts** such as `isBlank`, `isWhitespace`, `Normalizer NFC/NFD`, and `codePointCount` should be asserted against exact expected values rather than merely checking "does not throw an exception". Test explicit `U+XXXX` code values to prevent editors from accidentally saving two fixtures identically.

For projects required to run on **Java 11**, configure verification to:

- Compile with `javac --release 11` or equivalent build settings.
- Run tests on an actual JDK 11 in at least one CI job; you can add a newer JDK to detect cross-version differences, especially if the project must support multiple runtimes.
- Set source/test resource encoding to UTF-8 and verify round-trips at file, DB, or HTTP boundaries.
- Do not rely on fonts, default locale, or how a terminal draws emoji to decide PASS/FAIL; use Unicode codes, booleans, and exact comparable `String` values.
- If business requirements depend on Unicode properties or grapheme segmentation that vary across Unicode data versions, document **the JDK, Unicode version, and specification** tested. Do not expect an immutable set of Unicode metadata across every JDK release.
- Keep **product contract** tests separate from tests demonstrating **Java's contract**. For example, business rules may treat NBSP as empty, but you must not change the standard expectation of `String.isBlank()` to `true`.

### Common testing mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Typing characters via keyboard by eye. | Misses NFD, NBSP, zero-width, and combining marks. | Use `\uXXXX`/`Character.toChars`, print code points. |
| Merging `length`, code point, and grapheme into one count. | Splits surrogate pairs, wrong input length limits. | Test each unit separately, use `offsetByCodePoints` when appropriate. |
| Comparing Vietnamese with `equals` without defining normalization form. | Visually identical strings fail equality. | Define canonical normalization at data boundaries and test before/after. |
| Testing only `" "` for `isBlank`. | Misses EM SPACE, NBSP, ZERO WIDTH SPACE. | Add a true/false table for individual code points. |
| Using `trim` as a Unicode whitespace check. | Fails on many Unicode characters, including `U+2003`. | Read `trim` and `strip` contracts carefully; test per required policy. |
| Using Java `assert` and forgetting `-ea`. | Tests can be silently skipped under default runs. | Use a test framework or an assertion helper that always throws `AssertionError`. |
| Running tests on one JDK and assuming all JDKs match. | Misses Unicode database or runtime config differences. | Run CI against the JDKs the product actually supports. |

## 7. Practice questions

**Question 1.** The two strings `"\u1EAF"` and `"a\u0306\u0301"` look nearly identical. Why is `equals()` `false`, while comparing after `Normalizer.Form.NFC` is `true`?

**Answer:** They have different code-point/code-unit sequences; canonical NFC normalization converts equivalent forms into the same representation. NFC is **not** accent stripping.

**Question 2.** A symbol has code point `U+1F642`. What are `String.length()` and `codePointCount(0, length())` respectively?

**Answer:** `2` UTF-16 code units and `1` Unicode code point.

**Question 3.** Can you use `substring(index, index + 1)` to extract a supplementary emoji character?

**Answer:** No. It may return a lone surrogate; determine code-point or grapheme boundaries depending on your goal.

**Question 4.** What do `"\u00A0".isBlank()` and `Character.isSpaceChar(0x00A0)` return?

**Answer:** `false` and `true`. NBSP is a Unicode separator, yet it is excluded from the `Character.isWhitespace` definition.

**Question 5.** Why is round-trip testing of `"a\u0306\u0301"` important even though the UI displays `ắ`?

**Answer:** **Data-preserving** round-trips must keep the exact original code points unless the system has a contract permitting normalization. Just looking at the screen does not prove bytes or code-point sequences remain intact.

**Question 6.** Why must tests run on Java 11 if already compiled with `javac --release 11` and passing on a newer JDK?

**Answer:** `--release 11` checks compilation against Java 11 APIs and class-file targets, but does not replace verifying behavior on the actual Java 11 runtime, encoding configuration, and Unicode data of the supported environment.

## Lesson completion checklist

- [ ] Have tests for **both NFC and NFD**, including Vietnamese accents and a case where letters must not change such as `đ` vs `d`.
- [ ] Have tests for **UTF-16 length, code point count, surrogate pairs, and index boundaries** on a non-BMP character.
- [ ] Have a **lone surrogate** case to show that code point counting alone does not validate input.
- [ ] Have tests where `isBlank()` returns both `true` and `false` for **EM SPACE, NBSP, FIGURE SPACE, NARROW NBSP, ZERO WIDTH SPACE**.
- [ ] Have a **UTF-8 round-trip** test with Vietnamese, combining marks, and supplementary characters.
- [ ] Can run the program with `javac --release 11` and know the expected output; on failure, tests must fail clearly.
- [ ] Know when standard Java APIs suffice and when a **product-specific Unicode/linguistic rule** must be designed and tested separately.

## Official reference sources

- [Java SE 11 — String: UTF-16, length, codePointCount, codePointAt, offsetByCodePoints, isBlank, strip](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html)
- [Java SE 11 — Character: Unicode code point, surrogate pair, isWhitespace, and isSpaceChar](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Character.html)
- [Java SE 11 — java.text.Normalizer: NFC, NFD, and normalization forms](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/text/Normalizer.html)
- [Java SE 11 — Files: readString/writeString and charset](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html)
- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://unicode.org/reports/tr15/)
- [Unicode Standard Annex #29 — Unicode Text Segmentation](https://unicode.org/reports/tr29/)
- [Java SE API Specification of current JDKs](https://docs.oracle.com/en/java/javase/27/docs/api/)