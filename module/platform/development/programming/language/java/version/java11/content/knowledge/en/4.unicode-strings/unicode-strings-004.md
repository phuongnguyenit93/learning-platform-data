# Character.isWhitespace and Data to Test (Java 11+)

**Parent topic: Unicode Strings.** This lesson explains exactly which Unicode *code points* Java recognizes as *whitespace*, cases easily confused with non-breaking spaces and invisible characters, and how to design test data for `Character.isWhitespace`, `String.isBlank`, and `String.strip`. All Java examples below are compatible with JDK 11 and later; classification criteria are verified against the official Java API.

## 1. Whitespace in Java is a specific rule

A character that looks like whitespace on screen **is not necessarily** considered whitespace by `Character.isWhitespace`. The API has two overloads:

```java
Character.isWhitespace(char ch);
Character.isWhitespace(int codePoint);
```

- `char` is **one UTF-16 code unit**, not necessarily a complete Unicode character. The `char` overload does not handle a code point outside the BMP (U+10000 and above) as a single unit.
- `int codePoint` is the general choice when processing Unicode text. Combine it with `String.codePoints()`, `codePointAt()`, or `Character.charCount()` when you need to traverse code points accurately.
- Both return `boolean`; they do not perform removal, replacement, or string normalization.

Under the `Character.isWhitespace(int)` contract, the result is `true` when the code point is:

1. A Unicode character in category `SPACE_SEPARATOR`, `LINE_SEPARATOR`, or `PARAGRAPH_SEPARATOR`, **excluding** the three non-breaking spaces U+00A0, U+2007, U+202F.
2. One of the control characters U+0009 (TAB), U+000A (LF), U+000B (vertical tab), U+000C (form feed), U+000D (CR).
3. One of U+001C, U+001D, U+001E, U+001F (the separator controls).

The three non-breaking spaces are not removed from Unicode; rather, they are **intentional exceptions in the Java whitespace definition**. This rule remains true in modern Java versions.

### Comparing `isWhitespace` and `isSpaceChar`

`Character.isSpaceChar(int)` returns `true` for the Unicode general categories `SPACE_SEPARATOR`, `LINE_SEPARATOR`, and `PARAGRAPH_SEPARATOR`. It **does** recognize the three non-breaking spaces mentioned above, but **does not** recognize TAB, LF, CR, or standard separator controls. Therefore, the two methods cannot substitute for one another.

**Do not equate** three distinct concepts: Java `Character.isWhitespace`; `Character.isSpaceChar` (the Unicode space/line/paragraph separator categories); and the Unicode `White_Space` property used in some libraries/regexes. They overlap, but they are not equivalent.

## 2. Code point table for your test suite

Unicode names and `U+....` codes make test data clearer than typing invisible characters directly into tests.

| Code point | Meaning | `isWhitespace` | `isSpaceChar` | Reason to test |
| --- | --- | :---: | :---: | --- |
| U+0009 | HORIZONTAL TAB | true | false | Control-style whitespace |
| U+000A | LINE FEED (LF) | true | false | Unix newline |
| U+001C | FILE SEPARATOR | true | false | Java-specific control exception |
| U+0020 | SPACE | true | true | Standard ASCII case |
| U+0085 | NEXT LINE (NEL) | false | false | May be interpreted as whitespace in other conventions |
| U+00A0 | NO-BREAK SPACE (NBSP) | false | true | Commonly appears when copying from HTML |
| U+1680 | OGHAM SPACE MARK | true | true | Non-ASCII Unicode space character |
| U+2003 | EM SPACE | true | true | Tests Unicode whitespace beyond U+0020 |
| U+2007 | FIGURE SPACE | false | true | Another non-breaking space |
| U+200B | ZERO WIDTH SPACE | false | false | Invisible but not Java whitespace |
| U+2028 | LINE SEPARATOR | true | true | Unicode line separator |
| U+2029 | PARAGRAPH SEPARATOR | true | true | Unicode paragraph separator |
| U+202F | NARROW NO-BREAK SPACE | false | true | Narrow non-breaking space |
| U+3000 | IDEOGRAPHIC SPACE | true | true | Whitespace commonly encountered in CJK data |
| U+FEFF | ZERO WIDTH NO-BREAK SPACE/BOM | false | false | Can appear at the start of data during encoding handling |
| U+1F600 | GRINNING FACE | false | false | Code point outside BMP: verifies proper UTF-16 traversal |

