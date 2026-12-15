# Text Blocks Have the Same `String` Type as Regular Literals (Java 15+)

> **Goal:** understand that a Java text block (`""" ... """`) and a string literal (`"..."`) both produce values of type `java.lang.String`, sharing the same API, equality rules, interning mechanism, and places where they can be used in a program. The difference lies in **source syntax** and **the actual character-generation pipeline**, particularly line breaks, indentation, and escapes. Text blocks became an **official feature in Java 15** (JEP 378) and remain applicable in modern Java; examples use JDK 17+ and do not need Java 14's preview mode.

## 1. Concept: Two Ways to Write, One Data Type

In Java, a regular string uses a pair of double quotes `"..."`, whereas a **text block** uses triple double-quote delimiters `"""` to hold content that usually spans multiple lines. Despite the different syntax, **the resulting value is still a `java.lang.String` object**. Java has no separate runtime type named `TextBlock`.

```java
String ordinary = "Hello\nJava\n";
String block = """
        Hello
        Java
        """;

System.out.println(ordinary.equals(block)); // true
System.out.println(block.getClass() == String.class); // true
```

This is an illustrative snippet placed inside a method. Both variables hold the exact same **character sequence** `H e l l o LF J a v a LF` after the compiler processes the text block, so `equals()` returns `true`. The line break between lines is the `\n` (LF) character. A text block is not a `StringBuilder`, `char[]`, `List<String>`, template engine, or special data stream.

**Practical consequence:** everywhere an API expects a `String`, it can accept a text block—for example, method parameters, `return` values, `+` string concatenation, string constant declarations, `Map` keys, `Set` elements, JSON/XML/SQL content, or multiline text. A method taking `String` **does not know** whether the data came from a single-line literal, a text block, or a runtime computation.

## 2. Text Block Syntax and the Newline After the Opening Delimiter

The opening part of a text block consists of three `"""` characters, optionally whitespace, and **must end with a line break**. Content begins only on the following line. The closing part is also three `"""` characters, placed either on its own line or right at the end of a content line.

```java
String greeting = """
        Hello, Mai!
        Welcome.
        """;
```

This snippet is equivalent in content to:

```java
String greeting = "Hello, Mai!\nWelcome.\n";
```

The line break after the opening delimiter serves as syntactic separation and **does not automatically become a leading LF character in the string**. By contrast, when the closing delimiter is **on its own line**, the LF at the end of the final content line is normally kept. When the closing delimiter is **on the same line as the last character**, no extra LF is added after that character.

```java
String withFinalLf = """
        red
        blue
        """;                 // "red\nblue\n"

String withoutFinalLf = """
        red
        blue""";            // "red\nblue"
```

**Two common syntax errors:**

```java
// INTENTIONALLY WRONG: no newline immediately after opening delimiter.
String bad1 = """hello""";

// INTENTIONALLY WRONG: content begins right on the opening line.
String bad2 = """hello
    world
    """;
```

To represent a single line with a text block, a newline after the opening delimiter is still required—such as `String one = """` followed by `hello""";` on the next line. However, if a string has only one short line, a regular `"hello"` literal is usually clearer.

## 3. Same `String` API, Operators, and Parameter Types

There is no separate method set for text blocks. Their values can call the entire appropriate public API of `String`: `length()`, `substring()`, `contains()`, `replace()`, `equals()`, `hashCode()`, `lines()`, `strip()`, `isBlank()`, `formatted()`, `getBytes(...)`, etc.

```java
String message = """
        Hello
        Java
        """;

int numberOfChars = message.length();     // 11: 5 + LF + 4 + LF.
long lineCount = message.lines().count(); // 2.
String upper = message.toUpperCase(java.util.Locale.ROOT);
String firstLine = message.lines().findFirst().orElse(""); // "Hello".
```

Unlike `String.split("\n")`, `String.lines()` handles line endings per its API contract and is a direct way to process text line by line. Both literals and text blocks can call this API. `String.length()` measures **UTF-16 code units**, not necessarily user-perceived characters if supplementary Unicode characters outside the BMP are present; that rule applies identically to both ways of creating strings.

**Passing parameters / returning values:**

```java
static String firstLine(String text) {
    return text.lines().findFirst().orElse("");
}

// Called inside a method:
String head = firstLine("""
        red
        blue
        """); // "red".
```

The method `firstLine(String text)` takes `String`; no dedicated overload for text blocks is needed. Using a text block also does not depend on whether the argument is constructed at compile time or runtime.

