# Content Equality Between Text Blocks and String Literals (Java 15+)

## 1. Same `String`, Different Source Representation

Since Java 15, a **text block** (`""" ... """`) is a literal notation for a `java.lang.String` object, particularly useful for multi-line strings. A traditional **string literal** (`"..."`) also produces a value of type `String`. The two forms are **equal in content** when the characters obtained after Java processes the syntax are identical, in the exact same order.

For example, the two expressions below yield the same content, including the trailing newline:

```java
String regular = "Hello\nJava\n";
String block = """
        Hello
        Java
        """;

System.out.println(regular.equals(block)); // true
```

The result of both is the character sequence `H e l l o \n J a v a \n`. Newlines and spaces are **part of the content**; seeing the words “Hello” and “Java” on screen is not enough to conclude that two strings are equal.

**Main rule:** Use `a.equals(b)` to compare content when `a` is guaranteed non-`null`, or `Objects.equals(a, b)` (requiring `import java.util.Objects;`) when `null` is possible. The `==` operator checks whether two variables point to the **same object**; it is not a general-purpose content comparison operator.

## 2. Full Example: What Do `equals` and `==` Return?

Save the code as **`TextBlockContentEquality.java`**:

```java
public class TextBlockContentEquality {
    public static void main(String[] args) {
        String literal = "Xin chào!\nJava 15\n";
        String block = """
                Xin chào!
                Java 15
                """;

        String builtAtRuntime = new String(literal);
        String withoutLastNewline = """
                Xin chào!
                Java 15""";

        System.out.println(literal.equals(block));
        System.out.println(literal == block);
        System.out.println(builtAtRuntime.equals(block));
        System.out.println(builtAtRuntime == block);
        System.out.println(
                withoutLastNewline.equals("Xin chào!\nJava 15")
        );
    }
}
```

Compile and run with JDK 17 or later (this feature has been standard since Java 15, requiring no preview flag):

```bash
javac -encoding UTF-8 TextBlockContentEquality.java
java TextBlockContentEquality
```

Exact output:

```text
true
true
true
false
true
```

Line-by-line explanation:

1. `literal.equals(block)` is `true` because the contents of both strings are completely identical.
2. `literal == block` is also `true` **in this specific case**: both the string literal and the text block are constant strings **interned** by Java, so when they have the same value, they reference the same object in the string pool.
3. `builtAtRuntime.equals(block)` is still `true`: `new String(literal)` creates a distinct object while preserving the same character sequence.
4. `builtAtRuntime == block` is `false` because they are two distinct objects. That proves why you should not rely on `==` to check content in real programs.
5. The text block whose closing `"""` immediately follows `Java 15` has **no** trailing newline, so it equals `"Xin chào!\nJava 15"`.

The conclusion about `==` must be understood properly: **two constant literals with identical content are interned**, so `==` may return `true`; however, when a value comes from input, string operations, an API, or a newly constructed object, that outcome cannot serve as a general comparison rule. Keep `equals` as the default choice.

## 3. How Does Java Compute Text Block Content?

Do not directly compare the characters visible between two `"""` delimiters with those written inside `"..."`. When processing a text block, Java executes in order:

1. **Normalize line terminators:** physical line endings in the source code—CR, CRLF, or LF—are all converted to **LF** (`\n`, U+000A) in the text block's value.
2. **Strip incidental indentation:** Java determines the common indentation from non-blank lines and, when the closing delimiter is on its own line, also the closing delimiter's position; this common indentation is stripped from each line, while meaningful relative indentation is retained. Excess trailing whitespace at the end of each line is also stripped.
3. **Interpret escape sequences:** sequences such as `\n`, `\t`, `\s`, `\"`, `\\`, or `\` immediately before a newline are converted into their corresponding values.

Afterward, the result is a normal `String`. A string literal `"..."` also interprets escape sequences, but **has no mechanism for automatically stripping indentation and trailing whitespace based on source layout**. Therefore, when converting from `"..."` to a text block, you must compare the **post-processed value**, not merely the visual formatting.

### 3.1. Trailing Newline

```java
String withFinalNewline = """
        A
        B
        """;

