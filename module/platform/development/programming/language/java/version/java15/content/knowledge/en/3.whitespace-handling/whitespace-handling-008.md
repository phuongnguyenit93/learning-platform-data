# Normalizing CR, LF, and CRLF in Java Text Blocks

## 1. Core Rule

A text block is a multi-line `String` literal using triple double quotes `"""`. This is official syntax since Java 15 and continues to be supported in modern Java versions. **Inside the source content of a text block, all CR, LF, and CRLF line terminators are normalized to a single LF (`\n`, U+000A)** at compile time.

Thanks to this, the same text block produces a consistent `String` value even when `.java` files use different line endings across Windows, Linux, macOS, or different editors. The rule applies only when processing *text block literals in source code*; Java does not automatically normalize every `String` read from files, networks, or databases.

## 2. How Do CR, LF, and CRLF Differ?

| Symbol | Name | Java escape representing the character | Unicode | Character count |
| --- | --- | --- | --- | --- |
| CR | Carriage Return | `\r` | U+000D | 1 |
| LF | Line Feed | `\n` | U+000A | 1 |
| CRLF | Carriage Return + Line Feed | `\r\n` | U+000D then U+000A | 2 |

CRLF consists of two characters, yet Java recognizes it as **one line terminator** in source code. Text block processing rule:

| Actual line terminator in source file | Result in `String` |
| --- | --- |
| CR | One LF (`\n`) |
| LF | One LF (`\n`) |
| CRLF | One LF (`\n`), not two LFs |

Example:

```java
String colors = """
        red
        green
        blue
        """;
```

Regardless of whether the Java file is saved with CR, LF, or CRLF, the value is equivalent to:

```java
String colors = "red\n" + "green\n" + "blue\n";
```

There is no leading newline at the start of the string even though a line break is mandatory after the opening `"""`. The newline after `blue` is kept because the closing delimiter sits on its own line immediately after the last content line.

## 3. Three Text Block Processing Steps per the Java Language Specification

The compile-time order for processing text block content is:

1. **Normalize line terminators:** CRLF → LF, CR → LF, LF unchanged.
2. **Strip incidental whitespace:** handle incidental white space as with `String.stripIndent()`, including common indentation and trailing line whitespace rules.
3. **Translate escape sequences:** process as with `String.translateEscapes()`, including `\r`, `\n`, `\t`, `\s`, and other valid escapes.

Crucially, **escapes are translated after the normalization step**. Line breaks created by pressing Enter in the text block undergo step 1; escapes like `\r` or `\n` in the source code become actual characters only in step 3.

Consequently, Java still allows creating CR and CRLF *intentionally* in a text block. This differs from preserving raw CR, LF, or CRLF characters from the source code file.

## 4. Runnable Example on Java 17+

Create the file `TextBlockLineEndingDemo.java`:

```java
public class TextBlockLineEndingDemo {
    public static void main(String[] args) {
        String onlyLf = """
                first
                second
                """;

        String escaped = """
                first\r
                second\r
                """;

        String built = onlyLf.replace("\n", "\r\n");

        System.out.println(onlyLf.equals("first\nsecond\n"));
        System.out.println(onlyLf.chars().filter(c -> c == '\r').count());
        System.out.println(onlyLf.chars().filter(c -> c == '\n').count());
        System.out.println(escaped.equals("first\r\nsecond\r\n"));
        System.out.println(built.equals(escaped));
        System.out.println(onlyLf.length());
        System.out.println(built.length());
    }
}
```

Compile and run:

```bash
javac TextBlockLineEndingDemo.java
java TextBlockLineEndingDemo
```

Exact output (verified with the JDK):

```text
true
0
2
true
true
13
15
```

**Explanation:**

- `onlyLf` equals `"first\nsecond\n"`: contains two LFs, no CRs.
- `escaped` equals `"first\r\nsecond\r\n"`. On each line, the `\r` escape sits right before a real source newline. After processing, those two characters form one CRLF pair.
- `built` also has exactly two CRLF pairs because each `\n` in `onlyLf` was replaced with `\r\n`.
- `"first\nsecond\n"` is 13 UTF-16 units long (5 + 1 + 6 + 1); the CRLF form is 15 units long (5 + 2 + 6 + 2).

The test still passes when an editor changes the `.java` file's line endings from LF to CRLF. For bare CR sources, an editor supporting CR mode can be used to verify the same rule.

## 5. Closing Delimiter Position and the Final Newline Character

Line-ending normalization determines only **which character type** is used; it does not arbitrarily add or delete a trailing newline. The closing delimiter's position determines whether there is a real line break before it:

```java
String withFinalLf = """
        hello
        """;
// Value: "hello\n"

String withoutFinalLf = """
        hello""";
// Value: "hello"
```

With a two-line text block:

```java
String twoLines = """
        A
        B""";
// Value: "A\nB"
```

The newline between `A` and `B` is normalized to LF; after `B` there is no newline because the closing delimiter is flush against the content. When moving the closing delimiter onto its own line, also check the incidental indentation rule because its indentation can alter leading whitespace in the result.

