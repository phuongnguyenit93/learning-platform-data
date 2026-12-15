# Compiler Warnings, Lint, Formatting, and Static Analysis in Java 27

A Java project may **compile successfully** yet still contain unsafe casts, deprecated APIs slated for removal, unclosed resources, Javadoc mistakes, or patterns that make maintenance difficult. Conversely, a project with hundreds of uncategorized warnings causes developers to ignore genuinely dangerous ones.

In **Java 27**, a code quality workflow should combine **`javac` diagnostics**, **lint categories**, **automated formatting**, **static analysis tools**, and **testing**, rather than expecting a single tool to handle everything.

This lesson belongs to the **Builds and Dependency Management** chapter in the **Java 27 and Related Knowledge** module. It describes currently supported Java SE APIs and tools. Maven, Gradle, and third-party plugins are introduced as **integration options**, noting that versions compatible with JDK 27 must be selected.

## 1. Distinguishing Compiler Errors, Warnings, Lint, and Static Analysis

| Concept | Goal | Impact When Detected | Example Tools |
| --- | --- | --- | --- |
| **Compiler error** | Detects invalid programs per Java language/type rules | `javac` fails to produce a valid build | `javac` |
| **Compiler warning** | Highlights risks or code needing attention even when compilable | May not block the build by default | `javac` diagnostics |
| **Lint** | Enables extra warning categories per compiler rules | Can be enabled per group and escalated in severity | `javac -Xlint` |
| **Formatting** | Standardizes source presentation | Formatter rewrites text; check mode can fail CI | Google Java Format, Spotless, IDE formatter |
| **Style checks** | Verifies syntax, organization, naming, and documentation conventions | Reports project policy violations | Checkstyle |
| **Bug-oriented static analysis** | Finds potential bug patterns, data flow, and API misuse | Reports findings with varying severity/confidence | SpotBugs, PMD, Error Prone |
| **Dependency analysis** | Inspects dependencies and build-related risks | Warns on conflicts, unwanted APIs, library versions | Maven/Gradle dependency reports, `jdeps` |
| **Tests** | Verifies runtime behavior | Fails if tests catch incorrect behavior | JUnit, integration tests |

**A compiler warning is not the same as a compiler error.** With `-Werror`, emitted warnings can fail compilation, yet the underlying cause remains a warning promoted to a failure condition.

**A formatter is not a static bug analyzer.** Changing indentation or brace placement improves consistency, but does not prove code is safe regarding `null`, concurrency, or exception paths.

**Static analysis does not replace testing.** Tools analyze only according to models and rules they understand; bugs depending on real data, runtime configuration, or system interactions can still slip through.

## 2. Development Workflows Need Layered Controls

A typical pipeline includes:

```text
Source .java + dependencies + JDK 27 toolchain
           │
           ├──► Formatter check ──► check formatting diffs
           │
           ├──► javac ────────────► errors / warnings / -Xlint
           │                                  │
           │                                  └─► -Werror or -Werror:key
           │
           ├──► Style/static analyzers ──► rule violations / findings
           │
           ├──► Unit + integration tests ──► behavioral failures
           │
           ├──► Javadoc/doclint ─────────► API documentation errors
           │
           └──► Build/package ──────────► artifact
                                              │
                                      release if policy PASSES
```

The diagram shows **check layers**; builds do not have to execute steps in this exact order. For example, SpotBugs typically analyzes **compiled bytecode**, while a formatter checks source files independently.

Each step should have an agreed **purpose, tool version, build-blocking threshold, and finding triage workflow**. A CI spitting out hundreds of ignored warnings is usually less effective than CI with clear policies and low noise.

## 3. Observing Compiler Warnings with javac in JDK 27

Basic commands:

```bash
javac --version
javac --help-lint
javac -Xlint LintExample.java
```

- `javac --version` confirms which compiler is used.
- `javac --help-lint` lists the **lint keys actually available on that JDK**; this is the reliable way to avoid copying lists from another version.
- `-Xlint` enables recommended lint categories; in JDK 27, `javac` documentation describes all available lint categories as recommended.
- `-Xlint:all` enables all lint categories.
- `-Xlint:unchecked,rawtypes` enables only the two listed categories.
- `-Xlint:all,-serial` enables all categories except `serial`.

Do not confuse compiler `-Xlint` with a code-formatting command; it **only diagnoses** and never modifies source files.

### 3.1. Reading a Diagnostic

Example output format:

```text
LintExample.java:9: warning: [unchecked] unchecked conversion
    List<String> names = raw;
                         ^
```

Typical details shown:

1. Filename, line number, and sometimes column position.
2. Severity such as `warning` or `error`.
3. Lint key in brackets, e.g., `[unchecked]`.
4. Description and the relevant source location.

This is a **format illustration**; exact wording and line numbers vary across compiler versions and actual source code.

If the warning is `[rawtypes]`, find variables or signatures using a generic type **without type arguments**. If it is `[deprecation]`, identify which API element is marked deprecated, starting from its Javadoc and suggested replacement.

### 3.2. Practical Command When Compiling Multiple Files

```bash
javac -encoding UTF-8 --release 27 -Xlint:all -d out src/example/*.java
```

