# Combining `formatted()`, `stripIndent()`, `indent()`, and `transform()` in Java

## 1. Goal and Big Picture

When generating reports, email templates, multi-line logs, or data-driven text, we often need four distinct operations: **normalizing indentation**, **filling in data**, **adjusting indentation for display**, and **transforming the result to fit application needs**. Java provides four methods on `java.lang.String` to compose into a readable pipeline:

- `stripIndent()`: removes incidental indentation and trailing whitespace on each line; normalizes line breaks.
- `formatted(Object... args)`: uses the current string itself as a format template, substituting placeholders such as `%s`, `%d`, `%.2f`, etc.
- `indent(int n)`: adds or removes indentation at the start of *each* line.
- `transform(Function<? super String, ? extends R> f)`: passes the string through a processing function, potentially returning a result of any type.

All four are **current APIs**: `indent` and `transform` were added in Java 12; `formatted` and `stripIndent` in Java 15. The examples use Java 17 or later, compatible with modern Java. Each method produces a result with its own semantics without mutating the original `String` object (since `String` is immutable).

A common pipeline:

~~~text
Template string or externally read string
       │
       ▼
stripIndent()     normalize template indentation (when genuinely needed)
       │
       ▼
formatted(...)    fill values into the template
       │
       ▼
indent(n)         set new indentation for display context
       │
       ▼
transform(f)      customize output or convert to another type
~~~

**The order is not fixed for every case.** For instance, you can call `formatted()` directly on a text block whose indentation was already processed by the compiler, and `transform()` can appear elsewhere when the transformation function needs to run earlier.

## 2. Understanding Each Method Accurately

### 2.1. `formatted(Object... args)` — Filling Data Using Formatter Syntax

~~~java
String message = """
        Name: %s
        Score: %d
        """.formatted("Lan", 95);
~~~

The result is `"Name: Lan\nScore: 95\n"`. Calling `template.formatted(args)` is equivalent to `String.format(template, args)`. Some commonly used specifiers:

| Specifier | Meaning | Example |
| --- | --- | --- |
| `%s` | String representation of an object | `"%s".formatted("Java")` → `"Java"` |
| `%d` | Decimal integer | `"%d".formatted(15)` → `"15"` |
| `%.2f` | Floating-point number with two decimal places | `"%.2f".formatted(1.5)` → depends on format locale |
| `%%` | Literal `%` character | `"Done: %d%%".formatted(80)` → `"Done: 80%"` |
| `%n` | Platform-specific line separator | Differs from fixed `\n` in text blocks |

Two key points:

1. `formatted()` relies on **`Formatter` and the default `FORMAT` locale**. For numbers, dates, and separators requiring identical output across machines, use `String.format(Locale.ROOT, template, args)` instead of `formatted()`, because `formatted()` takes no `Locale` parameter.
2. A format template containing `%` must be syntactically valid: write `%%` for a literal percent sign. Mismatched placeholder types, missing arguments, or malformed templates can throw `IllegalFormatException`. Argument values are not automatically escaped for HTML, JSON, SQL, or shell commands; use proper tools if data enters those contexts.

### 2.2. `stripIndent()` — Stripping Common Indent and Trailing Line Whitespace

With ordinary strings (not necessarily text blocks):

~~~java
String input = "    A  \n      B  ";
String normalized = input.stripIndent();
~~~

`normalized` is `"A\n  B"`: both lines lose four common leading spaces; the two trailing spaces on each line are removed; the two relative spaces before `B` are preserved. The method also normalizes `CRLF`/`CR` to `LF`.

The algorithm selects the smallest leading whitespace count among non-empty lines, **while also considering the last line even if the last line is empty**. Therefore, a trailing `\n` can yield a result very different from intuition (see Section 5). Each leading whitespace character is counted per character unit: a tab counts as one character, not expanded into multiple display spaces.

`stripIndent()` differs from `strip()`: `strip()` trims whitespace at both *ends of the entire string*, whereas `stripIndent()` processes line-by-line and preserves **relative indentation across lines**.

### 2.3. `indent(int n)` — Actively Adjusting Indentation