## 6. Intentionally Producing CR, LF, or CRLF

### 6.1. Use default LF when there is no other requirement

```java
String text = """
        apple
        banana
        """;
// "apple\nbanana\n"
```

This is the simplest way to obtain cross-platform consistency. Do not automatically convert to the operating system's newline if the target format or system already accepts LF.

### 6.2. When output strictly requires CRLF

If the current data **contains only LF**, you can convert all line terminators to CRLF:

```java
String crlfText = text.replace("\n", "\r\n");
```

`String.replace(CharSequence, CharSequence)` performs literal replacement; no regular expression is needed.

If the current platform's line separator is required, use:

```java
String nativeText = text.replace("\n", System.lineSeparator());
```

`System.lineSeparator()` depends on the runtime environment, so do not substitute it for `"\r\n"` when a protocol requires fixed CRLF across all operating systems.

### 6.3. Inserting CR or CRLF with escapes inside a text block

```java
String withCrLf = """
        alpha\r
        beta\r
        """;
// Value: "alpha\r\nbeta\r\n"

String withBareCr = """
        left\rright""";
// Value: "left\rright"
```

In `withCrLf`, the CR comes from the `\r` escape; LF is the actual newline after the content line. Both characters combine into CRLF and **are not normalized a second time**. In `withBareCr`, there is only a standalone CR between the two words.

If there is already an actual newline at the end of a line, adding a `\n` escape right before it produces **two consecutive LFs**, not one LF.

### 6.4. Strings read externally may mix multiple newline types

Normalizing text block content at compile time is not enough for data received from I/O. For an existing `String` at runtime, normalize all CRLF/CR line terminators to LF with a helper:

```java
static String normalizeToLf(String input) {
    return input.replace("\r\n", "\n")
                .replace("\r", "\n");
}
```

If the output must be entirely CRLF:

```java
String crlf = normalizeToLf(input).replace("\n", "\r\n");
```

CRLF must be handled **before** bare CR. If the input already contains CRLF, calling `input.replace("\n", "\r\n")` directly can produce malformed `\r\r\n` sequences.

## 7. Impact on File Writing and Display

- **Writing files:** `Files.writeString(path, text, StandardCharsets.UTF_8)` encodes `text` to write to the file; it does not automatically convert all LFs to CRLFs on Windows. If the target file requires CRLF, build the CRLF value before writing.
- **Printing to console:** `System.out.println(text)` appends its own line terminator, which can make readers think there is an extra newline in `text`. Do not treat console visuals as sole proof.
- **Data comparison:** `"A\nB"`, `"A\rB"`, and `"A\r\nB"` are three distinct `String` values even though many tools display them similarly.
- **Character counting:** `String.length()` counts UTF-16 code units; CRLF consists of two characters and is therefore one unit longer than LF at every line break.
- **Testing:** compare directly against an expected string, or count `'\r'` and `'\n'`.

Verification example without relying on console appearance:

```java
String value = """
        A
        B
        """;

if (!value.equals("A\nB\n")) {
    throw new AssertionError("Unexpected text block line endings");
}
if (value.indexOf('\r') >= 0) {
    throw new AssertionError("Unexpected carriage return");
}
```

If you want to *see* newlines as escapes, use:

```java
String visible = value.replace("\r", "\\r")
                      .replace("\n", "\\n");
System.out.println(visible);
```

The output is a single line showing the visible characters `A\nB\n` instead of actual line breaks.

## 8. Common Mistakes to Avoid

1. **"CRLF source produces a CRLF `String`."** False: real line breaks inside a text block are normalized to LF.
2. **"CRLF source produces two LFs."** False: one CRLF pair produces exactly one LF.
3. **"The `\r` escape is also normalized to LF."** False: escapes are decoded after the normalization step.
4. **"Every `String` in Java is normalized."** False: this behavior belongs to text block literal compilation; strings from files/networks must be handled separately.
5. **"A text block always has a trailing newline."** False: it depends on the closing delimiter and escapes.
6. **"Just use `replace("\n", "\r\n")` on any input."** False for strings that already contain CRLF; normalize all CRLF/CR to LF first.
7. **"`println` proves how many newlines exist in a string."** False because `println` adds its own trailing line break.

## 9. Summary and Application

When using text blocks, separate three questions: (1) what are the **actual line breaks in the Java file**; (2) after normalization, escapes, and closing delimiter placement, what characters does the **runtime `String`** contain; (3) does the output file, API, or protocol require LF, CRLF, or platform newlines? Test against actual string values whenever data must be character-exact.

**General rule:** CR / LF / CRLF *in text block source* → LF; `\r` and `\n` escapes apply afterward; convert to CRLF intentionally when output requires it.

## Official Reference Documentation

- [Java Language Specification, §3.10.6 — Text Blocks, Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): three transformation steps for text block content.
- [Oracle — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): line terminator normalization, escapes, and practical examples.

This is current knowledge based on official text block syntax from Java 15, applicable to Java 17+ and newer Java releases.