In the table, `true` and `false` are Java 11's expected results for **each individual code point**, not how a font or browser displays them. A test suite should keep code points in numeric form such as `0x00A0` to prevent editors from automatically replacing whitespace.

Note: U+200B (*zero width space*) and U+FEFF (*BOM/zero width no-break space*) are not automatically recognized by `isWhitespace`. If data contains these characters, decide on a separate cleaning policy rather than arbitrarily grouping them with standard whitespace.

## 3. Connection to `String` in Java 11

Java 11 provides string-handling APIs that use the same whitespace definition as `Character.isWhitespace(int)`:

- `text.isBlank()`: `true` if the string is **empty** or every code point in the string is Java whitespace.
- `text.strip()`: removes Java whitespace at **both ends** of the string; leaves middle characters intact.
- `text.stripLeading()` / `text.stripTrailing()`: handles only the left/right end respectively.
- `text.trim()`: remains a valid API, but uses its own criterion: removes characters with UTF-16 value `<= U+0020` at both ends, so it is not equivalent to `strip()` when encountering Unicode whitespace such as U+2003.
- `text.isEmpty()`: checks only whether the string length is 0, and does not mean the same as `isBlank()`.

In particular, for a string containing only NBSP `"\u00A0"`: `isBlank()` is `false` and `strip()` retains NBSP, because `Character.isWhitespace(0x00A0)` is `false`. This behavior is per the API specification, not a bug in `strip`.

### Standalone runnable example: `WhitespaceBehaviorDemo.java`

```java
public class WhitespaceBehaviorDemo {
    public static void main(String[] args) {
        String emSpace = "\u2003";
        String nbsp = "\u00A0";
        String padded = emSpace + "Java" + emSpace;

        System.out.println("EM SPACE whitespace: "
                + Character.isWhitespace(0x2003));
        System.out.println("NBSP whitespace: "
                + Character.isWhitespace(0x00A0));
        System.out.println("NBSP spaceChar: "
                + Character.isSpaceChar(0x00A0));

        System.out.println("empty isBlank: " + "".isBlank());
        System.out.println("mixed isBlank: " + ("\t" + emSpace).isBlank());
        System.out.println("NBSP isBlank: " + nbsp.isBlank());

        System.out.println("strip EM SPACE: " + padded.strip().equals("Java"));
        System.out.println("trim EM SPACE: " + padded.trim().equals("Java"));
        System.out.println("strip NBSP length: " + nbsp.strip().length());

        System.out.println("internal preserved: "
                + ("A" + emSpace + "B").strip().equals("A" + emSpace + "B"));
    }
}
```

Compile/run with JDK 11 or later:

```bash
javac --release 11 -encoding UTF-8 WhitespaceBehaviorDemo.java
java WhitespaceBehaviorDemo
```

Stdout:

```text
EM SPACE whitespace: true
NBSP whitespace: false
NBSP spaceChar: true
empty isBlank: true
mixed isBlank: true
NBSP isBlank: false
strip EM SPACE: true
trim EM SPACE: false
strip NBSP length: 1
internal preserved: true
```

The example shows that `strip()` is appropriate when the data-processing contract is "remove Java whitespace at both ends"; it does not automatically convert NBSP into SPACE, nor does it remove EM SPACE from the middle of a non-empty string.

## 4. A regression test suite runnable in plain Java

Do not rely on your eyes to verify tests: spaces can look identical. Check the **numeric value of code points**, both for classification results and string-level behavior.

The following example uses checks that throw `AssertionError` directly, because Java `assert` can be disabled if the JVM is not launched with `-ea`. No external test library is needed, so it runs immediately with JDK 11.

### `WhitespaceRegressionTest.java`