- `n > 0`: prepends `n` spaces to the start of **each line**.
- `n < 0`: strips up to `|n|` leading whitespace characters from each line; does not require lines to share the same indent amount.
- `n == 0`: leaves indentation unchanged, yet **still normalizes line breaks**.

`indent(n)` builds its output by taking lines, adjusting each line, and **appending LF (`\n`) after each line**. Thus, for non-empty strings, `"Hello".indent(0)` produces `"Hello\n"`. It is not a no-op for content requiring exact byte/character preservation.

Example:

~~~java
String content = "A\n  B";
String padded = content.indent(2); // "  A\n    B\n"
String reduced = padded.indent(-2); // "A\n  B\n"
~~~

`reduced` differs from `content` by the **trailing LF**. With tabs, `"\tItem\n".indent(-1)` gives `"Item\n"` because one tab counts as one indentation character.

### 2.4. `transform(Function... f)` — A Flexible Processing Step

~~~java
String text = "  Java 15  ";
String result = text.transform(String::strip); // "Java 15"
int length = text.transform(s -> s.strip().length()); // 7
~~~

Semantically, `text.transform(f)` calls `f.apply(text)`. `transform` does not automatically normalize whitespace, fill placeholders, or **force a `String` return type**: the return type `R` is determined by the function—such as `Integer`, `Long`, a data object, or another `String`. If the function throws an exception, it propagates out.

`transform` is helpful when chaining a custom processing step not already present as a `String` method into a fluent call chain. Do not use it merely to replace simple, already clear calls.

## 3. Step-by-Step Example Combining All Four APIs

Suppose we receive a **template** with common indentation, extra trailing spaces per line, and CRLF endings (e.g., data read from elsewhere). We want to:

1. Normalize the template's indentation before inserting data.
2. Fill in the values.
3. Indent the whole report by two extra spaces when embedding into a parent document.
4. Change the display label `State:` to `Status:` using a function.

The snippet below is the core part of the complete program in Section 6:

~~~java
String raw = "    Item: %s  \r\n      State: %s  ";

String cleaned = raw.stripIndent();
String filled = cleaned.formatted("Java 15", "ready");
String indented = filled.indent(2);
String result = indented.transform(s -> s.replace("State:", "Status:"));
~~~

The stages (using `·` for one space, `<CR>`/`<LF>` to make line breaks visible):

| Stage | Key Content |
| --- | --- |
| `raw` | `····Item:·%s··<CR><LF>······State:·%s··` |
| `cleaned` | `Item:·%s<LF>··State:·%s` |
| `filled` | `Item:·Java·15<LF>··State:·ready` |
| `indented` | `··Item:·Java·15<LF>····State:·ready<LF>` |
| `result` | `··Item:·Java·15<LF>····Status:·ready<LF>` |

The first template line is indented four spaces, the second six spaces: `stripIndent()` strips four common spaces while preserving **two** spaces before `State`. The template has no trailing LF so an empty last line does not reduce the common indent to 0. After `indent(2)`, both lines gain two spaces and **the string ends with an LF**.

The same pipeline can be written compactly once its effects are well understood:

~~~java
String result = raw
        .stripIndent()
        .formatted("Java 15", "ready")
        .indent(2)
        .transform(s -> s.replace("State:", "Status:"));
~~~

Writing via intermediate variables is more convenient when debugging, logging lengths, or inspecting content after each stage.

## 4. Order of `formatted()` and `stripIndent()` Alters Inserted Data

When arguments are multi-line or carry intentional indentation, process the **template's** indentation first, then call `formatted()`. Compare:

~~~java
String template = "    Note: %s\n    Done: yes";
String supplied = "alpha\n      beta";

String cleanBefore = template.stripIndent().formatted(supplied);
String cleanAfter = template.formatted(supplied).stripIndent();
~~~

Output rendered with `·`:

~~~text
cleanBefore=Note:·alpha<LF>······beta<LF>Done:·yes
cleanAfter=Note:·alpha<LF>··beta<LF>Done:·yes
~~~

**Why do they differ?**

- `cleanBefore`: `stripIndent()` sees only *the template's two lines*, stripping four common spaces; `formatted()` inserts `supplied` verbatim, so all six spaces before `beta` are preserved.
- `cleanAfter`: `formatted()` produces a new string containing the `beta` line; `stripIndent()` then evaluates **all lines including the inserted data**, stripping the common indentation level. The six spaces before `beta` drop to two.

