# Content Containing Double Quotes or Delimiters in Java Text Blocks

## 1. Text Blocks and Core Rules

A **text block** is a syntax for representing a multiline `String` in Java, useful when data contains many double quotes such as JSON, HTML, SQL, or source code to display. Compared to concatenating many regular string literals, a text block is usually easier to write and read:

```java
String json = """
    {
      "name": "An",
      "active": true
    }
    """;
```

The `"` characters surrounding `name`, `An`, and `active` are **ordinary content**, requiring no `\"`. A text block **still has type `String`**, creates no new data type, and does not automatically parse JSON.

A text block is bounded by:

- **Opening delimiter:** three consecutive double quotes `"""`, followed by a newline character (valid whitespace may precede the newline).
- **Closing delimiter:** three consecutive double quotes `"""`, placed either on its own line or immediately after the last content character.

**Key rule:** One or two consecutive `"` characters inside content normally need no escaping. If **three consecutive `"""`** are needed in content, at least one quote must be escaped to avoid being interpreted as the closing delimiter. Oracle's recommendation is to escape the **first quote** in each trio of double quotes.

**Version:** Text blocks were introduced as a preview feature in Java 13/14 and **standardized in Java 15** (JEP 378). This article applies only the rules currently valid in Java 17 and later, without needing old preview flags.

## 2. One or Two Double Quotes Inside Content

In a regular string, including a `"` requires escaping:

```java
String ordinary = "She said \"Hello\".";
```

In a text block, writing it directly is enough:

```java
String quoted = """
    She said "Hello".
    """;
```

The value of `quoted` contains `She said "Hello".` and a trailing newline character. A lone `"` within a line is not a closing delimiter of the text block.

Two adjacent quotes `""` do not close the block either:

```java
String html = """
    <input type="text" name="search" value="">
    <a href="https://example.com" title="Open">Link</a>
    """;
```

This is why text blocks are especially convenient when content includes HTML/XML attributes or JSON double quotes.

### Can You Still Write `\"`?

Yes. `\"` remains a valid Java escape sequence, though it is unnecessary in most text block cases:

```java
String plain = """
    She said "Hi".
    """;

String escaped = """
    She said \"Hi\".
    """;

boolean same = plain.equals(escaped); // true
```

Both values are equal. The `\"` escape translates into a single double-quote character in the resulting string; the backslash is not retained. Do not escape every `"` out of habit without reason, as doing so reduces the readability benefit of text blocks.

## 3. When Content Contains Exactly Three `"""`

Suppose you need a string containing the line:

```text
Triple: """
```

The snippet below is **invalid** because Java recognizes the three double quotes in content as an early closing delimiter:

```java
// DOES NOT compile: delimiter closes prematurely.
String broken = """
    Triple: """
    """;
```

Correct snippet:

```java
String triple = """
    Triple: \"""
    """;
```

The sequence `\"""` in **source code** has a backslash before the first double quote; `\"` produces an actual `"` at runtime, and the remaining two `"` characters also belong to the content. The final result **has exactly three `"""` characters, with no backslash before them**.

When data contains sequences of three or more double quotes, handle each sequence to avoid creating an unintended closing delimiter. The most readable approach is to escape the **first quote of each trio of double quotes**.

### A Text Block Inside Source Code Stored in a Text Block

An application can use a text block to generate a Java code snippet that itself contains another text block:

```java
String sourceCode = """
    String inner = \"""
        hello
        \""";
    """;
```

In the **outer** source code, the `\"""` sequences are escaped content. Inside `sourceCode` at runtime, they become the `"""` delimiters opening and closing the **inner text block in the generated code**. Only the final unescaped `"""` closes the outer text block.

Distinguish between **characters desired in the output** and **characters used to write Java syntax in source**. This is a common source of errors when embedding code, formatted text, or technical documentation.

## 4. Opening and Closing Delimiter Placement Also Matters

### 4.1. A Newline Must Follow the Opening Delimiter

Wrong:

```java
String invalid = """Hello"""; // Compilation error
```

Right:

```java
String valid = """
    Hello
    """;
```

Content cannot be placed immediately after the opening delimiter on the same line as in a simple string literal. The opening `"""` requires moving to the next line.

### 4.2. Closing Delimiter on Its Own Line and the Trailing `\n`

```java
String withNewline = """
    done
    """;
```

The value is `"done\n"`. The newline after `done` is kept at the end of the string.