The glob `src/example/*.java` depends on the shell/environment; in real projects with multiple source sets and dependencies, let **Maven/Gradle** construct the appropriate command line. This command only illustrates encoding, release, lint, and output directory options, omitting classpath/module path.

## 4. Most Useful Lint Categories

All names below belong to documented `-Xlint` categories in JDK 27:

| Lint Key | What to Watch For | Risk Example |
| --- | --- | --- |
| `unchecked` | Generic operations not fully type-checked by compiler | Assigning raw `List` to `List<String>` |
| `rawtypes` | Using a generic class/interface without type arguments | `List items` instead of `List<String>` |
| `deprecation` | Using an API marked `@Deprecated` | Relying on a discouraged method |
| `removal` | Using an API deprecated **for removal** | Risk of disappearing in a future release |
| `fallthrough` | Switch statement case falling through unprotected into next branch | Missing `break` in classic switch statement |
| `finally` | `finally` cannot complete normally, e.g., `return` masking results/exceptions | Hard to trace original errors |
| `try` | Issues related to try-with-resources | Resource declared yet unreferenced in certain patterns |
| `serial` | Issues related to serializable classes | Missing serialization metadata/contract |
| `cast` | Redundant casts | `(String) "hi"` |
| `overrides` | Anomalies in override signatures | Varargs vs. array mismatch between base and overriding method |
| `options` | Unusual/incompatible compiler flags | Invalid combination of source/release flags |
| `path` | Invalid classpath or path entries | Dependency pointing to non-existent directory |
| `processing` | Issues during annotation processing | Processor failing to claim annotations |
| `exports` | Issues with types in a module's API | Exported API exposing an inaccessible dependent type |
| `module` | Issues in module declarations/usage | Signs of improper module structure |
| `dangling-doc-comments` | Misplaced Javadoc comments | Comment no longer attached to intended declaration |

This table does not replace `javac --help-lint`: lint keys can continue to evolve across JDKs. **Default** warnings and warnings enabled by `-Xlint` are also not completely identical.

### 4.1. Choosing a Targeted Lint Set

Teams can start with categories impacting correctness and API lifecycle:

```bash
javac -Xlint:unchecked,rawtypes,deprecation,removal,fallthrough,try -d out LintExample.java
```

After addressing historical warnings, expand to `-Xlint:all` to evaluate which policy fits best. Never disable all compiler warnings just because a few remain uncategorized.

## 5. Practical Example: Raw Types and Unchecked Conversions

Create `LintProblem.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class LintProblem {
    static List<String> copyUnsafe(List source) {
        List<String> result = source;
        return result;
    }

    public static void main(String[] args) {
        List source = new ArrayList();
        source.add("Java 27");

        List<String> result = copyUnsafe(source);
        System.out.println(result.get(0));
    }
}
```

Verification command:

```bash
javac -Xlint:rawtypes,unchecked -d out LintProblem.java
```

Typical warning locations:

- `List source` and `new ArrayList()` use **raw types**.
- `source.add(...)` operates on a raw generic collection.
- `List<String> result = source;` performs an **unchecked conversion** because the compiler cannot verify every element is a `String`.

The code still compiles and runs on the demo data, yet if `source` contains an `Integer`, a subsequent access can throw `ClassCastException`. One test input succeeding does not prove type safety.

### 5.1. Fixing for Type Safety

Create `LintFixed.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class LintFixed {
    static List<String> copy(List<String> source) {
        return new ArrayList<>(source);
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("Java 27");

        List<String> result = copy(source);
        System.out.println(result.get(0));
    }
}
```

Commands:

```bash
javac -Xlint:rawtypes,unchecked -Werror -d out LintFixed.java
java -cp out LintFixed
```

Output:

```text
Java 27
```

The fix is not just adding `<String>` to a few lines: the **method contract** specifies the input type and the constructor uses diamond syntax. This code no longer relies on runtime casts to treat `Object` as `String`.

### 5.2. What If a Boundary Truly Receives Untyped Data?

Do not cast `List<?>` straight to `List<String>` and hide the warning:

```java
// Not a type-safe solution:
// @SuppressWarnings("unchecked")
// List<String> strings = (List<String>) unknown;
```

If input arrives from an untyped API or JSON decoded into arbitrary objects, **validate every element**:

```java
import java.util.ArrayList;
import java.util.List;

static List<String> checkedStrings(List<?> source) {
    List<String> result = new ArrayList<>();

    for (Object value : source) {
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("Element is not a String");
        }
        result.add(text);
    }

    return List.copyOf(result);
}
```

This is a **method fragment** placed inside a class, with the two imports shown. For legacy data, validating at the **boundary** is safer than assuming without proof.

## 6. @SuppressWarnings: Scoped Exceptions

Java supports the `@SuppressWarnings` annotation to silence specified compiler warnings within an appropriate scope:

```java
@SuppressWarnings("unchecked")
static <T> T castAfterValidation(Object value) {
    return (T) value;
}
```

**The example above only shows syntax and still performs an unchecked cast.** Naming it `castAfterValidation` does not make the cast safe. Any real `@SuppressWarnings("unchecked")` requires reasoning/tests proving the invariant before casting.

Usage rules:

1. **Prefer fixing warnings** over suppressing them.
2. Apply the annotation to the **narrowest possible scope**: variable, method, or class that actually needs it.
3. Document briefly why the warning is a false positive or cannot be removed via redesign.
4. Do not use `@SuppressWarnings("all")` as a general policy.
5. Not every lint category can be suppressed via annotations; for example, command-line option/path issues require fixing **build configuration**, not annotating source files.

For warnings triggered by external dependencies, first check whether you can **upgrade the library**, switch APIs, or configure the analyzer to skip generated/vendor code. Do not put broad suppressions on application modules to hide all warnings.

## 7. Deprecation and APIs Marked forRemoval

Two related cases with different severity:

- `@Deprecated`: element is no longer recommended for use; may still be provided.
- `@Deprecated(forRemoval = true)`: the API author announces intent to remove it in a future release; this signals migration should be prioritized.

Self-contained example using the project's own API:

```java
public class CompatibilityExample {

    @Deprecated(since = "27", forRemoval = true)
    static String oldDisplayName(String name) {
        return name.toUpperCase();
    }

    static String displayName(String name) {
        return name.strip().toUpperCase(java.util.Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(displayName("Java"));
    }
}
```

This snippet does not call the old API, so no call-site warning is emitted. If **another** class calls `oldDisplayName(...)`, the compiler can emit `[removal]` when the corresponding lint category is enabled.

**Do not mistakenly assume an element marked `forRemoval` has already been removed in Java 27**: it may still exist in the current release. However, new projects should avoid choosing it when a supported replacement exists.

### 7.1. Practical Migration Policy

When encountering a warning:

1. Read the **API's Javadoc** and `@Deprecated.since`/`forRemoval`.
2. Find the replacement API in documentation for the **exact JDK/library version**.
3. Evaluate semantic differences, not just renaming.
4. Update code, tests, and dependencies.
5. Check every affected module/consumer.
6. Only use temporary suppressions with an expiration and clear justification.

Enabling `-Xlint:deprecation,removal` is the way to locate old API usages; you **do not need** to inspect internal JDK library files or depend on `sun.*` APIs.

## 8. Switch Fallthrough, finally, and Warnings That Cause Logic Bugs

In colon-style switch statements, omitting `break` in a matching branch causes execution to fall through into the next branch:

```java
static String describe(int status) {
    StringBuilder result = new StringBuilder();

    switch (status) {
        case 1:
            result.append("created");
            // Missing break: falls through to case 2.
        case 2:
            result.append(" processed");
            break;
        default:
            result.append("unknown");
    }

    return result.toString();
}
```

`javac -Xlint:fallthrough` helps catch patterns needing review. For new code, **switch expressions** or arrow-style branches (`case ... ->`) are clearer when appropriate:

```java
static String describe(int status) {
    return switch (status) {
        case 1 -> "created";
        case 2 -> "processed";
        default -> "unknown";
    };
}
```

Not every fallthrough is wrong: sometimes it is intentional. Express it clearly and test it; do not use comments/suppressions merely to bypass a case you do not understand.

### 8.1. finally Can Mask the Original Error

```java
static int badExample() {
    try {
        throw new IllegalStateException("origin");
    } finally {
        return 0;
    }
}
```

Returning inside `finally` suppresses propagation of the original exception. `-Xlint:finally` is designed to warn about `finally` blocks that cannot complete normally.

Fix: use `finally` only for cleanup and **never return/throw uncontrollably** to swallow error paths. For `AutoCloseable` resources, prefer `try-with-resources` to close cleanly and preserve cleanup failures as suppressed exceptions.

## 9. -Werror: Defining a Boundary for Warnings

Command:

```bash
javac -Xlint:all -Werror -d out LintFixed.java
```

enables all lint categories and turns **emitted warnings** into compilation failures. `-Werror` does not enable lint categories on its own: to fail on a warning group, ensure that group is **enabled**.

**JDK 27** `javac` documentation also describes selecting specific lint categories to treat as errors via:

```bash
javac -Xlint:unchecked,rawtypes,deprecation \
      -Werror:unchecked,rawtypes \
      -d out LintFixed.java
```

Meaning:

- `unchecked` and `rawtypes` warnings are enabled and can fail compilation.
- `deprecation` warnings are still emitted for review, yet **do not fail compilation under the `-Werror:...` selection above**.
- `-Werror` without a list fails on **all** emitted warnings, including non-lint warnings.

**Toolchain compatibility:** the `-Werror:<key>` syntax is documented for JDK 27; if a project must still build on an older JDK, verify whether that release's compiler supports it. Do not blindly copy new flags expecting older compilers to understand them.

### 9.1. No Need to Block Every Warning on Day One

A reasonable rollout path:

1. Start by enabling `-Xlint` on CI and archiving reports.
2. Categorize warnings by risk and module.
3. Fix dangerous warnings and warnings appearing in new code.
4. For legacy code, establish a controlled baseline without hiding new warnings.
5. Enable `-Werror` on cleaned-up categories.
6. Expand scope as tooling and dependencies stabilize.

Enabling `-Werror` abruptly on a monorepo with thousands of warnings from generated code can make CI unusable. What matters is **preventing new debt and measurably reducing existing debt**.