This is a major distinction in report generators, code snippets, YAML, aligned text, or user-supplied data. To preserve the layout of inserted values, **normalize the template before inserting**; if you want to normalize *the whole result*, call it afterward while accepting that it may alter the inserted data.

## 5. Two Error-Prone Cases Involving Newlines and Whitespace

### 5.1. `stripIndent()` with a Trailing LF

~~~java
String withLF = "    A\n    B\n";
String withoutLF = "    A\n    B";

String a = withLF.stripIndent();       // "    A\n    B\n"
String b = withoutLF.stripIndent();    // "A\nB"
~~~

These two results are **different despite visually similar content**. In `withLF`, after the final `\n` there is an empty trailing line whose indent is 0 and which participates in finding the minimum indent; thus `stripIndent()` cannot subtract the four common spaces. In `withoutLF`, the last line contains `B` and has four spaces of indent, so common indent stripping works as expected.

`stripIndent()` **preserves whether the original string had a trailing LF**, while normalizing line-ending style. If you explicitly want a trailing LF after stripping indentation, keep the template **without a trailing LF**, call `stripIndent()`, and then use `indent(0)` to add an LF for non-empty strings. Do not blindly call `stripTrailing()` as a universal fix, as it may strip meaningful whitespace.

### 5.2. Text Blocks Are Already Processed by the Compiler Before API Calls

~~~java
String textBlock = """
        Root: %s
          Child: %s
        """;

String formattedBlock = textBlock.formatted("A", "B");
~~~

`formattedBlock` equals `"Root: A\n  Child: B\n"`. The compiler **already stripped incidental indentation** from `textBlock`, so calling `stripIndent()` again is usually **unnecessary**. However, `stripIndent()` can still alter data whitespace if called.

For example, `\s` in a text block intentionally preserves a space **after** the compiler's whitespace-stripping phase:

~~~java
String preserved = """
        data\s
        """;
// preserved.equals("data \n") == true
// preserved.stripIndent().equals("data\n") == true
~~~

Here `stripIndent()` called at runtime strips the trailing space created by `\s`. Therefore, on properly indented text blocks with meaningful whitespace, **do not add `stripIndent()` out of habit**.

## 6. Runnable Java 17+ Program and Exact Output

Save as **`StringPipelineDemo.java`**:

~~~java
public class StringPipelineDemo {
    public static void main(String[] args) {
        String raw = "    Item: %s  \r\n      State: %s  ";
        String cleaned = raw.stripIndent();
        String filled = cleaned.formatted("Java 15", "ready");
        String indented = filled.indent(2);
        String result = indented.transform(s -> s.replace("State:", "Status:"));

        System.out.println("raw=" + visible(raw));
        System.out.println("cleaned=" + visible(cleaned));
        System.out.println("filled=" + visible(filled));
        System.out.println("indented=" + visible(indented));
        System.out.println("result=" + visible(result));
        System.out.println("lineCount=" + result.transform(s -> s.lines().count()));

        String template = "    Note: %s\n    Done: yes";
        String supplied = "alpha\n      beta";
        String cleanBefore = template.stripIndent().formatted(supplied);
        String cleanAfter = template.formatted(supplied).stripIndent();
        System.out.println("cleanBefore=" + visible(cleanBefore));
        System.out.println("cleanAfter=" + visible(cleanAfter));

        System.out.println("indentZero=" + visible("Hello".indent(0)));
        System.out.println("indentMinusOne=" + visible("\tItem\n".indent(-1)));
        String textBlock = """
                Root: %s
                  Child: %s
                """;
        System.out.println("textBlock=" + visible(textBlock.formatted("A", "B")));

        String withLF = "    A\n    B\n";
        String withoutLF = "    A\n    B";
        System.out.println("stripWithLF=" + visible(withLF.stripIndent()));
        System.out.println("stripWithoutLF=" + visible(withoutLF.stripIndent()));
        System.out.println("checks=" + (
                cleaned.equals("Item: %s\n  State: %s")
                && filled.equals("Item: Java 15\n  State: ready")
                && result.equals("  Item: Java 15\n    Status: ready\n")
                && cleanBefore.equals("Note: alpha\n      beta\nDone: yes")
                && cleanAfter.equals("Note: alpha\n  beta\nDone: yes")
                && "Hello".indent(0).equals("Hello\n")
                && "\tItem\n".indent(-1).equals("Item\n")
                && textBlock.formatted("A", "B").equals("Root: A\n  Child: B\n")
                && withLF.stripIndent().equals("    A\n    B\n")
                && withoutLF.stripIndent().equals("A\nB")));
    }

