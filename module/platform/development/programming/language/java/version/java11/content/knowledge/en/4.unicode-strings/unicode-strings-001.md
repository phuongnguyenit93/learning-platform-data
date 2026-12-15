# String.isBlank() and Unicode Whitespace in Java 11

## Objectives

After this lesson, you will be able to explain exactly when `String.isBlank()` returns `true`, recognize characters that look like spaces but are not considered whitespace by Java, distinguish `isBlank()` from `isEmpty()`, `trim()`, and `strip()`, and choose an appropriate data validation policy when working with Unicode strings.

This lesson focuses on APIs that **remain supported in current Java** and uses syntax that runs on Java 11 and later. The whitespace classification below is verified against the Java 11 Javadoc and the `Character` documentation of current JDK releases.

## 1. What does `String.isBlank()` check?

The method:

~~~java
public boolean isBlank()
~~~

was added in **Java 11** (`Since: 11`) to `java.lang.String`. According to the Javadoc, the result is:

- `true` if the string is **empty** (`""`), or **every Unicode code point** in the string is considered whitespace by Java.
- `false` if there is **at least one code point** not considered whitespace by Java.

The concept of *Java whitespace* here is defined by `Character.isWhitespace(int)`, **not** simply whether a character looks blank on screen so that `isBlank()` must return `true`.

Some quick examples:

~~~java
"".isBlank();          // true: empty string
" ".isBlank();         // true: U+0020 SPACE
"\t\n".isBlank();      // true: tab and newline
"\u2003".isBlank();    // true: U+2003 EM SPACE
"\u3000".isBlank();    // true: U+3000 IDEOGRAPHIC SPACE
"A".isBlank();         // false: contains letter A
" A \t".isBlank();     // false: contains A
"\u00A0".isBlank();    // false: U+00A0 NO-BREAK SPACE
"\u200B".isBlank();    // false: U+200B ZERO WIDTH SPACE
~~~

**Read it accurately:** `isBlank()` checks the **entire** string, not whether the string *contains* whitespace. `"A B"` contains a space, yet `"A B".isBlank()` is `false`.

This is an instance method returning `boolean`; it **does not modify the string**, does not strip whitespace automatically, and does not handle `null`:

~~~java
String text = null;
// text.isBlank(); // Throws NullPointerException if uncommented.
boolean missing = text == null || text.isBlank(); // true
~~~

Whether `null` is treated as "missing data" or a programming error must be decided by the input contract; `isBlank()` itself does not make that decision.

## 2. Unicode code points and Java's definition of whitespace

Unicode assigns each character a **code point**, usually written in the form `U+XXXX`. `String` stores text in UTF-16 code units; a character outside the BMP may occupy two `char`s. `isBlank()` is specified in terms of **code points**, so when writing custom classification rules, you should use `Character.isWhitespace(int)` and `String.codePoints()` rather than assuming each `char` is always a complete character.

You can conceptualize the condition of `isBlank()` with a semantically equivalent expression for a non-`null` `String`:

~~~java
text.codePoints().allMatch(Character::isWhitespace)
~~~

In this expression, `allMatch` returns `true` for an empty stream, which matches `"".isBlank()` being `true`. This is a **mental model for understanding the mechanism**; there is no need to reimplement it when `isBlank()` already exists.

### What does `Character.isWhitespace(int)` include and exclude?

According to the Java SE Javadoc, `Character.isWhitespace(codePoint)` returns `true` for:

- Characters in the Unicode categories **SPACE_SEPARATOR**, **LINE_SEPARATOR**, and **PARAGRAPH_SEPARATOR**, **except for the three non-breaking spaces** `U+00A0`, `U+2007`, and `U+202F`.
- The control characters explicitly listed by Java: `U+0009` TAB, `U+000A` LINE FEED, `U+000B` VERTICAL TAB, `U+000C` FORM FEED, `U+000D` CARRIAGE RETURN, and `U+001C` through `U+001F`.

Therefore, you cannot use a simplistic rule such as "every character with SPACE in its name is Java whitespace". **Non-breaking space** characters are designed to prevent line breaks at certain positions, and `Character.isWhitespace` actively **excludes** them.

`Character.isSpaceChar(int)` is a **different** check: it evaluates the Unicode categories `SPACE_SEPARATOR`, `LINE_SEPARATOR`, and `PARAGRAPH_SEPARATOR`; therefore, it recognizes the three non-breaking spaces mentioned above, but does **not** consider TAB a space character. The two methods have overlapping result sets, but they are not identical.

### Table of important code points

