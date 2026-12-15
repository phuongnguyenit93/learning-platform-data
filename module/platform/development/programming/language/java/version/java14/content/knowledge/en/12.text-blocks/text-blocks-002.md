# Java 14 Additions Retained in Official Text Blocks Since Java 15

## 1. Objectives, Context, and Compatibility

A **text block** is a literal form of `java.lang.String` written with triple double quotes `"""` to embed multiline text (JSON, HTML, SQL, message templates, etc.) in a readable way. Two important capabilities **added in Java 14** (JEP 368, *second preview*) and **retained when text blocks became official in Java 15** (JEP 378) are:

1. **`\s`:** represents a single **SPACE U+0020** character, especially useful for preserving trailing spaces at the end of a line that the text block processing algorithm normally strips.
2. **`\` immediately followed by a line terminator:** *line continuation*; removes the backslash and the source newline from the `String` value, allowing line breaks in source code without inserting line breaks into the data.

| Java Version | Status | Relevant Knowledge |
| --- | --- | --- |
| Java 13 — JEP 355 | Text blocks first preview | Foundational syntax and margin processing |
| Java 14 — JEP 368 | Second preview | **Added `\s` and `\` + line terminator** |
| Java 15 — JEP 378 | **Official** | Both escapes retained in the language |
| Java 17, 21, and modern releases | Stable feature | Used normally in project code |

An important distinction: **Java 14 is the milestone where the syntax was added, not the Java level you need to target for current examples.** Use JDK 17+ and `javac --release 17` for practice; do not enable `--enable-preview` for official text blocks. This guide does not rely on any legacy behavior or unstable preview syntax.

## 2. Review of Text Block Rules

```java
String html = """
        <html>
          <body>Hello</body>
        </html>
        """;
```

- Opens with `"""` and **must have a line terminator** before content begins. Writing `String x = """abc""";` on one line is not allowed.
- Multiline content sits between the opening and closing delimiters; ordinary double quotes `"` in JSON/HTML usually do not need escaping.
- The closing `"""` can be placed on its own line or right next to the last content character; that position affects indentation calculation and whether there is a trailing newline.
- The resulting value is still a normal `String`: you can call `equals`, `formatted`, `lines`, etc.
- Text blocks **do not automatically** interpolate variable names, parse JSON, or open SQL connections. They are solely string-representation syntax.

The example above has a value equivalent to:

```java
String html = "<html>\n"
        + "  <body>Hello</body>\n"
        + "</html>\n";
```

Here, the two spaces on the `<body>` line are preserved as **intentional indentation**, whereas the common source-code alignment indentation has been removed.

Example that is **intentionally invalid syntax**:

```java
// Does not compile: no newline after opening delimiter.
String invalid = """hello""";
```

`javac` may report `illegal text block open delimiter sequence, missing line terminator`. If you only have a short single line, writing `"hello"` is clearer.

## 3. First Addition: `\s` Preserves Intentional Spaces

### 3.1. `\s` Is a Single Space

```java
String s = "A\sB";
System.out.println(s.equals("A B")); // true
```

In Java 15+, `\s` means **a single SPACE**, Unicode code point U+0020, in both traditional `"..."` literals and text blocks. It does **not** represent all kinds of whitespace—not tab or LF.

### 3.2. Why Use `\s` at the End of a Line?

Text blocks automatically **strip trailing whitespace** (whitespace at the end of each line). This is a helpful design because trailing spaces are invisible and easily stripped by editors/formatters. However, if a protocol or data field requires an exact number of spaces, you must explicitly mark their presence.

```java
String padded = """
        red  \s
        green\s
        blue \s
        """;
