# Distinguishing `javadoc` Snippet Syntax Checking from Compiling or Running Example Code

## 1. Three Different Questions When Verifying API Documentation

An API documentation page may display an example that looks plausible, yet that example could still fail to compile or produce wrong results when executed. Conversely, a Java class that works completely properly might fail to appear in documentation because Javadoc's `region` reference is wrong.

Starting in **Java 18**, JEP 413 added the **`{@snippet}`** tag for presenting code examples in API documentation. This mechanism remains supported on modern JDKs. In the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module, three goals must be clearly separated:

| Tool / Step | Question answered | Not automatically guaranteed |
| --- | --- | --- |
| **`javadoc`** (Standard Doclet) | Does the `{@snippet}` tag resolve, are the file and region found, is the markup valid, and can HTML be generated? | Whether the sample code is type-safe, syntactically valid Java, or runs correctly. |
| **`javac`** | Do the **`.java` files passed to the compile command** have valid Java syntax, types, names, and API signatures? | Whether runtime results are right; whether Javadoc extracts the right region. |
| **`java`**, tests, or assertions | When executed, does the code return expected results, throw expected exceptions, and perform expected side effects? | Whether the HTML documentation displays the right excerpt or formatting. |

**Principle:** Valid Javadoc, successful compilation, and correct runtime behavior are **three conditions that must be verified separately**. You cannot infer the other two from any single one.

### Lesson Objectives

After this lesson, you will be able to:

1. State accurately what Javadoc checks for inline and external snippets.
2. Create an API and a Java example class that can be compiled, run, and extracted by region into Javadoc.
3. Intentionally introduce three different kinds of errors to observe which tool catches each one.
4. Set up documentation and sample-code verification steps using commands that remain applicable on modern JDKs.

## 2. What Does `javadoc` Check in a Snippet?

### 2.1. Responsibilities of the Standard Doclet

Consider a tag referencing an external snippet:

```java
/**
 * Example:
 *
 * {@snippet class=TwiceExample region=usage}
 */
```

When generating documentation with the Standard Doclet, Javadoc handles:

- The syntax of the `{@snippet}` tag and attributes such as `class`, `file`, and `region`.
- Locating the external file, typically in the `snippet-files` directory of the package containing the API, or in a path specified via `--snippet-path`.
- Recognizing the region named `usage` via markup comments such as `// @start region=usage` and `// @end region=usage`.
- Recognized presentation directives such as `@highlight` and `@replace`, along with detectable markup errors.
- Consistency between inline and external content **if using a hybrid snippet** (a tag containing both forms).
- The resulting snippet content in the generated HTML documentation.

This is **structural and presentation checking for snippets**. The Standard Doclet **does not compile and does not run code inside snippets**. Even when content is declared with `lang=java`, that is still no guarantee that the content is a valid Java program. `lang` helps identify the language for display or processing by other tools.

The following inline snippet has valid tag structure, yet the statement inside has a Java type error:

```java
/**
 * {@snippet :
 *     int number = "not-a-number";
 * }
 */
```

Javadoc can display this statement as documentation content. It **does not automatically run `javac` on that statement**. For inline snippets, a short excerpt may even lack surrounding context such as `package`, `import`, class, or method declarations, so it cannot be assumed to be a standalone compilation unit.

### 2.2. Distinguishing API Sources Processed by Javadoc from External Snippet Code

Javadoc reads and parses the **API sources** to build the documentation model. If the API file itself contains a severe Java error, the `javadoc` command may still fail. However, Javadoc parsing the API file **does not turn lines of code inside external snippets into compiled and tested targets**.

Two situations must be distinguished:

- **API file has invalid Java syntax:** Javadoc may fail while parsing the API source, even if the snippet tag itself is valid.
- **External snippet file has invalid Java syntax or type errors:** Javadoc may still extract and display the snippet text, whereas `javac` will catch the error **if the example file is included in the compilation list**.

Options `-Xdoclint:all` and `-Werror` increase strictness when generating Javadoc: they check documentation issues and turn warnings into errors. They **do not add an example-execution step**, nor do they turn external snippets into compiled programs.

### 2.3. Why Care About Regions?

Suppose the Javadoc comment requests:

```java
{@snippet class=TwiceExample region=usage}
```

While the example file only contains:

```java
// @start region=sample
int result = Twice.twice(21);
// @end region=sample
```