| Code point | Name / Java literal representation | `isWhitespace` | `isSpaceChar` | Does a `String` containing only that character have `isBlank()`? |
| --- | --- | --- | --- | --- |
| `U+0020` | SPACE: `" "` | `true` | `true` | `true` |
| `U+0009` | TAB: `"\t"` | `true` | `false` | `true` |
| `U+000A` | LINE FEED: `"\n"` | `true` | `false` | `true` |
| `U+2003` | EM SPACE: `"\u2003"` | `true` | `true` | `true` |
| `U+3000` | IDEOGRAPHIC SPACE: `"\u3000"` | `true` | `true` | `true` |
| `U+00A0` | NO-BREAK SPACE: `"\u00A0"` | `false` | `true` | **`false`** |
| `U+2007` | FIGURE SPACE: `"\u2007"` | `false` | `true` | **`false`** |
| `U+202F` | NARROW NO-BREAK SPACE: `"\u202F"` | `false` | `true` | **`false`** |
| `U+200B` | ZERO WIDTH SPACE: `"\u200B"` | `false` | `false` | **`false`** |
| `U+0085` | NEXT LINE (NEL): `"\u0085"` | `false` | `false` | **`false`** |

**Note:** the **Unicode White_Space** property in the Unicode Standard, the definition of **Java whitespace**, and the concept of **Java space character** are different classifications. For example, `U+0085` is listed by Unicode under the `White_Space` property but does not satisfy the criteria of `Character.isWhitespace`. If a system requires the exact Unicode property from a specific version, you must choose a dataset/library and test against that exact specification; **do not assume** `isBlank()` covers every character in Unicode `White_Space`.

The `Character` Javadoc may use different Unicode version data across JDK releases. For characters and rules critical to business logic, test on the **actual JDK version in use**.

## 3. Java 11 practice: seeing the differences with real output

Create a file named **BlankUnicodeDemo.java** with a standalone program:

~~~java
public class BlankUnicodeDemo {
    private static void inspect(String label, String text) {
        System.out.printf(
                "%s: empty=%s, blank=%s, trimEmpty=%s, stripEmpty=%s%n",
                label,
                text.isEmpty(),
                text.isBlank(),
                text.trim().isEmpty(),
                text.strip().isEmpty());
    }

    public static void main(String[] args) {
        inspect("empty", "");
        inspect("space", " ");
        inspect("tab+lf", "\t\n");
        inspect("em-space", "\u2003");
        inspect("ideographic", "\u3000");
        inspect("nbsp", "\u00A0");
        inspect("figure-space", "\u2007");
        inspect("narrow-nbsp", "\u202F");
        inspect("zero-width", "\u200B");
        inspect("text", " A ");

        int nbsp = 0x00A0;
        System.out.println(
                "NBSP predicates: whitespace=" + Character.isWhitespace(nbsp)
                + ", spaceChar=" + Character.isSpaceChar(nbsp));
    }
}
~~~

Compile and run with JDK 11 or a newer JDK supporting target 11:

~~~bash
javac --release 11 BlankUnicodeDemo.java
java BlankUnicodeDemo
~~~

**Exact output:**

~~~text
empty: empty=true, blank=true, trimEmpty=true, stripEmpty=true
space: empty=false, blank=true, trimEmpty=true, stripEmpty=true
tab+lf: empty=false, blank=true, trimEmpty=true, stripEmpty=true
em-space: empty=false, blank=true, trimEmpty=false, stripEmpty=true
ideographic: empty=false, blank=true, trimEmpty=false, stripEmpty=true
nbsp: empty=false, blank=false, trimEmpty=false, stripEmpty=false
figure-space: empty=false, blank=false, trimEmpty=false, stripEmpty=false
narrow-nbsp: empty=false, blank=false, trimEmpty=false, stripEmpty=false
zero-width: empty=false, blank=false, trimEmpty=false, stripEmpty=false
text: empty=false, blank=false, trimEmpty=false, stripEmpty=false
NBSP predicates: whitespace=false, spaceChar=true
~~~

Explanation of easily confused rows:

- **`empty`:** Both `isEmpty()` and `isBlank()` return `true` because the string contains no code points.
- **`em-space`, `ideographic`:** These are whitespace characters recognized by `Character.isWhitespace`; `strip()` removes them, whereas `trim()` does not because they lie outside the `U+0020` threshold.
- **`nbsp`, `figure-space`, `narrow-nbsp`:** They look like spaces, yet **are not accepted by `isBlank()` or `strip()` under Java's definition**.
- **`zero-width`:** Zero display width is not enough to make a character Java whitespace; a string containing `U+200B` is still not `isBlank()`.
- **`text`:** It contains the character `A`, so it cannot be blank even with spaces at both ends.

