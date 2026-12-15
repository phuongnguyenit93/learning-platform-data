# Java 15 — Compiler Warnings with `-Xlint:text-blocks`: Controlling Whitespace in Text Blocks

## 1. The Problem to Recognize

**Text Blocks** became a permanent feature in Java 15 and continue to be used in modern Java for writing multi-line strings more clearly, such as JSON, SQL, HTML, log templates, and test data. A text block's value is still a `String`. The compiler normalizes line endings, strips **leading indentation meant only for layout** (*incidental indentation*), and strips trailing line whitespace before processing escape sequences.

Precisely because spaces and tabs are often invisible in editors, a text block can **compile successfully yet produce a different string than intended**. `javac` provides dedicated warnings to catch two kinds of such risks:

~~~bash
javac -Xlint:text-blocks ClassName.java
~~~

The `-Xlint:text-blocks` option **remains documented in `javac` across modern JDKs**, and is neither a preview mechanism nor a deprecated flag. It applies at **compile time with `javac`**, not as an argument to the `java` launch command.

Goals after this lesson:

- Understand why whitespace displayed in source code and whitespace inside the `String` can differ.
- Distinguish the two messages `[text-blocks] inconsistent white space indentation` and `[text-blocks] trailing white space will be removed`.
- Enable and correctly interpret warnings with `javac`; know when `-Werror` fails the build.
- Fix source code to both eliminate warnings and preserve **the exact required string content**, especially using the `\s` escape.
- Integrate checks into the project build and accurately assess the limits of the lint.

## 2. Whitespace Mechanics: Why Does the Compiler Need to Warn?

A text block uses three opening double quotes `"""`, **immediately followed by a line break**; three closing double quotes end the content. Example:

~~~java
String message = """
    Hello,
      Java!
    """;
~~~

This is an **illustrative snippet inside a method**, not a standalone Java file. Here, the second line has two more leading spaces than the first line; the common margin is stripped, while the two intentional extra spaces remain in the string. Corresponding result:

~~~text
Hello,
  Java!
~~~

For text blocks, key processing steps include:

1. Normalizing source line terminators to `\n`.
2. Identifying and removing common leading indentation meant solely for source alignment. Non-blank lines and the closing delimiter position affect the stripped margin.
3. Stripping excess spaces at the **end of source lines** inside the text block.
4. Translating escape sequences, such as `\n`, `\t`, `\s`, and `\` used for source line continuation.

**Most common point of confusion:** a tab character at the start of a line **counts as one whitespace character** during indentation processing; an editor might render a tab four or eight columns wide. Thus, seeing lines aligned visually on screen does not prove they share the same indentation as counted by the compiler.

Having extra **spaces** on a line to express nested structure (such as nested JSON) is completely valid; `-Xlint:text-blocks` does not force every line to have identical indentation. What must be avoided is mixed source whitespace that causes the margin-stripping rule to yield unexpected data.

## 3. Two Kinds of `-Xlint:text-blocks` Warnings

| `javac` warning | Typical cause | Risk to resulting string | How to handle |
| --- | --- | --- | --- |
| `inconsistent white space indentation` | Using inconsistent indentation characters, commonly mixing tabs and spaces | Some lines retain extra spaces while others are trimmed differently than expected | Standardize the text block's indentation rule; use spaces consistently or tabs consistently per project conventions |
| `trailing white space will be removed` | Literal whitespace present at the end of a line inside a text block | Trailing whitespace in source is stripped by the compiler | Remove excess whitespace; if you want to keep it in the string, use `\s` or an appropriate escape |

These are **warnings**, so when using `-Xlint:text-blocks` alone, triggering a warning **does not by itself make `javac` fail**. The program can still compile and run, yet the generated data may be wrong. Messages typically carry the `[text-blocks]` tag, and the pointer location may point to the **opening delimiter of the text block** rather than pointing directly to invisible spaces at the end of a particular line.

### 3.1. Inconsistent indentation warning

Suppose a text block is laid out as follows. This is a **whitespace visualization diagram, not Java code to copy and compile**:

~~~text
String x = """
················alpha··
⇥beta
················gamma
················""";
~~~

In the diagram, `·` represents **one literal space** and `⇥` represents **one literal tab**. `alpha` and `gamma` have 16 spaces of leading indentation, whereas `beta` has one tab. After the compiler counts the tab as one character and strips the shortest common margin, `alpha` and `gamma` retain **15 leading spaces**, while `beta` has no leading spaces left. That is a data bug, not merely a formatting issue.

If all three lines use the same 16 spaces before `alpha`, `beta`, and `gamma`, the string becomes `"alpha\nbeta\ngamma\n"` as expected. You do not need to keep 16 leading spaces in the runtime `String` just to make Java source look nicely aligned.

### 3.2. Trailing whitespace will be removed warning

In the diagram above, the two `··` symbols right after `alpha` represent **two spaces at the end of the source line**. They are stripped by the compiler from the text block content. This is an intentional design choice so that editors automatically trimming trailing whitespace do not accidentally alter string values.

Consequences:

- If those two spaces were merely leftovers from copy/paste or editing, deleting them is the right fix.
- If the data format **genuinely needs** a trailing space on a line, write `alpha\s` in the text block. The `\s` escape is processed after source whitespace removal and produces **exactly one space in the `String`**.
- If a meaningful tab is needed in the data, use the `\t` escape at the desired content position. Do not use a tab for source indentation expecting it to survive indentation stripping.
- Writing `\u0020` is not a substitute for `\s`: Unicode escapes are processed very early when reading source code, so the generated space can still be treated as trailing whitespace and stripped.

## 4. Runnable Experiment: Reproducing Both Warnings Exactly

So this exercise can be copied even in editors that strip trailing spaces automatically, we generate the example file using a small Java program. The program **explicitly appends two spaces** after `alpha` and a **tab character** before `beta`, avoiding invisible spaces in Markdown.

Create a new practice directory and save the file **`PrepareWarningSample.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class PrepareWarningSample {
    public static void main(String[] args) throws Exception {
        String source = String.join("\n",
                "public class WarningSample {",
                "    public static void main(String[] args) {",
                "        String x = \"\"\"",
                "                alpha" + "  ",
                "\t" + "beta",
                "                gamma",
                "                \"\"\";",
                "        System.out.println(x.replace(\" \", \".\").replace(\"\\n\", \"<LF>\"));",
                "    }",
                "}") + "\n";

        Files.writeString(
                Path.of("WarningSample.java"), source,
                StandardCharsets.UTF_8);
        System.out.println("Wrote WarningSample.java");
    }
}
~~~

This is a standalone Java program: it creates `WarningSample.java` in the **current working directory**. Run the exercise in a fresh folder so filenames do not collide with other projects. With JDK 17 or newer (the example below was verified on a newer compiler with `--release 17`), run sequentially:

~~~bash
javac --release 17 PrepareWarningSample.java
java PrepareWarningSample
javac --release 17 -Xlint:text-blocks WarningSample.java
java WarningSample
~~~

The command `java PrepareWarningSample` prints:

~~~text
Wrote WarningSample.java
~~~

The `javac ... -Xlint:text-blocks` command displays the **two core messages** below (line numbers, column markers, and file paths may vary by machine/JDK):

~~~text
warning: [text-blocks] inconsistent white space indentation
warning: [text-blocks] trailing white space will be removed
2 warnings
~~~

`java WarningSample` then prints:

~~~text
...............alpha<LF>beta<LF>...............gamma<LF>
~~~

In this output, dots stand for literal spaces and `<LF>` stands for newline characters. There are exactly **15 dots** before `alpha` and **15 dots** before `gamma`, and zero dots before `beta`. The two spaces at the end of `alpha` have vanished. This proves the warnings relate directly to runtime results.

**Try further:** run `javac --release 17 WarningSample.java` without enabling the lint group. With current `javac` default settings, these two warnings do not appear, yet the resulting `String` remains the same. Enabling lint only **detects** the issue; it does not modify data or change the text block processing algorithm.

## 5. Clean Code: Keeping Indentation Consistent and Preserving Spaces When Truly Needed