```java
public final class WhitespaceRegressionTest {
    private static int checks = 0;

    private static void expect(boolean expected, boolean actual, String label) {
        checks++;
        if (expected != actual) {
            throw new AssertionError(label
                    + ": expected=" + expected + ", actual=" + actual);
        }
    }

    private static String describe(String text) {
        StringBuilder result = new StringBuilder();
        text.codePoints().forEach(cp -> {
            if (result.length() > 0) {
                result.append(' ');
            }
            result.append(String.format("U+%04X", cp));
        });
        return result.toString();
    }

    private static void checkCodePoint(int cp, boolean white, boolean space) {
        String name = String.format("U+%04X", cp);
        expect(white, Character.isWhitespace(cp), name + " isWhitespace");
        expect(space, Character.isSpaceChar(cp), name + " isSpaceChar");
    }

    private static void checkText(
            String label, String source, boolean blank, String stripped) {
        expect(blank, source.isBlank(), label + " isBlank");
        checks++;
        String actual = source.strip();
        if (!stripped.equals(actual)) {
            throw new AssertionError(label + " strip"
                    + ": expected " + describe(stripped)
                    + ", actual " + describe(actual));
        }
    }

    public static void main(String[] args) {
        checkCodePoint(0x0009, true, false);  // TAB
        checkCodePoint(0x000A, true, false);  // LF
        checkCodePoint(0x001C, true, false);  // FILE SEPARATOR
        checkCodePoint(0x0020, true, true);   // SPACE
        checkCodePoint(0x0085, false, false); // NEL
        checkCodePoint(0x00A0, false, true);  // NBSP
        checkCodePoint(0x1680, true, true);   // OGHAM SPACE MARK
        checkCodePoint(0x2003, true, true);   // EM SPACE
        checkCodePoint(0x2007, false, true);  // FIGURE SPACE
        checkCodePoint(0x200B, false, false); // ZERO WIDTH SPACE
        checkCodePoint(0x2028, true, true);   // LINE SEPARATOR
        checkCodePoint(0x2029, true, true);   // PARAGRAPH SEPARATOR
        checkCodePoint(0x202F, false, true);  // NARROW NBSP
        checkCodePoint(0x3000, true, true);   // IDEOGRAPHIC SPACE
        checkCodePoint(0xFEFF, false, false); // BOM
        checkCodePoint(0x1F600, false, false);// emoji, supplementary cp

        String emoji = new String(Character.toChars(0x1F600));

        checkText("empty", "", true, "");
        checkText("whitespace sequence", " \t\u2003", true, "");
        checkText("EM SPACE outside text", "\u2003Java\u2003", false, "Java");
        checkText("NBSP only", "\u00A0", false, "\u00A0");
        checkText("NBSP then EM SPACE", "\u00A0\u2003", false, "\u00A0");
        checkText("EM SPACE inside text", "A\u2003B", false, "A\u2003B");
        checkText("BOM only", "\uFEFF", false, "\uFEFF");
        checkText("supplementary emoji", emoji, false, emoji);

        System.out.println("PASS: " + checks + " assertions");
    }
}
```

```bash
javac --release 11 -encoding UTF-8 WhitespaceRegressionTest.java
java WhitespaceRegressionTest
```

When all expectations match Java 11, stdout is:

```text
PASS: 48 assertions
```

There are 16 code points, each checking two APIs (32 assertions), plus 8 strings, each checking `isBlank` and `strip` (16 assertions). If any case fails, the program throws an `AssertionError` with the test name/code point to fix. This test suite also serves as a "living specification" for data normalization under current Java rules.

## 5. Traversing code points properly instead of only iterating `char`

In UTF-16, a non-BMP character like U+1F600 is represented by **two `char`s (a surrogate pair)**. `text.length()` counts UTF-16 code units, which does not always equal the number of Unicode code points. When general Unicode classification is needed, avoid assuming incrementing `i++` once always moves to the next character.

Using a stream:

```java
boolean onlyJavaWhitespace =
        text.codePoints().allMatch(Character::isWhitespace);
```