```

Each line has **6 characters before `\n`**:

| Source content | Line Content in String Value | Character Count |
| --- | --- | --- |
| `red  \s` | `red` and 3 spaces | 6 |
| `green\s` | `green` and 1 space | 6 |
| `blue \s` | `blue` and 2 spaces | 6 |

Verification:

```java
System.out.println(
        java.util.Arrays.toString(
                padded.lines().mapToInt(String::length).toArray()
        )
); // [6, 6, 6]
```

**Mechanism:** the trailing-whitespace stripping step happens **before** escape translation. While trailing spaces are being stripped, `\s` is still source characters rather than an actual space, so it acts as a "fence" and **preserves** the spaces immediately preceding it. Only at the escape translation step does `\s` itself become an additional space.

If you write `red   ` with three trailing spaces without using an escape, the compiler may strip them; do not assume spaces after text in source code will be retained as intended.

### 3.3. `\s` in a Java String Differs from `\s` in a Regular Expression

This is an easy trap to fall into:

```java
java.util.regex.Pattern onlySpace =
        java.util.regex.Pattern.compile("\s+");

java.util.regex.Pattern anyWhitespace =
        java.util.regex.Pattern.compile("\\s+");
```

`"\s+"` is translated by the Java compiler into a string containing **a space + `+`**, so the regex matches only spaces. Conversely, `"\\s+"` passes the two characters `\` and `s` along with `+` to the regex engine, so the regular expression means **one or more whitespace characters according to regex rules**.

The same holds when building a regex with a text block: backslashes must still follow Java String rules; a text block is not a *raw string*.

## 4. Second Addition: `\` + Line Break Is Line Continuation

Place a `\` **immediately before a line terminator in source** to remove that newline from the final string:

```java
String joined = """
        left \
        right\
        """;
```

The exact value is `"left right"`, **containing no trailing `\n`**. You can verify:

```java
System.out.println(joined.equals("left right")); // true
System.out.println(joined.contains("\n"));       // false
```

The two `\` characters serve two purposes:
- The one after `left ` **joins** `left` and `right` into the same String line.
- The one after `right` removes the newline right before the closing delimiter, leaving no trailing `\n`.

**Spaces before `\` matter.** On the line `left \`, the space after `left` is preserved so the two words do not run together. If you write:

```java
String glued = """
        hello\
        world\
        """;
```

the value is `"helloworld"`. To get `"hello world"`, you must deliberately place a space before the first `\`.

### 4.1. Used to Hard-Wrap Long Source Lines

```java
String message = """
        Yêu cầu của bạn đang được xử lý và \
        sẽ được phản hồi sau khi hoàn tất.\
        """;
```

The String value remains **a single line**: `"Yêu cầu của bạn đang được xử lý và sẽ được phản hồi sau khi hoàn tất."`. You can wrap lines in source code for readability without accidentally introducing newlines into the message content.

### 4.2. Distinguishing `\n`, Literal Line Breaks, and Line Continuation

| In Text Block Source | Result in String | When to Use |
| --- | --- | --- |
| Normal line break | Produces `\n` after line terminator normalization | Multiline JSON, HTML, logs |
| `\n` (escape) | Inserts an actual LF during escape translation | When explicitly inserting a newline |
| `\` immediately before a literal line break | **Removes** the newline at that position | Long line in source but single line in String |
| `\\` (escape) | Produces a single backslash character `\` | Paths, regexes, or content needing a backslash |

**Do not place a space after `\`** when intending line continuation: the syntax requires `\` to be directly adjacent to the line terminator. A `\` followed by an ordinary space does not mean "line continuation".

**Different scope:** `\s` works in both traditional `"..."` strings and text blocks. However, traditional strings do not allow a real line terminator between two double quotes, so `\` + source line break **only applies practically in text blocks**.

## 5. The Final Line and Closing Delimiter Position

The snippet:

```java
String withFinalLine = """
        a
        b
        """;
```

has the value `"a\nb\n"` — with a trailing newline. Meanwhile:

```java
String noFinalLine = """
        a
        b\
        """;
```

has the value `"a\nb"` — **without** a trailing newline.

Another way to omit the trailing newline is to place the closing delimiter immediately after the content of the last line:

```java
String alsoNoFinalLine = """
        a
        b""";