**String concatenation:** `"prefix:" + block` and `block + "suffix"` are both valid. The expression type remains `String`; the plus sign has the same character-concatenation semantics as with regular literals. Thus text blocks can be combined with regular literals and string variables.

## 4. `equals()`, `hashCode()`, and Use as Keys

Two `String` objects are equal under `equals()` when they have **the same character sequence**, regardless of how they were written in source code. Therefore, text blocks and standard literals are interchangeable in `HashMap<String,V>` or `HashSet<String>` when the produced string values are identical.

```java
String a = "red\nblue\n";
String b = """
        red
        blue
        """;

System.out.println(a.equals(b));                   // true
System.out.println(a.hashCode() == b.hashCode()); // true
System.out.println(java.util.Map.of(b, 7).get(a)); // 7
```

`hashCode()` is the hash function of the `String` value per the `String` API contract—there is **no** separate hash function for text blocks. If `equals()` returns `true`, hashes must match. Conversely, matching hashes do not prove two strings are equal due to possible hash collisions. Do not use `hashCode()` as an ID or security checksum.

**Trap:** a text block that looks identical to a literal but has an extra `\n`, space, tab, or different Unicode character is **not equal**. For example, `"red\nblue"` differs from `"red\nblue\n"`. When lookups fail, inspect the actual characters (`length`, `endsWith("\n")`, code points, or visible newline markers) instead of guessing from editor alignment.

## 5. Both Literals Are Interned, Yet `==` Is Still Not How to Compare Strings

According to the Java Language Specification, values of **string literals** and **text blocks** are interned in the string pool. When two literals written in either style represent **the exact same value**, their references resolve to the same instance:

```java
String ordinary = "red\nblue\n";
String block = """
        red
        blue
        """;

System.out.println(ordinary == block);      // true for two literals with the same value.
System.out.println(ordinary.equals(block)); // true.
```

`==` returns `true` in this example because both expressions are interned literals—**not because `String` uses `==` to compare content**. For strings created or modified at runtime, references may differ even when characters match:

```java
String runtime = new String("red\nblue\n");
System.out.println(runtime.equals(block)); // true.
System.out.println(runtime == block);      // false: different runtime object.
```

**Practical rule:** compare content using `equals()` (or `Objects.equals()` when `null` is possible). Never build business checks around `==`, because data does not always come directly from literals; `intern()` is not a default solution for string comparison.

## 6. The Text Block Processing Pipeline Determines the Actual `String` Value

A text block is not a "raw" block of characters. The compiler processes it in order:

1. **Normalize line endings** inside the text block to LF (`\n`): CRLF and CR in source code are normalized.
2. **Strip incidental indentation whitespace** based on the common margin of lines and closing delimiter position, equivalent in effect to the `String.stripIndent()` process described by the JLS.
3. **Interpret escape sequences** last, equivalent to the `String.translateEscapes()` phase specified by the JLS.

These are rules for producing the characters of a `String`; they do not alter the data type. The resulting value can be passed to any `String` API as usual.

### 6.1. Indentation Is Removed When It Is Incidental

```java
String json = """
        {
          "name": "Mai",
          "active": true
        }
        """;
```

With the closing delimiter at the base margin of the content, Java strips the indentation used to align source code while preserving the relative two-space indentation of lines inside the object. Meaningful spaces deeper than the base margin are retained.

Placing the closing `"""` in a different position can change **how much indentation** is stripped and result in a different string. When data requires character-by-character precision (snapshots, digital signatures, canonical JSON, request bodies), verify the compiled string rather than relying solely on visual appearance in the editor.

### 6.2. Trailing Newlines and Line Continuation

```java
String a = """
        A
        B
        """;       // "A\nB\n"

String b = """
        A
        B""";      // "A\nB"

String joined = """
        A\
        B
        """;       // "AB\n": backslash right before line break joins two lines.
```

A backslash `\` **immediately before a line terminator** is *line continuation*; it removes that line break during escape interpretation. This is not an operation concatenating two `String` objects: the entire text block still represents a single `String` value.

### 6.3. Escapes Are Still Supported; Text Blocks Do Not Auto-Interpolate Variables

Both literals and text blocks support common escapes such as `\n`, `\t`, `\r`, `\"`, `\\`, `\s` (space), as well as line continuation in text blocks. Individual double quotes inside a text block usually **do not need** to be written as `\"`, though a `"""` sequence can terminate the text block and must be escaped appropriately when three consecutive quotes are needed.

```java
String withTrailingSpace = """
        A\s
        """; // "A \n": \s produces a space at line end after indentation stripping.

