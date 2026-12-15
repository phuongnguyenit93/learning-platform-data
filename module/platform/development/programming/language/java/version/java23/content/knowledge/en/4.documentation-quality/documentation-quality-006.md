# Verifying Snippets via Separate Compilation or Tests: from Markdown Javadoc to Reliable CI

> **Chapter:** Documentation Quality  
> **Module:** `JAVA_VERSION_JAVA23` — examines improvements introduced around Java 23 that remain valuable in modern Java, especially **Javadoc Markdown, tooling, and libraries**; distinguishes standardized APIs from preview/incubator features to choose the right mechanism for the target JDK.  
> **Status:** verified on **2026-11-29** against **Oracle JDK 27** documentation. `{@snippet}` has been an **official feature since JDK 18 (JEP 413)**; Markdown documentation comments `///` have been an **official feature since JDK 23 (JEP 467)**. **No** `--enable-preview` or `--add-modules` is needed for these two mechanisms. Checks should run on a vendor-supported JDK toolchain; do not recommend building new production systems on JDK 23, whose feature-release lifecycle has ended.

## 1. The real-world problem: good-looking docs do not guarantee working code

An example in API documentation can look completely plausible:

```java
var result = Integer.parseInt("12x");
System.out.println(result); // "12" — WRONG: NumberFormatException
```

The Markdown parser still renders the code to HTML. `javadoc` can still produce a valid API page. DocLint may emit zero errors, because **the example's Java content is neither compiled nor executed**. Users copying the code will hit errors or results contradicting the description.

Other frequent failures:

- Example calls a **renamed method** after a dependency upgrade.
- Snippet file contains **syntactically broken** Java source, yet Javadoc embeds the text anyway.
- Code **compiles yet behaves wrongly** regarding `null`, Unicode, time zones, currency, or exceptions.
- API documentation changed while an **old snippet** still shows the previous return type, default value, or exception contract.
- Example relies on a **JDK 23 preview API** when production already moved to the **final API** in JDK 24/25; running it demands obsolete flags.
- External file contains valid logic yet Javadoc **points to the wrong `region`** or an outdated file, showing readers something different from what is tested.
- A **fenced Java block** inside Markdown `///` is literal text—it **does not automatically become a compilable `.java` file**.

**Topic:** "Verifying Snippets via Separate Compilation or Tests". The goal is to build **independent yet linked verification layers** so Javadoc examples stay **up-to-date, runnable, and accurately displayed**.

### 1.1. Six mandatory quality questions

| Question | How to verify | Must NOT be inferred from |
|---|---|---|
| **Is the API source file valid?** | `javac` on actual source. | Javadoc HTML exists. |
| **Does the snippet file have valid syntax/types?** | `javac` with exact dependencies/JDK target. | Standard Doclet found the file. |
| **Does the example code behave correctly?** | Test assertions, smoke/integration tests, exception/output checks. | Successful compilation. |
| **Does Javadoc reference the right file/region?** | Run `javadoc`, check file/region errors, inspect rendered HTML. | Test source ran cleanly. |
| **Is the displayed code the tested code?** | Single source of truth, or verify **hybrid snippet**/synchronization. | Two blocks looking similar in a pull request. |
| **Is the real Java release compatible?** | JDK release, `javac --release`, runtime matrix, dependency graph. | Java version on the author's laptop. |

Thus **"compile PASS"**, **"test PASS"**, and **"Javadoc PASS"** are **three separate claims**, alongside snippet-mapping and compatibility checks.

## 2. What Javadoc guarantees — and what it does not

Two current mechanisms relate to this lesson:

1. **JEP 413 (JDK 18):** `{@snippet ...}` inserts **inline**, **external**, or **hybrid** code blocks with markup for regions, links, highlights, and replacements.
2. **JEP 467 (JDK 23):** `///` lines enable **Markdown** in Javadoc, including backtick code spans and fenced code blocks; Javadoc tags like `{@snippet}` remain processed **outside literal code regions**.