The snippet above uses a variable `text` already in scope and yields the same logic as `text.isBlank()` for a non-null Java string. An empty stream gives `allMatch` as `true`, matching the convention `"".isBlank() == true`.

Or traversing manually when an index is needed:

```java
for (int offset = 0; offset < text.length(); ) {
    int codePoint = text.codePointAt(offset);
    boolean white = Character.isWhitespace(codePoint);
    System.out.printf("U+%04X: %s%n", codePoint, white);
    offset += Character.charCount(codePoint);
}
```

This is an **illustrative snippet** inside a method that has a `String` variable `text`. If `text = "\u2003\u00A0"`, the output is:

```text
U+2003: true
U+00A0: false
```

The index `offset` advances by `Character.charCount(codePoint)` (1 or 2 UTF-16 units), avoiding splitting a supplementary code point into two entries. For data containing unpaired surrogates, add tests if the system allows non-standard UTF-16 strings from external inputs.

## 6. Designing test data around business behavior

Having only `" "` and `"\t"` is far too little. At a minimum, include the following groups:

1. **Empty and non-empty values:** `""`, `"A"`, `"A B"`, `"A\u2003B"`. Check `isBlank` and verify that `strip` does not lose internal whitespace.
2. **ASCII and line endings:** SPACE, TAB, LF, CR, combinations like `" \t\n"`, both at the edges and between words. If the system handles CRLF, test strings with `"\r\n"` (two code points).
3. **Unicode whitespace recognized by Java:** e.g., U+1680, U+2003, U+2028, U+2029, U+3000. Do not rely on visual width.
4. **Non-breaking spaces excluded by Java from `isWhitespace`:** U+00A0, U+2007, U+202F. Test each standalone, at the start/end, mixed with EM SPACE, and between letters.
5. **Invisible characters that are not Java whitespace:** U+200B, U+FEFF, if present in sources; expect them **not** to disappear when calling `strip()`.
6. **Controls that differ across definitions:** U+001C has `isWhitespace == true`, while U+0085 has `isWhitespace == false`. Make sure Java's rules are not confused with Unicode White_Space or another library's line-splitting rules.
7. **Supplementary code points and unusual Unicode data:** use U+1F600 to force proper code point traversal logic; add unpaired surrogate cases if input data can contain them.
8. **`null` versus empty string:** `null` is not a `String` object; calling `null.isBlank()` causes `NullPointerException`. Handle the `null` policy separately and write tests for it.

For an API receiving usernames, order codes, Vietnamese text, or data copied from HTML/CSV, state the requirement explicitly: does "blank" mean *Java whitespace* or does it also include NBSP? Choose the definition first, then lock in the test data according to that definition. You cannot conclude every invisible character is meaningless: NBSP prevents line breaks, and some invisible characters carry meaning in writing systems or emoji.

### Custom policy example: treating NBSP as whitespace too

If product requirements specify Unicode *space separators* (including NBSP) as whitespace for empty-input checks, you can create a **clearly named** predicate rather than assigning it Java's default meaning:

**`PolicyBlankDemo.java`**

```java
public class PolicyBlankDemo {
    static boolean isBlankIncludingNonBreakingSpaces(String value) {
        return value != null
                && value.codePoints().allMatch(cp ->
                    Character.isWhitespace(cp) || Character.isSpaceChar(cp));
    }

    public static void main(String[] args) {
        System.out.println(isBlankIncludingNonBreakingSpaces("\u00A0"));
        System.out.println(isBlankIncludingNonBreakingSpaces("\u2007"));
        System.out.println(isBlankIncludingNonBreakingSpaces("\u200B"));
        System.out.println(isBlankIncludingNonBreakingSpaces(null));
    }
}
```

```bash
javac --release 11 -encoding UTF-8 PolicyBlankDemo.java
java PolicyBlankDemo
```

```text
true
true
false
false
```

This is a **custom business convention**, not how `String.isBlank()` works by default. It accepts only the union of the two character sets above; it does **not** mean "all invisible characters" or the entire Unicode `White_Space` property. `null` is defined as `false` in the example, while an empty string is `true` thanks to `allMatch` on an empty stream. If data needs to be transformed at both ends under this convention, write a matching strip function rather than still calling `String.strip()` (which only uses Java whitespace).

