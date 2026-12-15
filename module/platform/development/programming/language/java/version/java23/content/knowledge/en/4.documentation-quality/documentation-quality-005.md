# Short Code Examples with JDK Version and Execution Conditions

## 1. Goal of verifiable technical documentation

A code example in Javadoc or Markdown documentation is not just meant to **look like Java**. A good example must answer: **which JDK runs this code, are any special flags required, where does the learner create the file, what commands are run, and what result is expected?** Without those conditions, code that works on the author's machine can cause errors when copied by readers.

This lesson belongs to the **Documentation Quality** chapter in the **`JAVA_VERSION_JAVA23`** module. The module explores capabilities introduced around Java 23 that remain valuable in modern JDKs, especially **Javadoc Markdown**, tooling, libraries, and language evolution. Accordingly, the lesson focuses on **documentation principles still applicable today**, without requiring adherence to outdated preview syntaxes just to mimic the past.

After this lesson, you will be able to:

1. Write a **small, self-contained Java example with a clear goal and expected output**.
2. State the **minimum JDK**, tested JDK build, compiler target, and any genuinely required **preview/incubator/native access** flags.
3. Distinguish **illustrative** code fragments from **runnable Java files**, avoiding leaving readers guessing missing imports or wrapper classes.
4. Use **`///` Javadoc Markdown**, Markdown code fences, and **`{@snippet}`** for their intended purposes.
5. Verify examples with `javac`, `java`, `jshell`, `javadoc`, and appropriate negative tests.
6. Avoid hidden dependencies on locale, time zone, network, OS paths, secret files, or non-deterministic ordering.
7. Organize code examples in CI to catch documentation-versus-source drift.
8. Migrate examples that previously used Java 23 preview features to standardized APIs on newer JDKs when possible.

### 1.1. Minimum criteria: others must be able to reproduce it

| Information | What to state? | Why? |
| --- | --- | --- |
| **Goal** | One concrete API behavior | Avoids long examples without a clear lesson |
| **JDK** | E.g., **JDK 23+**, verified on **OpenJDK 25.0.1** | Prevents guessing the wrong version |
| **Stability** | **Standard**, **preview**, or **incubator** | Prevents wrong flags and false stability promises |
| **File** | Filename, package/class, working location | Avoids `public class` vs filename mismatch |
| **Dependencies** | JDK-only or full library coordinates and version | Prevents missing JARs/modules |
| **Commands** | Copyable on Bash/PowerShell | Avoids incompatible shell syntax |
| **Data** | Fixed inputs, encoding/locale/zone if relevant | Ensures reproducible output |
| **Expectation** | Stdout, stderr, exit status, or exception | Readers know what PASS looks like |
| **Limitations** | Demo is not a security sandbox or benchmark | Avoids overgeneralization |

**Rule:** a code snippet containing only `System.out.println(...)` **is not a complete example** if readers need types, imports, a wrapper class, and run instructions. If it is an illustrative fragment inside a method, **state explicitly**: "excerpt, does not compile standalone."

## 2. JDK versions: record the right feature and the right stage

### 2.1. Milestones that still matter

| Capability | Status in Java 23 | Value on modern JDKs | Impact on examples |
| --- | --- | --- | --- |
| **Markdown documentation comments — JEP 467** | **Standardized in Java 23** | Still supported | Use `///`, no `--enable-preview` needed |
| **Code Snippets in Java API Documentation — JEP 413** | Standard Javadoc feature since **JDK 18** | Still present in Javadoc | `{@snippet}` is not a Java 23 preview |
| **Records** | Standardized in Java 16 | Still supported | Usable in examples without enabling preview |
| **Module Import Declarations — JEP 476** | **Preview in Java 23** | **Standardized in Java 25 — JEP 511** | Distinguish flags for reproducing Java 23 vs targeting JDK 25+ |
| **Class-File API — JEP 466** | Second Preview in Java 23 | **Standardized in Java 24 — JEP 484** | Write new examples using the target JDK's standard API |
| **Stream Gatherers — JEP 473** | Second Preview in Java 23 | **Standardized in Java 24 — JEP 485** | Do not copy old preview code when no longer appropriate |
| **Scoped Values — JEP 481** | Preview in Java 23 | **Standardized in Java 25 — JEP 506** | Check signature/API changes before use |

**Do not use release year as proof a feature is still preview**. For instance, `import module java.base;` was preview in Java 23 yet **became final in Java 25**. When documentation targets JDK 25+, do not add `--enable-preview` just because the feature originated in JEP 476.

**On the other hand**, to **reproduce a Java 23 preview feature accurately**, both compiler and runtime must be **JDK 23**; a newer JDK compiler **cannot recreate preview language features of an older release** merely via `--release 23`.

### 2.2. Distinguishing three commonly conflated concepts

```text
JDK running the tool  !=  --release source/API level  !=  JVM running the program

Example:
  javac JDK 25 --release 23      -> checks source/API level 23
  class file major 67, minor 0   -> normal class targeting Java 23
  java JDK 25                    -> runs on Java 25; does not by itself prove
                                    it was tested on Java 23
```

Source can **compile with `--release 23` on JDK 25** and run cleanly on JDK 25 without **ever having been tested on JVM 23**. If documentation claims **"verified on Java 23 runtime"**, you need actual execution results from JVM 23.

### 2.3. Standard commands for three scenarios

**Example using only Java 23 stable features:**

```bash
# Requires a JDK whose javac still supports --release 23.
javac --release 23 Example.java
java Example
```

**Example using Java 23 preview, for historical study only:**

```bash
# MUST use javac AND java from JDK 23.
javac --enable-preview --release 23 Example.java
java --enable-preview Example
```

**Example using a feature finalized in JDK 25:**

```bash
# Use JDK 25+, compile source suited for Java 25.
javac --release 25 Example.java
java Example
```

These three blocks show **command patterns**. `Example.java` must actually use the APIs/syntax of the corresponding scenario; not every arbitrary file will run across all three modes.