Create the standalone file **`TextBlockLintClean.java`**:

~~~java
public class TextBlockLintClean {
    public static void main(String[] args) {
        String text = """
            alpha\s
            beta
            """;

        System.out.println(text.equals("alpha \nbeta\n"));
        System.out.println(
                text.replace(" ", ".").replace("\n", "|"));

        String nested = """
            red
              green
            blue
            """;
        System.out.println(
                nested.replace(" ", ".").replace("\n", "|"));
    }
}
~~~

~~~bash
javac --release 17 -Xlint:text-blocks TextBlockLintClean.java
java TextBlockLintClean
~~~

This compilation produces no `[text-blocks]` warnings. Execution output:

~~~text
true
alpha.|beta|
red|..green|blue|
~~~

Explanation:

- `alpha\s` holds exactly **one trailing space** thanks to the `\s` escape; the string equals `"alpha \nbeta\n"`.
- `alpha.|beta|` is printed by turning spaces into dots and `\n` into `|`, helping reveal whitespace that ordinary printing hides.
- The `green` line is indented two spaces deeper than `red` and `blue`, so the string contains `..green`; this is **intentional content indentation**, not a warning.
- The closing `"""` is on its own line, so each text block result ends with `\n`. If a payload requires no trailing newline, design the closing delimiter placement or string handling deliberately, then verify with `equals`.

**How to fix the case in section 4:** replace the tab before `beta` with the same leading space indentation as the other lines and delete the two trailing spaces after `alpha`. If business requirements demand two trailing spaces after `alpha`, replace them with `\s\s` and test the output with assertions rather than keeping them as invisible trailing whitespace.

## 6. Using Lint in Modern Build Workflows

### 6.1. Relevant `javac` options

| Command / option | Effect |
| --- | --- |
| `javac -Xlint:text-blocks File.java` | Enables specifically the text block whitespace warning category |
| `javac -Xlint:all File.java` | Enables all lint warning categories, which may include unrelated categories |
| `javac -Xlint:all,-text-blocks File.java` | Enables other lint categories while excluding `text-blocks`; use only with a specific reason |
| `javac -Xlint:text-blocks -Werror File.java` | Turns warnings into build errors if any warning occurs; useful for established quality gates |
| `javac --release 17 -Xlint:text-blocks File.java` | Checks Java 17 API/language compatibility while enabling text block warnings on a supporting JDK compiler |

`-Xlint:text-blocks` belongs to the **compile** step, so do not pass it after the `java` command. In `-Xlint:all,-text-blocks`, the minus sign sits **inside the list of lint categories**, unlike disabling all checks.

### 6.2. When the build should fail on warnings

If a project enforces a lint-clean codebase, you can test with:

~~~bash
javac --release 17 -Xlint:text-blocks -Werror WarningSample.java
~~~

For the file generated in section 4, `javac` prints the two warnings and then fails with an error similar to:

~~~text
error: warnings found and -Werror specified
1 error
2 warnings
~~~

With `-Werror`, the compiler exits with a non-zero exit code. File paths and warning line positions vary by environment; the message and behavior above are what to check. After fixing indentation/trailing spaces, rerun the build with the **same flags** to confirm no warnings remain. Do not silence `-Xlint:text-blocks` merely to hide signs that a data literal differs from what you intended.

### 6.3. Integrating into Gradle or Maven

In a Gradle project using **Groovy DSL**, the following configuration block adds the argument to Java compilation tasks. This is a **`build.gradle` configuration snippet**, not a standalone project:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-Xlint:text-blocks")
}
~~~

When using the Maven Compiler Plugin, pass the same option in the plugin's `configuration` section (the XML snippet below goes **inside the `maven-compiler-plugin` declaration**):

~~~xml
<configuration>
    <compilerArgs>
        <arg>-Xlint:text-blocks</arg>
    </compilerArgs>
</configuration>
~~~

Both configurations only **enable diagnostics**; they do not auto-fix files. In CI, consider `-Werror` after auditing existing project warnings and establishing build policy. When using Gradle toolchains or Maven toolchains, verify the JDK **actually used for compilation**, not just the JDK used to run the application; available warnings depend on compiler version.