The [Oracle JDK 27 doc-comment specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) clearly specifies how the Standard Doclet locates snippets and handles markup. The [Oracle Programmer's Guide to Snippets](https://docs.oracle.com/en/java/javase/22/javadoc/programmers-guide-snippets.html) states directly: **the Standard Doclet does not compile or test snippets**, instead providing mechanisms for external tools to do so.

| Capability | `javadoc` / Standard Doclet | `javac` | Test runner |
|---|---|---|---|
| Extract files/regions and emit HTML | **Yes** | No | No |
| Validate `{@snippet}` tag / region reference syntax | **Yes**, per doclet spec | No | No |
| Check Java types, imports, accessibility inside example code | **Not automatically** | **Yes**, when code is a valid compilation unit | Indirectly via compile step |
| Check output, nulls, exceptions, state, and side effects | **No** | No | **Yes**, when tests are written properly |
| Verify docs block renders as author intended | Partial; needs **HTML review** | No | Can add snapshot/semantic assertions |
| Guarantee compatibility across all JDKs | **No** | Per target release only | Must run matrix across supported runtimes |

### 2.1. Why DocLint is not "JUnit for example code"

`javadoc -Xdoclint:all -Werror` is helpful for catching **doc syntax, HTML, accessibility, reference, and missing-doc issues**. Yet a line like:

```java
int result = 1 / 0;
```

can be **rendered** without DocLint flagging bad logic. Even a compilable example with `int denominator = 0; int result = 1 / denominator;` still throws `ArithmeticException` at runtime.

**DocLint's maximum guarantee:** **structural documentation quality** within its scope, **not** the runtime semantics of example code. Treat DocLint, `javac`, and unit/integration tests as **distinct gates** in CI.

## 3. Choosing snippet types based on testability

| Presentation style | In-source example | Real code reuse | Testing strategy |
|---|---|---|---|
| **Markdown code span** | ``String.isBlank()`` | Just text inside a sentence. | Review API name, link/DocLint if needed; do not "compile code spans". |
| **Markdown fenced block** | `///` comment contains a triple-backtick block labeled `java`. | Text sits inline in comment; may lack imports/class/context. | Move example into real code and tests, or use an extractor pipeline with managed wrappers. |
| **Inline `{@snippet}`** | `{@snippet lang="java" : ... }` | Content inside docs; needs extractor/template to compile. | For a few lines, review + separate parser/test; externalize when logic matters. |
| **External `{@snippet file=...}`** | `{@snippet file="SnippetCases.java" region="happy"}` | **Yes**, points to an external source file. | **Compile/run the source file**, then Javadoc pulls a tested region. |
| **Hybrid `{@snippet file=... : ...}`** | Contains both inline text and external file. | Yes, though two texts must stay synced. | Doclet **compares** inline and external results, failing on mismatch; still test external source separately. |

**Default recommendation:** for public APIs with important Java examples, use **external snippets from test source**, or treat test fixtures as the single source of truth. Inline snippets and Markdown fenced blocks remain handy for brief illustrations, yet **do not protect examples from breaking during refactors**.

### 3.1. `{@snippet}` forms still applicable in JDK 27

~~~~java
/// API description and short example.
///
/// {@snippet lang="java" :
/// System.out.println("Hello");
/// }
///
/// Example in an external file:
/// {@snippet file="SnippetCases.java" region="happy"}
///
/// Entire external class example:
/// {@snippet class="SnippetCases"}
public final class Illustration {
    private Illustration() {}
}
~~~~

The code above illustrates **syntax**; for external tags to work, learners must have **matching files on the snippet search path**. `class=` targets a Java source file by class name, while `file=` targets any file (possibly non-Java). `file="SnippetCases.java"` is chosen in this lesson for transparency and straightforward path mapping.

**Constraint:** when a Markdown code span/fence contains `{@snippet ...}`, the doclet treats it as **literal text**, not a snippet directive. Place the tag outside literal regions to render a real snippet.

## 4. Testing architecture: example code as part of the test suite

Rather than duplicating Java code in docs and writing separate tests with roughly similar semantics, structure it like this:

```mermaid
flowchart TD
    A["API source: Slug.java"] --> B["javac: compile API"]
    C["Test source: SnippetCases.java with @start/@end"] --> D["javac: compile snippet/test"]
    B --> D
    D --> E["java: run assertions and exception cases"]
    A --> F["javadoc: parse docs"]
    C --> F
    F --> G["HTML: snippet extracted from exact region"]
    E --> H["CI release gate"]
    G --> H
    H --> I["Public documentation artifact"]
```

The practice code below **needs no Maven, Gradle, JUnit, or external libraries**. We use:

- JDK 23+ for `///` and `{@snippet}`.
- Java API `Slug.normalize(String)` with a clear contract: strips outer whitespace, lowercases under `Locale.ROOT`, collapses **ASCII whitespace** between words into `-`, and rejects blank strings.
- **SnippetCases.java**, compiled by the compiler and run by the JVM; inside it are **two named regions** extracted by Javadoc.
- The exact same **test file** holds the displayed code, leaving no duplicate copy to go stale.

## 5. Sample project structure for learners to build

```text
docs-snippet-lab/
├── src/
│   ├── main/java/demo/docs/Slug.java
│   └── test/java/demo/docs/SnippetCases.java
└── build/                     # created when running commands below
    ├── classes/
    ├── test-classes/
    └── docs/
```

**Location explanation:** `SnippetCases.java` sits in **test sources**, **excluded from the library's runtime JAR**. Javadoc finds it via `--snippet-path src/test/java/demo/docs`. That points to the **directory directly containing** `SnippetCases.java`; this avoids package-hierarchy confusion and compiles test sources using familiar workflows.

In real build tools, you can substitute Javadoc's standard `snippet-files` layout; the [JDK 27 Javadoc tool docs](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) confirm the Standard Doclet searches **package-local `snippet-files` first**, followed by paths given to `--snippet-path`. Avoid leaving **two files with the same name and different contents** in both places, which obscures which source gets rendered.

### 5.1. Creating the practice directories on the learner's machine

```bash
mkdir -p docs-snippet-lab/src/main/java/demo/docs
mkdir -p docs-snippet-lab/src/test/java/demo/docs
cd docs-snippet-lab
mkdir -p build/classes build/test-classes build/docs
java -version
javac -version
javadoc --version
```

The `Slug.java` and `SnippetCases.java` files below are **content learners create on their own**, **not** files written by the worker into the lesson repository during STEP 4. Use a supported JDK toolchain such as **JDK 25 LTS or JDK 27**, while `javac --release 23` enforces the demo's minimum API/language target.

## 6. Documented real source: `Slug.java`

File `src/main/java/demo/docs/Slug.java`:

~~~~java
package demo.docs;

import java.util.Locale;
import java.util.Objects;

/// Normalizes a display label into a URL-friendly slug.
///
/// Rules:
///
/// - Strips outer whitespace using `String.strip()`.
/// - Converts deterministically to lowercase with `Locale.ROOT`.
/// - Collapses consecutive **ASCII whitespace** into `-`.
/// - Rejects `null` and whitespace-only strings.
///
/// Success example drawn from **actual test source**:
///
/// {@snippet file="SnippetCases.java" region="happy"}
///
/// Invalid-input test example:
///
/// {@snippet file="SnippetCases.java" region="blank"}
public final class Slug {
    private Slug() {}

    /// Converts a label into a slug.
    ///
    /// @param raw input label, must not be `null` or empty after trimming
    /// @return lowercase slug with ASCII whitespace groups replaced by `-`
    /// @throws NullPointerException if `raw` is `null`
    /// @throws IllegalArgumentException if no characters remain after `strip()`
    public static String normalize(String raw) {
        String value = Objects.requireNonNull(raw, "raw").strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("raw must contain text");
        }
        return value.toLowerCase(Locale.ROOT).replaceAll("\\s+", "-");
    }
}
~~~~

**API contract note:** Java regex `\\s+` in `java.util.regex.Pattern`'s default mode matches common ASCII whitespace characters; for arbitrary Unicode inputs, `String.strip()` and `\\s` do not necessarily classify the exact same character set. Production systems must explicitly decide **Unicode whitespace/normalization, diacritics, percent-encoding, and URL safety**. This demo limits scope to ASCII examples so test outcomes are transparent; **do not** label it a full multilingual slugifier.

**Why place snippets on the class documentation?** Users need to see **how to call** the API, not an implementation pasted into docs. Test snippets compile separately while production classes hold only the contract and behavior.

## 7. Executable test source: `SnippetCases.java`

File `src/test/java/demo/docs/SnippetCases.java`:

~~~~java
package demo.docs;

public final class SnippetCases {
    private SnippetCases() {}

    private static void happyPath() {
        // @start region=happy
        String result = Slug.normalize("  Hello   Java  ");
        if (!"hello-java".equals(result)) {
            throw new AssertionError("Unexpected slug: " + result);
        }
        // @end region=happy
    }