### 2.4. `--enable-preview` is not an "enable everything" switch

- **Standard feature**: do not pass the preview flag merely because a feature appeared in a recent Java version.
- **Preview language/API**: requires the exact compiler/JVM release and flags per JDK documentation.
- **Incubator module**: usually requires `--add-modules jdk.incubator...`, **not equivalent to preview**.
- **Native access controls** or other JVM/runtime configs: have dedicated flags, not enabled automatically by `--enable-preview`.
- **Javadoc** and `///`: a **standard documentation feature/tool**, not forcing the application to run with preview enabled.

Before adding any flag to an example, read the JEP/Javadoc for **that exact JDK version** and state *why* the flag is used.

## 3. Recipe for writing a quality example

Every example should have at least five parts in order:

1. **Context/goal:** what formatting function or API usage the example tests.
2. **Run conditions:** JDK, OS when needed, filename, dependencies, preview flags, and inputs.
3. **Short, self-contained source:** no `...` in executable Java, no hidden critical imports.
4. **Run commands + expected output:** stdout/exception/exit code, rule for PASS.
5. **Limitations + negative checks:** boundary data, invalid inputs, non-applicability to production environments.

### 3.1. Documentation template to adopt in projects

```text
Example name: <one specific behavior>
Minimum JDK: <version supporting required features>
Verified JDK: <specific vendor + build>
Feature status: standard / preview / incubator
OS/shell: <note only if significant differences exist>
External libraries: none / group:artifact:version
File: <ClassName.java or relative/path>
Input: <fixed values, no secrets>

  [complete code block]

Compile: <exact command>
Run: <exact command>
Expected stdout: <fixed output>
Expected stderr/exit code: <if applicable>

Limitations: <what this snippet DOES NOT prove>
```

You do not have to repeat the full template for **every line of code in Javadoc**, yet copy/runnable examples must have all of this info **right beside them or in a clearly linked document**. Do not force readers to hunt across multiple pages to find versions and dependencies.

### 3.2. What does "short" mean?

"Short" does not mean **omitting all error checks**. Pick one behavior, minimal setup lines, and one or two easily verified assertions. For APIs with heavy prerequisites (network, TLS, database, concurrency), a **small example with explicit environment conditions** beats 50 lines of half-baked scaffolding.

| Example | Quality | Reason |
| --- | --- | --- |
| `var value = service.fetch();` without `service` | Fragment only | Cannot compile standalone |
| `Example.java` with `main` + fixed input | Runnable | Reproducible |
| File with `main`, JDK version, commands, and output | **More trustworthy** | Separates environment failures from logic bugs |
| File also testing bad inputs and stating limits | **Illustrationally complete** | Avoids equating happy path with full contract |

### 3.3. Fixed results beat machine-dependent results

Avoid patterns like:

```java
// Should not be used for fixed expected output:
System.out.println(System.currentTimeMillis());
System.out.println(java.util.Locale.getDefault());
System.out.println(System.getenv("TOKEN"));
```

Timestamps, locales, and secrets belong to the runner's environment. Replace them with **fixed inputs** or explicitly supplied `Clock`, `ZoneId`, and `Locale`. **Never** print API tokens/credentials in guides or CI logs.

## 4. First standard example: runnable file on Java 23+

### 4.1. Problem and prerequisites

Build a display label from text, stripping leading/trailing whitespace and converting to uppercase under **`Locale.ROOT`**, so output does not vary when a learner's machine uses another locale. This example **does not** access the network, filesystem, or live data.

**Prerequisites:** **JDK 23 or newer**; string handling APIs were already stable before Java 23, while the example uses **`///` Javadoc Markdown**, standardized by **JEP 467/Java 23**. No external dependencies beyond the JDK, and no `--enable-preview`.

### 4.2. Creating `VerifiedExample.java`

```java
import java.util.Locale;

/// Converts text into a normalized, display-only label.
///
/// # Example
///
/// ```java
/// String label = VerifiedExample.format("  java 23  ");
/// System.out.println(label); // [JAVA 23]
/// ```
///
/// The conversion uses [Locale#ROOT] to avoid depending on the
/// default locale of the machine running the program.
public final class VerifiedExample {
    private VerifiedExample() { }

    /// Returns a trimmed, uppercase label surrounded by brackets.
    ///
    /// @param raw the text to format; must not be blank or null
    /// @return a label such as `[JAVA 23]`
    /// @throws IllegalArgumentException if raw is null or blank
    public static String format(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("raw must not be blank");
        }
        String normalized = raw.strip().toUpperCase(Locale.ROOT);
        return "[" + normalized + "]";
    }

    /// Runs the small example using a fixed input.
    ///
    /// @param args command-line arguments (unused)
    public static void main(String[] args) {
        System.out.println(format("  java 23  "));
    }
}
```

This is a **complete file**: all imports, class name, constructor, method, and `main` are present. No `package-info.java`, database, or environment variables are needed.

**Details worth learning:**

- `import java.util.Locale;` makes the Java SE dependency explicit.
- `///` creates **Markdown documentation comments**; the fenced code block shows how to call the method.
- `[Locale#ROOT]` is a Javadoc Markdown link to `Locale`'s field (resolved by the standard doclet when generating docs).
- `raw == null || raw.isBlank()` handles null via short-circuiting before checking empty/whitespace strings.
- `Locale.ROOT` prevents default-locale case conversion surprises; the example uses ASCII input for predictable output.
- `@throws` and `@return` describe observable method conditions rather than vague claims.

### 4.3. Compiling and running

On Bash:

```bash
javac --version
java --version

javac --release 23 -encoding UTF-8 VerifiedExample.java
java VerifiedExample
```

On Windows PowerShell 5.1:

```powershell
javac --version
java --version
javac --release 23 -encoding UTF-8 VerifiedExample.java
java VerifiedExample
```

**Expected stdout:**

```text
[JAVA 23]
```