## 7. Distinguishing Common Scenarios

**Scenario A — source looks aligned yet the string is shifted.** Enable whitespace rendering in your IDE and check leading tabs/spaces and the closing `"""`. Do not trust displayed column counts alone; a tab may expand to multiple columns in the editor while the compiler counts it as one character.

**Scenario B — payload must have trailing whitespace.** Write `\s` where it needs to be preserved and assert `equals(...)` against the expected string. `-Xlint:text-blocks` is neither a normalizer nor a formatter, so it cannot replace data-content tests.

**Scenario C — lines need different indentation depths.** That is completely valid when data such as JSON, YAML, or code snippets requires nested indentation. Keep the *common indentation* consistent; extra spaces for content structure remain meaningful. The warning does not mean every line must have the exact same indentation.

**Scenario D — no warnings appear, yet there is a bug.** This lint category detects only specific whitespace risks. It does not catch every newline discrepancy, escape character issue, invalid JSON/SQL, SQL injection, or encoding problem. Forgetting the mandatory newline after the opening `"""` is a **compiler syntax error**, which does not need `-Xlint:text-blocks` to catch.

**Scenario E — teammates use different editors or formatters.** Standardize indentation rules via editor settings/formatters; add exact `String` equality tests for whitespace-sensitive payloads. Running the lint in builds helps catch copy/paste edits that mix tabs and spaces or leave trailing whitespace.

**Scenario F — misunderstanding the relationship with `String.stripIndent()`.** `-Xlint:text-blocks` inspects **source syntax at compile time**. `String.stripIndent()` is a **runtime string-processing** method, not a compiler option to silence warnings. Fix the original text block when you control the source code rather than transforming the payload at runtime and masking formatting bugs.

## 8. Pull Request Review Checklist for Text Blocks

1. **Consistent indentation rule:** leading whitespace on lines in the block does not mix tabs/spaces in a way that strips margins incorrectly.
2. **No invisible trailing whitespace:** if trailing line whitespace is meaningful, escapes such as `\s` are used and results are verified.
3. **Exact actual string:** `equals` tests or byte comparisons exist whenever data is sensitive to spaces/newlines.
4. **Lint enabled:** `javac -Xlint:text-blocks` or equivalent build-tool configuration is active.
5. **Do not equate warnings with compile errors:** plain warnings still allow compilation; only `-Werror` or explicit build policy fails the build on warnings.
6. **Correct JDK version:** flags are tested on the JDK compiler used in CI/production; Text Blocks are a permanent feature and use no preview flags.

## 9. Self-Check

**1. Why can a text block indented with one tab produce a different result from 4 spaces even when an editor displays them identically?**  
Because the compiler counts a tab as **one whitespace character** when calculating incidental indentation, whereas an editor may render a tab across multiple columns.

**2. Does `-Xlint:text-blocks` automatically fix whitespace in a string?**  
No. It **emits warnings** when detecting risks; the text block rules themselves determine the `String` content.

**3. To keep exactly one trailing space on a line without using invisible trailing whitespace, what should you write?**  
Write `\s` before the newline, for example `alpha\s`.

**4. Can `\u0020` be used instead of `\s` to protect a trailing space?**  
You should not. Unicode escapes are processed early, so the generated space can still be stripped during text block whitespace processing.

**5. Which command turns the two warnings in the experiment into a build error?**  
`javac --release 17 -Xlint:text-blocks -Werror WarningSample.java`.

## 10. Official Reference Documentation

- [Oracle Java SE 25 — Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html): the **Incidental White Space**, **Trailing White Space**, and **Detecting Potential Issues with White Space** sections explain the mechanics and both `-Xlint:text-blocks` warnings.
- [Oracle Java SE 25 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): examples and guidance on indentation, tabs, line terminators, and `\s`.
- [Oracle Java SE 26 — `javac` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): the `text-blocks` lint key, `-Xlint` categories, and the `-Werror` option.
- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): specification of the feature finalized in Java 15.