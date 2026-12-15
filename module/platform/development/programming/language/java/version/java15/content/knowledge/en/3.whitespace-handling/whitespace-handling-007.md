# Preserving Relative Indentation of HTML, JSON, or Source Code with Java Text Blocks

> **Context:** Java 15 standardized **text blocks** (JEP 378). This feature remains supported in modern Java versions, including Java 17+. This lesson focuses on how to preserve *meaningful* whitespace inside HTML, JSON, and source code embedded in a `String`.

## 1. The Problem: Java Code Indentation Differs from Content Indentation

When embedding HTML, JSON, or a source code snippet inside Java, two kinds of indentation usually exist:

1. **Indentation of the `.java` file:** helps developers read `class` structures, methods, `if` blocks, and variable locations.
2. **Indentation inside the string:** represents parent–child relationships of HTML tags, JSON properties, or embedded statement blocks.

Example of hierarchical HTML:

~~~html
<section>
  <h2>Java 15</h2>
  <p>Hello</p>
</section>
~~~

We want to keep **two spaces** before `<h2>` and `<p>` relative to `<section>`. However, when placing the HTML inside a Java method, every HTML line may need eight or more extra spaces to remain readable in the source file. If those eight spaces also entered the string, the printed output would be unnecessarily shifted.

**Text blocks** solve this by automatically stripping **incidental indentation** (indentation tied to where the string sits in the Java file), while preserving **relative indentation** (the indentation offset between content lines).

### Text blocks are not syntax purely for formatting

`"""` produces an ordinary `String` value. It does not parse HTML, JSON, or Java; those formats remain plain character content. The Java 15 feature is the **literal representation** and the literal's whitespace transformation rules.

## 2. Text Block Syntax and Actual Resulting Value

Syntax:

~~~java
String html = """
        <section>
          <h2>Java 15</h2>
        </section>
        """;
~~~

This is a **code snippet inside a method**, not a standalone Java program.

Rules:

- Begins with three double quotes `"""` and **must** have a line break after the opening delimiter; you cannot write the entire text block on one line.
- Content can include ordinary double quotes `"` (very convenient for HTML attributes and JSON) without escaping each quote.
- The closing `"""` can sit on its own line or right after the last character of content. That position affects the result.
- A text block produces a `String`, not a new data type.
- The compiler **normalizes line breaks to LF** (`\n`), strips incidental whitespace, and only afterward processes escape sequences.

With the closing delimiter on its own line as above, the resulting string is:

~~~text
<section>
  <h2>Java 15</h2>
</section>
~~~

The result still has **one `\n` character at the end of the string**. The code fence only shows the visible text; you can verify with the expression:

~~~java
boolean exact = html.equals("<section>\n  <h2>Java 15</h2>\n</section>\n");
~~~

The value of `exact` is `true`.

If you place the closing delimiter on the last line:

~~~java
String withoutFinalNewline = """
        <section>
          <h2>Java 15</h2>
        </section>""";
~~~

then the value ends right after `</section>`, **with no trailing `\n`**. This is an intentional choice when the output format requires an exact match.

## 3. Incidental Indentation Stripping Mechanism: Why Does "Relative" Remain?

Consider the string:

~~~java
String html = """
            <ul>
              <li>A</li>
              <li>B</li>
            </ul>
            """;
~~~

In this example, the `<ul>` and `</ul>` lines have the same source margin. The two `<li>` lines are indented **two extra spaces**.

To visualize clearly, **`·` = one space in the source file**, used only for diagrams (not valid Java code):