**Expected stderr:** empty under normal conditions. **Exit code:** `0`. On newer JDKs, `javac --release 23` works only if the compiler still supports target 23 (check `javac --help`); if a future JDK drops that target, use an appropriate toolchain.

### 4.4. Using source-file mode for quick runs

```bash
java VerifiedExample.java
```

`java <file>.java` predates Java 23; the Java launcher compiles source in memory to run main. It is **not equivalent** to producing `.class` files for distribution. To verify the class-file target of `javac --release 23`, run:

```bash
javap -verbose VerifiedExample
```

For compiler output targeting Java 23 **without preview**, class-file version is typically **major `67`, minor `0`**. Java 23 preview class files can be **`67.65535`** with different runtime rules; **do not** conflate the two.

### 4.5. Why a code fence in Javadoc is not a test

A **fenced code block** inside a `///` comment is **rendered as HTML code**, yet the standard doclet **does not compile or run it**. An example can render nicely even while calling a non-existent method.

To verify, use the **actual `VerifiedExample.java` file** and a test. You can compile the test in the next section or use `main` itself as a smoke test. **Never claim "Javadoc build PASSES so the example runs cleanly."**

## 5. Adding small tests covering invalid inputs too

### 5.1. `VerifiedExampleTest.java` without external frameworks

The test has two goals: verify output for valid inputs and verify **`IllegalArgumentException`** for null/blank inputs. Create `VerifiedExampleTest.java` **beside `VerifiedExample.java`**:

```java
public final class VerifiedExampleTest {
    private static void equalsText(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "expected=" + expected + ", actual=" + actual
            );
        }
    }

    private static void rejects(String raw) {
        try {
            VerifiedExample.format(raw);
            throw new AssertionError("Expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            equalsText("raw must not be blank", expected.getMessage());
        }
    }

    public static void main(String[] args) {
        equalsText("[JAVA 23]",
            VerifiedExample.format("  java 23  "));
        equalsText("[ABC]", VerifiedExample.format("abc"));
        rejects(null);
        rejects("  ");
        System.out.println("ALL_EXAMPLE_TESTS_PASSED");
    }
}
```

Run with a **JDK supporting `--release 23`**:

```bash
javac --release 23 -encoding UTF-8 \
    VerifiedExample.java VerifiedExampleTest.java
java VerifiedExampleTest
```

On PowerShell, put `javac` on a single line:

```powershell
javac --release 23 -encoding UTF-8 VerifiedExample.java VerifiedExampleTest.java
java VerifiedExampleTest
```

**Expected stdout:**

```text
ALL_EXAMPLE_TESTS_PASSED
```

If any check fails, the program throws `AssertionError` and exits with a non-zero code. This **test runs independently of `-ea`** because we throw directly rather than relying on whether Java assertions are enabled.

### 5.2. A negative example with expected outcome

**Do not merely write "null is rejected" without showing readers how to verify it.** JShell can be used:

```java
VerifiedExample.format(null);
```

**This is a snippet to run in JShell** once the class is on the classpath. In default JShell, unnamed-package classes must be visible on the classpath; you can run:

```bash
jshell --class-path .
```

However, **JShell has its own limitations when referencing classes in the unnamed package**. For a stable test, **prefer `VerifiedExampleTest.java`** in section 5.1 over environment-sensitive JShell snippets.

**Expected failure of `format(null)`:** `IllegalArgumentException` with message `raw must not be blank`. In an automated negative test, **PASS** means catching **the exact expected exception type**; not every runtime error is a good sign.

### 5.3. Do not turn examples into microbenchmarks

`VerifiedExampleTest` only verifies **correctness** of a formatting function on a few inputs. It does not measure throughput, latency, or garbage collection. For performance work, use JMH or an appropriate benchmarking harness with warmup, multiple iterations, and controlled environments; never treat a single `System.nanoTime` call as a reliable benchmark.

## 6. Generating Javadoc to verify the documentation too

With the same `VerifiedExample.java`:

```bash
javadoc -d docs \
    -encoding UTF-8 \
    -docencoding UTF-8 \
    -charset UTF-8 \
    -Xdoclint:all \
    VerifiedExample.java
```

PowerShell:

```powershell
javadoc -d docs -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -Xdoclint:all VerifiedExample.java
```

**Prerequisites:** run in a **separate practice project** with write permission for `docs`; Javadoc uses the **standard doclet** from JDK 23 or newer. No `--enable-preview` is needed for `///` Markdown comments.

Inspect `docs/VerifiedExample.html`:

1. Class and method summaries must appear.
2. The **Example** heading renders at a sensible heading level on the page.
3. The `java`-tagged code fence does not collapse into a paragraph.
4. The link to `Locale.ROOT` resolves cleanly.
5. `@param`, `@return`, and `@throws` for `format(String)` appear clearly.
6. Zero doclint errors, dangling documentation comments, or broken link targets.

**`javadoc -Xdoclint:all` does not guarantee code inside Markdown fences compiles.** Hence a quality pipeline needs both **source/test builds** and **docs builds**. For complex docs, inspect HTML in a browser and with accessibility tooling as required.

## 7. Choosing how to represent code in Javadoc

### 7.1. Three forms with different semantics

| Form | When to use | Automatically compiled/tested? |
| --- | --- | --- |
| **Code span** ``value`` in `///` | A short expression/token | **No** |
| **Markdown fenced block** | A few lines of illustrative Java or shell | **No**; doclet only renders |
| **JavaDoc `{@snippet}` — JEP 413** | Examples needing highlights/links/regions, or separate testable source | **Not auto-run**, yet external/hybrid snippets integrate easily into tests |

JavaDoc `{@snippet}` has existed since **JDK 18 (JEP 413)**, before Java 23 Javadoc Markdown. **Do not call this "Java 23 preview"** and do not pass `--enable-preview` to use it.

Another rule: if a sample is **only a method-body fragment**, label it "fragment"; if readers are meant to **copy it into a file**, include complete `import`, `public class`, and `main`.