    private static void rejectsBlank() {
        // @start region=blank
        try {
            Slug.normalize("   ");
            throw new AssertionError("Expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            // Passing test path: rejects whitespace-only input.
        }
        // @end region=blank
    }

    private static void rejectsNull() {
        try {
            Slug.normalize(null);
            throw new AssertionError("Expected NullPointerException");
        } catch (NullPointerException expected) {
            // Contract verified.
        }
    }

    public static void main(String[] args) {
        happyPath();
        rejectsBlank();
        rejectsNull();
        System.out.println("SNIPPET TESTS PASSED");
    }
}
~~~~

**Four sound design choices:**

1. It is a **complete Java compilation unit**: package, class, methods, balanced braces, and a `main` runner.
2. **Markup comments** `// @start region=happy` / `// @end region=happy` (and `blank`) are Javadoc snippet syntax: **stripped from HTML snippet output**, yet the enclosed code compiles and runs normally as plain Java comments.
3. Tests avoid Java `assert ...;` so they do not depend on `-ea`. When expectations fail, throwing `AssertionError` forces a non-zero exit code.
4. Both **Javadoc-referenced** regions are **executed by the JVM** from `main`. Testing null adds extra contract protection even when not shown in docs.

**Verification boundary:** code inside `happy` accesses `Slug` from the same package. Copying those two lines into JShell or a different package without imports changes the context. That is why **compiling full source files** beats forcing snippet text to stand alone in every situation.

## 8. Mandatory three-command pipeline: `javac → java → javadoc`

Run from `docs-snippet-lab` created in section 5. Examples below use **Bash on Linux/macOS** with **JDK 23+** from a supported vendor. They are learner instructions, **not executed by the worker** during STEP 4.

### 8.1. Gate 1 — compile the API at minimum Java level

```bash
javac --release 23 -encoding UTF-8 \
  -d build/classes \
  src/main/java/demo/docs/Slug.java
```

**Why `--release 23`?** The lesson uses Javadoc Markdown finalized in Java 23, and the demo app relies on no APIs or syntax finalized only in JDK 24/25/27. Using a JDK 25/27 compiler with target 23 controls **source language level, allowed Java SE APIs, and class-file target**.

Caveats:

- `--release 23` **forbids** using APIs finalized in Java 24/25 if absent from 23.
- When building a library supporting Java 17, switch to **target 17** and ensure source/API stays within Java 17; Javadoc can still be generated with JDK 23+ tools if the source builds.
- `--release 23` neither requires nor enables `--enable-preview` since no Java 23 preview features are used. **Do not keep binaries depending on Java 23 previews** when moving to JDK 27.
- If the compiler errors, **do not run the next two steps and do not mark tests passing**.

### 8.2. Gate 2 — compile the snippet file with the same target

```bash
javac --release 23 -encoding UTF-8 \
  -cp build/classes \
  -d build/test-classes \
  src/test/java/demo/docs/SnippetCases.java
```

This ensures the **real** source Javadoc is about to extract has valid Java syntax, accesses APIs in `build/classes`, and **does not accidentally call JDK 27 APIs** if the library targets Java 23.

**Common pitfall:** `javadoc` reads the snippet file as **text**, whereas the compiler demands valid package, imports, class/method context, dependencies, and access modifiers. Those are two different contexts. Putting snippets in valid test files solves the missing-context problem.

### 8.3. Gate 3 — run example tests, not merely check for `.class` files

```bash
# Linux/macOS: classpath separator is a colon.
java -cp "build/classes:build/test-classes" demo.docs.SnippetCases
```

**Expected** output:

```text
SNIPPET TESTS PASSED
```

If a check fails, `AssertionError` makes the process exit with an error, and a pipeline using `set -e` stops immediately. Seeing `SNIPPET TESTS PASSED` in a log from an **earlier build** is insufficient; pipelines must check **the current process's exit code** and ensure clean test builds.

On **Windows PowerShell**, the classpath separator is `;`:

```powershell
java -cp "build\classes;build\test-classes" demo.docs.SnippetCases
if ($LASTEXITCODE -ne 0) { throw "Snippet tests failed" }
```

### 8.4. Gate 4 — generate HTML from API code and tested snippets

```bash
javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  -sourcepath src/main/java -subpackages demo.docs \
  --snippet-path src/test/java/demo/docs \
  -Xdoclint:all -Werror \
  -d build/docs
```

**Expected** outcome, to verify on the learner's machine: `build/docs/demo/docs/Slug.html`, with the class description displaying two code snippets (`happy` and `blank`) extracted from `SnippetCases.java`.

Key options:

| Option | Role |
|---|---|
| `-sourcepath src/main/java` | Where to find Java source/APIs to document. |
| `-subpackages demo.docs` | Selects packages for the doclet to document. |
| `--snippet-path src/test/java/demo/docs` | Second directory where doclet looks for external `SnippetCases.java`. |
| `-encoding UTF-8` | Reads Java sources with proper encoding. |
| `-docencoding UTF-8 -charset UTF-8` | Emits proper HTML and charset metadata. |
| `-Xdoclint:all` | Enables all supported doc checks. |
| `-Werror` | Turns warnings into build failures; prevents ignoring notices. |
| `-d build/docs` | Separate HTML output directory, leaving `src` untouched. |

**Order matters:** ensure **API compile → snippet file compile → tests run → javadoc generates HTML**. Running `javadoc` alone first might succeed, yet that is **no proof the snippet works**.

### 8.5. Full smoke-test script without extra framework dependencies

On Bash, learners can wrap the commands into a CI script:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Run from docs-snippet-lab directory.
mkdir -p build/classes build/test-classes build/docs

javac --release 23 -encoding UTF-8 -d build/classes \
  src/main/java/demo/docs/Slug.java

javac --release 23 -encoding UTF-8 \
  -cp build/classes -d build/test-classes \
  src/test/java/demo/docs/SnippetCases.java

java -cp "build/classes:build/test-classes" demo.docs.SnippetCases

javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  -sourcepath src/main/java -subpackages demo.docs \
  --snippet-path src/test/java/demo/docs \
  -Xdoclint:all -Werror -d build/docs

test -s build/docs/demo/docs/Slug.html
printf 'Source, snippet tests and Javadoc: PASS\n'
```

**Do not use this script as a timing or stress benchmark.** It only verifies a **specified set of API scenarios** and HTML page existence. Next sections extend checks to semantic HTML, snippet region bugs, and API compatibility.

## 9. Verify what is **displayed**, not just what is **executed**

After running the four gates:

1. Open `build/docs/demo/docs/Slug.html` in a browser.
2. Under class description, locate the example pulled from `happy`. It must contain `Slug.normalize("  Hello   Java  ")` and the `"hello-java"` check.
3. Locate `blank` and verify it exercises `IllegalArgumentException` without rendering `// @start region=...` or `// @end region=...` markup lines.
4. Inspect `normalize`'s summary/description and `@param`, `@return`, `@throws` tags.
5. If linking to Java symbols from prose, place Javadoc links outside literal code and confirm resolution.
6. Record the JDK/vendor/build of the tool that generated HTML.

### 9.1. Why is HTML inspection necessary even when DocLint PASSES?

Javadoc and CommonMark can render **syntactically valid output that misses the author's intent**. For example:

- Region `happy` exists yet **captures only one line** instead of three.
- The author put `{@snippet ...}` **inside a fenced Markdown code block**; it prints literally as syntax prose without embedding the file.
- Test file has two similarly named regions; Javadoc points to an outdated yet valid region.
- `@replace` markup makes displayed code **differ from executed code**; runtime tests PASS while docs need separate review.
- An HTML code block omits `import` context, so users pasting the snippet into another project cannot compile it.

**Never fix errors with `-Xdoclint:none`:** fix the file/region, comment structure, or clarify imports/context. Tooling warnings are not the enemy; a **meaningful** test suite catches bugs rather than simply running fast.

### 9.2. Use semantic assertions rather than fragile full-HTML byte matching

A snapshot check can verify:

```text
PASS: Slug.html exists and is non-empty.
PASS: Slug class description is present.
PASS: Displays Slug.normalize("  Hello   Java  ").
PASS: Displays "hello-java" check.
PASS: Displays IllegalArgumentException handling.
PASS: No @start/@end region markers appear in rendered code.
PASS: Parameters/Returns/Throws sections for normalize are accurate.
PASS: Zero unresolved snippet/file/region errors or DocLint warnings.
```

When searching HTML text, remember `<`, `>`, `&`, quotes, and entities can be escaped differently by context, so **parse HTML/DOM or use HTML-aware assertions** when needed. Also avoid comparing whole generated HTML files byte-for-byte since JDK versions, CSS classes, timestamps, and layout may change without altering API doc semantics.

### 9.3. Test both **consistency** and **correctness**

Accurate documentation must satisfy two equations:

\[
\text{RenderedSnippet}
=\text{IntendedRegion}(\text{TestedSource})
\]

and

\[
\text{Behavior}(\text{TestedSource})
=\text{DocumentedContract}.
\]

The first protects **docs/source synchronization**; the second protects **runtime correctness**. Having only the first can **synchronize broken code**; having only the second can still show readers **an outdated region**.

## 10. Understanding external snippet lookup and region markers

Per the Standard Doclet specification:

- `{@snippet class=Example}` references a **Java source file** by class name.
- `{@snippet file="Example.java"}` references a file by name/short path; works for Java or non-Java sources such as `.properties` or `.json`.
- `region="name"` selects **a section** of a file delimited by markup comments.
- Search paths include **package-local `snippet-files`** and directories in `--snippet-path`; external files must **actually exist** when Javadoc runs.
- **Never assume files in `--snippet-path` are compiled by Javadoc**: that path locates **text snippets**, not Java compiler sourcepaths.

### 10.1. Proper region markers

```java
public static void example() {
    // @start region=happy
    String text = "hello";
    System.out.println(text);
    // @end region=happy
}
```

Placing `@start`/`@end` inside **Java line comments** lets source compile normally. When the doclet processes it:

- It extracts content **between markers**, applying snippet indentation trimming rules.
- Markup comments `// @start ...` and `// @end ...` **do not appear in output**.
- Region names must **match `region="happy"` with exact case sensitivity**.
- A file may contain **multiple regions**, even nested or overlapping, though **distinct non-overlapping names** are best for maintainability unless genuinely needed.
- Regions must close properly; an unclosed `@end` or malformed markup must not be accepted as valid docs.

### 10.2. Avoid turning snippets into fake Java code

`@replace`, `@highlight`, and `@link` markup can alter **displayed text** without altering compiled code. Illustrative example:

```java
String token = "example"; // @replace substring='"example"' replacement='"<TOKEN>"'
```

**Compiler/tests still evaluate `"example"`**, while HTML displays `"<TOKEN>"`. This is handy to **elide details** or show placeholders; however, if docs ask readers to **copy/paste verbatim**, the replaced display may **no longer run unchanged**.

**Review rule:** when using replacement/elision markup, note in docs that displayed text is **pseudo-code/placeholder** rather than literal tested source. Never use replacements solely to mask credentials; **real secrets must never enter source or training materials** in the first place.

### 10.3. Comparing external vs hybrid

A hybrid snippet combines **two content sources**:

~~~~java
/// {@snippet file="SnippetCases.java" region="happy" :
/// String result = Slug.normalize("  Hello   Java  ");
/// if (!"hello-java".equals(result)) {
///     throw new AssertionError("Unexpected slug: " + result);
/// }
/// }
~~~~

**This is only an illustrative documentation comment fragment**, not a complete Java class. By specification, Javadoc processes **both inline and external parts** and **errors if their outputs mismatch**. It helps detect *text drift* between inline docs and the test file. Still, **it does not replace running `javac`/tests** to check runtime behavior.

**Recommendation:** unless reading raw source comments must show the full example, prefer **external-only** to **avoid two places to edit**. Hybrid fits when in-source readability is strongly required and the team accepts maintaining both representations.

## 11. Markdown fenced code blocks are not tests by themselves

JEP 467 supports code spans and fenced code blocks inside `///` documentation comments since JDK 23:

~~~~java
/// Example method call:
///
/// ```java
/// String result = Slug.normalize("  Hello   Java  ");
/// System.out.println(result); // hello-java
/// ```
public final class DescriptionOnly {
    private DescriptionOnly() {}
}
~~~~

**This is a Markdown code block**: the Standard Doclet renders text as code, yet **does not compile it**. Someone could change the comment's output note to `hello_world` and Javadoc would still pass. Moreover, those two statements **are not a Java compilation unit**: there is no package, enclosing class/method, or imports.

### 11.1. Three ways to verify fenced code when you must keep it

1. **Extract into real Java source and test** — add a class/test fixture with package, imports, and assertions; works only if the team enforces doc-to-fixture synchronization. Downside: **two copies can diverge** during refactoring.
2. **Use a doc example extractor** — a custom tool extracting fenced blocks, wrapping them in compilable templates, and compiling/testing them. Requires defining syntax, markers, imports, main/test context, error messages, and build reproducibility. **Java/Javadoc does not bundle such a tool by default**.
3. **Replace the code block with an external `{@snippet}` pulled from test files** — preferred when wanting a single source of truth. API changes immediately trigger compiler/test errors on the displayed code.

**Decision:** for examples involving **algorithms, security, or likely copy-paste into apps**, prefer option 3 or a strictly tested option 2. Reserve code fences for **brief illustrations, pseudo-code, or syntax demos** where making them runnable code adds little value.

### 11.2. Careful with `///` and `*/` sequences

Traditional documentation comments `/** ... */` cannot directly contain `*/` without ending the comment. Markdown `///` can display it cleanly:

~~~~java
/// Regex pattern ending with slash:
///
/// ```java
/// String regex = ".*/";
/// /* Java block comment in example is displayed intact. */
/// ```
public final class RegexDocs {
    private RegexDocs() {}
}
~~~~

When putting samples containing `*/` into external test files, still ensure **valid Java syntax positions**—e.g., `String regex = ".*/";` is a string literal and `/* ... */` is a real Java comment. `///` Javadoc prevents premature comment termination, yet **does not make invalid Java syntax valid Java**.

### 11.3. Code spans in sentences should be reviewed against API docs

`String.isBlank()` in a code span is merely **literal text**. It may not exist on older runtimes (pre-JDK 11), or a third-party library signature may have changed. For reference-checked links, use a **Javadoc API link** outside code spans (such as `{@link String#isBlank()}`) or an extended Markdown API reference. **Even a valid link does not test runtime semantics of examples**.

## 12. Replacing manual assertions with JUnit when a project uses a test framework

Section 7 used `main()` for zero dependencies. In a codebase with **JUnit Jupiter** managed by Maven/Gradle, **`@Test`, `assertEquals`, and `assertThrows`** can test examples and API contracts.

*Illustrative* file `SlugContractTest.java` (compiles only if the project declares a compatible JUnit Jupiter dependency):

```java
package demo.docs;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class SlugContractTest {
    @Test
    void normalizesWords() {
        assertEquals("hello-java",
                Slug.normalize("  Hello   Java  "));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
                () -> Slug.normalize("   "));
    }

    @Test
    void rejectsNull() {
        assertThrows(NullPointerException.class,
                () -> Slug.normalize(null));
    }
}
```

**Distinguishing the JUnit sample from the minimal project:**

- `SlugContractTest.java` **cannot** run directly via `java SlugContractTest`; the JUnit test engine/launcher must be provided by a build tool or JUnit ConsoleLauncher.
- Do not fabricate a `junit-*.jar` path/version or claim the JVM bundles JUnit. The framework is an **external dependency** requiring BOM/version and CVE management.
- A test class **lacking the markup regions Javadoc extracts** still verifies the API contract, yet **does not prove the displayed snippet source itself is valid**. Therefore keep **SnippetCases.java** as the snippet source, or point Javadoc at a fixture compiled and run directly by JUnit.
- Testing `null` and `blank` is great, while production projects also need boundary conditions, Unicode locales, security, concurrency, and integration paths per contract.

### 12.1. Common mistake: Java `assert` disabled

This line:

```java
assert "hello-java".equals(Slug.normalize("  Hello Java  "));
```

executes the check only when the JVM **enables assertions** (e.g., `java -ea ...`). If pipelines run without `-ea` by default, examples can "PASS" even when wrong. That is why the demo uses `if (...) throw new AssertionError(...)` or JUnit `assertEquals(...)`.

**Never use `System.out.println("PASS")` as a test without assertions.** Printed text is a log message, not proof of correctness.

### 12.2. Common mistake: catching too broadly and swallowing errors

Exception testing must cover two cases:

1. If the expected exception **does not occur** → **fail**.
2. If the **exact expected type** occurs (and, when needed, matching message/cause) → **pass**.

Example:

```java
try {
    Slug.normalize(" ");
    throw new AssertionError("Expected IllegalArgumentException");
} catch (IllegalArgumentException expected) {
    // PASS
}
```

**Never catch `Throwable` silently**: that can swallow `AssertionError`, `OutOfMemoryError`, and unexpected errors, producing false PASSes. In JUnit, `assertThrows` is cleaner.

### 12.3. Intentional test data, not happy-path only

| Input | Expected behavior of `Slug.normalize` | Purpose |
|---|---|---|
| `"  Hello   Java  "` | `"hello-java"` | Case/ASCII whitespace normalization. |
| `"HELLO"` | `"hello"` | `Locale.ROOT` case conversion. |
| `" "` | `IllegalArgumentException` | Whitespace-only strings rejected. |
| `null` | `NullPointerException` | Null contract. |
| `"a-b"` | `"a-b"` | Existing `-` preserved. |
| `"ab\\tcd"` (real tab) | `"ab-cd"` | ASCII whitespace regex collapsing. |
| Non-ASCII Unicode | Per product's **extended spec**, do not assume. | Forces team decisions on Unicode/URL escaping. |

For **published code**, prove at least **one success path, one failure path, and one boundary case**. Do not extrapolate the short test table above into a universal Unicode or URL-encoding contract.

## 13. Intentional fault injection: six negative scenarios

A quality pipeline must **catch failures when someone intentionally breaks an example**. Create negative fixtures in a temporary test branch, then **restore valid source** after evaluation; never ship broken fixtures in main documentation.

| Scenario | Intentional change | Gate that must FAIL | What it proves |
|---|---|---|---|
| **N1 — Java syntax error** | Delete `;` in `SnippetCases.java`. | `javac` test source. | Snippets are genuinely compiler-checked. |
| **N2 — wrong result** | Change `"hello-java"` to `"hello_world"` in assertion. | `java demo.docs.SnippetCases`. | Tests verify semantics, not just compilation. |
| **N3 — invalid error path** | Change `Slug.normalize("   ")` to return `""`, breaking contract. | Negative tests. | Exceptions are tested, not only happy paths. |
| **N4 — wrong region name** | Change `region="happy"` to `region="happyy"` in docs. | `javadoc`/DocLint. | Docs actually look up the exact region. |
| **N5 — missing snippet file** | Rename `SnippetCases.java` without updating docs. | `javadoc`. | Doc build does not silently use stale files. |
| **N6 — snippet drift** | In hybrid snippet, change inline to differ from external. | `javadoc` mismatch. | Displayed text synchronization is checked. |

**Run a clean build** before each critical negative test. If Javadoc or tests pick up stale artifacts in `build/`, a "PASS" might come from cached/stale classes rather than current source. Isolate outputs by commit/build ID and inspect process exit codes.

### 13.1. Failures **not** automatically caught by those gates

| Scenario | Why it can pass all gates | Supplement |
|---|---|---|
| Javadoc points to a **real yet wrong-context region** | Region exists, source compiles, and tests pass. | Semantic HTML review; ID→expected example mapping tests. |
| Method lacks boundary test coverage | Code compiles and existing tests miss the failing input. | Property-based, fuzz, integration, boundary tests. |
| Doc snippet is pseudocode with ellipses | Not valid Java, unsuited for direct compile tests. | Label clearly as pseudocode; test underlying algorithm separately. |
| Example depends on OS/locale/timezone | Passes on default Linux CI locale, fails elsewhere. | OS/locale/timezone matrix, deterministic fixtures. |
| Example needs secrets/external services | CI tests use mocks while production dependencies differ. | Isolated staging integration; zero secrets in docs. |
| `@replace` markup alters displayed text | Compiler tests raw source; HTML shows altered text. | Review rendered semantics; ensure replacements do not mislead instructions. |

## 14. CI/CD: check source, tests, docs, and rendered output separately

Recommended practical sequence:

```mermaid
flowchart TD
    A["Checkout exact commit; select JDK toolchain"] --> B["Clean outputs/cache per job"]
    B --> C["Compile production source --release N"]
    C --> D["Compile executable snippet fixtures"]
    D --> E["Run assertions/unit/integration tests"]
    E --> F["Generate Javadoc + DocLint + Werror"]
    F --> G["Verify snippet file, region, and rendered HTML"]
    G --> H["Artifact provenance, security review"]
    H --> I["Publish docs with same release build"]
```

### 14.1. Simple CI shell pattern

```bash
#!/usr/bin/env bash
set -euo pipefail

# Job runs at docs-snippet-lab root after checkout.
test -f src/main/java/demo/docs/Slug.java
test -f src/test/java/demo/docs/SnippetCases.java

# In real CI jobs use a clean workspace or run-id build directory.
mkdir -p build/classes build/test-classes build/docs

javac --release 23 -encoding UTF-8 \
  -d build/classes src/main/java/demo/docs/Slug.java

javac --release 23 -encoding UTF-8 \
  -cp build/classes -d build/test-classes \
  src/test/java/demo/docs/SnippetCases.java

java -cp "build/classes:build/test-classes" \
  demo.docs.SnippetCases

javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  --snippet-path src/test/java/demo/docs \
  -sourcepath src/main/java -subpackages demo.docs \
  -Xdoclint:all -Werror -d build/docs

test -s build/docs/demo/docs/Slug.html
printf 'CI source + executable snippets + Javadoc: PASS\n'
```

**Goal:** every command must **return exit code 0** in a clean job. `set -euo pipefail` prevents "first test fails, last line prints PASS" when commands are pasted into scripts.

**Not yet enough for large projects:** configure build tools to run `test` and `javadoc` automatically in CI, pin plugin/toolchain versions, and verify output across **all public API modules**. The shell demo above covers only one class/API and one test fixture.

### 14.2. Compatibility test matrix setup

| Project scope | Compile source | Run tests | Generate docs | Conclusion |
|---|---|---|---|---|
| Supports Java 25 LTS only | `--release 25` on vendor JDK 25+ compiler | Supported **JDK 25** | JDK 25 or 27 `javadoc` | API/fixtures must pass within Java 25 scope. |
| Supports Java 23 language/API during migration | `--release 23` on JDK 23+ compiler | Run on actual target JDK e.g. 25/27; JDK 23 only in permitted maintained environments | JDK 23+ | `///` docs are final, no preview. |
| Supports Java 17 runtime yet wants Markdown docs | `--release 17` on current JDK compiler | Test on vendor-supported JDK 17 and newer JDK | JDK 23+ `javadoc` on valid source | Javadoc toolchain and **runtime bytecode/API target** are distinct. |
| Code uses JDK 24+ final Stream Gatherers | `--release 24` | Target JDK 24+ | JDK 24+ Javadoc | Do not use JDK 23 Gatherers preview flags. |
| Code uses JDK 25+ final Scoped Values | `--release 25` | Target JDK 25+ | JDK 25+ Javadoc | Do not use JDK 23/24 preview flags. |
| Dedicated experimental preview code | Exact JDK N, `--release N --enable-preview` | Exact JDK N, `--enable-preview` | Matching release toolchain | Do not mix preview-dependent artifacts with broadly published core docs. |
| Optional Vector incubator code | `--add-modules jdk.incubator.vector` on JDK with module | Matching JVM version and flags | Optional section docs | Do not turn incubator modules into mandatory dependencies for basic examples. |

**Follow SPECIAL_NOTE:** do not recommend JDK 23 preview APIs for new production systems. Modern Javadoc examples use only stable Java SE APIs. For a library targeting 17 or 21, compile target and test matrix must match the contract; **do not confuse the ability to generate newer Javadoc with the app runtime's ability to execute newer bytecode**.

## 15. Three failure sources and diagnostic workflow

### 15.1. Compiler fails: fix Java code, not HTML

**Java compilation** issues:

- Syntax error: missing `;`, braces, parentheses, string quotes.
- Wrong import or package.
- Calling a method with a changed signature, or using an API outside `--release` target.
- Insufficient method/class visibility for test source access.
- Pasting an expression into a `.java` file without valid class/method context.
- Missing dependency on classpath/module-path; e.g., `@Test` without JUnit Jupiter.

**Fix:** compiler diagnostics name file/line; fix source/API/tests. **Do not blindly add preview flags** to mask a missing API or wrong Java version.

### 15.2. Test runtime fails: find logic/contract bugs

**Runtime correctness** issues:

- Assertion failure because output differs from documentation.
- Expected exception did not occur or had the wrong type.
- Locale/timezone/encoding causing non-deterministic output.
- Race condition/timing dependency appearing only in parallel runs.
- Test catches `Throwable` broadly and swallows exceptions, giving false PASS.
- Unisolated DB/file/network causing side effects across tests.

**Fix:** tie tests to an explicit contract, verify both positive and negative cases, use deterministic inputs, check exit codes, and add integration tests matching real environments. Docs pointing to valid-looking code that behaves wrongly must still **FAIL the release gate**.

### 15.3. Javadoc fails or renders wrong: find doc bugs

**Rendering/docs** issues:

- `SnippetCases.java` missing from doclet search locations.
- `region="happy"` does not match `// @start region=happy` and `// @end region=happy`.
- Malformed markup comments or unclosed regions.
- Inline hybrid mismatches external output.
- `{@snippet ...}` sits **inside a fenced Markdown code block**, rendering literally.
- `///` sequence broken by an unprefixed blank line.
- Unclosed code span/fence, or `@param`/`@return` block tags rendered as plain prose.
- Javadoc API links failing reference resolution.

**Fix:** check Javadoc diagnostics and HTML; check `--snippet-path`, files/regions, marker syntax, literal boundaries, and DocLint. **Do not tweak `javac` flags trying to fix a snippet-path issue**.

### 15.4. Quick triage table

| Symptom | Compiler | Test | Javadoc/HTML | Next step |
|---|---|---|---|---|
| `cannot find symbol: Slug` in test | **FAIL** | Not run | May still render text | Fix test classpath/package. |
| `AssertionError: Unexpected slug` | PASS | **FAIL** | May PASS | Fix code/expected contract. |
| `SnippetCases.java not found` during HTML build | May PASS | May PASS | **FAIL** | Fix `--snippet-path` or source location. |
| `region not found: happy` | PASS | PASS | **FAIL** | Fix region name/markers. |
| Javadoc renders a valid yet wrong region | PASS | PASS | May **PASS** | Semantic HTML review + mapping checks. |
| Code block renders `{@snippet...}` verbatim | PASS | PASS | HTML **misses intent** | Move Javadoc tag outside Markdown literal. |
| Running JVM throws `UnsupportedClassVersionError` | May PASS compile on newer JDK | **FAIL** on old runtime | Docs may PASS | Fix `--release`/runtime target, test version matrix. |
| JDK 23 preview code fails on JDK 27 | Historical compile may PASS | **FAIL** on port | Docs may PASS | Migrate to target JDK's stable API/syntax. |

## 16. Code patterns that must NOT be considered tested

### 16.1. Snippets missing imports/context

```java
Path path = Path.of("demo.txt");
Files.writeString(path, "hello");
```

This may be valid **inside a method importing** `java.nio.file.Path` and `java.nio.file.Files`, yet **is not a standalone compilation unit**. To truly verify it, place a test method inside a valid class using a temporary directory with cleanup rather than writing into the production working directory.

### 16.2. Examples that print output without asserting

```java
System.out.println(Slug.normalize("HELLO"));
```

This runs, yet stdout is never checked against the contract. In tests, turn it into:

```java
String actual = Slug.normalize("HELLO");
if (!"hello".equals(actual)) {
    throw new AssertionError("Expected hello, got " + actual);
}
```

### 16.3. Examples depending on external systems

```java
// Pseudocode: does not call a real API in the demo.
var response = paymentGateway.charge(customer, amount);
```

This **is not complete compilable code**, and **must not execute** in CI against live accounts/gateways. For payment API docs, use **verified sandboxes/mocks**, test idempotency/error paths, and avoid real user data. Label it "pseudocode" instead of calling it an **executable snippet**.

### 16.4. Examples using unfinalized preview APIs

```java
// NOT JDK 23/27 production code; illustrates risk only:
// an example depending on a preview Structured Concurrency API.
```

If 2024 Java 23 docs contain preview types/methods, by JDK 27 syntax/behavior may differ. Prefer **porting examples to finalized APIs where available**, or **isolating a dedicated preview test suite with exact JDK N and `--enable-preview` flags**. For Java SE public docs supporting multiple runtimes, favor **stable alternatives** and label experimental examples clearly.

## 17. Lifecycle governance and security of snippets

### 17.1. Single source of truth and avoiding code duplication

Minimal-duplication design:

```text
Production API
    |
    +-- Unit/integration tests (compile/run)
    |      |
    |      +-- // @start/@end regions inside test source
    |               |
    |               +-- Javadoc {@snippet file=... region=...}
    |
    +-- Public API docs generated from the exact same release commit
```

An API change must **break tests when incompatible**, and because docs pull from **the same test source**, the example updates alongside the test. This beats maintaining two lookalike examples in separate places that drift apart.

**Still requires review:** tests can be edited so an old `region` ceases to be pedagogically clear, or setup/assertions clutter the displayed snippet. Keep internal test scaffolding out of the displayed region; keep regions short and focused.

### 17.2. Test artifacts and release provenance

Every doc publication should record:

| Metadata | Why |
|---|---|
| **JDK vendor/build** used to compile/test/javadoc | Distinguishes environments and doclet/tooling updates. |
| **Source commit / artifact version** | Docs must match the released API. |
| **Java SE target** `--release N` | Prevents newer APIs sneaking into docs for older JDK targets. |
| **Test suite version/report** | Proves which tests actually ran, not merely saying PASS. |
| **Javadoc log/DocLint result** | Captures file/region/reference errors and warnings. |
| **Generated HTML artifact** | Enables post-release inspection and semantic snippet checks. |
| **Dependency locks/SBOM** | Reproducibility, especially with optional examples. |

**Never publish raw test logs containing secrets, tokens, or internal paths.** Snippet source can appear in public docs: every value inside a region must be **safe for public disclosure**.

### 17.3. Minimizing risk when running examples

- Never run snippets with side effects **against production databases**, email gateways, payment processors, or live systems.
- Use **temp directories**, sandboxes/test accounts/mock servers, and dummy data.
- If examples spawn virtual threads, network calls, or native APIs, enforce **timeouts, resource limits, and cleanup**.
- Keep tests deterministic: avoid `now()`, unseeded randomness, default timezones/locales, or nondeterministic thread ordering unless testing those specifically.
- If a snippet uses modern JDK APIs backed by native libraries, test on the **exact OS/CPU/ABI**; `javac` succeeding does not prove native loading succeeds.
- Publish docs only after **DocLint + tests + docs review** PASS; new Markdown/Javadoc features do not automatically confer security guarantees.

## 18. Case study: a PR breaks the contract while Javadoc still looks nice

Suppose a PR changes `Slug.normalize` to:

```java
public static String normalize(String raw) {
    return raw.trim().toLowerCase(); // Intentionally buggy code:
                                     // skips blank check,
                                     // uses default locale,
                                     // does not replace whitespace.
}
```

**This code is a counterexample, NOT a recommended implementation.** The pipeline will observe:

1. Java source still **compiles with PASS**.
2. `SnippetCases.happyPath()` **FAILS** because output is not `hello-java`.
3. `rejectsBlank()` **FAILS** because no `IllegalArgumentException` is thrown.
4. `rejectsNull()` may still get an NPE from `trim()`, yet **one passing test does not prove the full API contract holds**.
5. `javadoc` still **renders with PASS** because it merely displays the file/region it found.

**Takeaway:** when test sources serve as both doc examples and behavior tests, PRs introducing faulty API changes get caught **before docs ship**. A "nice-looking" example never excuses failing tests.

### 18.1. When a contract change is intentional

If the product decides to change semantics from lowercase-join to another mapping:

- Discuss breaking changes and migration guides.
- Update the implementation.
- Update *contract tests* and negative tests.
- Update the examples in the snippet source file.
- Verify docs extract the right regions and document new outputs/exceptions.
- Consider versioned docs and customer notices when public APIs change.

**Do not simply alter assertions to PASS when code violates original requirements.** Expected test values must derive from the **approved contract**, not incidental implementation output.

### 18.2. Per-snippet review rubric

| Criterion | Review question | Required signal |
|---|---|---|
| **API correctness** | Does example call real API/signature? | `javac` PASS. |
| **Runtime correctness** | Do positive/negative paths honor contract? | Unit/integration tests PASS. |
| **Source/doc synchronization** | Do docs pull from tested test source? | Valid external region; HTML verified. |
| **Compatibility** | Matches minimum JDK and dependency versions? | `--release` + runtime matrix. |
| **Clarity** | Copy-pasteable, or clearly labeled pseudocode? | Imports/context/prerequisites stated. |
| **Security** | Any secrets/side effects/sensitive data? | Sanitized fixtures and isolated tests. |
| **Maintenance** | Who owns the snippet when APIs change? | Clear owner and CI gates. |

## 19. Integrated practical exercises

### Exercise 1 — Distinguishing rendering from testing

A fenced code block contains:

```java
int n = Integer.parseInt("abc");
System.out.println(n);
```

Why can `javadoc` PASS? Write a Java test expecting **`NumberFormatException`**, and explain when the snippet above is actually valid as an "error-illustration" example.

**Pass criteria:** distinguishes compilation, runtime behavior, and doc purpose, with explicit assertions.

### Exercise 2 — Reproducing external snippets

Set up both `Slug.java` and `SnippetCases.java` and run the commands from section 8. Submit:

- `java -version`, `javac -version`, `javadoc --version`.
- Command and exit code compiling API.
- Command and exit code compiling test fixture.
- `SNIPPET TESTS PASSED` output from a fresh run.
- Javadoc command and final HTML path.

**Pass criteria:** all steps execute against the real sources/targets with test source in the real `--snippet-path`.

### Exercise 3 — Region boundaries

Add a `null` region to `SnippetCases.java`, place the `Slug.normalize(null)` call inside the region, and add the Javadoc tag to the class description. The null test **must run in main/test runner** and render in Javadoc.

**Pass criteria:** code appears in the exact region and markup comments stay hidden.

### Exercise 4 — Negative tests catching bugs

Try N1/N2/N4 from section 13 in a test branch. Record which gate fails, exit code, diagnostics, and recovery steps. Explain why N2 might **not** cause Javadoc to report an error.

**Pass criteria:** understands differences among Java syntax, runtime behavior, and Javadoc references.

### Exercise 5 — Avoiding false PASSes

In `SnippetCases.java`, replace all checks with `assert ...;` and run the JVM without `-ea`. What can happen? Fix the tests using `if` statements throwing `AssertionError` or JUnit `assertEquals`.

**Pass criteria:** tests genuinely check expected values rather than only printing PASS.

### Exercise 6 — Javadoc missing file

Rename `SnippetCases.java` without updating `{@snippet file=...}` or `--snippet-path`. Analyze the expected failure during doc generation. How does it differ from test-class compilation failing?

**Pass criteria:** distinguishes Javadoc search paths from Java test source/classpath.

### Exercise 7 — Drift in hybrid snippets

Change one word in the inline part of a hybrid `{@snippet ... : ...}` while leaving the external source unchanged. Observe the failure per spec and explain **why runtime tests are still needed** even when inline and external match.

**Pass criteria:** understands **text equality ≠ behavior correctness**.

### Exercise 8 — Markdown code fences

Documentation uses `///` and a fenced code block containing 20 lines of Java without a snippet file. Design:

- A strategy to extract and wrap into a template class for compilation, **or**
- A plan to externalize into test source with named regions.

**Pass criteria:** establishes a concrete path from **prose** to **contextualized code with assertions**.

### Exercise 9 — Version matrix

A team's library has a public API running on **JDK 17**, while Javadoc is generated on **JDK 27** using `///`. Propose compiler target, runtime tests, and docs toolchain. Why is there no rule saying "docs built on JDK 27 force class files to major 71"?

**Pass criteria:** separates **documentation tool version** from Java SE API/bytecode target.

### Exercise 10 — An API using newer features

Docs include a `Stream.gather(...)` example. Identify the **minimum stable JDK** for this API; what value must replace `--release 23` if the sample requires final Gatherers? Why shouldn't Java 23 preview flags be recommended?

**Pass criteria:** Gatherers finalized in JDK 24; use `--release 24` and JDK 24+ tests/runtime.

### Exercise 11 — Unicode and locale bugs

Extend `Slug.normalize` to handle Unicode whitespace and multilingual product locale policies. Write tests for Vietnamese text, Turkish locale edge cases, and Unicode characters. Explain why a code example calling `Locale.getDefault()` can be non-deterministic.

**Pass criteria:** defines an **explicit Unicode contract** rather than assuming the ASCII demo handles all languages globally.

### Exercise 12 — Docs security review

An external snippet holds a real test token and calls a production database. Propose replacement test fixtures/credentials/service endpoints, raw HTML auditing, and log hygiene when publishing docs.

**Pass criteria:** tests are isolated with zero secrets or production side effects.

### Exercise 13 — Release version provenance

A team builds Javadoc from commit A while shipping the library from commit B. Even if both pipelines PASS, what could go wrong? Design metadata covering commit SHA, JDK vendor/build, test reports, and source checksums.

**Pass criteria:** docs and artifacts share **the exact same release identity**.

### Exercise 14 — Reviewing docs with replacement markup

An external snippet uses `@replace` to turn a literal string in source into `"<TOKEN>"` on the HTML page. The original code compiles and tests PASS. How do you verify the replacement does not mislead readers about runnable code?

**Pass criteria:** distinguishes runtime source from rendered text and marks placeholders/pseudocode clearly.

### Exercise 15 — Non-terminating tests

A snippet demonstrating virtual threads or an HTTP server can hang if it forgets to close the executor/server. Propose test timeouts, resource cleanup, and separating API demos from integration load tests. Should the Javadoc build itself run that server?

**Pass criteria:** **never** execute code via the doclet; run isolated test runners with timeouts and shutdowns.

### Exercise 16 — Complete PR checklist

Pick a public library method; create docs with `///` and external snippets, one positive test, one negative test, Javadoc DocLint, and semantic HTML assertions. Submit file tree, commands, test report, HTML evidence, and JDK target notes.

**Pass criteria:** covers compilation, execution, region/render checks, compatibility, and release provenance.

## 20. Guided answers and rubric

### 20.1. Short answers by exercise group

| Exercise group | Required points |
|---|---|
| 1, 4, 5 | `javadoc` does not execute snippets; `javac` checks syntax/types; test runner checks outputs/exceptions using active assertions. |
| 2, 3, 6 | `--snippet-path` is independent of `-sourcepath`/`-cp`; `file` and `region` must locate tested source, with markers processed and stripped from HTML. |
| 7, 8 | Hybrids only compare inline vs external text; fenced Markdown is literal text needing an extractor or external Java fixture to compile. |
| 9–10 | `--release` depends on minimum runtime/API, while Javadoc Markdown is stable since JDK 23; Gatherers finalized in JDK 24—avoid old previews. |
| 11–12 | Unicode/locale/side effects require explicit contracts/tests; keep secrets and production side effects out of examples. |
| 13–14 | Pin source/artifact/docs to the same commit; `@replace` markup alters **rendered text** rather than tested source code. |
| 15–16 | Test runners enforce timeouts/cleanup; publish only after compile + test + DocLint + HTML review all PASS. |

### 20.2. Practical grading rubric

| Criterion | Weight | Passing bar |
|---|---|---|
| **Structure and test source** | 20% | API source + executable snippet fixture with clear regions and matching package/context. |
| **Compilation per JDK target** | 15% | Valid `--release`, dependency resolution, and compile logs. |
| **Runtime assertions** | 20% | Real positive/negative tests and exit codes, no false PASSes. |
| **Javadoc references/HTML** | 20% | Valid files/regions, DocLint, rendered snippet matches source. |
| **Versioning/security** | 15% | Stable APIs, accurate runtime matrix, no secrets/side effects. |
| **CI/release provenance** | 10% | Clean pipeline, reproducible release metadata, clear diagnostics. |

**Total 100%.** Never award full marks if HTML builds without running tests, nor if tests pass while Javadoc renders an outdated different example.

## 21. Pre-merge and pre-publish Java API docs checklist

```text
[ ] Selected a vendor-supported JDK toolchain; recorded exact vendor/build.
[ ] Markdown Javadoc /// is stable from JDK 23, requiring no preview.
[ ] {@snippet} is standard from JDK 18, not incubator.
[ ] API contract in prose matches implementation and exceptions.
[ ] Javadoc snippet has a clear form: inline/external/hybrid/fenced Markdown.
[ ] Key public API examples are backed by real executable test sources.
[ ] Test source has compilable package/import/class/method context.
[ ] API source and test fixtures compile under library's target --release.
[ ] No accidental JDK 24/25 final APIs inside a JDK 23 target.
[ ] Test runner actually executes; CI checks process exit code.
[ ] Assertions are active (JUnit asserts or if/throw, no false PASSes).
[ ] Positive, negative, and boundary scenarios match contract.
[ ] External snippet file sits in exact search location, unshadowed by old files.
[ ] --snippet-path is configured independently of --sourcepath and compile classpath.
[ ] All @start/@end regions have valid names and boundaries.
[ ] File/region displayed by Javadoc is the exact code compiled and run.
[ ] Any hybrid snippet has zero text drift between inline and external.
[ ] @replace/@highlight/@link reviewed for rendered semantics.
[ ] Any fenced code block needing tests has a matching fixture/extractor.
[ ] DocLint -Xdoclint:all and -Werror emit zero release-blocking errors/warnings.
[ ] HTML pages exist and snippets are semantically reviewed.
[ ] Never treat Javadoc PASS as proof example code compiles/runs.
[ ] Tests use timeouts/cleanup where needed, zero production side effects.
[ ] No secrets, customer data, or private endpoints appear in docs/logs.
[ ] Build/docs/test artifacts share the same release commit/checksum.
[ ] CI uses clean workspaces and verifies exit codes for every step.
[ ] Clear owner assigned to update snippets when API/dependencies/JDK change.
```

## 22. Practical conclusion

**Javadoc is neither a compiler nor a test runner for code snippets.** Since **JDK 18**, `{@snippet}` has supported external files and markup regions; since **JDK 23**, Markdown documentation comments `///` make code spans, fenced code blocks, and API docs far easier to read. Both remain **official** mechanisms in modern JDKs, **requiring no preview/incubator flags**.

A trustworthy documentation system satisfies independent conditions:

1. **API source and example source compile** with an explicit minimum JDK/API target.
2. **Tests actually execute** and assert outputs/exceptions against the contract.
3. **Javadoc extracts the exact source/region** from verified files rather than stale copies.
4. **Rendered HTML is reviewed**, because DocLint does not catch every Markdown quirk or divergence between displayed text and author intent.
5. **Pipelines are reproducible**, keeping secrets and production side effects out of examples, with ownership/versioning as Java/JDK/dependencies evolve.

To meet all of these together, the pragmatic approach is **external snippets pointing into Java test sources**: the compiler checks types and imports, the test runner verifies behavior, and Javadoc extracts only the code learners need to see. For Markdown fenced blocks lacking external source files, **add dedicated test fixtures or extraction pipelines** before claiming "examples are tested".

**Key message:** a nicely rendered Javadoc page is a **necessary presentation condition**, not **proof that the code is correct**.

## 23. Official documentation and verification references

1. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413) — `{@snippet}` standardized in JDK 18, rationale, edge cases, and external code guidance.
2. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — `///` and CommonMark in JavaDoc from JDK 23, non-preview.
3. [Oracle JDK 27 — Documentation Comment Specification for Standard Doclet](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) — inline/external/hybrid snippets, file/class attributes, regions, markup, literal Markdown boundaries.
4. [Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — `--snippet-path`, `-sourcepath`, `-subpackages`, `-Xdoclint`, `-Werror`, encoding, and outputs.
5. [Oracle JDK 27 — JavaDoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/index.html) — guide to tool, snippets, Markdown documentation comments.
6. [Oracle JDK 26 — Snippets](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html) — class/file mechanics, local `snippet-files`, `@start`/`@end`, external/hybrid, display markup.
7. [Oracle — Programmer's Guide to Snippets](https://docs.oracle.com/en/java/javase/22/javadoc/programmers-guide-snippets.html) — explicitly notes Standard Doclet **does not compile/test snippets**, plus testing with external tools.
8. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html) — `///`, fenced blocks, literal tags, CommonMark rendering.
9. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`, classpath/module-path, source/API compatibility.
10. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — classpath, runtime, flags, target JDK constraints.
11. [OpenJDK — JEP 12: Preview Features](https://openjdk.org/jeps/12) — why preview code is bound to its release and must not be blindly ported.
12. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) and [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — examples of features finalized in JDK 24/25, distinguishing minimum JDK when testing snippets.
13. [CommonMark — Fenced Code Blocks](https://spec.commonmark.org/0.31.2/#fenced-code-blocks) and [Code Spans](https://spec.commonmark.org/0.31.2/#code-spans) — Markdown literal regions that do not auto-check Java syntax.
14. [Oracle JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — verify final/preview status per target JDK.
15. [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — select vendor/release JDKs still under support when running tests and publishing docs.

> **STEP 4 boundary:** Paths, Java code, and shell commands in this lesson are **instructions for learners to create projects and run themselves**. The Worker **did not create additional source/test files**, **did not run real `javac`/`javadoc`/JUnit/CI**, and **has not performed STEP 6 specialist Content QA**. Any output/HTML labeled "expected" must be verified against the matching JDK/toolchain during practice.