## 10. Toolchains, --release, and Checking Against Proper Java 27

Warnings depend on the **compiler version** and language/API target you choose. Separate:

- **JDK running Maven/Gradle:** the JVM executing the build tool.
- **JDK used as compiler:** the actual `javac` compiling code.
- **Target release:** permitted language level, class-file version, and standard APIs.
- **JRE/JDK running the app:** the actual runtime environment.

Example:

```bash
javac --version
javac --release 27 -Xlint:all -d out LintFixed.java
```

`--release 27` tells `javac` running on JDK 27 to use the language, public APIs, and class-file target corresponding to Java 27.

If a library still supports **Java 21** while building with **JDK 27**, using `--release 21` for that code instructs the compiler to check APIs/language at level 21:

```bash
javac --release 21 -Xlint:all -d out LintFixed.java
```

This still **does not replace** running tests on an actual JDK 21 when the project claims support for that runtime, especially for dependencies and OS/native behaviors.

### 10.1. Why Not Use Only -source/-target?

`-source` controls language rules and `-target` controls class-file version, yet neither prevents accidentally using **newer JDK APIs**. When compatibility with a specific Java release is needed, `--release` is preferred.

With Gradle, configure **Java toolchains** to align compiler/Javadoc/test runtimes where appropriate. With Maven, ensure the process invokes the intended compiler/toolchain rather than only setting `<maven.compiler.release>` and ignoring the actual JDK.

A formatter or static analyzer may also need **its own version** supporting Java 27 syntax. Building on JDK 27 does not guarantee third-party plugins already parse new syntax.

## 11. Annotation Processing: Configure Explicitly, Do Not Rely on Legacy Auto-Discovery

Projects using annotation processors such as DTO generators, mappers, or metadata tools must declare **processor paths/dependencies** explicitly. In current `javac`, processing is configured using options like `-processor`, `--processor-path`, `--processor-module-path`, or `-proc:full`/`-proc:only`.

```bash
javac --release 27 \
      --processor-path path/to/processor.jar \
      -processor example.processor.MyProcessor \
      -d out \
      src/example/App.java
```

This is a **configuration pattern**, not a runnable demo: `example.processor.MyProcessor` and `path/to/processor.jar` are placeholders requiring a real processor, complete dependencies, and valid source files.

Modes:

| Flag | Behavior |
| --- | --- |
| `-proc:none` | Performs no annotation processing |
| `-proc:only` | Runs annotation processing without continuing regular class compilation |
| `-proc:full` | Performs both processing and compilation |
| `-processor A,B` | Selects processors by name |
| `--processor-path path` | Specifies where to look for processors |
| `--processor-module-path path` | Specifies where to look for modular processors |

Important modern rule: **do not assume simply having a processor on the classpath makes every JDK compiler run it automatically as before**. Check JDK 27 and build plugin configuration, declaring processors via dedicated dependency scopes/modes.

Benefits:

- Clear visibility into **which plugins execute code during the build**.
- Prevents adding an unrelated dependency from accidentally activating an unwanted processor.
- More reliable build reproducibility.
- Fewer processing warnings and local/CI discrepancies.

Do not disable all processing just to "clear warnings" if the project genuinely relies on source generation; doing so can make generated classes disappear.

## 12. DocLint: Checking Javadoc Is a Separate Step

Documentation comments can contain broken `{@link ...}` links, missing `@param`, missing `@return`, invalid HTML structure, or API reference errors.

The JDK provides **DocLint** in two tools:

- `javac -Xdoclint`: enables doc-comment checks during compilation (disabled by default in `javac`).
- `javadoc -Xdoclint:all`: validates documentation during API doc generation; standard Javadoc has DocLint enabled per current documentation.

Example:

```bash
javac -Xdoclint:all/protected -d out src/example/Calculator.java
javadoc -Xdoclint:all -d docs src/example/Calculator.java
```

These are example commands assuming `Calculator.java` exists; depending on packages, modules, and classpath, additional options may be required.

### 12.1. DocLint Groups

| Group | Detects |
| --- | --- |
| `accessibility` | Certain accessibility issues in Javadoc HTML |
| `html` | Certain HTML structural errors |
| `missing` | Missing comments/tags per visibility level |
| `reference` | Broken API references, `@see`, `@link`, `@param`, `@throws` |
| `syntax` | Syntax errors in documentation comments |

You can specify the access level:

```bash
javac -Xdoclint:all/protected -d out src/example/Calculator.java
```

This checks `protected` and `public` declarations per DocLint rules rather than requiring Javadoc on every private helper.

### 12.2. Example of Valid Documentation

```java
/**
 * Computes the sum of two integers.
 *
 * @param left first addend
 * @param right second addend
 * @return sum of the two integers
 */
public static int add(int left, int right) {
    return Math.addExact(left, right);
}
```

This is a fragment inside a class, not a standalone Java file. It describes the API, parameter names, and return value. To document that addition **can throw `ArithmeticException` on overflow**, documentation should also specify that contract.

**DocLint does not auto-fix doc errors** nor guarantee HTML meets every standard. It provides focused validation and should be paired with API reviews and testing.