### 4.3. Closing Delimiter on the Same Line as the Final Content

```java
String withoutNewline = """
    done""";
```

The value is `"done"`. Both expressions are valid, yet they **do not produce equal strings** because they differ in the trailing newline. Be explicit about this when generating data for exact comparisons, signing content, or sending to an API.

If a content line ends with a double quote and the closing delimiter is placed right after it, the run of double quotes can become long and hard to read. To keep code maintainable, consider putting the closing delimiter on its own line or escaping a content quote appropriately.

### 4.4. Indentation Is Normalized

```java
String lines = """
    first
    second
    """;
```

The value is equivalent to `"first\nsecond\n"`. Common spaces used to indent source code are not preserved by default. Position—especially the **indentation of the closing delimiter**—participates in determining how much incidental whitespace is stripped.

Java processes text blocks in order: **normalize line endings to LF → strip incidental whitespace → interpret escape sequences**. When testing whitespace-sensitive data, use `String.equals` or compare exact length and characters rather than inferring solely from visual appearance in the editor.

## 5. Text Blocks Are Not Raw Strings: Escapes Still Take Effect

Text blocks allow writing many `"` directly, yet still interpret Java escapes:

| Symbol in Source | Meaning at Runtime |
| --- | --- |
| `"`, `""` | One or two double quotes as content |
| `\"` | One double quote |
| Two consecutive backslashes | One backslash |
| `\n` | One newline character |
| `\t` | One tab character |
| `\s` | One space, useful when preserving trailing whitespace |
| Backslash immediately before line terminator | Joins source lines without including that line terminator in the result |

In particular, text blocks **do not keep every backslash verbatim**. For example, a Windows path:

```java
String path = """
    C:\\data\\report.txt
    """;
```

The `path` value is the line `C:\data\report.txt`, followed by a trailing `\n`. Each pair of backslashes in source produces one backslash in the result. Writing `C:\temp\new` directly is dangerous because `\t` or `\n` will be processed as escapes.

### Escapes Across Multiple Nested Languages

Text blocks process only **Java escapes**. If the final content is JSON whose string value contains double quotes in the middle, **JSON** itself also requires escaping. For example, to produce valid JSON data:

```json
{"message":"Say \"Hi\" now"}
```

The Java code can be written as:

```java
String json = """
    {"message":"Say \\\"Hi\\\" now"}
    """;
```

In the Java source, `\\\"` is interpreted so that the resulting string contains a backslash before the double quote, matching JSON's escape rules. Conversely, if you write only `\"` in Java source, the backslash is consumed by Java and will not appear in the JSON data.

Remember the **two layers of processing**: first Java constructs the `String`; then the JSON/SQL/regex parser interprets its content. Text blocks do not guarantee valid JSON, do not prevent SQL injection, and do not replace a proper serialization/escaping library. For SQL statements taking user data, use `PreparedStatement` and parameter binding instead of direct string concatenation.

## 6. Java 17+ Program with Verified Output

Save the complete program as **`TextBlockDelimiterDemo.java`**:

```java
public class TextBlockDelimiterDemo {
    public static void main(String[] args) {
        String single = """
            She said "Hi".
            """;
        String doubleQuotes = """
            Two quotes: "".
            """;
        String triple = """
            Triple: \"""
            """;
        String escaped = """
            She said \"Hi\".
            """;
        String json = """
            {"message":"Hi","count":2}
            """;
        String path = """
            C:\\data\\report.txt
            """;
        String embedded = """
            String inner = \"""
                hello
                \""";
            """;
        String noFinalNewline = """
            done""";
        String withFinalNewline = """
            done
            """;

        System.out.println("single=" +
                single.equals("She said \"Hi\".\n"));
        System.out.println("double=" +
                doubleQuotes.equals("Two quotes: \"\".\n"));
        System.out.println("triple=" +
                triple.equals("Triple: \"\"\"\n"));
        System.out.println("escapedSame=" + escaped.equals(single));
        System.out.println("json=" +
                json.equals("{\"message\":\"Hi\",\"count\":2}\n"));
        System.out.println("path=" +
                path.equals("C:\\data\\report.txt\n"));
        System.out.println("nested=" +
                (embedded.contains("String inner = \"\"\"")
                 && embedded.contains("\"\"\";")));
        System.out.println("noFinalNewline=" +
                noFinalNewline.equals("done"));
        System.out.println("withFinalNewline=" +
                withFinalNewline.equals("done\n"));
    }
}
```