The names `usage` and `sample` differ. This is a **region reference error**, which Javadoc must detect when processing the snippet. But the Java compiler treats marker comments as ordinary comments, so it can compile the example class cleanly. A region mismatch **is not a Java type error**.

## 3. Building an Example to Test All Three Steps

This section uses a tiny API with only stable Java syntax to demonstrate the Javadoc feature introduced in Java 18. The commands below are suitable for JDK **18 and later**.

### 3.1. Directory Tree

```text
demo/
└── src/
    └── demo/
        ├── Twice.java
        └── snippet-files/
            └── TwiceExample.java
```

`src/demo/Twice.java` is the API to document. `src/demo/snippet-files/TwiceExample.java` is the full Java class used for demonstration.

The name **`snippet-files`** has special meaning to the Standard Doclet. It resides inside the API's package directory, yet is not part of the Java package name. Both Java files below still declare `package demo;`.

### 3.2. API: `src/demo/Twice.java`

```java
package demo;

/**
 * Collection of simple arithmetic operations.
 */
public final class Twice {
    private Twice() {
    }

    /**
     * Multiplies an integer by two.
     *
     * <p>Usage example:</p>
     * {@snippet class=TwiceExample region=usage}
     *
     * @param value the integer to double
     * @return result equal to two times {@code value}
     */
    public static int twice(int value) {
        return value * 2;
    }
}
```

The method's Javadoc has one example-related job: locate `TwiceExample.java` and extract the `usage` region into the description of `Twice.twice`.

### 3.3. Example: `src/demo/snippet-files/TwiceExample.java`

```java
package demo;

/**
 * Executable example and behavior check for Twice.
 */
public final class TwiceExample {
    private TwiceExample() {
    }

    public static void main(String[] args) {
        // @start region=usage
        int result = Twice.twice(21);
        if (result != 42) {
            throw new AssertionError("Expected 42, got " + result);
        }
        System.out.println(result);
        // @end region=usage
    }
}
```

The `usage` region includes three parts: calling the API, verifying the value, and printing the result. Thanks to `AssertionError`, a wrong result causes the program to fail and exit with an error status rather than relying on a human reading the printed output. The Java `assert` keyword is not used here because assertions written with `assert` are **disabled by default** when running `java` without `-ea`.

The `// @start ...` and `// @end ...` comments do not affect compiling or running the Java class. They serve only Javadoc. When Javadoc is generated, the displayed content consists of the statements **between** the two markers, excluding the markers themselves.

## 4. Running Three Independent Checks

From the `demo/` directory, use JDK 18 or later and run the following commands. Examples are written in POSIX shell syntax; on PowerShell, adjust directory creation and line-continuation syntax accordingly.

### Step A — Compile **Both the API and the Example File**

```bash
mkdir -p build/classes

javac --release 18 -encoding UTF-8 -d build/classes \
  src/demo/Twice.java \
  src/demo/snippet-files/TwiceExample.java
```

If successful, the two files are compiled into `build/classes/demo/Twice.class` and `build/classes/demo/TwiceExample.class`.

**Easy to miss:** a build system or `javac` command might **not automatically collect** files inside `snippet-files`. Compiling only `Twice.java` tells you nothing about whether `TwiceExample.java` compiles. When using Gradle/Maven or CI, make sure example classes are actually included in a source set or dedicated compilation step for examples.

### Step B — Run the Example and Verify the Result

```bash
java -cp build/classes demo.TwiceExample
```

Expected output:

```text
42
```

If the result differs from 42, the program throws `AssertionError`; the process exit code is non-zero. This check proves behavior **for input 21**, not that every input is right. A significant API needs additional tests for boundary values, exceptions, edge cases, and behaviors specified by the API contract.

### Step C — Generate Javadoc and Check the Snippet

```bash
javadoc -d build/api \
  -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  src/demo/Twice.java
```

This command generates documentation for the **API file** `Twice.java`, while resolving the external snippet at `src/demo/snippet-files/TwiceExample.java` and the `usage` region. If a tag, file, or region error is reported, the documentation structure itself must be fixed.

After generating the documentation, open **`build/api/demo/Twice.html`**, locate the description of `twice(int)`, and verify:

- There is an excerpt starting with `int result = Twice.twice(21);`.
- The `@start` and `@end` lines do not appear as code to copy.
- `package demo`, the class declaration, and the `main` wrapper outside the region are not displayed.
- The excerpt reflects the latest example that was compiled and run.