A Java string like `"\u00A0"` in a program represents the corresponding Unicode character, which differs from a string containing the visible characters `\`, `u`, `0`, `0`, `A`, `0`. When testing, label/annotate code points clearly because whitespace characters themselves are very hard to distinguish visually.

## 4. How do `isBlank()`, `isEmpty()`, `trim()`, and `strip()` differ?

| Call | Role / definition | Distinguishing example |
| --- | --- | --- |
| `s.isEmpty()` | Checks only `s.length() == 0`. | `" ".isEmpty()` is `false`. |
| `s.isBlank()` | Returns `true` when the string is empty or every code point satisfies `Character.isWhitespace`. | `"\u2003".isBlank()` is `true`; `"\u00A0".isBlank()` is `false`. |
| `s.trim()` | Returns a new/existing string after removing leading and trailing characters with code value `<= U+0020`. | `"\u2003".trim()` still retains EM SPACE. |
| `s.strip()` | Returns a string after removing `Character.isWhitespace` code points from **both ends**. | `"\u2003".strip()` is `""`; `"\u00A0".strip()` still contains NBSP. |
| `s.stripLeading()` / `s.stripTrailing()` | Removes Java whitespace only from the beginning / end of the string. | Does not automatically remove whitespace in the middle of the string. |

`trim()` is still an existing API with its own semantics; however, **`trim().isEmpty()` is not an exact replacement for `isBlank()`**. For example, `"\u2003".isBlank()` is `true`, while `"\u2003".trim().isEmpty()` is `false`. Conversely, `trim()` can remove control characters `<= U+0020` that `Character.isWhitespace` does not recognize: a string containing only `U+0000` has `trim().isEmpty() == true` but `isBlank() == false`.

For `s != null`, the expression `s.strip().isEmpty()` yields a boolean result consistent with `s.isBlank()` because they use the same `Character.isWhitespace` criterion. Even so, when **only checking for blank**, calling `s.isBlank()` directly makes the intent clear and avoids creating/scanning an intermediate string just to test the result.

**Important:** `isBlank()`, `strip()`, and `trim()` are not **Unicode normalization** (NFC/NFKC) tools; they do not remove zero-width characters in general, do not normalize every character a user perceives as blank, and do not automatically clean up all Unicode formatting.

## 5. When should `isBlank()` be used in an application?

### 5.1. Validating required input fields

If a policy requires that a name must not be empty and must not consist solely of Java whitespace:

~~~java
public static boolean hasVisibleRequiredText(String value) {
    return value != null && !value.isBlank();
}
~~~

This is an **illustrative method snippet** to place inside a Java class; it returns `false` for `null`, `""`, and strings containing only Java whitespace. The name `hasVisibleRequiredText` here describes business intent; **do not treat it as an exact check for every visible character**. For instance, `"\u200B"` causes the function to return `true` even though no clear content is displayed.

At the request-handling layer, you can explicitly return a validation error if the value is missing; you should not silently equate `null` and `""` when the API contract requires distinguishing them.

### 5.2. Data containing non-breaking spaces from web pages, PDFs, and office documents

Copy/paste from HTML, documents, or formatted sources may contain `U+00A0`. In that case:

~~~java
String copied = "\u00A0";
System.out.println(copied.isBlank()); // false
~~~

This is **not a bug** in `isBlank()`: it is following its contract. If the business logic treats non-breaking spaces as "no content", you need to **define a different rule** rather than assuming `isBlank()` will do it.

An additional policy example, using APIs still present in Java 11:

~~~java
public class BlankPolicyDemo {
    public static boolean onlyJavaWhitespaceOrUnicodeSeparators(String value) {
        return value.codePoints().allMatch(cp ->
                Character.isWhitespace(cp) || Character.isSpaceChar(cp));
    }

    public static void main(String[] args) {
        System.out.println(onlyJavaWhitespaceOrUnicodeSeparators("\u00A0\u2007\u202F"));
        System.out.println(onlyJavaWhitespaceOrUnicodeSeparators("\t\u2003"));
        System.out.println(onlyJavaWhitespaceOrUnicodeSeparators("\u200B"));
    }
}
~~~

Save in file **BlankPolicyDemo.java**, run:

~~~bash
javac --release 11 BlankPolicyDemo.java
java BlankPolicyDemo
~~~

Output:

~~~text
true
true
false
~~~

This function treats Java whitespace **or** the Unicode `SPACE_SEPARATOR`/`LINE_SEPARATOR`/`PARAGRAPH_SEPARATOR` categories as blank, so it additionally accepts the three non-breaking spaces excluded by `isBlank()`. It is **not** an exact implementation of the Unicode Standard's `White_Space` property; for example, `U+0085` still does not fall under either check above.

The function also assumes `value != null` (like the instance method `isBlank()`). It should only be used when there is a clear **business requirement**. For proper names, identifiers, multilingual text, or zero-width characters with linguistic roles, do not arbitrarily delete or collapse character codes without defining the policy and consequences.

### 5.3. When an exact Unicode `White_Space` check is needed

If a protocol, data format, or interchange standard requires the exact **Unicode White_Space** property (instead of "Java whitespace"), state the **Unicode version** and applicable property set explicitly. `Character.isWhitespace`, `Character.isSpaceChar`, and the policy expression in section 5.2 do not automatically substitute for that standard property table.

Similarly, the regex `\s` and Unicode flag options in Java regex may use different rules depending on configuration; do not infer that `split`, `matches`, `strip`, and `isBlank` share the same character set just because all of them mention *whitespace*. Test important input code points specifically.

## 6. Common mistakes and how to avoid them

1. **Using `isEmpty()` to reject space-only input:** `"   ".isEmpty()` is `false`. If you want to reject strings consisting only of Java whitespace, use `isBlank()` after deciding on the `null` policy.
2. **Assuming every Unicode space makes `isBlank()` return `true`:** `U+00A0`, `U+2007`, and `U+202F` are exceptions explicitly stated in the Javadoc.
3. **Relying on visual appearance in the UI:** `U+200B` and certain formatting characters can be invisible yet still make `isBlank()` return `false`. Inspect data by code point when debugging.
4. **Using `trim().isEmpty()` as a drop-in replacement for `isBlank()`:** the character-removal definitions differ; testing `U+2003` and `U+0000` shows the difference.
5. **Forgetting `null`:** calling `null.isBlank()` is invalid and throws `NullPointerException` via a `null` reference variable. Choose a policy distinguishing missing data, empty strings, and whitespace-only strings.
6. **Writing a `char`-based loop and claiming it "checks every Unicode code point":** `String` stores UTF-16, so surrogate pairs must be understood. Prefer `String.isBlank()` for Java's standard rule or `codePoints()` when a custom policy is genuinely required.
7. **Automatically deleting every non-visible character:** removing `ZERO WIDTH`, combining marks, or formatting characters can alter valid text. Define field requirements before normalizing.

## 7. Self-assessment questions

**Question 1.** What does `" \t\u2003".isBlank()` return?

**Answer:** `true`, because SPACE, TAB, and EM SPACE all satisfy `Character.isWhitespace`.

**Question 2.** Why is `"\u00A0".isBlank()` `false` while `Character.isSpaceChar(0x00A0)` is `true`?

**Answer:** NO-BREAK SPACE is a separator character in the `SPACE_SEPARATOR` category, so `isSpaceChar` recognizes it. `isWhitespace` intentionally excludes the three non-breaking spaces, including `U+00A0`, and `String.isBlank()` relies on `isWhitespace`.

**Question 3.** How do `"\u2003".trim().isEmpty()` and `"\u2003".strip().isEmpty()` differ?

**Answer:** `false` and `true`. `trim` removes only character codes `<= U+0020` from both ends, whereas `strip` uses `Character.isWhitespace` and therefore removes `U+2003`.

**Question 4.** A "full name" field must reject a string containing only `U+00A0`. Is calling `isBlank()` alone sufficient?

**Answer:** No. An additional condition must be included in the input rule, for example also checking `Character.isSpaceChar` if appropriate. Test with real code points and clarify the impact on valid text.

**Question 5.** Does the string `""` need a whitespace character for `isBlank()` to return `true`?

**Answer:** No. The Javadoc explicitly states that an empty string is also blank.

## Key takeaways to remember

- `String.isBlank()` was introduced in **Java 11**, remains a supported API in current JDKs, and returns `true` when a string is empty or all Unicode code points are **Java whitespace**.
- The canonical definition to consult is **`Character.isWhitespace(int)`**. It differs from **`Character.isSpaceChar(int)`** and is also not completely identical to the **Unicode White_Space** property.
- `U+00A0`, `U+2007`, and `U+202F` are not treated as blank by `isBlank()`; `U+200B` is also not Java whitespace.
- `isEmpty()` checks for zero length; `trim()` and `strip()` return strings after removing characters under **two different rules**. `isBlank()` only returns a boolean.
- For real-world inputs, clearly define policies for `null` and special whitespace characters; use the code point table, runnable examples, and the Javadoc of the Java version you need to support to verify behavior.

## Official references

1. [Java SE 11 — `String.isBlank()`, `isEmpty()`, `strip()`, `trim()`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html)
2. [Java SE 11 — `Character.isWhitespace(int)` and `Character.isSpaceChar(int)`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Character.html)
3. [Java SE 27 — `Character` (cross-referencing behavior still applicable on current JDKs)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html)
4. [Unicode Character Database — Unicode Standard](https://www.unicode.org/ucd/)