### 7.2. Fenced block in `///`: simple and readable

```java
/// Creates a normalized display label.
///
/// Example:
///
/// ```java
/// String value = VerifiedExample.format(" java ");
/// System.out.println(value); // [JAVA]
/// ```
///
/// The example assumes [VerifiedExample#format(String)] is available.
class FencedExampleGuide { }
```

Fenced blocks fit well when showing just one or two calls without needing snippet markup. The standard doclet accepts CommonMark code fences; `{@link}` inside code spans/fences is treated as **literal text**, not resolved as a link.

**Missing prerequisites if copying those 2 lines:** they must sit inside a method/JShell and `VerifiedExample` must exist. Quality docs therefore clearly mark **this is an excerpt**, alongside a runnable file like section 4 as the verified source.

### 7.3. Inline `{@snippet}`: structured with referencing support

A Java 23+ comment can contain:

```java
/// Shows how a normalized value can be printed.
///
/// {@snippet :
///     String label = VerifiedExample.format(" java ");
///     System.out.println(label);
/// }
public final class InlineSnippetGuide { }
```

Syntax:

- `{@snippet :` starts an inline snippet; requires a **colon `:` and newline** before content.
- `/// }` closes the **inline JavaDoc tag** in the corresponding comment.
- Snippet content may contain balanced braces; `<`, `>`, and `&` do not need HTML entity escaping.
- **Read the actual Javadoc output** to confirm indentation and presentation.

Code inside the inline `{@snippet}` above still **does not auto-compile/run**. To test it, put the same logic in an executable test or choose an **external snippet** from real source. Do not pretend a snippet fragment is a standalone Java file without class/method wrappers.

### 7.4. External snippet: keeping sample code in a testable file

For long-lived examples, libraries can store **example sources** in a `snippet-files` directory beside package sources and pull them into Javadoc via `{@snippet file="..." region="..."}`.

A sample layout **learners create in their own project**:

```text
example-project/
  VerifiedExample.java
  SnippetReference.java
  snippet-files/
    FormatSnippet.java
```

Contents of `SnippetReference.java`:

```java
/// Provides an externally maintained, testable example.
///
/// {@snippet file="FormatSnippet.java" region="use"}
public final class SnippetReference { }
```

Contents of `snippet-files/FormatSnippet.java`:

```java
public final class FormatSnippet {
    public static void main(String[] args) {
        // @start region="use"
        System.out.println(
            VerifiedExample.format("  java 23 ")
        );
        // @end
    }
}
```

**This is sample code for a learner's project, not files being created by the Worker.** You can compile and verify the example source itself:

```bash
javac --release 23 -d out \
    VerifiedExample.java snippet-files/FormatSnippet.java
java -cp out FormatSnippet
```

**Expected stdout:**

```text
[JAVA 23]
```

When generating Javadoc:

```bash
javadoc -d docs -Xdoclint:all \
    VerifiedExample.java SnippetReference.java
```

The standard doclet finds external snippets via `snippet-files` per `@snippet` rules, or via `--snippet-path` when storing snippet sources elsewhere. Markers `// @start region="use"` and `// @end` display **only the relevant region**, rather than the entire wrapper class.

**Distinguish:**

- **Actual runnable example** is `FormatSnippet.main`, testable in CI.
- **Documentation-displayed example** is the `use` region selected by `@snippet`.
- One snippet file can hold multiple regions for multiple use cases, keeping region names and code synchronized.
- **Never assume the doclet compiles external snippet files**: add `javac`/tests to the pipeline explicitly.
- `--snippet-path` is a **doclet input**, not a JVM classpath when running tests.

### 7.5. Hybrid snippets and consistency

JavaDoc also permits **hybrid snippets**: a single tag containing both inline text and a pointer to an external file. The doclet verifies equivalence of both displayed portions under snippet rules, though it **does not verify runtime behavior**.

Hybrids are useful when readers want code visible right inside source comments **and** backed by testable code. However, they raise maintenance cost since two copies must stay in sync. For new examples, usually choose:

- **Inline snippet** for ultra-short examples that rarely change and have separate tests guarding the logic.
- **External snippet** when execution reliability matters, code needs imports/wrappers, or code is frequently refactored.
- **Fenced block** when displaying 2–3 calls without needing snippet directives.

### 7.6. Use inline code for tokens, not entire programs

A contract might state:

```java
/// Returns `null` only when the supplied value is missing.
///
/// Use [String#isBlank()] to check a non-null string.
class TokenGuide { }
```

In this comment:

- Backticks mark **literal Java tokens**.
- `[String#isBlank()]` is a JavaDoc-aware link.
- A long fenced block is unnecessary when referencing **a single method**.

**`@snippet` limits:** markup comments and region selectors must follow exact syntax; do not invent `@highlight`/`@replace` inside a Markdown code fence expecting Javadoc to interpret them as snippet directives.

## 8. Second example: same idea, different status across JDKs

To write durable docs, distinguish **source that can be kept** from **old preview binaries that cannot be reused**.

### 8.1. `ModuleImportExample.java`

```java
import module java.base;

public final class ModuleImportExample {
    public static void main(String[] args) {
        int sum = List.of(2, 4, 6).stream()
            .mapToInt(Integer::intValue)
            .sum();
        System.out.println("sum=" + sum);
    }
}
```

**Expected stdout:**

```text
sum=12
```

### 8.2. Two ways to run, two feature statuses

| Reproducing Java 23 history | Using JDK 25+ where finalized |
| --- | --- |
| **JDK 23** compiler and runtime | **JDK 25+**, both compiler/runtime |
| **JEP 476 — preview** | **JEP 511 — standard** |
| `javac --enable-preview --release 23 ModuleImportExample.java` | `javac --release 25 ModuleImportExample.java` |
| `java --enable-preview ModuleImportExample` | `java ModuleImportExample` |
| Class file may carry **67.65535** | Class **69.0** targeting Java 25 |

**Do not** take a 67.65535 preview class built on Java 23 and run it directly on JVM 25: the JVM refuses preview class files from a different release, even with `--enable-preview` on JVM 25. **Recompile from source** with the target release's API/syntax.

### 8.3. How to document versions accurately

An accurate note:

> "Example uses module imports, which were **preview in Java 23 (JEP 476)** and **standardized in Java 25 (JEP 511)**. Commands below target JDK 25+. To reproduce Java 23, use JDK 23 and enable preview at both compile and run time."

An **inaccurate** note:

> "Java 23 introduced `import module`, so every newer Java requires `--enable-preview`."

**Long-term principle:** verify the **final JEP, current JavaDoc, and target JDK**, rather than treating outdated preview guides as default production configs.

## 9. Stating environmental conditions when examples are not pure Java

### 9.1. Frequently overlooked conditions

| Environmental factor | When to document | How to make reproducible |
| --- | --- | --- |
| **Locale** | Sorting, uppercase/lowercase, number/date formatting | `Locale.ROOT` or explicit locale |
| **Timezone** | Parsing/formatting timestamps, calendars | `ZoneId.of("UTC")` or explicit zone |
| **Encoding** | Reading/writing text, Unicode, shell console | `StandardCharsets.UTF_8`, `-encoding UTF-8` |
| **Randomness** | Shuffling, IDs, probabilistic tests | Fixed seed **only in tests**, never for security tokens |
| **Wall clock** | Expiry, scheduling, TTL | `Clock.fixed(...)` in tests |
| **Network** | HTTP, TLS, proxy, DNS | Mock/local server or explicit URLs/ports/timeouts |
| **Filesystem** | File paths, permissions, symlinks | Dedicated demo directory and relative paths |
| **Native code** | JNI/FFM, shared libraries | OS/architecture, native-access policy, library path |
| **External dependencies** | Maven/Gradle libraries | Exact version, repository, license, dependency resolution |
| **Concurrency** | Virtual threads, scheduling, cancellation | Result assertions, no fixed execution-order assumptions |

**Avoid examples using real credentials in lessons.** When authentication is needed, use fake tokens or test doubles rather than asking learners to paste secrets into source. **Never** enable `trust-all` TLS or skip certificate validation just to make a demo "run quickly".

### 9.2. Fixing dates and times

A Java 23+ example whose output does not depend on the machine clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public final class FixedClockExample {
    public static void main(String[] args) {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-02T03:04:05Z"),
            ZoneOffset.UTC
        );
        System.out.println(Instant.now(clock));
    }
}
```

**JDK:** Java 23+ (all APIs used here were standardized before Java 23). **External libraries:** none. **Expected stdout:**

```text
2026-01-02T03:04:05Z
```

Run:

```bash
javac --release 23 FixedClockExample.java
java FixedClockExample
```

**Do not put parameterless `Instant.now()` inside a fixed expected-output test.** `Clock.fixed(...)` turns time input into an explicitly controlled dependency.

### 9.3. Should OS/shell details be documented too?

If an example only uses single-line `javac` and `java`, commands look alike on Bash and PowerShell. When needed:

- **Bash**: trailing `\` for line continuation.
- **PowerShell**: use a **single line** (or PowerShell backtick continuation, which easily breaks with trailing spaces).
- **Windows paths**: `C:\...` differs from POSIX paths; use relative paths whenever possible.
- **Exit code**: Bash uses `$?`; PowerShell uses `$LASTEXITCODE` for external executables—understand how that differs from PowerShell's `$?`.

Never display a multi-line Bash block labeled "works in every terminal". **Copyable commands that fail to run are a documentation bug**, even when the Java code is valid.

## 10. Diagnosing "works on my machine" examples

| Symptom | Likely cause | Fix in documentation |
| --- | --- | --- |
| `cannot find symbol` on `List` or `Collectors` | Missing `import` or module import used on unsupported target | Supply **full imports**; state module-import preview/final status |
| `class X is public, should be declared in a file named X.java` | Filename differs from `public class` | State exact **filename** |
| `Could not find or load main class` | Wrong `-cp`, package, or output directory | Specify **classpath root** and binary class name |
| Java 21 compiles `///` sources yet docs fail | JavaDoc Markdown unsupported before JDK 23+ | Require **JDK 23+** toolchain to build Markdown Javadoc |
| `@snippet` shows raw text / missing code | Tag in code span, bad syntax, or not processed by standard doclet | Move tag outside literal code, check `{@snippet}` |
| `cannot find snippet file` | Missing `snippet-files` or wrong `--snippet-path` | Publish/include snippet source and verify path |
| Markdown fence looks good yet test does not run | Code in fence is **not compiled by Javadoc** | Add runnable file or tested external snippet |
| `invalid source release ... with --enable-preview` | Compiler and preview release target mismatch | Pick matching JDK or update source to final API |
| `UnsupportedClassVersionError` for `67.65535` | Java 23 preview class run on wrong JVM or without preview flag | Recompile or use exact JDK 23 + runtime flag |
| Expected output prints today's date | Directly calling wall clock | Inject `Clock.fixed(...)` |
| Expected output differs across machines | Locale, zone, encoding, file path, or iteration order | Make those dependencies explicit |
| Tests pass yet Javadoc warnings grow | Missing `@param`, broken links, split doc comments | Enable doclint and fix before publishing |
| Bash `\` multiline command fails in PowerShell | Wrong shell syntax | Provide single-line Windows equivalent |
| Example asks for real token or disables TLS verify | Unsafe demo design | Replace with test double/local mock; keep validation |

### 10.1. Java source errors and Javadoc errors are two different categories

The **Java compiler** answers "is this program valid under this source/API level?". The **Javadoc standard doclet** answers "can documentation comments render HTML, and are tags/links valid to the degree it checks?".

Example:

```java
/// Example:
///
/// ```java
/// int result = DoesNotExist.calculate(2);
/// ```
public class DocOnlyExample { }
```

The source above **compiles normally** (since `DoesNotExist.calculate` is just **text in a doc comment**), and Javadoc **renders the code fence**. Yet the call cannot execute because `DoesNotExist` does not exist. That is why docs must **tie to real files/tests**, not merely "look at HTML to see code".

### 10.2. Block tag errors in JavaDoc Markdown

A `///` documentation comment **must be line-contiguous**. To insert blank space **within the same comment**, write a line prefixed with `///`:

```java
/// Returns the parsed value.
///
/// The input must be a decimal integer.
///
/// @param raw the text to parse
/// @return the parsed integer
public static int parse(String raw) {
    return Integer.parseInt(raw);
}
```

This is a **method fragment** that must sit inside a class to compile; it illustrates `///` layout and `@param`/`@return`. **Do not** leave an unprefixed blank line between the two sections: that splits the comment, and the top part may detach from the declaration.

**Ordering:** main description first, `@param`/`@return`/`@throws` block tags afterward. Content after the first block tag belongs to the block-tag section rather than starting a new main-description paragraph.

### 10.3. Unspecified expectations in negative tests

Saying "try null input and see an error" is **too vague**:

- Specify **`IllegalArgumentException`**, not just any `Throwable`.
- State the **message** if the contract controls it.
- Keep the input fixed.
- Distinguish errors **intentionally detected by the application** from errors caused by **missing classpath, JVM flags, or JDK version**.

In `VerifiedExampleTest`, `rejects(...)` is a **passing negative test** when the method throws `IllegalArgumentException`. An unexpected `NullPointerException` or `NoClassDefFoundError` is not a PASS for this test.

### 10.4. Access-permission documentation bugs

`Files.readString(Path.of("config.txt"))` can be completely valid code yet **fail to run** because `config.txt` does not exist. If docs require a file, supply **sample content**, path, and where to run the command. Same for:

- JDBC: database URL/schema, mock credentials, and permissions.
- TLS: certificate, truststore, hostname, and policy.
- HTTP: local server/port, timeout, mock, proxy.
- JNI/FFM: native library, OS/architecture, native-access flags.

For introductory tutorials, **choosing pure-JDK, zero-I/O examples** helps learners focus on one API rather than debugging infrastructure.

## 11. CI workflow for verifying reproducibility

### 11.1. A small pipeline with three control gates

```text
         README / Javadoc / code examples
                       |
               1) Compile source
                  --release 23
                       |
               2) Execute tests
                  stdout/exit code
                       |
               3) Generate docs
                  doclint / links
                       |
                  Review HTML
                       |
                  READY TO MERGE
```

To reproduce the `VerifiedExample` case in a practice project:

```bash
# Bash: stop when any command fails.
set -e
javac --release 23 -encoding UTF-8 \
    VerifiedExample.java VerifiedExampleTest.java
java VerifiedExampleTest
javadoc -d docs -Xdoclint:all \
    -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
    VerifiedExample.java
```

On **Windows PowerShell 5.1**, check `$LASTEXITCODE` after each external tool:

```powershell
javac --release 23 -encoding UTF-8 VerifiedExample.java VerifiedExampleTest.java
if ($LASTEXITCODE -ne 0) { throw 'javac failed' }

java VerifiedExampleTest
if ($LASTEXITCODE -ne 0) { throw 'tests failed' }

javadoc -d docs -Xdoclint:all -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 VerifiedExample.java
if ($LASTEXITCODE -ne 0) { throw 'javadoc failed' }
```

**Prerequisites:** these are **commands for a practice project with file write access**, not a task for the Worker to run in the current repository. If an output directory already exists for Javadoc, pick `docs-new` to avoid mixing stale artifacts. To **fail builds on warnings**, evaluate `javadoc -Werror` and triage warnings properly instead of turning off checks wholesale just to publish.

### 11.2. Three test lanes that often need separation

| Lane | Toolchain | Goal |
| --- | --- | --- |
| **API floor** | `javac --release 23` compiler (if supported) | Proves source uses no Java SE API newer than 23 |
| **Runtime floor** | **Actual JVM 23** if product supports Java 23 | Proves live execution on the minimum release |
| **Current JDK** | JDK 25/26/27 per organization policy | Catches regressions, API changes, warning/doc differences |

Do not merge **API floor** and **runtime floor** into one assertion. `--release 23` verifies the compiler target; **it does not replace** running the program on an actual JVM 23.

If Java 23 is no longer among the product's supported runtimes, **you do not need to keep a production Java 23 CI lane**; state clearly "syntax requires Java 23+, runtime verified on JDK 25+". Clarity beats maintaining an unsupported old runtime without real demand.

### 11.3. Test not only `main`, test what is "visible"

For `javadoc`, verify:

1. Summary and API descriptions are accurate and not lost from split `///` comments.
2. Links such as `[Locale#ROOT]` open the right API.
3. Code fences and `{@snippet}` render as expected.
4. `@param`, `@return`, `@throws` are not misplaced.
5. External snippet files, region markers, and `--snippet-path` are configured properly.
6. No unsafe HTML markup or secret data enters the docs.

Avoid **byte-for-byte full-HTML snapshots** unnecessarily: CSS, navigation structure, and heading levels can change across JDK/doclet versions. Check **content and logical structure** first, then check visual styling if the product mandates UI conformance.

### 11.4. Self-grading acceptance table