```

However, the closing delimiter position can also change how **incidental indentation** is calculated. Using `\` at the end of the line keeps the closing delimiter on its own line, making layout clear and newline control explicit. When formatting requires character-by-character precision, test with `equals` or print a visible representation as shown in the complete program.

## 6. Three Processing Steps Explain Both Additions

According to the Java Language Specification, the compiler processes text block content in this order:

1. **Normalize line terminators:** CRLF/CR in source become LF (`\n`). The same text block produces consistent results across operating systems.
2. **Strip incidental whitespace:** removes common indentation and trailing whitespace; indentation detection is influenced by the content and the closing delimiter.
3. **Translate escape sequences:** processes `\s`, `\` + newline, `\n`, `\t`, `\\`, and other escapes.

```text
Text block in source
        |
        v
Normalize CR / CRLF -> LF
        |
        v
Remove incidental indentation / trailing whitespace
        |
        v
Translate escapes: \s -> SPACE; \<line terminator> -> nothing
        |
        v
java.lang.String
```

**Step 2 before step 3 is the key:** `\s` is not yet an actual space when trailing whitespace is stripped, and `\` + newline is only removed when escapes are translated. Do not assume that characters typed in source will always be kept space-for-space.

**Technical note on Unicode escapes:** in Java source code, forms like `\u0020` are processed very early when reading source, before the compiler parses text blocks. Therefore, `\u0020` is not a reliable way to preserve trailing spaces the way `\s` does. Clearer choices are `\s` or `\040` when you need to represent a space using an escape.

## 7. Standalone Java 17+ Example with Verified Output

Save under the exact filename **`TextBlockFinalDemo.java`**:

```java
import java.util.Arrays;

public class TextBlockFinalDemo {
    static String show(String s) {
        return s.replace(" ", "·").replace("\n", "|");
    }

    public static void main(String[] args) {
        String ordinary = """
                alpha
                  beta
                """;

        String joined = """
                left \
                right\
                """;

        String padded = """
                red  \s
                green\s
                blue \s
                """;

        String noFinalLine = """
                a
                b\
                """;
        String withFinalLine = """
                a
                b
                """;

        String inline = "A\sB";

        String json = """
                {
                  "name": "%s",
                  "active": true
                }
                """.formatted("Lan");

        String escapedSequence = "\\n".translateEscapes();
        String rawString = "    one\n      two".stripIndent();

        System.out.println("ordinary=" + show(ordinary));
        System.out.println("joined=" + show(joined));
        System.out.println("padded=" + show(padded));
        System.out.println("paddedLengths=" +
                Arrays.toString(padded.lines().mapToInt(String::length).toArray()));
        System.out.println("noFinalLine=" + show(noFinalLine));
        System.out.println("withFinalLine=" + show(withFinalLine));
        System.out.println("inline=" + show(inline));
        System.out.println("json=" + show(json));
        System.out.println("translateEscapes=" + show(escapedSequence));
        System.out.println("stripIndent=" + show(rawString));
    }
}
```

Run with JDK 17 or newer:

```bash
javac --release 17 TextBlockFinalDemo.java
java TextBlockFinalDemo
```

Verified compiler/runtime standard output:

```text
ordinary=alpha|··beta|
joined=left·right
padded=red···|green·|blue··|
paddedLengths=[6, 6, 6]
noFinalLine=a|b
withFinalLine=a|b|
inline=A·B
json={|··"name":·"Lan",|··"active":·true|}
translateEscapes=|
stripIndent=one|··two
```

**Display convention in `show`:** `·` represents a space, and `|` represents an LF character. Those symbols **do not appear** in the original String.

Explanation:

1. `ordinary`: common indentation is stripped, leaving the two spaces on the `beta` line and the trailing `\n`.
2. `joined`: line continuation joins both lines, keeps one space between the words, and drops the trailing newline.
3. `padded`: the `\s` escape preserves the intended number of trailing spaces on each line.
4. `paddedLengths`: all three lines are exactly 6 characters long before `\n`.
5. `noFinalLine` vs `withFinalLine`: differ only by the trailing `\n` character.
6. `inline`: `\s` is valid in traditional string literals.
7. `json`: JSON double quotes can be written directly; `formatted("Lan")` replaces `%s` with the supplied value.
8. `translateEscapes`: `"\\n"` has two characters, backslash and `n`; the method translates it to an actual LF.
9. `stripIndent`: the initial string has 4-space indentation, while the extra 2 spaces on the second line are retained.

### Related String APIs Still Supported

| API | Since | Purpose |
| --- | --- | --- |
| `String.formatted(Object...)` | Java 15 | Formats based on `String.format(this, ...)` |
| `String.stripIndent()` | Java 15 | Removes incidental indentation in multiline strings and normalizes line endings |
| `String.translateEscapes()` | Java 15 | Translates escape sequences in a runtime String value; does not translate source Unicode escapes |
| `String.lines()` | Java 11 | Returns a stream of lines for inspection/processing |

**Note on `stripIndent()`:** incidental indentation calculation also depends on the structure of the final line. `"    one\n      two".stripIndent()` yields `"one\n  two"`; another string with a trailing LF and a blank line may preserve different indentation. Test actual data if whitespace is part of the contract.

## 8. Current Uses and Safety Limits

### Multiline JSON

```java
String json = """
        {
          "id": 12,
          "status": "READY"
        }
        """;