## 7. Be careful with regular expressions

Expressions that look similar often do not share the same criteria:

| Java regex expression | Interpretation |
| --- | --- |
| `"\\s"` | Default: regex whitespace class (primarily ASCII SPACE and TAB/LF/CR/vertical tab/form feed controls) |
| `"(?U)\\s"` | Enables `UNICODE_CHARACTER_CLASS`: based on Unicode `White_Space`, may match NBSP which `Character.isWhitespace` does not |
| `"\\p{javaWhitespace}"` | Classifies by `Character.isWhitespace` itself in regex |

In Java source, `"\\s"` has **two backslashes in source form** because one backslash must be escaped so the regex engine receives `\s`. Do not assume `replaceAll("\\s+", " ")` is equivalent to `strip()`: regex may use a different whitespace definition and generally replaces whitespace in the middle of the string as well.

When the goal is to check an input field for all-whitespace under **Java's definition**, `String.isBlank()` is usually clearest; when only stripping leading/trailing whitespace, `String.strip()` is usually clearest. Use regex when a complex pattern is genuinely needed, and test cases like NBSP, U+2003, and U+0085 to lock down semantics.

## 8. Testing, observability, and common mistakes

- **Test data by code point, not by screenshot or visual inspection.** In debug logs, print codes like `U+00A0` and lengths/escaped strings rather than just printing a blank box that can be misread.
- **Do not confuse Java whitespace with all of Unicode White_Space.** Especially U+00A0, U+2007, U+202F, and U+0085; these are very valuable distinguishing tests.
- **Do not use `trim()` as proof that the system cleans Unicode whitespace.** State the required API and definition, and compare against `strip` in tests when handling Unicode.
- **Do not delete all invisible characters on impulse.** U+200B, U+FEFF, and related code points need explicit policies depending on the data source; arbitrary changes can lose meaning or corrupt text.
- **Do not use `charAt(i)` to assume one `char` is always one Unicode character.** For supplementary code points, prefer `codePoints()` or `codePointAt()` with `charCount()`.
- **Do not use `assert` without enabling `-ea` and think tests ran.** In the standalone demo above, every failing case throws `AssertionError`; in real projects, use the test runner (JUnit) supported by the project.
- **Do not assume `strip()` removes internal whitespace or `isBlank()` accepts `null`.** Both intents must be encoded as separate requirements.
- **Pin the JDK and re-test when upgrading Unicode versions/sources.** The Unicode character properties supported by Java libraries can evolve across JDK releases; behaviors affecting data must be locked down with regression tests rather than relying on how a font renders them.

## 9. Check your understanding

**Question 1.** Why does `"\u00A0".isBlank()` return `false` even though NBSP looks like SPACE?

**Question 2.** Are `"\u2003A\u2003".strip()` and `"\u2003A\u2003".trim()` equal?

**Question 3.** When checking whether a string consists solely of Java whitespace code points, does `text.codePoints().allMatch(Character::isWhitespace)` handle an empty string the same way as `text.isBlank()`?

**Question 4.** If a business requirement treats NBSP as whitespace, should we say `Character.isWhitespace(0x00A0) == true` to simplify the logic?

**Answers:** 1. Because NBSP is one of `isWhitespace`'s three non-breaking space exceptions, so `isBlank` does not treat it as Java whitespace. 2. No: `strip` removes U+2003 at both ends, whereas `trim` does not. 3. Yes, for a non-null string: `allMatch` on an empty stream returns `true`. 4. No: preserve the API contract, write a dedicated predicate, and test the policy explicitly.

## Official reference sources

- [Java 11 — Character.isWhitespace(int) and Character.isSpaceChar(int)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Character.html).
- [Java 11 — String: isBlank, strip, stripLeading, stripTrailing, trim](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html).
- [Java 11 — Pattern: `\s`, `\p{javaWhitespace}`, and UNICODE_CHARACTER_CLASS classes](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/regex/Pattern.html).
