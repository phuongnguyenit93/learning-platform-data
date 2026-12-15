# Mixing Tabs and Spaces and Its Effect on Results in Java 15

## Objectives and Scope

In Java, a line of code can be indented using **spaces** (U+0020) or **horizontal tabs** (U+0009). These two characters usually have the same effect **when placed between tokens or used to indent source code outside strings**. However, they are **two distinct data characters**; when they appear inside a `String`, a text block, whitespace-sensitive formats, or input to be parsed, they can alter the result.

This lesson clearly distinguishes the impact on **Java syntax**, **string values**, **text blocks standardized since Java 15**, and **reproducibility across IDEs, terminals, Git, and CI**. These rules still apply in modern Java; no preview syntax or deprecated libraries are needed.

### Illustrative Conventions

| Symbol used for explanation | Actual character | Unicode code point | Meaning |
| --- | --- | --- | --- |
| `·` | One ordinary space | U+0020 | One space character |
| `⇥` | One horizontal tab | U+0009 | One tab character, **does not automatically turn into four spaces** |
| `\n` | Newline character in Java strings | U+000A (LF) | Ends a line of data |
| `\t` | Escape in Java source code | Decodes to U+0009 | Explicit way to write a tab, clearly visible during review |

`·` and `⇥` are purely **visual symbols in illustrative output**, not how Java writes spaces/tabs in source code. A tab may be *displayed* across multiple columns by an editor or terminal, yet the tab itself remains a single character.

## 1. For Ordinary Java Syntax, Tabs and Spaces Are Token Separators

Java Language Specification `3.6` defines syntactic whitespace from ASCII space, horizontal tab, form feed, and line terminators. In Java code outside literals/comments, replacing **spaces with tabs at indentation positions or between tokens that are already separated** does not change compilation or runtime results.

For example, the following two lines perform the exact same addition; the `⇥` symbol on the second line only depicts a literal tab between tokens, **not a character typed into Java code**:

```text
int·total·=·7·+·5;
int⇥total⇥=⇥7⇥+⇥5;
```

Both represent the tokens `int`, `total`, `=`, `7`, `+`, `5`, `;`, so `total` evaluates to `12` in both. Similarly, replacing a tab with four spaces at the **start of an ordinary Java statement** does not alter an `if` condition, loop, or `{ ... }` block scope. Java does not use indentation column counts to determine blocks; braces and syntax determine blocks.

**Token boundaries must be preserved.** *Deleting all* whitespace differs from *changing tabs to spaces*. For instance, `int total` is a valid declaration, whereas `inttotal` is a different single identifier rather than two tokens. Or `a + +b` is addition with a unary plus operator, whereas collapsing it into `a++b` yields different tokenization and does not form an equivalent expression. Line breaks are also especially important for `//` comments, text blocks, and string literal structure.

**Not every character that looks like a space is Java syntactic whitespace.** For instance, non-breaking space (U+00A0) may look like a space yet is not the ASCII space listed in grammar `3.6`. When copying code from websites, documents, or chat, check for unexpected characters if `javac` reports errors even though the code looks right.

## 2. Inside `String` and `char`, Tabs and Spaces Produce **Different Values**

A literal `"A\tB"` contains three characters: `A`, **tab U+0009**, `B`. Meanwhile `"A    B"` contains six characters: `A`, **four spaces**, `B`. Depending on console and tab-stop settings, the two values may sometimes look nearly identical, yet they are not equal under `String.equals`.

Differences can propagate to:

- **Comparison, testing, and stored data:** `equals`, `hashCode`, checksums, cache keys, and snapshots depend on the actual characters.
- **Column splitting:** tab-separated TSV data will not split properly if tabs are replaced with spaces.
- **Display alignment:** terminals/editors may set different tab stops; **never assume a tab equals exactly 4 or 8 spaces**.
- **Searching and regex:** an expression matching only spaces differs from one matching tabs or multiple whitespace types.