    static String visible(String value) {
        return value.replace(" ", "·").replace("\t", "<TAB>")
                .replace("\r", "<CR>").replace("\n", "<LF>");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 StringPipelineDemo.java
java StringPipelineDemo
~~~

Output verified on JDK 24 compiled with `--release 17`:

~~~text
raw=····Item:·%s··<CR><LF>······State:·%s··
cleaned=Item:·%s<LF>··State:·%s
filled=Item:·Java·15<LF>··State:·ready
indented=··Item:·Java·15<LF>····State:·ready<LF>
result=··Item:·Java·15<LF>····Status:·ready<LF>
lineCount=2
cleanBefore=Note:·alpha<LF>······beta<LF>Done:·yes
cleanAfter=Note:·alpha<LF>··beta<LF>Done:·yes
indentZero=Hello<LF>
indentMinusOne=Item<LF>
textBlock=Root:·A<LF>··Child:·B<LF>
stripWithLF=····A<LF>····B<LF>
stripWithoutLF=A<LF>B
checks=true
~~~

The lines above use `<LF>` and `<CR>` as **display markers**, while the `String` data inside the program holds actual control characters. `checks=true` directly asserts each result against the expected string, preventing misunderstandings caused by invisible whitespace.

## 7. Choosing the Right Order and Checking Properly in Applications

| Need | Combination to Consider | Reason |
| --- | --- | --- |
| Ordinary text template with excess indent | `template.stripIndent().formatted(values)` | Normalizes the template alone, preserving indent of inserted data |
| Properly aligned text block template | `template.formatted(values)` | Compiler already stripped incidental indentation |
| Embedding result into another structural level | `result.indent(2)` or appropriate `indent(n)` | Adds new indentation to every line; watch trailing LF |
| Custom post-processing function needed | `result.transform(f)` | Keeps call chain readable, can return another result type |
| Counting lines after processing | `result.transform(s -> s.lines().count())` | Result is `long`, not `String` |
| Formatting numbers consistently across machines | `String.format(Locale.ROOT, template, args)` | `formatted` depends on default locale |

**Common mistakes:**

1. Calling `stripIndent()` after inserting multi-line strings without verifying inserted data layout.
2. Assuming `stripIndent()` always strips common indent even when the string ends with an LF (the empty last line can make `min = 0`).
3. Mistaking `indent(0)` for a strict no-op; in fact it normalizes line endings and appends LF to each non-empty line.
4. Assuming `indent(-n)` is the exact inverse of `indent(n)`; trailing LF, tabs, and original indentation can make results differ.
5. Overusing `stripIndent()` on text blocks already processed at compile time; this can erase spaces intentionally kept with `\s`.
6. Forgetting `formatted()` uses `Formatter` rules: `%%` for percent, platform-dependent `%n`, placeholders must match argument types and can depend on locale.
7. Thinking `transform()` always returns `String`; the function can return a number, record, or any type, and exceptions thrown by it propagate out.

**Self-check question:** Given `String template = "    X: %s\n    Y: end";` and data `"a\n      b"`, do `template.stripIndent().formatted(data)` and `template.formatted(data).stripIndent()` produce the same number of spaces before `b`? **No**: the first order keeps six spaces from the data, while the second leaves two spaces after stripping the common indentation level.

## Official Applicable Documentation

- Oracle Java SE API, `String` (`formatted`, `stripIndent`, `indent`, `transform`): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html
- Oracle Java Language Specification, Text Blocks: https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6
- OpenJDK, JEP 378 (text blocks standardized in Java 15): https://openjdk.org/jeps/378