```

Text blocks make source code easier to read, but **do not** automatically escape external data. If you must include user-supplied values, use a proper JSON serializer/encoder instead of ad-hoc string interpolation with `formatted`.

### Multiline SQL

```java
String sql = """
        SELECT id, title
        FROM books
        WHERE category = ?
        ORDER BY title
        """;
```

`sql` is a regular String. Use `PreparedStatement` and bind `?` parameters via JDBC; **do not** insert user input directly into SQL using `formatted` expecting text blocks to prevent SQL injection.

### Content Requiring Trailing Spaces

```java
String table = """
        ID  \s
        123 \s
        """;
```

The `\s` escape preserves trailing spaces. If the task requires complex width formatting, `String.format` or `formatted` is usually clearer than manual alignment with whitespace.

### Long Single-Line Message

```java
String status = """
        Hồ sơ đã được nhận và đang \
        chờ xử lý theo quy trình.\
        """;
```

The source lines are wrapped for readability; **the String value has only one line**. Leave a space before `\` to separate words when joined.

### No Automatic Variable Interpolation

```java
String name = "Lan";
String message = """
        Hello $name
        """;
```

Text blocks **do not** replace `$name` with the `name` variable. If you want to format:

```java
String message = """
        Hello %s
        """.formatted(name);
```

`formatted` is useful for ordinary strings, but does not replace JSON escaping, HTML escaping, or SQL prepared statements.

## 9. Common Mistakes

### 9.1. Forgetting the Line Break After the Opening Delimiter

```java
// INTENTIONALLY WRONG:
String invalid = """hello""";
```

Fix by writing `String valid = "hello";` for a single-line string, or move the content to the line after `"""`.

### 9.2. Assuming Text Blocks Preserve All Indentation and Trailing Spaces

```java
String text = """
        alpha
          beta
        """;
```

The value is `"alpha\n  beta\n"`, not a value containing all 8 alignment spaces from the source. Use `\s` when **trailing spaces** are needed, and adjust the closing delimiter position or use `indent` when controlling **leading spaces**.

### 9.3. Thinking `\s` Means Regex Whitespace

```java
// Regex matches ONLY space, NOT all whitespace:
java.util.regex.Pattern p1 = java.util.regex.Pattern.compile("\s+");

// Regex receives the \s escape of the regex engine:
java.util.regex.Pattern p2 = java.util.regex.Pattern.compile("\\s+");
```

This is a logic error, not necessarily a compilation error. `\s` in Java source is translated before the regex engine receives the string.

### 9.4. Using `\n` When the Goal Is No Newline

```java
String a = """
        hello\n
        world
        """;
```

`\n` **adds** an LF rather than removing a line break. Use `\` + a literal line break to join source lines:

```java
String b = """
        hello \
        world\
        """;
```

`b.equals("hello world")` is `true`.

### 9.5. Forgetting the Space When Joining Lines

```java
String s = """
        hello\
        world\
        """;
```

The value is `"helloworld"`, not `"hello world"`. Fix by writing `hello \` on the first line to preserve the word-separating space.

### 9.6. Having a Space Immediately After a Line-Ending Backslash

The line-continuation escape requires `\` **immediately before** the line terminator; inserting whitespace after `\` breaks the line-continuation intent and can cause an escape error. When precision matters, enable visible whitespace in your editor and write unit tests on `equals`/`length`.

### 9.7. Overlooking the Trailing Newline in Data

```java
String a = """
        ready
        """;
String b = """
        ready\
        """;
```

Both `a.equals("ready\n")` and `b.equals("ready")` are true. Snapshot tests or network payloads can fail solely because of this trailing newline.

### 9.8. Treating Text Blocks as Raw Strings or Safe JSON Templates

Text blocks still interpret Java escapes such as `\n`, `\t`, `\s`, `\\`. To keep literal backslashes in a string, write `\\` in Java source or use a dedicated tool to generate content. Text blocks do not automatically escape names or double quotes in input data, do not validate JSON, and do not prevent SQL injection.

## 10. Exercises and Answers

**Question 1:** What did Java 14 add to text blocks, and are those additions still valid in Java 17+?

**Answer:** The two escapes `\s` and `\` + line terminator; both were retained when text blocks became official in Java 15.

**Question 2:** How many spaces are between A and B in `"A\sB"`?

**Answer:** One SPACE U+0020. `\s` works in both traditional string literals and text blocks.

**Question 3:** Does the value of the snippet below have a trailing LF?

```java
String s = """
        x
        y\
        """;
```

**Answer:** No. `s.equals("x\ny")` is `true`.

**Question 4:** Why does `red  \s` keep three spaces after `red`?

**Answer:** The two spaces before `\s` are preserved during the trailing-whitespace stripping phase, and then `\s` is translated into the third space during the escape translation phase.

**Question 5:** To match tabs and newlines in a regex, should you choose `Pattern.compile("\s+")` or `Pattern.compile("\\s+")`?

**Answer:** `Pattern.compile("\\s+")` because the regex engine needs to receive `\s`, whereas `"\s"` in Java source becomes a single space.

**Question 6:** Why doesn't `String message = """...""";` automatically replace `$name` with the Java variable value?

**Answer:** A text block is a String literal and has no interpolation feature. `String.formatted` can format placeholders, but does not automatically guarantee escaping for structured data.

**Question 7:** Should a text block be used to concatenate user input directly into a SQL query?

**Answer:** No. Text blocks only make SQL easier to read in source; use `PreparedStatement` and parameter binding.

## 11. Project Checklist

- [ ] Use text blocks only where they genuinely improve readability for multiline text.
- [ ] Target **Java 15+**; Java 17+ needs no preview flags.
- [ ] To preserve trailing spaces: use `\s`.
- [ ] To join source lines into one data line: place `\` immediately before the literal newline.
- [ ] Put a space before `\` if two words must not stick together.
- [ ] Check whether a trailing newline is present or absent when the closing delimiter is on its own line.
- [ ] Remember the order: normalize CR/CRLF → strip incidental whitespace → translate escapes.
- [ ] Do not confuse Java `\s` with regex `\\s`, or Java `\n` with line continuation.
- [ ] Use `formatted` where appropriate, but do not treat it as JSON encoding or SQL parameterization.
- [ ] When exact spaces/newlines are required, use unit tests comparing strings and/or visualize hidden characters.

## Official Documentation Still Applicable

1. [Oracle — Java Language Changes (Java 14 / JEP 368 section)](https://docs.oracle.com/en/java/javase/17/language/java-language-changes-release.html): text blocks second preview and the two additional escapes.
2. [Oracle — Significant Changes in JDK 15](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-15.html): text blocks finalized in Java 15, no preview required.
3. [Oracle Java 17 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): using `\s`, line continuation, indentation, trailing newlines, and related `String` APIs.
4. [Java Language Specification, Java SE 25 — `3.10.6/`3.10.7](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): the 3-step text block rules and escape sequences.
5. [Oracle — Java SE 17 `String` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): `formatted`, `stripIndent`, `translateEscapes`.