## 13. Automated Formatting and Linting Are Two Different Jobs

A **formatter** parses source and re-emits layout according to deterministic rules. In *apply* mode, the formatter can **modify files**. In *check* mode, it only verifies whether current source matches expected output.

**Linters/static analyzers** primarily produce diagnostics/findings; they may offer auto-fixes, though such fixes should not be equated with formatting.

Example of two distinct problems:

```java
// Formatting problem:
class  Example{ int number(){return 27;} }

// Type-safety problem, unsolvable by indentation alone:
java.util.List raw = new java.util.ArrayList();
```

A formatter can adjust spaces, indentation, line breaks, or braces, yet **cannot turn a raw `List` into a type-safe generic `List<String>`**.

### 13.1. Common Formatter Tools

Practical choices:

- **Google Java Format**: opinionated formatter with minimal configuration, often integrated via IDE or build tools.
- **Spotless**: integrates into Gradle/Maven with **check/apply** tasks, can invoke Google Java Format and check config files/headers.
- **IDE formatter**: convenient locally, though policies must be exported/shared so team members' IDEs do not produce conflicting diffs.
- **EditorConfig**: specifies file attributes like charset, end-of-line, and indentation for supporting editors; **does not replace** a full Java formatter.

For Java 27, verify **the underlying formatter/parser version supports the syntax used by your project**. An older third-party formatter may fail on newer language constructs even when `javac 27` compiles them.

### 13.2. Check in CI, Apply Locally

Recommended workflow:

```text
Developer modifies source
   ├── runs formatter apply when needed
   ├── reviews diff
   └── commits
         │
         ▼
CI runs formatter check
   ├── PASS → continues to compiler/lint/static analysis
   └── FAIL → reports unformatted files
```

CI should normally **fail and require the developer to commit properly formatted code**, rather than silently rewriting files and publishing an artifact built from unreviewed code. This keeps tested code aligned with committed code.

## 14. EditorConfig: A Simple Convention Across IDEs

Illustrative `.editorconfig` file:

```ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.java]
indent_style = space
indent_size = 4

[*.md]
trim_trailing_whitespace = false
```

Meaning:

- `charset=utf-8` helps prevent encoding errors, especially with non-ASCII docs or strings.
- `end_of_line=lf` standardizes line endings when collaborating across OSes.
- `insert_final_newline=true` ensures consistent trailing newlines.
- `trim_trailing_whitespace=true` limits extraneous trailing spaces.
- `indent_size=4` applies to editors/plugins honoring the setting.

**Do not assume EditorConfig overrides Google Java Format.** Where a formatter enforces its own conventions, the formatter remains the authoritative check for Java code; EditorConfig primarily standardizes editor behavior and non-Java files.

This is a **configuration file example**, not a request to create extra files in this assignment.

## 15. Gradle Kotlin DSL: Configuring Warnings and Formatters

For Gradle projects using Kotlin DSL, the following can go into `build.gradle.kts`:

```kotlin
plugins {
    java
    id("com.diffplug.spotless") version "8.12.0"
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 27
    options.encoding = "UTF-8"
    options.compilerArgs.addAll(
        listOf(
            "-Xlint:all",
            "-Werror"
        )
    )
}

spotless {
    java {
        target("src/**/*.java")
        googleJavaFormat()
    }
}
```

**Notes on the example:**

1. `java.toolchain` selects an appropriate JDK 27 if installed or if Gradle provisioning is configured.
2. `options.release = 27` controls `javac`'s language/API/class-file target.
3. `options.compilerArgs` passes actual flags to the Java compiler.
4. `spotless` provides check/apply tasks via the configured formatter.
5. `Spotless 8.12.0` is a **concrete plugin version released in 2026**, yet you still must verify **Gradle, JDK, and Google Java Format compatibility** with your actual project. Do not treat this version as mandatory or permanent.
6. Calling `googleJavaFormat()` without a version argument uses the plugin's default; for strictly reproducible builds, **pin a verified formatter engine version** per Spotless documentation.

Commands once the project is configured:

```bash
./gradlew spotlessCheck
./gradlew spotlessApply
./gradlew clean check
```

- `spotlessCheck`: verifies formatting, suitable for CI.
- `spotlessApply`: fixes formatting, suitable for developers before committing.
- `check`: runs verification tasks per project setup.

On Windows, use `gradlew.bat` accordingly. Do not run `spotlessApply` directly on CI if policy requires building exact committed sources.

### 15.1. Before Failing on Every Warning