String plainQuotes = """
        {"name":"Mai"}
        """;
```

Writing `\s` or using other escapes is useful because the compiler normally strips trailing spaces from text block lines during indentation processing. `\s` is interpreted **after** that step, so it preserves the desired space. To include a literal `\` character in the string, you still must escape it just as in a regular literal.

**Text blocks do not automatically replace `${name}`, `{name}`, or `%s` with variable values.** To substitute data, use `String.formatted(...)`, `String.format(...)`, or a specialized tool depending on context. For example:

```java
String template = """
        Hello, %s!
        Role: %s
        """;
String message = template.formatted("Mai", "admin");
// message is a String containing "Hello, Mai!\nRole: admin\n".
```

`String.formatted(...)` has existed since Java 15 and uses `Formatter` formatting rules—it is **not** language-level interpolation inside text blocks. When constructing SQL, do not concatenate untrusted data directly into a text block or `.formatted` as a substitute for parameter binding: use `PreparedStatement` with bound parameters. For HTML/JSON, use a context-appropriate serializer/encoder when input data is involved.

## 7. Complete Java 17+ Program: Two `String` Syntaxes Behave Identically

Create the file **`TextBlockStringDemo.java`** below. The program checks type, equality, hash, literal interning, `String` APIs, newlines, line continuation, formatting, and `Map` keys.

```java
public class TextBlockStringDemo {
    static String firstLine(String text) {
        return text.lines().findFirst().orElse("");
    }

    public static void main(String[] args) {
        String literal = "red\nblue\n";
        String block = """
                red
                blue
                """;

        String noFinalNewline = """
                red
                blue""";

        String joined = """
                A\
                B
                """;

        String preservedSpace = """
                A\s
                """;

        String template = """
                Hello, %s!
                Role: %s
                """;

        String json = """
                {"name":"Mai","roles":["editor"]}
                """;

        System.out.println("class=" + block.getClass().getSimpleName());
        System.out.println("equals=" + literal.equals(block));
        System.out.println("sameHash=" + (literal.hashCode() == block.hashCode()));
        System.out.println("literalInterned=" + (literal == block));
        System.out.println("length=" + block.length());
        System.out.println("lines=" + block.lines().count());
        System.out.println("first=" + firstLine(block));
        System.out.println("endsLF=" + block.endsWith("\n"));
        System.out.println("noFinalLF=" + noFinalNewline.equals("red\nblue"));
        System.out.println("joined=" + joined.strip());
        System.out.println("preservedSpace=" + preservedSpace.endsWith(" \n"));
        System.out.println("formatted=" +
            template.formatted("Mai", "admin").replace("\n", "|"));
        System.out.println("json=" + json.strip());
        System.out.println("mapKey=" + java.util.Map.of(block, 7).get(literal));
    }
}
```

Compile and run with JDK 17+ (no `--enable-preview` required):

```bash
javac -encoding UTF-8 TextBlockStringDemo.java
java TextBlockStringDemo
```

**Exact stdout:**

```text
class=String
equals=true
sameHash=true
literalInterned=true
length=9
lines=2
first=red
endsLF=true
noFinalLF=true
joined=AB
preservedSpace=true
formatted=Hello, Mai!|Role: admin|
json={"name":"Mai","roles":["editor"]}
mapKey=7
```

**Output explanation:** `block` and `literal` both represent `"red\nblue\n"`, 9 UTF-16 units long, spanning 2 lines of text. The two literals are interned with the same value, so `==` also evaluates to true **in this specific case**, yet `==` should not be used to compare strings that may be constructed dynamically. Closing right after `blue` omits the trailing LF; `A\` joins lines before `B`; `A\s` preserves a space right before the LF; `formatted()` produces a new `String` with arguments substituted into `%s`; `Map` looks up `7` by key value.

## 8. Proper Use Cases for Text Blocks

| Scenario | Which Form to Choose? | Reason |
|---|---|---|
| Short single-line string such as error message or status code | Literal `"..."` | Less syntax, easier to scan |
| Multiline static JSON/XML/HTML | Text block | Avoids chained concatenations and escaping double quotes |
| Multiline **static** SQL query | Text block + `PreparedStatement` | Readable query layout; input data must still use parameter binding |
| Multiline paragraph or formatting template | Text block + `formatted()` / dedicated tool | Clear structure; data remains `String` |
| Content requiring exact CRLF or trailing whitespace | Consider explicit escapes / character tests | Text blocks normalize line endings and strip incidental whitespace |
| Strings received from APIs / user input | Standard `String`-producing APIs | Text block is source-code syntax only, not a runtime input processor |

In all cases, method signatures continue to accept `String` or general types like `CharSequence` as usual. Choose the syntax based on **readability and content fidelity**, not assumed performance: there is no language guarantee that text blocks always run faster than regular literals.

## 9. Common Misconceptions and Errors

### Misconception 1: Text blocks create a separate type

**Wrong:** writing an overload `process(TextBlock value)` or expecting a `TextBlock.class` to exist in standard Java. **Right:** use `process(String value)`; a text block is an expression of type `String`.

### Misconception 2: Two strings that look alike are always equal under `equals()`

```java
String literal = "a\nb";
String block = """
        a
        b
        """;