Use JDK 17 or higher and compile against the Java 17 language standard:

```bash
javac --release 17 TextBlockDelimiterDemo.java
java TextBlockDelimiterDemo
```

**Exact output:**

```text
single=true
double=true
triple=true
escapedSame=true
json=true
path=true
nested=true
noFinalNewline=true
withFinalNewline=true
```

Meaning of each check:

1. `single` shows a single `"` needs no escape.
2. `double` shows `""` remains normal content.
3. `triple` confirms escaping the first quote of `"""` preserves all three quotes in the string.
4. `escapedSame` confirms `\"` and a direct `"` can produce the same value.
5. `json` confirms individual JSON double quotes need no escaping in text block source.
6. `path` confirms Java's backslash rule.
7. `nested` confirms text block delimiters inside an **embedded code snippet** do not close the outer block.
8. The last two lines verify the difference between closing on its own line and closing immediately after the content.

The example is verified using a JDK supporting `--release 17`; all nine checks print `true`. Using `equals` verifies the trailing newline as well, which is hard to spot by just printing the string with `println`.

## 7. Common Mistakes and How to Avoid Them

| Mistake or Misconception | Consequence | Fix |
| --- | --- | --- |
| Escaping every `"` in a text block | Cluttered and less readable code | Write single `"` and paired `""` directly |
| Writing `"""` directly when intended as content | Delimiter may close early | Escape the first quote with `\"""` |
| Writing `String s = """abc""";` | Syntax error due to missing newline after opening delimiter | Start content on the next line |
| Closing a text block on its own line while expecting no trailing `\n` | Result differs from expected string | Close right after the last content when needed |
| Thinking all source whitespace is preserved | Indentation gets stripped | Check closing delimiter position and test the string |
| Thinking text blocks are raw strings | Escapes `\n`, `\t`, backslash are still interpreted | Distinguish source characters from resulting characters |
| Writing `C:\temp\new` directly | `\t`, `\n` can corrupt the data | Escape backslashes in source |
| JSON needs `\"` but Java source only writes `\"` | Java consumes the backslash | Preserve the backslash using `\\\"` |
| Embedding code containing `"""` without escaping inner delimiters | Outer text block closes at the wrong place | Escape the first quote of each embedded delimiter |
| Believing text blocks guarantee valid JSON/SQL | Parse or security errors | Use a parser/serializer and bind parameters |

## 8. Exercises and Answers

**Question 1.** Does a text block containing `<p title="Hi">Hello</p>` need to escape `"`?  
**Answer:** No. They do not form three consecutive double quotes.

**Question 2.** To make the result contain exactly three `"""`, how should you write it in a content line?  
**Answer:** A clear way is `\"""`, escaping the first quote.

**Question 3.** Is `String s = """abc""";` valid?  
**Answer:** No, because a newline character is missing after the opening delimiter.

**Question 4.** How does placing the closing delimiter on its own line after `abc` differ from closing immediately after `abc`?  
**Answer:** Its own line produces `"abc\n"`; closing flush with content produces `"abc"`, assuming standard indentation.

**Question 5.** Does using `\"` keep a backslash at runtime?  
**Answer:** No. It produces `"`; to keep a backslash, add another escape in Java source.

**Question 6.** Why does JSON containing `\"` in a value need special handling?  
**Answer:** Because that is a **JSON** escape, not only a Java escape. Both the backslash and the double quote characters must be produced in the resulting string.

**Question 7.** Should text blocks be used to concatenate user input directly into SQL?  
**Answer:** No. Text blocks do not prevent injection; use parameterized statements and appropriate APIs.

## 9. Summary and Official References

- **One or two double quotes** can usually appear directly inside a text block.
- **Three `"""` quotes** belonging to content must escape at least one quote, preferably the first: `\"""`.
- **The opening delimiter must have a newline**; the closing delimiter's position affects the trailing `\n` and indentation calculation.
- **Text blocks still interpret Java escape sequences**; embedded JSON/SQL/regex data may have additional rules of its own.
- These rules **have been stable since Java 15 and remain in effect** in Java 17+.

Official documentation:
- [Oracle Java 17 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): delimiters, escaping triple double quotes, indentation, and G8 guidelines.
- [JLS Java SE 17 `3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.6): delimiter syntax, escapes, and whitespace handling.
- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): feature standardized in Java 15.