In Java 15, the `\s` escape inside a **Java string literal** means **one U+0020 space**. It differs from `\s` in **regular expressions**, where `\s` denotes a whitespace character class. To pass the regex `\s+` into `String.split`, write `"\\s+"` in Java source (two `\` characters in Java source to produce one `\` in the regex); writing `"\s+"` in Java 15 merely produces the regex `" +"`, which matches spaces but not tabs.

## 3. Runnable Java Example: Same Appearance, Different Results

Create the file **`WhitespaceEffects.java`** with the exact class name below. The example uses only Java SE, compiles at source/API level Java 15 or newer, and has no external dependencies:

```java
public class WhitespaceEffects {
    public static void main(String[] args) {
        int sum = 7 + 5;

        String withTab = "A\tB";
        String withSpaces = "A    B";

        System.out.println("sum=" + sum);
        System.out.println("equal=" + withTab.equals(withSpaces));
        System.out.println("tab.length=" + withTab.length());
        System.out.println("spaces.length=" + withSpaces.length());
        System.out.println("tab[1]=" + (int) withTab.charAt(1));
        System.out.println("space[1]=" + (int) withSpaces.charAt(1));

        System.out.println("tsv.fields="
                + withTab.split("\t", -1).length + "/"
                + withSpaces.split("\t", -1).length);

        // Java regex \s+ is whitespace; Java literal \s+ is space +.
        System.out.println("regex-whitespace="
                + withTab.split("\\s+").length);
        System.out.println("regex-space-only="
                + withTab.split("\s+").length);

        // No trailing LF in raw, so the last line participates in indent calculation.
        String raw = "    red\n\tgreen\n    blue";
        String stripped = raw.stripIndent();

        System.out.println("stripIndent:");
        stripped.lines().forEach(line -> System.out.println(
                "[" + line.replace(" ", "·").replace("\t", "⇥") + "]"
        ));
    }
}
```

On a machine with a modern JDK supporting the Java 15 target (such as JDK 21), compile and run from the directory containing the file:

```bash
javac --release 15 -encoding UTF-8 -d out WhitespaceEffects.java
java -cp out WhitespaceEffects
```

**Exact stdout:**

```text
sum=12
equal=false
tab.length=3
spaces.length=6
tab[1]=9
space[1]=32
tsv.fields=2/1
regex-whitespace=2
regex-space-only=1
stripIndent:
[···red]
[green]
[···blue]
```

Explanation of each output group:

1. `sum=12` is ordinary Java arithmetic; indenting source code with tabs or spaces does not alter the value.
2. `equal=false` and character codes `9` vs. `32` confirm that tabs and spaces are **different at the data level**, even though both can create blank space when displayed.
3. `tsv.fields=2/1` proves that a tab is an actual TSV delimiter and cannot be arbitrarily replaced by four spaces.
4. The two regex lines show the difference between **a Java escape** (`"\s+"` becoming the regex string `" +"`) and **a regex escape** (`"\\s+"` becoming `\s+`).
5. `stripIndent` removes **one whitespace character from the start of each line** because the `green` line begins with exactly one tab, while `red` and `blue` begin with four spaces. Thus each of the red/blue lines retains three spaces (shown as `···`). In practice, mixing tabs and spaces causes uneven stripping even when an editor displays those lines as having nearly identical indentation.

`String.stripIndent()` has existed since Java 15; it normalizes line terminators and processes line margins. In this example, `raw` **has no trailing newline**, so the final line is `blue` and the minimum indent is indeed one character. If the input has a trailing newline, the trailing blank line must also be accounted for under `stripIndent`'s rules; do not deduce the result visually.

## 4. Java 15 Text Blocks: Mixing Tabs/Spaces Can Alter Content

Since Java 15, **text blocks** (`"""..."""`) are an official feature and are very helpful for JSON, HTML, SQL, or multi-line text. Java does not keep all indentation whitespace seen in the source code. Instead, it processes content in order:

1. Normalize `CRLF` or `CR` line endings to `LF`.
2. Strip **incidental indentation** as with `String.stripIndent()`.
3. **Finally** translate escapes such as `\t`, `\s`, and `\n`.

In step 2, **each leading whitespace character counts as one**, so a tab counts as **one** space when measuring how many characters to strip; the compiler does not know how an editor renders a tab into 4 or 8 columns. If one line starts with 8 spaces while another starts with a single tab, indentation removal can end up off by 7 spaces.

A text block with the closing `"""` on its own line uses the whitespace before the closing delimiter when determining the margin. Shifting the closing delimiter or switching to tabs there can also change the resulting string. This is **real String content**, so it can affect string comparisons, outgoing requests, snapshot tests, and embedded file formatting.

### Comparing a text block using four spaces vs. one intentionally creating a tab

Create the file **`TextBlockWhitespace.java`**:

```java
public class TextBlockWhitespace {
    public static void main(String[] args) {
        String withSpaces = """
                top
                    child
                """;

        String withTab = """
                top
                \tchild
                """;

        System.out.println("spaces:");
        withSpaces.lines().forEach(
                line -> System.out.println("[" + show(line) + "]")
        );

        System.out.println("tab:");
        withTab.lines().forEach(
                line -> System.out.println("[" + show(line) + "]")
        );
    }

    private static String show(String line) {
        return line.replace(" ", "·").replace("\t", "⇥");
    }
}
```

Compile and run:

```bash
javac --release 15 -encoding UTF-8 -d out TextBlockWhitespace.java
java -cp out TextBlockWhitespace
```

**Exact stdout:**

```text
spaces:
[top]
[····child]
tab:
[top]
[⇥child]
```

In the first text block, `child` is indented four **literal spaces** deeper than `top`. In the second text block, `\t` inside the content is decoded into **one literal tab** after Java has already processed incidental indentation. This defines the data's tab character explicitly without depending on invisible tabs in code indentation.

**Rule:** consistently use spaces or consistently use tabs for the *source code* indentation containing a text block; if the data needs a tab, place the `\t` escape explicitly at the data position. If you need to keep a space at the end of a text block data line, use `\s` (Java 15+) instead of typing an invisible space at the end of the line, because ordinary trailing whitespace is removed during text block processing.

### Getting compiler warnings

Use a Java compiler supporting the following option when compiling text block examples:

```bash
javac --release 15 -Xlint:text-blocks -encoding UTF-8 -d out TextBlockWhitespace.java
```

The `-Xlint:text-blocks` option helps detect situations such as **inconsistent white space indentation** and **trailing white space will be removed** when present in a text block. The two intentional examples using `\t` above do not need to emit warnings. Warnings target indentation that mixes **literal** tabs and spaces in text block source, or trailing whitespace that will be stripped.

## 5. When Do Results Change, and When Does Only Appearance Change?

| Situation | What happens if tabs are changed to multiple spaces? | What to check |
| --- | --- | --- |
| Start of a Java declaration, `if` statement, loop, or ordinary block | Usually changes only visual formatting, not runtime behavior | Keep syntax/tokens and braces intact |
| Between two Java tokens that already have a clear boundary | Both tabs and spaces separate tokens | Do not delete the separator entirely or merge operators |
| Inside `String`, `char`, or text block content | Can change **character codes**, length, `equals` results, and output | Use explicit escapes and character-level checks |
| Leading lines of a text block, including the margin before the closing delimiter | Can change **incidental indentation** results | Count a tab as **one character**, not a column count |
| TSV strings / tab-delimited data | Replacing tabs with spaces usually breaks column boundaries | Verify the actual delimiter by character code |
| Formats embedded in text blocks such as YAML or indentation-sensitive config files | Can invalidate data or alter structure | Validate/parse actual output with the corresponding parser |
| Git/IDE/terminal reviews with different tab stops | Visual alignment can differ even when bytes are unchanged | Check tab stops and render whitespace characters |

Do not apply the remark "Java ignores whitespace" to **data**. That rule holds only for lexical whitespace in **Java source code**, and still depends on token boundaries.

## 6. How to Prevent Issues in Team Workflows

### Standardize source code indentation

A sample `.editorconfig` configuration for a project choosing **4 spaces** to indent Java files:

```ini
root = true

[*.java]
indent_style = space
indent_size = 4
tab_width = 4
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true
```

`.editorconfig` only takes effect when editors/tools support and read the configuration; it does not change Java's compilation rules. `tab_width = 4` mainly governs how **any remaining tabs are displayed**, not proof that tabs are saved as four spaces. Share the same settings across the team and enable **Show Whitespace / Render Whitespace** in your IDE so tabs, spaces, and trailing whitespace are visible.

When auto-formatting code, review the diff if the formatter modifies whitespace-sensitive literals or text blocks. Do not run a file-wide find-and-replace turning every `\t` into four spaces: doing so can corrupt data strings, TSVs, or text blocks.

### Reproduction and diagnosis

1. **Read character by character instead of eyeballing:** use `String.length()`, `charAt(index)`, or `codePoints()` in code, or a visibility helper like `replace(" ", "·").replace("\t", "⇥")` as in the examples.
2. **Verify bytes/characters:** tab is U+0009; space is U+0020. In UTF-8 files, the corresponding bytes are `09` and `20` (hex). If an issue stems from copy/paste, also check for other Unicode whitespace characters.
3. **Inspect source after formatting:** run `git diff --check` to catch certain whitespace issues such as trailing spaces; this command **does not replace** checking mixed tab/space indentation or comparing actual `String` values.
4. **Inspect text blocks:** compile with `-Xlint:text-blocks`, use whitespace-revealing output, and run the embedded format's parser (if applicable).
5. **Verify across environments:** run on an appropriate JDK, keep UTF-8 encoding fixed for code containing sample characters, standardize editor settings, and check stdout/parse results in CI.

### Quick decision rules

- If whitespace is used to **indent Java code**, stay consistent with one style project-wide; for many teams, **spaces** are easier to keep visually consistent.
- If whitespace is **data**, determine strictly whether U+0020 or U+0009 is required. Write `\t` or `\s` in Java source whenever the character needs to be explicit.
- If writing a **text block**, check the compiled data, pay attention to the closing `"""` margin, and avoid mixing literal tabs and spaces at the start of lines.
- If reading delimited files, **parse using the actual delimiter**; do not alter data by arbitrarily replacing tabs with spaces.

## Reference Documentation

- Java Language Specification, Java SE 15, `3.6 White Space` and `3.10.6 Text Blocks`: https://docs.oracle.com/javase/specs/jls/se15/html/jls-3.html
- Java SE 15 `String.stripIndent` and `String.lines`: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html
- Oracle, *Programmer's Guide to Text Blocks*, especially **Detecting Potential Issues with White Space**: https://docs.oracle.com/en/java/javase/17/text-blocks/index.html
- Oracle, description of text blocks maintained in modern Java: https://docs.oracle.com/en/java/javase/25/language/text-blocks.html

The examples use only **official features that remain active** in modern Java. The Java 15 context here describes the compatibility boundary for syntax and APIs; when developing or deploying real applications, choose a JDK/JVM that is actively supported by its vendor.