| ID | Check | PASS condition |
| --- | --- | --- |
| **D01** | JDK version and stability stated? | Clear Java 23+ stable, preview where needed |
| **D02** | Filename and `public class` match? | `VerifiedExample.java` contains `VerifiedExample` |
| **D03** | `javac --release 23` | Compiles cleanly with a target-supporting JDK |
| **D04** | Run `java VerifiedExample` | Stdout is exact `[JAVA 23]` |
| **D05** | Run `java VerifiedExampleTest` | `ALL_EXAMPLE_TESTS_PASSED` |
| **D06** | Null/blank inputs | `IllegalArgumentException` per contract |
| **D07** | Generate Markdown Javadoc | HTML displays class/method docs |
| **D08** | Code fence and link | Code block and `Locale.ROOT` link present |
| **D09** | External snippet in sample project | `FormatSnippet` prints `[JAVA 23]` |
| **D10** | Test JDK 25 final module imports source | `sum=12`, no preview flag |
| **D11** | Read `javap` when checking target version | Distinguishes `67.0` from `67.65535` |
| **D12** | Document limits and assumptions | Does not treat demo as security/benchmark |
| **D13** | Windows commands | Equivalent PowerShell guidance included |
| **D14** | Output and test artifact hygiene | No overwriting real files or leaking secrets |

**D07–D09** require learners to have a separate project to generate HTML and compile snippet sources. Checking Markdown text or `javadoc` exit codes alone is insufficient to declare documentation UX flawless.

## 12. Editorial rule to prevent long-term rot

### 12.1. Code and explanation must share a single source of truth

If a library API has:

```java
public static String format(String raw) {
    // ...
}
```

then the code sample must call **`format(String)`** on the real class, and tests must execute **that exact call**. When the library renames a method, docs should be reviewed/compiled in the same commit; avoid duplicating one example across multiple READMEs, blogs, and JavaDocs where they inevitably diverge.

**Prefer:** external `@snippet` from real sources, tested in CI, linking docs to example files where possible. Yet do not force a two-line fragment into a heavyweight repository subproject solely for the appearance of "automation".

### 12.2. "Works everywhere" comments are too broad

Instead of:

> "Works on any Java and any operating system."

Write:

> "Uses Java SE APIs and `///` Markdown docs supported from **JDK 23**. Verified on **OpenJDK 25.0.1**, with zero external dependencies and fixed inputs. Behavior across all JDK vendors/OSes is not claimed."

State **the verified scope**, rather than projecting onto every environment. If users need multi-OS support, add a matrix test in CI.

### 12.3. When examples grow long

If code requires heavy TLS/database/config setup, split it into:

- **Short Javadoc examples** demonstrating only the method.
- **A separate sample project** with tests, dependencies, README, and scripts.
- **Links** from API docs to the sample project pinned by a reliable version tag/commit.

In Markdown Javadoc, readers primarily want to understand the **API contract**. A 100-line startup scaffold buries the core information and increases maintenance burden.

### 12.4. Updating examples when the JDK changes

When changing the target JDK:

1. Check JEPs/Javadoc/release notes for the feature.
2. Determine whether the code uses stable, preview, or incubator APIs.
3. Recompile with the new appropriate `--release`.
4. Re-run unit tests and negative tests.
5. Generate Javadoc with the new standard doclet and inspect links/snippets.
6. Update **Verified JDK** while keeping minimum-version info **accurate**.
7. If a preview feature finalized, remove preview flags **after updating source/logic**, not merely changing explanatory text.
8. If a feature was withdrawn, never advertise the snippet as production-ready.

These steps apply to all Java features, not only Javadoc Markdown.

## 13. Practical exercises and guided answers

### Exercise 1 — Supplying run conditions

Documentation contains only:

```java
System.out.println("hello".toUpperCase());
```

Rewrite the **minimum information** so learners can run a complete program.

**Hint:** declare file `GreetingExample.java`, create `public final class GreetingExample` with `public static void main`, state minimum JDK, zero external libraries, `javac`/`java` commands, and stdout `HELLO`. The one-liner above **is not a full source file**.

### Exercise 2 — Truthful version claims

An author compiles with **JDK 25 `javac --release 23`** and runs on JVM 25. Can they write "verified on Java 23 runtime"?

**Answer:** **no**. The compiler checks source/API level 23, yet the actual JVM is 25. Write "source compiled with `--release 23` on JDK 25; runtime tested on JDK 25", or actually run on JVM 23 if minimum-runtime proof is required.

### Exercise 3 — Picking the right flags

Two examples:

1. `///` Javadoc, `String.strip`, and `Locale.ROOT`.
2. `import module java.base;` using **JDK 23** compiler/JVM.

Which example needs `--enable-preview`?

**Answer:** example 1 **does not**; example 2 **needs** `javac --enable-preview --release 23` and `java --enable-preview` when reproducing Java 23 preview. When using module imports on **JDK 25+** where finalized, no preview flag is needed.

### Exercise 4 — Code fences are not tests

Documentation contains:

```java
/// ```java
/// MissingApi.doWork();
/// ```
class DocumentationOnly { }
```

Why might `javac` and `javadoc` succeed even though the example is broken?

**Answer:** `MissingApi.doWork()` is only **Markdown text inside a comment**, not an executable Java call. Move the logic into a compilable/runnable source file or test, or label it explicitly as non-runnable pseudocode.

### Exercise 5 — Making output predictable

Convert:

```java
System.out.println(java.time.Instant.now());
```

into a program with **deterministic stdout**.

**Hint:** use `Clock.fixed(Instant.parse("2026-01-02T03:04:05Z"), ZoneOffset.UTC)` and `Instant.now(clock)` as in section 9.2. Record JDK requirements and expected stdout.

### Exercise 6 — Writing intentional negative tests

Test `VerifiedExample.format(null)` and `VerifiedExample.format("  ")`.

**Answer:** both must throw **`IllegalArgumentException`** with message `raw must not be blank`. The test PASSES when catching the exact exception; a `ClassNotFoundException` from a bad classpath must not count as a PASS.

### Exercise 7 — Choosing external snippets

A team frequently changes the implementation of `VerifiedExample.format`. They duplicated sample code across 5 Javadoc pages and only checked that HTML rendered. How should they improve?

**Hint:** keep a **single example source** in `snippet-files` or project tests, define regions for the Javadoc pages to reference, and compile/test the example in CI. For 1–2 line fragments, inline snippets can remain if **tests protect the logic**.

### Exercise 8 — Distinguishing snippet path from classpath

`javadoc --snippet-path samples` finds the external example, yet `java FormatSnippet` reports class not found. Why?

**Answer:** `--snippet-path` only helps **the doclet locate snippet sources**; the JVM needs compiled `.class` files and a proper **classpath/module-path**, e.g., `javac -d out ...` then `java -cp out FormatSnippet`.

### Exercise 9 — Commands across two operating systems

A Bash command spans three lines connected with `\`. A team copies it into PowerShell 5.1 and it fails. Does the Java source need fixing?

**Answer:** not necessarily. Fix the **shell instructions**, provide a **single-line** `javac`/`javadoc` command for PowerShell, and note where each runs. Do not confuse shell parsing errors with Java API bugs.

### Exercise 10 — Preview status and binary compatibility

A Java 23 preview class has class-file version **67.65535**. After the feature finalizes in Java 25, will copying the old class to JVM 25 with `--enable-preview` work?

**Answer:** no. JVM 25 rejects preview class files from **release 23**. **Recompile from source** under Java 25 syntax/APIs and test; if the app uses only final features, do not enable preview just to carry old artifacts forward.

### Exercise 11 — Infrastructure prerequisites

You must include a TLS handshake example in API docs. List prerequisites that must not be omitted.

**Hint:** JVM/JDK/provider, TLS version, hostname/SNI, truststore and valid certificate, TLS termination point, port, timeout, native/provider flags if applicable, expected handshake outcome, and how to avoid exposing private keys/credentials in docs. If the lesson only illustrates Javadoc Markdown, prefer an example without TLS infrastructure setup.

### Exercise 12 — Testing documentation across JDK upgrades

API docs were generated with JDK 23, then the doclet was upgraded to JDK 27. Should CSS class, attribute ordering, or HTML whitespace differences immediately be treated as functional bugs?

**Answer:** no. Verify **summaries, headings, code blocks/snippets, Java API links, tags, accessibility, and live example correctness**. Record the JDK version used to build docs, and reserve golden HTML snapshots for cases where they are truly needed.

### 13.1. Scoring rubric for example documentation

| Component | Points | Criteria |
| --- | ---: | --- |
| **Versions and conditions** | 20 | Minimum JDK, tested JDK, feature status, dependencies, flags |
| **Source code** | 20 | Short, complete when marked runnable, accurate imports/filename |
| **Run commands** | 15 | Copyable, clear shell/paths/classpath |
| **Output and errors** | 15 | Expected stdout/exception/exit code, fixed inputs |
| **Tests and Javadoc** | 15 | Source/tests run, `javadoc` + doclint, links/snippets |
| **Limits and safety** | 10 | Does not overclaim scope, no leaked secrets or disabled TLS verify |
| **JDK maintenance** | 5 | Preview/final updated, no conflated runtime targets |
| **Total** | **100** | Independently verifiable via table D01–D14 |

## 14. Pull request submission checklist

```text
[ ] Clearly states one behavior the example proves
[ ] Records minimum JDK, tested JDK, and vendor/build
[ ] Classifies feature: standard, preview, or incubator
[ ] For JDK 23+ Markdown Javadoc, does not enable preview just for ///
[ ] Every runnable class has exact filename, imports, package, main
[ ] Non-runnable fragments are explicitly labeled as illustrative
[ ] Has fixed inputs, expected stdout, and error/exit-code expectations
[ ] Avoids wall clock, default locale, or unseeded randomness in output checks
[ ] Avoids real secrets, trust-all TLS, or unintended filesystem side effects
[ ] Bash and PowerShell commands do not mix line-continuation syntax
[ ] Distinguishes java --version, javac --version, and --release
[ ] Has positive and negative tests for key contract rules
[ ] Source/external snippet compiled and tested, not merely rendered nicely
[ ] javadoc generates output; doclint, JavaDoc links, and snippet regions work
[ ] /// documentation comments are contiguous, losing no content to blank lines
[ ] CI runs on a supported JDK, testing runtime floor if required
[ ] Does not copy old preview binaries across major JVM releases
[ ] Documents applicability limits; does not treat demo as benchmark or sandbox
[ ] Updates source, tests, docs, and version notes when API/JDK changes
```

## 15. Authoritative references and verification sources

- [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` Javadoc Markdown standardized in **Java 23**.
- [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): CommonMark code fences, JavaDoc links, and `{@snippet}` inside `///` comments.
- [Oracle JDK 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): rules for JavaDoc tags, snippets, links, comments, and output structure.
- [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): `{@snippet}` supported since **JDK 18**, not a Java 23 preview.
- [Oracle JDK 23 — Programmer's Guide to Snippets](https://docs.oracle.com/en/java/javase/23/javadoc/snippets.html): inline, external, hybrid, `snippet-files`, regions, and snippet testing principles.
- [Oracle JDK 23 — `javadoc` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): `-d`, encoding, `-Xdoclint`, `-Werror`, and standard doclet.
- [Oracle JDK 23 — `javac` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `--release`, `--enable-preview`, and compiler behavior.
- [Oracle JDK 23 — `java` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html): source-file mode and launching programs.
- [OpenJDK — JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476): module import **preview status in Java 23**.
- [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): module import **standardized in Java 25**.
- [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) and [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): two Java 23-era APIs standardized in **Java 24**, helping update older code examples.
- [Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): reference for `{@snippet}` and Markdown docs on current JDKs.
- [Oracle JDK 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): verify standard/preview milestones before documenting flags.

**Summary:** A trustworthy Java example must be **short yet reproducible**: filename, minimum JDK, tested JDK, dependencies, flags, compile/run commands, and **expected output** must all be explicit. In Java 23, `///` Markdown Javadoc is **standard** (JEP 467); `{@snippet}` has existed since JDK 18 (JEP 413). **Fenced code and snippets only present code** without guaranteeing execution; proving correctness requires real source and tests. When migrating previews like Java 23 module imports to final Java 25, **recompile and test under the newer JDK** rather than carrying old preview classes or unnecessary flags forward.