You can start with:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf("-Xlint:unchecked,rawtypes,deprecation,removal")
    )
}
```

Once warnings are addressed, add `-Werror` or `-Werror:unchecked,rawtypes` on JDK 27. Do not switch `-Xlint:all` to `-Xlint:none` just to get a green pipeline.

**Limitation:** the configuration above affects only Gradle-managed `JavaCompile` tasks and their source sets. If other code is compiled via standalone `javac` calls, annotation generators, or separate builds, apply equivalent policies there.

## 16. Maven: Configuring javac Warnings with the Compiler Plugin

For Maven projects, a minimal `pom.xml` example can use **Maven Compiler Plugin 3.16.0** and JDK 27:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>lint-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>27</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <showWarnings>true</showWarnings>
                    <compilerArgs>
                        <arg>-Xlint:all</arg>
                        <arg>-Werror</arg>
                    </compilerArgs>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Meaning:

- `maven.compiler.release` requests compilation at the Java 27 level per plugin/JDK.
- `compilerArgs` passes `-Xlint:all` and `-Werror`.
- `showWarnings=true` does not replace **enabling lint categories** via `-Xlint`.
- The plugin version is explicitly declared so builds do not pick different default versions.

Illustrative command when JDK 27 and Maven are available:

```bash
mvn -B -ntp clean verify
```

**Do not confuse plugin version with Maven or JDK version.** A given Maven Compiler Plugin version can support multiple JDKs, yet before upgrading the JDK confirm Maven runtime, compiler plugin, surefire/test plugins, and static analyzers also support that environment.

### 16.1. Compiler Plugin Is Not a Formatter or Bug Analyzer

`maven-compiler-plugin` handles compilation. Formatters, Checkstyle, PMD, and SpotBugs require **their own plugins and configurations**; they are not activated merely by passing `-Xlint:all` to the compiler.

If using the Spotless Maven Plugin, `spotless:check`/`spotless:apply` are the corresponding goals **when the plugin is declared**. Never assume those goals exist in a POM containing only Maven Compiler Plugin.

## 17. Static Analysis: Choosing Tools by Risk Type

A Java project does not necessarily need every tool below; each has a distinct scope:

| Tool | Primary Analysis | Strengths | Things to Watch |
| --- | --- | --- | --- |
| `javac -Xlint` | Source/typing/compiler diagnostics | Built into JDK, easy build integration | Does not catch all logic bugs |
| Checkstyle | Structural/style/source conventions | Naming, imports, code conventions | Not a deep data-flow bug detector |
| PMD | Source rules and some flow analysis | Complexity, suspicious patterns, anti-patterns | Rule set needs tuning; false positives possible |
| SpotBugs | Bytecode analysis | Bug patterns, null/resource/concurrency findings | Requires bytecode; verify Java 27 class-file support |
| Error Prone | Static checks integrated into `javac` | Many bug patterns at compile time | Plugin/version closely tied to exact JDK/compiler |
| Formatter | Standardizes source presentation | Reduces stylistic diffs | Does not replace semantic analysis |
| `jdeps` | Class/package/module dependency analysis | Detects JDK internal references/module boundaries | Not a Java security scanner or full bug analyzer |

**Do not put every tool in CI just because it is popular.** Identify the classes of bugs you truly need to prevent, capacity to triage findings, and runtime cost.

Example lightweight policy:

1. `javac -Xlint:all` for compiler warnings.
2. Spotless check for formatting.
3. Checkstyle or PMD for team conventions.
4. SpotBugs for bytecode bug patterns.
5. Tests and dependency/security scanning for risks beyond source-level static analysis.

Another organization might use Error Prone instead of part of PMD's rule set; **avoid enabling overlapping rules** that report the exact same issue under three different names.

### 17.1. Always Verify Java 27 Parsing Support

JDK 27 introduces its own source level and class-file version. Third-party tools may not yet:

- Read Java 27 class-file versions.
- Parse new syntax corresponding to source level 27.
- Be compatible with `javac 27` internals/compiler hooks.
- Support the project's compiler plugins or annotation processors.

Therefore, **do not assume** a version of SpotBugs, PMD, Checkstyle, or Error Prone works just because JDK 27 installed cleanly. Before enabling CI failures, test exact tool versions against the repo and target JDK runtime.

## 18. What Makes a Static-Analysis Finding Useful?

Suppose a tool reports: *potential null dereference*. That signal is a **hypothesis about a buggy path**, not proof the program is guaranteed to crash at runtime.

Triage workflow:

1. Read the **rule ID**, severity, and source/bytecode location.
2. Reproduce the path that could produce `null` or invalid state.
3. Check the API contract and project invariants.
4. Fix code if buggy: validate inputs, adjust control flow, or refine data models.
5. Add unit/integration tests proving the case is guarded.
6. If the rule is a false positive, add a **narrow** suppression with justification and owner.
7. Re-evaluate after each tool upgrade.

Example contract improvement:

```java
static int nameLength(String name) {
    return name.length();
}
```

If `name` is not guaranteed non-null, the call can throw `NullPointerException`.

A clearer option:

```java
static int nameLength(String name) {
    return java.util.Objects.requireNonNull(
            name, "name must not be null"
    ).length();
}
```

The second snippet still throws an exception on `null`, yet **enforces the boundary** with a clearer message. If business logic accepts `null`, the solution must follow another policy—e.g., returning 0 or using a type representing "absent value"; static tools cannot decide that business rule for you.

## 19. Choosing Severity and Handling False Positives

Distinguish **severity** from **confidence**:

- High-impact issues with low tool confidence still merit review, rather than automatically blocking every build.
- Clear compiler warnings like unchecked conversions at API boundaries may rank higher than line-length style rules.
- Findings in generated code may need fixing in the **generator/template**, rather than editing generated files that will be overwritten.

A tiered strategy:

| Finding Type | Recommended Response |
| --- | --- |
| Compiler errors | Fail immediately |
| Generic type-safety or `forRemoval` API warnings in new code | Fix; consider gating |
| Confirmed high-severity bug findings | Fail CI or block release |
| Formatter violations | Fail formatter check and instruct developer to run apply |
| Low-priority style issues | Warn/baseline during transition |
| Confirmed false positives | Narrow suppression with justification |
| Issues in generated/third-party sources | Configure scope, fix generator, or upgrade dependency |

If every warning becomes an error on day one, teams may resort to blanket suppressions to silence warnings. Good policies encourage **fixing root causes** rather than just driving warning counts to zero.

## 20. Dependencies and Toolchains Are Also Part of Analysis Quality

CI results can differ from local results due to:

- Local running `javac 27`, CI running an older JDK.
- Differing Maven/Gradle plugin versions.
- Uncontrolled updates to Checkstyle/PMD/SpotBugs rule sets.
- Formatter engine auto-upgrading and generating mass diffs.
- Different annotation processors appearing on the classpath than expected.
- Sources compiled with different `--release` flags.
- Dependency resolution returning different libraries or transitive versions.

How to manage:

1. Pin **JDK/toolchain**, Maven/Gradle wrappers, and plugin versions.
2. Use dependency locking/version catalogs/BOMs or appropriate dependency management.
3. Keep rule sets and formatter configs in version control.
4. For reproducible builds, manage repositories, artifact checksums/verification, and dependency sources per policy.
5. Run the same verification commands locally and on CI where possible.
6. Plan version upgrades and inspect finding diffs before/after.

**Version management only makes the analysis environment consistent**; it does not turn any static-analysis rule into an absolute correctness proof.

## 21. Recommended CI Workflow for Java 27

A pipeline can be divided into stages:

```text
Checkout repository
   │
   ▼
