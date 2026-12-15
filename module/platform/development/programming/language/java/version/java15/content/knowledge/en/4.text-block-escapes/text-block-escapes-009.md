# Nesting Java Code with Text Blocks Inside Another Text Block (Java 15+)

## 1. Understanding the "Nesting" Requirement Properly

A **text block** is a way of writing a multiline `String` using `"""` delimiters, standardized as an official feature in **Java 15** and still used in modern Java. When you want to write **a Java code snippet containing a text block** inside **another text block**, you are usually doing **code generation**, writing documentation examples, building templates, or creating test fixtures.

Distinguish three layers:

1. **Outer Java code:** the program currently compiling, which contains a text block named `generated`.
2. **The `generated` string at runtime:** holds **Java source code text**, including the `"""` delimiters of the inner text block.
3. **Generated Java code:** once that string is saved to a `.java` file and compiled, the inner text block is parsed by Java as source syntax; when run, it produces a separate `String`.

Therefore, this is **not** direct nesting of two live string literals at the same time. At the outer layer, the inner text is merely **characters of a string**. It only becomes real Java code when compiled separately.

**Target outcome:** produce proper `"""` delimiters in the generated code; preserve backslashes (`\`), newlines, and indentation; and be able to save, compile, and run the generated code.

## 2. Main Issue: Triple Double Quotes Colliding with the Outer Delimiter

Suppose you want to generate the following Java snippet:

```java
String message = """
        Hello from inner text block
        """;
System.out.print(message);
```

If you paste both `"""` sequences verbatim into the content of the **outer text block**, Java may treat them as the **closing delimiter of the outer text block**, turning subsequent lines into invalid tokens. That results in a compile error in the generator program.

The proper solution per the Java specification is to **escape the first double quote** of each triple-quote delimiter that needs to appear in the content:

| In the source of the **outer text block** | String produced at runtime |
| --- | --- |
| `\"""` | `"""` |
| `String message = \"""` | `String message = """` |
| `\""";` | `""";` |

In `\"""`, the `\` applies to the **first double quote**; the next two quotes are kept as-is. When Java translates escapes, the four source characters `\` and three `"` become **three `"` characters in the resulting string**. This notation is shorter and clearer than escaping every quote in the triple.

**Escape only the quote sequences that form delimiters:** standalone double quotes inside a text block, such as `String name = "Mai";`, usually **do not need** escaping. In Java text blocks, isolated `"` characters are permitted directly.

Conceptual example (an **illustrative snippet only**, not a standalone program):

```java
String source = """
        String message = \"""
                Hello from inner text block
                \""";
        System.out.print(message);
        """;
```

The value of `source` **after the outer program compiles** is the exact Java snippet from the start of this section, with real `"""` delimiters and no remaining `\` before the inner delimiters.

## 3. Complete Example: Outer Program Generating a Java File with a Text Block

Create the file **`NestedTextBlockDemo.java`** with the following content. The program uses standard `java.nio.file` APIs, needs no external libraries, and is compatible with Java 15 and later:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class NestedTextBlockDemo {
    public static void main(String[] args) throws IOException {
        String generated = """
                public class GeneratedSnippet {
                    public static void main(String[] args) {
                        String text = \"""
                                Xin chao tu text block ben trong!
                                \""";
                        System.out.print(text);
                    }
                }
                """;

        Path target = Path.of("GeneratedSnippet.java");
        Files.writeString(target, generated, StandardCharsets.UTF_8);

        System.out.println("Created: " + target.getFileName());
        System.out.println("Has triple quotes: "
                + generated.contains("String text = \"\"\""));
        System.out.println("Has unwanted slash: "
                + generated.contains("\\\"\"\""));
    }
}
```

Key observations:

- `generated` is **one** valid text block in `NestedTextBlockDemo`.
- The two `\"""` occurrences in the **content** become the opening and closing delimiters of the text block in `GeneratedSnippet.java`. They do not close the outer text block.
- `Files.writeString` writes the **string content after Java escape processing**, not the raw `\` used to escape delimiters in the outer source. UTF-8 is specified explicitly for deterministic file output.
- `System.out.print` is used in the generated code because `text` already ends with a newline; using `println` would print an extra newline.
- The two `contains` checks verify that the generated source contains `"""` and **no longer** has a stray `\` right before the triple quotes.

In the directory containing the file, use a JDK whose `javac` supports `--release 15` (for example, a current supported LTS JDK) to compile and run:

```bash
javac --release 15 -encoding UTF-8 NestedTextBlockDemo.java
java -cp . NestedTextBlockDemo
```

**Exact stdout of the outer program:**

```text
Created: GeneratedSnippet.java
Has triple quotes: true
Has unwanted slash: false
```

After running, the program creates **`GeneratedSnippet.java`** with the exact contents below (this is **generated output**, so you do not need to type it manually):

```java
public class GeneratedSnippet {
    public static void main(String[] args) {
        String text = """
                Xin chao tu text block ben trong!
                """;
        System.out.print(text);
    }
}
```

Next, compile and run the **newly generated file**:

```bash
javac --release 15 -encoding UTF-8 GeneratedSnippet.java
java -cp . GeneratedSnippet
```

**Exact stdout of the inner program:**

```text
Xin chao tu text block ben trong!
```

The text block `text` in the generated program holds `"Xin chao tu text block ben trong!\n"`, so stdout has one LF character right after `!`. No `--enable-preview` is required: text blocks have been a **standard feature since Java 15**.

If you use a newer JDK to compile a Java 15 example, `--release 15` constrains syntax, Java SE APIs, and bytecode to Java 15. This lesson does not require installing or deploying an end-of-life Java 15 runtime; the classes can run on a suitable modern JVM.

## 4. Why Can Indentation Change When "Nesting" Two Text Blocks?

A Java text block is not a byte-for-byte copy of what appears in an editor. The compiler processes it in sequence:

1. Normalize line terminators to **LF**.
2. Strip **incidental indentation**, i.e., leading whitespace Java determines comes from source formatting, based on the content lines and closing delimiter placement.
3. Finally decode escapes such as `\"`, `\\`, `\n`, `\s`, and `\t`.

In the earlier example, **indentation stripping of the outer text block** runs first, producing a file with Java lines indented by 0, 4, 8, and 16 spaces. When **compiling the generated file**, the compiler performs indentation stripping **independently** on the inner text block. After both passes, the final value is the message line with no leftover indentation.

### Effect of the Closing Delimiter

Changing the indentation of the **closing** `"""` can alter how many spaces Java strips. The following is a standalone illustrative Java snippet:

```java
String a = """
        one
        two
        """;

String b = """
        one
        two
    """;
```

`a` holds `"one\ntwo\n"`. `b` holds `"    one\n    two\n"` because `b`'s closing delimiter is shifted **4 spaces** to the left of the content. If that string is **generated source code**, four extra spaces can make the code harder to read or affect data inside the inner text block.

**Practice:** align the closing delimiter with the intended indentation; keep all lines of a text block using the same indentation character (typically spaces). **One tab does not equal four spaces** in Java's incidental-indentation algorithm; mixing tabs and spaces can make the result differ from how it looks in an IDE.

### Last Line and Newlines

If the closing delimiter is on its own line, the text block normally has a **trailing LF**. If the closing delimiter sits immediately after the last content character, no trailing LF is added automatically. You can deliberately use a `\` line-continuation escape right before a line break to suppress a newline when appropriate, though for generated Java files it is usually easier to inspect when the file ends with a newline.

Relying solely on code **syntax highlighting or visual appearance** in an editor is not enough. Print `generated` or open the written file to inspect the exact source code that will be compiled.

## 5. Watch Out for Two Escape Layers: Quotes, Backslashes, and Newlines

When outer source generates inner source, a character may go through **two escape-processing passes**, one at each compilation. Determine what you want at each layer:

| Desired in generated Java code | Write in the **outer** text block | Reason |
| --- | --- | --- |
| Text block delimiter: `"""` | `\"""` | Prevents triple quotes from prematurely closing the outer text block |
| A literal in source: `"Hi"` | `"Hi"` | Standalone double quotes do not need escaping in a text block |
| Source newline escape: `\n` (two chars `\` and `n`) | `\\n` | The first `\` escapes the second, leaving `\n` for the inner compiler |
| Source tab escape: `\t` (two chars `\` and `t`) | `\\t` | Preserves the escape required in the generated file |
| Literal backslash in source: `\\` | `\\\\` | Each escape pass turns `\\` into one backslash |
| Percent sign `%` in source | `%` | Text blocks do not auto-format/interpolate; use `%%` only if actually passing the template to `formatted`/`format` |

Short illustration of multi-layer escaping (this Java snippet is **not yet a standalone program**):

```java
String source = """
        String value = "A\\nB";
        """;
```

`source` holds **one line of Java code**, where `"A\nB"` is six source characters: `"`, `A`, `\`, `n`, `B`, `"`. When saved to a valid Java file and compiled, the inner program's `String value` will contain a **real newline between A and B**. If the outer text block used `"A\nB"`, Java would turn `\n` into an LF character **too early**, likely breaking the generated Java line.

Likewise, if a generated text block needs to hold **literal backslash** characters, count every required escape layer. Use `String.contains(...)`, string length, or write the source to a file to verify.

**Do not use Unicode escapes like `\u0022` to "dodge" delimiters.** Java Unicode escapes are processed very early at the source level and easily introduce subtle bugs; `\"""` is the specification-backed and Oracle-recommended way to embed triple quotes.

## 6. Common Mistakes and Fixes

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `javac` reports an unclosed text block or unexpected tokens on the nested code line | Wrote `"""` verbatim, closing the **outer** text block | Change each nested delimiter to `\"""` in the outer source |
| Generated file still has `\` before `"""` | Escaped too many times, e.g. `\\\"""` | Count escape layers; verify the output file has exactly three quotes |
| Generated file fails to compile even though outer program succeeds | A valid `String` does not guarantee **its contents** are valid Java source | Save the file matching the `public class` name and run `javac` separately on generated code |
| Inner text block produces leading spaces | Indentation or closing delimiter does not match expected layout | Inspect the raw generated file; fix indentation and avoid mixing tabs/spaces |
| `\n` turns into a newline too early | Escaped only one layer when the second compiler needed the escape | In the outer text block write `\\n` so the generated file contains `\n` |
| Generated string has an unwanted trailing newline | Closing delimiter placed on its own line | Adjust delimiter or line-continuation placement; check `length` and `endsWith("\n")` |
| Generated code embeds user values that break quotes or source structure | Interpolated raw data into Java source without escaping/validation | Use proper Java literal representation and validate input; for untrusted data, avoid compiling/running arbitrary generated code |
| Compiler rejects `--release 15` | JDK compiler does not support that source level | Check `javac -version` and `javac --help`; use a suitable JDK compiler |

Note: you can write `\"\"\"` to escape **every** quote in the triple, though that makes the code harder to read. Oracle recommends escaping only the **first quote** of each triple double-quote sequence, i.e., `\"""`. If code contains **more than three consecutive quotes**, analyze the entire quote run so you do not accidentally create another delimiter.

## 7. Which Approach Scales as a Project Grows?

**Only a few embedded Java snippets, such as docs or tests:** use an outer text block with `\"""` for nested delimiters and `\\` for backslashes to preserve; keep indentation consistent and add tests checking generated file contents.

**Large Java templates with many text blocks or multiple nesting levels:** consider storing template code directly in separate `.java` or `.txt` resource files and reading them with `Files.readString(path, StandardCharsets.UTF_8)`. The template file then contains natural `"""` without multiplying escape layers in generator code. You can use a project-managed template engine if data interpolation is genuinely needed, but avoid adding a dependency solely to dodge triple quotes.

**Structured code generation:** when generating many classes, methods, or expressions from data, consider a structured Java source generation library (if it fits project maintainability) rather than complex string concatenation. Ensure generated code compiles and untrusted input cannot become executable code arbitrarily.

**Minimum testing:** run the generator; compare the output file with expected contents; compile the output file; run it and assert stdout or return values. The outer compiler accepting a text block **does not validate** the Java source inside that string.

## 8. Pre-Completion Checklist

1. Outer text block opens with `"""` followed by a newline and closes at the proper indentation.
2. **Every** `"""` delimiter intended to appear in generated code is written as `\"""` in the outer source.
3. Intentional `\` characters in generated code are escaped for the proper number of layers; check `\n`, `\t`, and paths in particular.
4. Actual output has no leftover `\` before `"""`.
5. Generated `.java` file name matches its `public class`, with consistent encoding and valid indentation.
6. Compile **both the generator and the generated program** on an appropriate Java version; run the generated program to verify stdout.
7. Rely only on **text blocks standardized since Java 15**, without preview flags, removed APIs, or an unsupported Java 15 runtime.

## Official Documentation

- Java Language Specification, `3.10.6 Text Blocks`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6
- Oracle, *Programmer's Guide to Text Blocks*, sections **Embedded Triple Quotes**, **Translation of Escape Sequences**, and guideline G8: https://docs.oracle.com/en/java/javase/25/text-blocks/index.html
- Oracle, *Text Blocks* in modern Java documentation: https://docs.oracle.com/en/java/javase/25/language/text-blocks.html

These principles apply to Java 15 and modern Java. For real-world environments, use a vendor-supported JDK/JVM and set `--release` appropriately when targeting Java 15 compatibility.