Visual HTML inspection or targeted HTML tests check **published content**. They do not replace `javac` or `java`.

## 5. Three Experiments Exposing Verification Boundaries

Start from the working example in Sections 3–4. **For each experiment, change only one point, verify, and restore the original state before moving to the next experiment**.

### Experiment 1 — Javadoc Catches a Region Error, Java Still Runs

In `Twice.java`, change:

```java
{@snippet class=TwiceExample region=usage}
```

to:

```java
{@snippet class=TwiceExample region=missing}
```

The example file still only has region `usage`.

- **`javadoc`:** reports an error that the requested `missing` region was not found.
- **`javac`:** still compiles both Java files because the tag sits inside the API's Javadoc comment.
- **`java`:** still runs the example class, printing `42`.

Takeaway from this experiment: **compiling and running cleanly does not confirm that Javadoc extracted the right code region**.

### Experiment 2 — Javadoc Can Generate Docs for an Uncompilable Example

Restore the tag in `Twice.java` to `region=usage`. In `TwiceExample.java`, edit **only** the API call line:

```java
int result = Twice.twice("21");
```

`Twice.twice` takes an `int` parameter, while `"21"` has type `String`.

- **`javadoc`:** may still find the file, find `usage`, and display the ill-typed call; the Standard Doclet does not compile external snippets itself.
- **`javac`:** fails because a `String` argument does not match the `twice(int)` signature.
- **`java`:** must not be treated as a valid check in this state because no new compilation succeeded. If you re-run the stale class in `build/classes`, you might accidentally see `42` and be misled.

To avoid **stale classes** masking errors, automated workflows should stop when compilation fails and only run from outputs of the current build.

### Experiment 3 — Both Javadoc and `javac` Succeed, Yet the Program Is Wrong

Restore the call `Twice.twice(21)`. In **`Twice.java`**, change the method body:

```java
return value * 3;
```

The API signature and snippet region remain unchanged. The example file still expects 42, yet receives 63 at runtime.

- **`javadoc`:** still generates documentation and extracts the `usage` region because the tag, file, and region are valid.
- **`javac`:** still compiles because all expressions are well-typed.
- **`java`:** fails with `AssertionError` because `result` is `63`, not `42`.

This case is especially important when maintaining a library: **code that compiles and documentation that builds cleanly can still violate the behavioral contract**.

### Summary Table of Expected Results

| Example state | `javadoc` | `javac` (with example file) | `java` running fresh build |
| --- | --- | --- | --- |
| Original code and region both correct | Succeeds | Succeeds | Succeeds, prints `42` |
| Javadoc references `region=missing` | Region error | Succeeds | Succeeds, prints `42` |
| Example file calls `twice("21")` | May succeed | Type error | Does not run because compilation failed |
| API returns `value * 3` | Succeeds | Succeeds | Fails due to assertion |

*The results above represent expected behavior of the example when running the stated commands; these are experiments for you to perform, not transcripts already run in this lesson.*

## 6. What Else Needs Checking to Trust the Documentation?

### 6.1. Recognizing the Limits of Each Check

| Claim | True or False? | Explanation |
| --- | --- | --- |
| "`javadoc` succeeded, so the Java code in the snippet is valid." | **False** | The Standard Doclet does not compile snippet code. |
| "Compiling the API file succeeded, so files in `snippet-files` also compile." | **False** | You must actually pass example files to `javac` or configure the corresponding source set. |
| "`javac` succeeded, so `twice(21)` returns 42." | **False** | Valid types do not imply right behavior; you must run and verify. |
| "`java` printed 42, so the HTML displays the right region." | **False** | Java programs do not read region references in Javadoc. |
| "`-Xdoclint:all -Werror` helps catch documentation errors." | **True**, within its supported scope | This configuration increases Javadoc checks and turns warnings into errors; it does not replace compiling/testing examples. |
| "External snippets can be used to ease compiling and testing." | **True** | Java files outside Javadoc can be compiled like regular source code. |

### 6.2. Inline, External, and Hybrid Snippets Offer Different Verification Levels

An **inline snippet** places content directly inside the comment:

```java
/**
 * {@snippet :
 *     int result = Twice.twice(21);
 * }
 */
```