Initialize JDK 27 + pinned build wrapper versions
   │
   ▼
Formatter check ──────► fail if source is unformatted
   │
   ▼
javac + -Xlint + -Werror policy
   │
   ▼
Style/static analysis (tools verified for JDK 27)
   │
   ▼
Unit tests + integration tests
   │
   ▼
Javadoc/DocLint and artifact verification
   │
   ▼
Publish artifacts if all quality gates pass
```

With Gradle, once corresponding plugins/tasks are configured:

```bash
./gradlew --no-daemon spotlessCheck
./gradlew --no-daemon clean check
```

With Maven, when formatting/static-analysis plugins are bound to the lifecycle:

```bash
mvn -B -ntp clean verify
```

**Build commands do not automatically run any analyzer unless plugins are properly bound.** For example, `clean verify` by default does not mean SpotBugs/PMD/Checkstyle have all executed.

### 21.1. Separating Fast Checks from Heavy Checks

- **Editor/pre-commit:** formatter and basic lint for fast feedback.
- **Pull request CI:** formatter check, compilation warnings, unit tests, static analysis on affected modules.
- **Main branch/release:** full module scan, integration tests, Javadoc, security/dependency audits, and packaging.
- **Nightly (when appropriate):** broad scans, fuzz/property testing, or time-consuming analyzers.

Not every project needs four pipelines. This is a suggestion to keep feedback loops short while preserving strict gates on final builds.

## 22. Roadmap for Tackling Warning Debt in Large Codebases

If a repository currently has thousands of warnings, adopt changes in phases:

**Phase 1 — Inventory**

- Enable `-Xlint:all` without `-Werror` in a build with a fixed JDK version.
- Record warnings by **category, module, and source owner**.
- Separate warnings in owned code from generated code.
- Identify true counts and common root causes.

**Phase 2 — Prioritize**

- Prioritize `unchecked`, `rawtypes` at API boundaries, `removal`, and runtime-impacting issues.
- Prioritize code being touched in pull requests.
- Avoid mixing massive formatter-only changes into PRs fixing complex bugs.

**Phase 3 — Quality Gate**

- Block **new** warnings in categories already cleaned up.
- Use temporary baselines for legacy warnings where supported by analyzers.
- Set deadlines for burning down the baseline.
- Forbid unjustified suppressions merely to hit "zero warnings."

**Phase 4 — Raise the Bar**

- Promote cleaned-up categories to `-Werror` or equivalent checks.
- Maintain a sustainable rule set.
- Track warning trends and false positives across tool upgrades.

A baseline is a **transition tool**, not a permanent storage bin for every defect.

## 23. Common Configuration Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using `-nowarn` to fix warnings | Only hides signals | Triage/fix root causes |
| Enabling `-Werror` without enabling needed lint categories | Many warnings are never emitted | Add `-Xlint`/appropriate keys |
| Copying `-Werror:key` to an older JDK without support | Build fails on unrecognized option | Check `javac --version` and release docs |
| Putting `@SuppressWarnings("all")` on large modules | Masks new bugs too | Narrow suppressions with justification |
| Assuming `-Xlint:unchecked` fixes generics | Compiler only warns | Fix type declarations and validate boundaries |
| Ignoring `@Deprecated(forRemoval=true)` | Dependent API may vanish in next release | Plan API replacement |
| Using `-source/-target` without controlling API level | May reference inappropriate newer JDK APIs | Use `--release` |
| Thinking Gradle/Maven on JDK 27 makes every task use javac 27 | Toolchain/fork configuration can differ | Check actual toolchains and build logs |
| IDE formatter differs from CI formatter | Recurring diffs | Pin engine/config; share same check/apply |
| Running `spotlessApply` in CI without committing | CI tests different source than reviewed | CI runs check; developers run apply |
| Treating Checkstyle as a full bug analyzer | Primarily enforces style conventions | Pair with proper analyzers/tests |
| Assuming SpotBugs understands all Java 27 class files | Tool version may lack support | Verify version before enabling |
| Assuming Error Prone works automatically with any `javac` | Compiler integration is version-sensitive | Check compatibility and config |
| Thinking `javadoc` tests runtime behavior | Only checks API documentation | Write tests |
| Letting processors auto-run from uncontrolled classpaths | Hard to reproduce and raises build risk | Declare processor path/selection explicitly |
| Ignoring generated-code warnings with project-wide suppression | Masks bugs in handwritten code | Exclude proper scope, fix generator |
| Blocking every warning immediately on legacy projects | Teams stall or abuse suppressions | Use baselines and phased gates |
| Believing static analysis proves zero races/security flaws | Analysis has inherent limits | Threat modeling, concurrency tests, security audits |
| Not verifying artifact/plugin origins | Build may receive unexpected code | Pin/verify dependencies and repositories |

## 24. Pull Request Review Checklist

Before merging a Java 27 PR, verify:

1. **Are JDK/compiler versions right?** `javac --version` and build toolchain must match.
2. **Is the target release right?** Does the project target Java 27 or need lower compatibility?
3. **Are there any compiler errors?** Every error must be resolved.
4. **Which lint categories do new warnings belong to?** Understand the cause before suppressing.
5. **Are there unchecked/raw types at boundaries?** Verify generic contracts and runtime data.
6. **Are deprecated/forRemoval APIs used?** Has a replacement been evaluated?
7. **Are there switch/finally/try-with-resources anomalies?** Prioritize logic-impacting warnings.
8. **Has code passed the formatter check?** Do not let CI rewrite sources and bypass diff review.
9. **Which analyzers ran?** Distinguish javac lint from PMD, Checkstyle, SpotBugs, Error Prone.
10. **Are analyzer versions confirmed to support Java 27?** Check parser/class-file support.
11. **Have critical findings been triaged?** Do not merely silence warnings with comments.
12. **Is generated code properly classified?** Do not hand-edit files overwritten by generators.
13. **Is annotation processing declared explicitly?** Know which processors run during the build.
14. **Are dependency/tool versions pinned?** Consistency between local and CI is required.
15. **Have relevant tests executed?** Static analysis does not substitute for actual behavior.
16. **Is API Javadoc checked with DocLint?** Especially for public libraries.
17. **Is there a warning baseline?** PRs must not silently accumulate technical debt.
18. **Does the final build produce the right artifact?** Passing compilation alone is insufficient for release.

**Conclusion:** Java 27 compiler warnings tell you **where the compiler sees risk**; `-Xlint` widens coverage; `-Werror` turns chosen warnings into **quality gates**. Formatters preserve **consistent style**, while static analyzers and tests protect **semantics and behavior**. A high-quality system does not have to block every warning from day one; it needs **clear policies, stable tool versions, and a verifiable warning-reduction roadmap**.

## 25. Official Documentation and Tool References

### 25.1. Java SE 27 / JDK 27

- [The `javac` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--help-lint`, `-Xlint`, `-Werror`/`-Werror:key`, `--release`, `-Xdoclint`, annotation processing, and compiler diagnostics.
- [The `javadoc` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `-Xdoclint`, doc-check categories, access scopes, and reference checking.
- [`java.lang.SuppressWarnings` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/SuppressWarnings.html): suppressing compiler warnings scoped to declarations.
- [`java.lang.Deprecated` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Deprecated.html): `since` and `forRemoval`.
- [Java Compiler API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/tools/JavaCompiler.html): driving compilation programmatically when building integrated tools.

### 25.2. Build Tools and Static Analysis

- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): toolchains, `JavaCompile`, target release, and configuring compiler flags.
- [Gradle — CompileOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.CompileOptions.html): `compilerArgs`, encoding, release, and warning-related options.
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): `release`, `compilerArgs`, and Java compilation setup.
- [Maven Compiler Plugin — Pass Compiler Arguments](https://maven.apache.org/components/plugins/maven-compiler-plugin-4.x/examples/pass-compiler-arguments.html): passing `-Xlint` to `javac`; note that Maven 4/plugin 4.x documentation differs from Maven 3/plugin 3.x configuration.
- [Spotless](https://github.com/diffplug/spotless): formatter check/apply for Gradle and Maven.
- [Google Java Format](https://github.com/google/google-java-format): Java source formatter.
- [Checkstyle](https://checkstyle.org/): coding conventions and style checks.
- [PMD](https://pmd.github.io/): source-based static analysis.
- [SpotBugs](https://spotbugs.github.io/): bytecode bug-pattern analysis.
- [Error Prone](https://errorprone.info/): bug checks integrated into `javac`; check compatibility when upgrading JDKs.