System.out.println(literal.equals(block)); // false: block has a trailing LF.
```

**Fix:** place the closing `"""` right after `b` if no trailing LF is desired, or write the literal with a trailing `\n`. Do not call `strip()`/`trim()` indiscriminately to hide differences when whitespace is meaningful data.

### Misconception 3: Writing content immediately after the opening delimiter

```java
String invalid = """one line"""; // Syntax ERROR.
```

**Fix:** a newline must follow the opening delimiter; use a regular literal if there is only one line.

### Misconception 4: Text blocks preserve CRLF or indentation verbatim from the source file

The compiler normalizes line endings to LF and strips incidental indentation; if a program needs byte-for-byte compatibility with another protocol, use proper escapes, encoding, and tests. `getBytes(StandardCharsets.UTF_8)` remains a `String` API call; text blocks do not produce byte arrays on their own.

### Misconception 5: Text blocks auto-interpolate variables

```java
String name = "Mai";
String text = """
        Hello, ${name}
        """;
// text literally contains ${name}; it does not insert the value of variable name.
```

**Fix:** use `%s` with `formatted(name)` or an explicit templating mechanism, along with escaping/binding when putting data into SQL/HTML/JSON.

### Misconception 6: `==` checks String content equality

`ordinary == block` may be `true` when both are interned literals, whereas strings created via `new String(...)`, file-reading APIs, `formatted(...)`, or transformations do not necessarily share the same reference. **Use `equals` for content equality.**

### Misconception 7: Thinking a text block must always contain multiple lines

The syntax requires a newline right after the opening delimiter, yet the resulting string **may have only one line or be empty** depending on the closing delimiter position. Therefore, choosing a text block is a matter of source convenience, not a line-count requirement on the `String` value.

## 10. Verification Checklist When Migrating Literals to Text Blocks

1. Is the migrated value still a `String` and still compatible with the parameter type of the called API?
2. Is an LF needed **at the end** of the string? Is the closing `"""` on its own line or on the last content line?
3. Did the number of leading/trailing spaces per line change after Java stripped incidental whitespace?
4. Are the line endings in the string LF (`\n`), or does the problem require a different CRLF (`\r\n`)?
5. If `\`, consecutive quotes, or `%s` appear, have escapes/formatting been verified accurately?
6. Has the **value** been compared against the legacy literal with `equals()` instead of only visual comparison or `==`?
7. If the data goes into a `HashMap`/`HashSet`, do the string characters match the reference key identically?
8. For dynamic data (SQL, HTML, JSON), are proper parameter binding, serializers, or escaping applied?
9. Are `length()`, `endsWith("\n")`, `lines()`, and special characters tested when character-by-character precision is required?
10. Is the code compiled with JDK 17+ or an appropriate official Java level (Java 15+), without using legacy preview flags?

## Official References

- Java Language Specification (SE 25), §3.10.5 *String Literals* and §3.10.6 *Text Blocks* — text blocks always have type `String`, LF/indentation/escape handling, and interning: https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6
- Oracle, *Programmer's Guide to Text Blocks* (syntax and usage guide, Java 15+): https://docs.oracle.com/en/java/javase/25/text-blocks/index.html
- Oracle, *Text Blocks* (Java SE 26): https://docs.oracle.com/en/java/javase/26/language/text-blocks.html
- OpenJDK, JEP 378 *Text Blocks* — finalized feature in Java 15: https://openjdk.org/jeps/378
- Java SE 17 API, `String` (`equals`, `hashCode`, `lines`, `formatted`): https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html