~~~text
············<ul>
············  <li>A</li>
············  <li>B</li>
············</ul>
············"""
~~~

**Resulting `String`:**

~~~html
<ul>
  <li>A</li>
  <li>B</li>
</ul>
~~~

Explanation:

1. The compiler normalizes line terminators.
2. It determines the common margin to remove from **non-blank content lines** and the closing `"""` line position when the closing delimiter is on its own line. Empty content lines do not pull the common margin down to 0.
3. It strips the number of leading whitespace characters corresponding to the common margin; **indentation deeper than that level remains**.
4. It strips meaningless trailing whitespace at line ends and then processes escape sequences.

In the diagram, the common margin is **12 spaces**. After stripping, the `<ul>` line has 0 left; each `<li>` line has 2 left; the `</ul>` line has 0 left.

Conceptually:

~~~text
Remaining indentation = content line indentation - stripped incidental margin

<ul>       : 12 - 12 = 0
  <li>A>   : 14 - 12 = 2
  <li>B>   : 14 - 12 = 2
</ul>      : 12 - 12 = 0
~~~

The numbers here are **the space counts in the example**, not "visual column counts" if tabs were used. Actual stripping depends on whitespace characters in the source.

**Key takeaway:** when moving an entire text block deeper inside an `if` block or method, if you shift both the content lines **and the closing delimiter** right by the same amount, the resulting string usually stays unchanged. That is the exact benefit of preserving *relative indentation*.

## 4. Practice with HTML

HTML typically has nested structure. Using a text block preserves parent–child structure without concatenating line by line with `+`.

~~~java
String html = """
        <main>
          <article>
            <h1>Introduction</h1>
            <p>Text blocks in Java</p>
          </article>
        </main>
        """;
~~~

Structured content:

~~~html
<main>
  <article>
    <h1>Introduction</h1>
    <p>Text blocks in Java</p>
  </article>
</main>
~~~

`<main>` and `</main>` return to column zero; `<article>` keeps 2 spaces, while `<h1>` and `<p>` keep 4 spaces.

### Note on significant whitespace in HTML

Not all whitespace in HTML is purely cosmetic. Inside certain elements, especially `<pre>`, indentation is **displayed data**.

~~~java
String html = """
        <pre>
          line one
            line two
        </pre>
        """;
~~~

After stripping the incidental margin, the spaces before `line one` and `line two` **still remain**. Browsers handle whitespace inside `<pre>` elements differently from ordinary HTML text; therefore check the actual string rather than relying solely on how the editor aligns it.

Text blocks also **do not perform HTML escaping**. If injecting untrusted data into dynamic HTML, use appropriate escaping mechanisms or a template engine; text blocks only address literal readability and whitespace.

## 5. Practice with JSON

Double quotes inside JSON can be written directly inside a text block, making JSON templates much clearer.

~~~java
String json = """
        {
          "module": "Java 15",
          "enabled": true,
          "lesson": {
            "topic": "Text blocks",
            "level": 2
          }
        }
        """;
~~~

String value after margin processing:

~~~json
{
  "module": "Java 15",
  "enabled": true,
  "lesson": {
    "topic": "Text blocks",
    "level": 2
  }
}
~~~

In JSON, indentation is usually for human readability; ordinary JSON data semantics do not depend on whether 2 or 4 spaces sit between tokens. However, if you need **exact string comparisons**, snapshots, test outputs, or payloads following a formatting convention, whitespace can be part of the test contract.

### Distinguishing Java string escapes from JSON escapes

Text blocks are **not raw strings**. Java still processes escape sequences. If you want the JSON text itself to contain the two characters `\` and `n` inside a JSON string value, write **`\\n` in the Java source**:

~~~java
String jsonWithEscapedNewline = """
        {"message": "line 1\\nline 2"}
        """;
~~~

When passed to a JSON parser, `\\n` is turned by Java into the two characters `\` and `n`, which the JSON parser then interprets as a newline **within the field value**. Conversely, writing `\n` directly in a Java text block produces an actual newline inside the JSON string's quotes and makes that JSON syntactically invalid.

Similarly, if JSON content requires many escapes or holds dynamic runtime data, use a **JSON serializer** to produce valid JSON. Text blocks are suited for writing **static JSON templates**, not replacing a JSON library.

## 6. Practice with Java Source Snippets

When placing a Java source code snippet inside a string (for examples, test fixtures, or template file generation), preserving braces and nesting indentation depth is important.

~~~java
String source = """
        class Greeter {
            void hello() {
                System.out.println("Hi");
            }
        }
        """;
~~~

Resulting value:

~~~java
class Greeter {
    void hello() {
        System.out.println("Hi");
    }
}
~~~

Distinguish **the Java code containing the text block** from **the Java code stored inside the text block**. The compiler compiles the outer code as a `String` expression; it **does not compile the `class Greeter` snippet inside the string**. That source snippet is only treated as Java when you explicitly save it to a file, pass it to the compiler API, or feed it to an appropriate tool.

If embedding a text block *inside another text block* (Java code containing `"""`), handle delimiters and escapes carefully so you do not accidentally terminate the outer string.

## 7. Complete Program: Checking HTML, JSON, and Java Source

Save with the exact filename **`RelativeIndentDemo.java`**:

~~~java
public class RelativeIndentDemo {
    public static void main(String[] args) {
        String html = """
                <section>
                  <h2>Java 15</h2>
                  <p>Hello</p>
                </section>
                """;

        String json = """
                {
                  "name": "Java",
                  "active": true
                }
                """;

        String javaSource = """
                class Greeter {
                    void hello() {
                        System.out.println("Hi");
                    }
                }
                """;

        System.out.print("HTML:\n" + html);
        System.out.print("JSON:\n" + json);
        System.out.print("JAVA:\n" + javaSource);

        System.out.println("CHECK HTML: "
                + html.contains("\n  <h2>"));
        System.out.println("CHECK JSON: "
                + json.contains("\n  \"name\""));
        System.out.println("CHECK JAVA: "
                + javaSource.contains("\n    void hello()"));
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac RelativeIndentDemo.java
java RelativeIndentDemo
~~~

**Exact stdout:**

~~~text
HTML:
<section>
  <h2>Java 15</h2>
  <p>Hello</p>
</section>
JSON:
{
  "name": "Java",
  "active": true
}
JAVA:
class Greeter {
    void hello() {
        System.out.println("Hi");
    }
}
CHECK HTML: true
CHECK JSON: true
CHECK JAVA: true
~~~

### Explaining the output

- Even though all three literals sit deep inside `main`, there is no incidental whitespace from the **Java file** before the root lines `<section>`, `{`, and `class Greeter`.
- Child lines in HTML and JSON stay indented by 2 spaces; child lines of Java code stay indented by 4 or 8 spaces according to nesting depth.
- `System.out.print` is used because each text block here **already ends with `\n`**. Replacing it with `println` would add an extra blank line after each block.
- The `contains` checks specify `\n` and exact space counts and therefore return `true`; they verify the **actual value**, not merely how it looks in an IDE.

You can check compilability for Java 15 on a modern JDK that still supports that release level:

~~~bash
javac --release 15 RelativeIndentDemo.java
~~~

Text blocks were finalized in Java 15, so the example needs no `--enable-preview`. In production, use a JDK actively supported and receiving security updates for your project; there is no need to keep an old Java 15 runtime solely to learn this syntax.

## 8. Closing Delimiter Position Determines the Common Margin

This is the most error-prone point. When the closing `"""` sits on **its own line**, its indentation participates in determining the incidental margin to strip.

### Case A: closing delimiter aligned with the outermost content line

~~~java
String aligned = """
        A
          B
        """;
~~~

Correct value: `"A\n  B\n"` — no whitespace left before `A`, yet two spaces remain before `B`.

### Case B: closing delimiter shifted left to **intentionally preserve leading whitespace**

~~~java
String preserved = """
        A
          B
    """;
~~~

Here the closing delimiter sits **4 spaces to the left** of line `A`. Less incidental margin is stripped; the value is `"    A\n      B\n"`.

Therefore, **closing delimiter alignment is not purely cosmetic**. It can be part of the literal's value.

The standalone program **`ClosingMarginDemo.java`** helps compare:

~~~java
public class ClosingMarginDemo {
    public static void main(String[] args) {
        String aligned = """
                A
                  B
                """;

        String shiftedTogether = """
                  A
                    B
                  """;

        String intentionallyIndented = """
                A
                  B
            """;

        System.out.println(aligned.equals("A\n  B\n"));
        System.out.println(aligned.equals(shiftedTogether));
        System.out.println(
                intentionallyIndented.equals("    A\n      B\n"));
    }
}
~~~

Run:

~~~bash
javac ClosingMarginDemo.java
java ClosingMarginDemo
~~~

**Exact stdout:**

~~~text
true
true
true
~~~

Three conclusions:

1. A closing delimiter aligned with line `A` produces the expected relative margin.
2. Shifting **both content and closing delimiter** right by the same amount does not change the string.
3. Intentionally placing the closing delimiter further left can be used to **keep extra margin** in the string.

### If the closing delimiter is on the final content line

~~~java
String singleLastLine = """
        A
          B""";
~~~

This case **has no trailing newline** and no separate closing delimiter line to serve as a margin marker. If you need to actively preserve leading margins, consider placing the closing delimiter on its own line or using `String` operations with explicit value checks.

## 9. Other Whitespace Not to Confuse with Indentation

### 9.1. Blank lines and trailing whitespace

In a text block, ordinary trailing whitespace at the end of a source line is stripped by the compiler. If a protocol or document genuinely needs a trailing space on a line, you can use **`\s`**:

~~~java
String oneTrailingSpace = """
        x\s
        """;
boolean correct = oneTrailingSpace.equals("x \n");
~~~

`correct` is `true`: the literal has one space **after** `x` and **before** `\n`. `\s` is processed after incidental whitespace stripping, so it preserves intentional spaces. When trailing spaces are not needed, omit them to keep data simpler.

Blank lines inside an HTML/JSON/source template may also be intentional formatting. Verify both the number of blank lines and the trailing newline in tests that perform exact comparisons.

### 9.2. Line breaks and line continuation

The opening `"""` requires a line terminator, yet that line terminator is **not** the first character of the value. Content begins on the following line.

To omit the final newline: place the closing delimiter right after the last content character, or use another suitable way of constructing the string.

Text blocks also support a `\` symbol at the end of a content line for **line continuation** (excluding that line terminator from the result). This is a specialized tool; use it intentionally and verify the resulting string because it alters actual whitespace and can merge two tokens together.

### 9.3. Tabs and spaces

Tabs (`\t`) and spaces are not the same:

- Editors can display a tab as 2, 4, or 8 columns wide; Java's whitespace-processing algorithm does not infer tab width from the reader's IDE settings.
- Do not arbitrarily mix tabs and spaces at the start of HTML/JSON/source lines in a text block. Visual appearance can mislead the author about actual indentation.
- For shared examples, prefer **consistent spaces** (such as 2 spaces for HTML/JSON, 4 spaces for Java code).
- If the data genuinely must contain tabs, use the `\t` escape intentionally and inspect the output characters.

### 9.4. Moving or reformatting source code

Reformatting a Java file is generally safe **if** the formatter preserves the relationship between the content's indentation and the closing delimiter's indentation. However, if a formatter shifts only the closing delimiter, or shifts a single content line outside the left margin, the string value can change.

This deserves special attention when HTML contains `<pre>`, in snapshot tests, or when embedded source snippets require exact formatting.

## 10. Common Errors and How to Fix Them

| Error | Consequence | Fix |
| --- | --- | --- |
| Placing closing `"""` too far left relative to content unintentionally | String retains extra leading spaces | Align the closing delimiter with the outermost line if you want to strip all incidental margin |
| One non-blank line shifted left relative to the rest | Common margin drops; other lines retain extra whitespace | Find the line with the fewest leading whitespace characters and align it |
| Moving only content without moving the closing delimiter | `String` value can change | When formatting, treat content and closing delimiter as one unit |
| Mixing tabs and spaces | Hard to deduce actual stripped character counts | Use spaces consistently, or test the exact string |
| Thinking double quotes inside JSON must be escaped like single-line string literals | Unnecessarily cluttered, hard-to-read code | In text blocks, ordinary single double-quotes can be written directly |
| Thinking text blocks are raw strings so `\n` or `\t` keep a literal `\` | Embedded JSON/source may change meaning or become invalid | Escape `\` when needing a literal backslash; e.g., `\\n` for JSON |
| Using `println` with a text block that already ends with `\n` | Adds an unintended extra blank line | Use `print` or control the trailing newline |
| Expecting the compiler to understand/validate embedded JSON, HTML, or Java | Content can still have syntax errors in the target format | Use an appropriate parser, validator, or compiler when needed |
| Assuming text blocks automatically handle dynamic data escaping | Data with special characters can break formatting | Use a serializer library, template engine, or context-appropriate escaping |

## 11. Practical Workflow for Preserving Relative Indentation

When writing or reviewing a multi-line literal:

1. **Design the target content first:** picture what the HTML, JSON, or Java code must look like after leaving the `.java` file.
2. **Choose an indentation standard:** 2 spaces for HTML/JSON and 4 spaces for Java code are readable choices; follow your project's conventions.
3. **Place content inside the text block:** indent the entire content to fit the variable's position in Java, while keeping the 2/4-space offsets between child lines.
4. **Align the closing delimiter to the root margin:** if the root line should start at column zero in the string, align `"""` with the root line. To keep extra margin, intentionally shift the closing delimiter left.
5. **Decide on the trailing newline:** closing delimiter on its own line usually yields a trailing newline; closing delimiter at the end of the last content line does not.
6. **Verify the value:** use `equals`, `startsWith`, `contains`, or full string assertions; for JSON/HTML/source requiring syntactic validity, pass the content to the corresponding parser/validator.
7. **After auto-formatting:** if multiple lines changed, re-run string tests wherever whitespace contracts matter.

### Review checklist

- [ ] Order and indentation depth of child lines match the expected content.
- [ ] Root lines do not have accidental margins caused by `"""` placement.
- [ ] Trailing newline and blank lines are verified.
- [ ] JSON/source have accurate `\`, quote, and escape sequences.
- [ ] Not relying on the editor's tab width to measure "two spaces."
- [ ] Where exact whitespace matters (e.g., snapshots/`<pre>`), string-equality tests exist.

## 12. Practice Exercises

**Exercise 1 — HTML.** Construct a text block whose value contains:

~~~html
<div>
  <span>A</span>
  <span>B</span>
</div>
~~~

**Hint:** the two `<span>` lines are indented 2 extra spaces relative to `<div>`. Align the closing delimiter with `<div>` and `</div>`.

**Sample solution (inside a Java method):**

~~~java
String html = """
        <div>
          <span>A</span>
          <span>B</span>
        </div>
        """;
~~~

**Exercise 2 — JSON.** Looking at the snippet below, explain why the two properties keep 2 spaces when extracted from Java:

~~~java
String json = """
            {
              "id": 42,
              "active": false
            }
            """;
~~~

**Answer:** the common margin of the root lines and the closing delimiter is stripped; the two property lines remain 2 spaces deeper than the root. Those two spaces are **relative indentation**.

**Exercise 3 — Closing delimiter.** When can two text blocks with identical letter lines but differently aligned closing delimiters produce two different strings?

**Answer:** if the closing delimiter sits at a different margin and participates in determining the common indentation, the number of leading spaces stripped from lines changes. Therefore compare **actual values** (`equals`), not just the visible text lines.

**Exercise 4 — JSON escape.** Inside a Java text block, to store a JSON string containing the `\n` escape (the two characters backslash and `n` in the JSON text), what should you write?

**Answer:** write `\\n` in Java source code so Java produces `\n` as two characters in JSON. You can pass the string to a JSON parser to verify.

## 13. Official Documentation Still Applicable

- **JEP 378 — Text Blocks (standardized in Java 15):** https://openjdk.org/jeps/378
- **Oracle — Programmer's Guide to Text Blocks:** https://docs.oracle.com/en/java/javase/17/text-blocks/index.html
- **Oracle — Text Blocks (modern JDK documentation):** https://docs.oracle.com/en/java/javase/25/language/text-blocks.html
- **Java Language Specification — Text Blocks:** https://docs.oracle.com/javase/specs/

**Key takeaway:** text blocks do not "delete all indentation." They strip incidental whitespace so the string does not depend on its placement in the `.java` file, while **preserving meaningful indentation offsets** across HTML, JSON, and source code lines. For deterministic results, control the closing delimiter line, trailing newline, and escapes, and test exact strings whenever whitespace is part of the requirements.