The advantage is brevity and visibility alongside the API. The limitation is that the code is not compiled automatically; to test it, you need tooling or a process to extract the code, wrap it in valid Java context, and verify it.

An **external snippet** places content in a separate file and references it via `class` or `file`. This is the appropriate choice when you want to compile and execute examples. However, **you must actively include the example file in the verification process**; storing it externally does not automatically trigger testing.

A **hybrid snippet** contains inline content while also pointing to an external file/region. Javadoc can compare the rendered text of both forms and report an error if they do not match. Still, two texts **matching string-for-string** does not indicate whether the Java code compiles or runs properly.

Another case requiring attention is `@replace`: Javadoc can display text that differs from the actual source code to improve readability. Compile/test results then verify only the **source code that ran**, not necessarily that the **transformed text** can be copied and compiled. For examples meant for learners to copy and paste, avoid character replacements that alter semantics.

### 6.3. CI-Friendly Verification Flow

```mermaid
flowchart TD
    A["Edit API, example, or documentation"] --> B["javac: compile API + external snippets"]
    B --> C{"Compilation passed?"}
    C -- "No" --> D["Fix syntax, types, API references"]
    C -- "Yes" --> E["java / unit tests: run examples"]
    E --> F{"Results right?"}
    F -- "No" --> G["Fix behavior or expectations"]
    F -- "Yes" --> H["javadoc: resolve tags, files, regions"]
    H --> I{"Docs generation passed?"}
    I -- "No" --> J["Fix tags, paths, or markers"]
    I -- "Yes" --> K["Review HTML: right region, right content"]
    K --> L["Accept change"]
    D --> B
    G --> E
    J --> H
```

Sample command sequence suitable for a CI step running in `demo/`, if the project uses a POSIX shell:

```bash
set -eu
mkdir -p build/classes

javac --release 18 -encoding UTF-8 -d build/classes \
  src/demo/Twice.java \
  src/demo/snippet-files/TwiceExample.java

java -cp build/classes demo.TwiceExample

javadoc -d build/api -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  src/demo/Twice.java
```

`set -e` stops the chain when a command returns a non-zero exit code, preventing a compilation or assertion failure from allowing later steps to pass. In larger build systems, these can be structured as equivalent tasks with separate logs retained for the three verification layers.

**Scope of CI results:** this pipeline verifies the compiled example class, the current runtime input, and documentation validity. It does not prove every path through the API; to broaden confidence, add unit tests and datasets covering published behaviors.

## 7. Common Maintenance Scenarios

Suppose the library changes the signature of `twice(int)` to a function taking `long` and returning `long`. A developer updates only the API without updating the example, making some expressions ill-typed. **`javac` run with the snippet file** will detect the signature mismatch. If the developer updates the example code as well but forgets to update the region in Javadoc, **`javadoc`** will report an error or the docs will miss the corresponding excerpt. If both are syntactically consistent yet the API fails to return the documented value, **runtime tests** catch it.

Using all three checks also speeds up diagnosis: do not waste time hunting for `@start` errors when `javac` reports a type mismatch, and do not modify program logic when Javadoc reports a missing `region`.

### Practice Questions

1. Write an inline snippet calling a non-existent method. Generate Javadoc, then explain why the result does not prove the call is valid.
2. Try removing `TwiceExample.java` from the `javac` command. What does compiling `Twice.java` alone tell you, and what does it fail to tell you?
3. Rename `region=usage` on only one side. Name the exact tool that should report an error.
4. Change `Twice.twice(21)` to return a wrong value that still has the right type. How do you ensure CI fails before publishing documentation?
5. Explain why when using `@replace`, compiling the original file may not be enough to guarantee the displayed text can be copied and run.

## 8. Official References

- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): origin of the snippet feature in Java 18.
- [Oracle Javadoc Guide — Snippets (JDK 26)](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html): writing inline, external, and hybrid snippets, regions, and the **Testing Snippets** section; confirms the Standard Doclet does not compile or test snippets.
- [JavaDoc Documentation Comment Specification (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): specification for snippet tags, markup, and code regions.
- [The javadoc Command (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): using `--snippet-path`, `-Xdoclint`, `-Werror`, and documentation generation options.

**Key Takeaway:** `javadoc` verifies how **examples are included in documentation**; `javac` verifies the validity of **the code selected for compilation**; `java` and tests verify **runtime behavior**. All three retain distinct roles on modern JDKs.