String withoutFinalNewline = """
        A
        B""";

System.out.println(withFinalNewline.equals("A\nB\n")); // true
System.out.println(withoutFinalNewline.equals("A\nB")); // true
System.out.println(withFinalNewline.equals("A\nB"));  // false
```

With the closing `"""` on its own line right after line `B`, the newline after `B` remains part of the content. Placing the closing delimiter on the same line as `B` leaves no trailing newline. The line break after the opening `"""` required by **syntax** does not automatically produce a leading blank line in the value.

If you need a trailing newline but want a particular layout, keep the closing delimiter on its own line. If you want no trailing newline, placing the closing delimiter on the last content line is a readable approach.

### 3.2. Common Indentation Is Stripped, Relative Indentation Remains

```java
String jsonBlock = """
        {
          "name": "Lan",
          "active": true
        }
        """;

String jsonLiteral = "{\n"
        + "  \"name\": \"Lan\",\n"
        + "  \"active\": true\n"
        + "}\n";

System.out.println(jsonBlock.equals(jsonLiteral)); // true
```

The lines of the text block are indented together for readability in the program. Common indentation disappears at compile time; the two spaces before `"name"` and `"active"` are **relative indentation**, so they remain in the value and must appear correspondingly in the string literal.

Moving the closing `"""` left or right can change the common indentation and thus alter the resulting value. Do not assume that source indentation adjustments are harmless in every case.

### 3.3. Trailing Whitespace and the `\s` Escape

Text blocks normally strip spaces located at the end of a line in source code. When you **need to keep an exact trailing space**, use `\s` (escape for the space character U+0020); because escapes are interpreted after indentation processing, this space is kept:

```java
String withTrailingSpace = """
        A\s
        """;

System.out.println(withTrailingSpace.equals("A \n")); // true
System.out.println(withTrailingSpace.equals("A\n"));  // false
```

This is an important distinction when storing content where spaces are significant, such as certain test fixtures, protocol messages, or text compared character by character. You should not place invisible trailing spaces at the end of a text block line expecting them to be preserved.

### 3.4. Source Line Breaks Do Not Necessarily Produce Newline Characters

In a text block, a `\` placed **immediately before** an actual source-code newline signals **line continuation**: that newline does not appear in the resulting string.

```java
String continuedLine = """
        A\
        B""";

System.out.println(continuedLine.equals("AB"));   // true
System.out.println(continuedLine.equals("A\nB")); // false
```

Do not confuse this syntax with `\n`: `\n` **adds** an LF newline character; `\` at the end of a text block line **removes** the newline at that position. To match a string literal's content, you must account for both escapes and closing delimiter placement.

### 3.5. CRLF, LF, and Unicode

Text blocks normalize **physical line endings in source code** to `\n`. Therefore:

```java
String block = """
        one
        two
        """;

System.out.println(block.equals("one\ntwo\n"));     // true
System.out.println(block.equals("one\r\ntwo\r\n")); // false
```

If data comes from a file or system using CRLF (`\r\n`), two strings may look identical in an editor yet `equals` still returns `false`. When business requirements allow, you can normalize **both sides with the same rule** before comparing, such as replacing `\r\n` with `\n`. Do not normalize arbitrarily if exact bytes or newline characters carry distinct meaning.

Similarly, `String.equals` checks the exact sequence of UTF-16 code units. Letter case, regular spaces versus tabs, and different Unicode representations of accented characters are not automatically treated as equal. Text blocks do not add case-insensitive comparison or Unicode normalization.

## 4. Easily Confused Comparison Cases

| Scenario | Equal in Content? | Why |
| --- | --- | --- |
| `"""` containing `A` followed by a newline and closing delimiter on its own line, vs. `"A\n"` | **Yes** | Both end with LF. |
| The text block above vs. `"A"` | **No** | The text block has an extra trailing LF. |
| Text block `A` with closing delimiter right after `A`, vs. `"A"` | **Yes** | Neither has a trailing LF. |
| Text block `A\s` followed by a newline, vs. `"A \n"` | **Yes** | `\s` preserves the trailing space. |
| Two-line source text block `A`, `B`, vs. `"A\r\nB\n"` | **No** | CRLF differs from LF. |
| Two `String` values with identical content where one is `new String(...)` | `equals`: **Yes**; `==`: usually **No** | Same content, different references; with `new String(...)` in the example above, `==` is definitely `false`. |

**Distinguishing “equal content” from “equivalent meaning”:** Two JSON strings with different whitespace can represent the same data when read by a parser, yet `String.equals` still returns `false`. If the task requires comparing JSON structure, parse and compare the structures; if the task requires comparing exact raw text, use `equals`.

## 5. How to Verify Accurately When Converting String Literals to Text Blocks

When refactoring a string with `\n`, quotes, and `+` concatenation into a text block:

1. **Write down the expected value** from the original string literal, especially trailing LF, CRLF, tabs, leading/trailing spaces on lines, and escape sequences.
2. **Write the text block** with opening `"""` followed by a newline; place the closing delimiter where it controls trailing LF and common indentation.
3. **Compare with `equals` in tests**, not `==`, to prove equivalence.
4. **If they differ, inspect invisible characters** using `length()`, `charAt()`, replacing newlines with visible markers, or checking character positions. Inspect the trailing newline and indentation first.
5. **Normalize only if requirements allow.** Methods like `strip()`, `trim()`, `stripTrailing()`, or replacing multiple spaces with one can erase meaningful data; do not call them just to force `equals` to return `true`.

A helper to visualize spaces and newlines during debugging:

```java
static String visible(String value) {
    return value
            .replace(" ", "·")
            .replace("\r", "\\r")
            .replace("\n", "\\n\n");
}
```

For instance, `visible("A \n")` returns text showing the space as `·` and the LF as the two characters `\n` followed by an actual line break. This method is an **inspection display tool**, not a normalization function for comparisons.

### Quick Check with an `equals` Assertion

```java
String expected = "first\n  second\n";
String actual = """
        first
          second
        """;

if (!expected.equals(actual)) {
    throw new AssertionError(
            "Content mismatch: expected=[" + expected + "], actual=[" + actual + "]"
    );
}
```

Points to verify: `actual` must contain exactly **two spaces** before `second`, no spaces before `first`, and a trailing `\n`.

## 6. Knowledge Self-Check

**Question 1.** Does the value of the text block below equal `"red\nblue"`?

```java
String colors = """
        red
        blue
        """;
```

**Answer:** No. `colors` equals `"red\nblue\n"` because it has a trailing LF.

**Question 2.** Can you prove two strings carry the same content using `a == b`?

**Answer:** No. Two equal constant literals may reference the same interned string, but `String` objects created at runtime can still have different references. Compare content with `equals`.

**Question 3.** Do text blocks automatically treat tabs and spaces as equivalent during comparison?

**Answer:** No. Stripping common indentation only processes text block source syntax when constructing the value; once created, `String.equals` still compares exact characters.

## Key Takeaways

- **Both text blocks and string literals produce `String`**; there are no separate `equals` rules for text blocks.
- **Content equality = identical post-processed character sequence.** Watch out for trailing LF, relative indentation, trailing whitespace, `\s`, line continuation, and CRLF.
- **`==` can be `true` for two interned literals**, but **`equals` is the reliable way to compare content**.
- When migrating code, test the actual value; do not infer content solely from how a text block looks on screen.

### Authoritative References

- [Oracle Java Text Blocks (Java 25)](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html) — syntax, indentation handling, trailing LF, escapes, and interning.
- [Java Language Specification, `3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6) — definition of text block values.
- [Java Language Specification, `15.29 — Constant Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.29) — string constants and interning.
