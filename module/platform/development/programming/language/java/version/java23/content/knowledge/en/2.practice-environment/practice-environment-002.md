# Separating Java 23 Examples from Java 24, 25, or 27 Examples

## 1. Practice Goals and Why Versions Must Be Separated

When learning **Java 23**, learners often want to re-run examples as they worked at the time JDK 23 shipped, while comparing them against **Java 24, Java 25, or Java 27**. If you use a single JDK and only change a `--release` flag, results easily go wrong: a feature that was **preview in Java 23** may have **become final in Java 24/25**, or **remain preview in Java 27 with an updated specification**.

The direct topic of this lesson belongs to the **Practice Environment** chapter in module **`JAVA_VERSION_JAVA23`**, focusing on improvements around Java 23 that **remain valuable in modern Java**—especially **Markdown Javadoc, Stream Gatherers, the Class-File API, and module imports**, along with organizing toolchains, libraries, and supporting tools. This lesson will:

1. Identify the **JDK used to compile and the JDK used to run** each example.
2. Separate **source code**, **bytecode**, **Javadoc output**, **preview flags**, and build configuration.
3. Apply the rule that **preview features are release-specific**, not a single toggle shared across all JDKs.
4. Set up reproducible verification across Java 23/24/25/27, favoring APIs **already finalized** in modern JDKs.
5. Avoid using changed or legacy APIs/syntax as new production recommendations.

> **As of November 2026:** JDK 23 and 24 are **non-LTS releases past their regular update cycle**. You can use them to reproduce historical behavior and practice migration, but for new applications choose a **supported JDK**, such as **JDK 25 LTS** or a newer JDK validated by your organization. **JDK 27** is a newer release, yet you should not assume every Java 23 preview has become final there.

## 2. Feature Matrix: How Java 23 Differs from 24, 25, and 27

| Feature Relevant to This Lesson | **Java 23** | **Java 24** | **Java 25** | **Java 27** |
| --- | --- | --- | --- | --- |
| **Markdown Javadoc `///`** | **Final** — JEP 467 | Final | Final | Final |
| **Stream Gatherers** | **Second Preview** — JEP 473 | **Final** — JEP 485 | Final | Final |
| **Class-File API `java.lang.classfile`** | **Second Preview** — JEP 466 | **Final** — JEP 484 | Final | Final |
| **Module Import Declarations `import module ...`** | **Preview** — JEP 476 | Second Preview — JEP 494 | **Final** — JEP 511 | Final |
| **Implicitly Declared Classes / instance `main`** | Third Preview — JEP 477 | Fourth Preview (named *Simple Source Files*) — JEP 495 | **Final**, named *Compact Source Files* — JEP 512 | Final |
| **Scoped Values** | Third Preview — JEP 481 | Fourth Preview — JEP 487 | **Final** — JEP 506 | Final |
| **Primitive types in patterns** | Preview — JEP 455 | Second Preview — JEP 488 | Third Preview — JEP 507 | **Fifth Preview** — JEP 532 |
| **Vector API** | **Eighth Incubator** — JEP 469 | Ninth Incubator — JEP 489 | Tenth Incubator — JEP 508 | **Twelfth Incubator** — JEP 537 |

**How to read the table:**

- **Final/standard**: usable on the corresponding compiler/runtime **without `--enable-preview`** for that feature itself.
- **Preview**: requires `--enable-preview` at both **compile** and **run** time if the compiled class relies on a preview feature. **Specifications, syntax, or APIs can change from release to release**.
- **Incubator**: typically placed in a **`jdk.incubator.*` module**, configured with **`--add-modules`**, and must not be conflated with preview; incubator APIs can change.
- A program combining **final and preview features** must enable preview **because of the preview part**, not because every feature used requires the flag.

**Do not copy-paste conclusions from Java 23 docs into Java 27:** For instance, `Stream.gather(...)` was **preview in JDK 23 but final since JDK 24**, while primitive patterns **are still preview in JDK 27** and have evolved across preview rounds.

### Do Not Confuse a JEP from One Release with Current Status

```text
                         Java 23            Java 24           Java 25        Java 27
Markdown Javadoc          FINAL  ─────────────────────────────────────────────►
Stream Gatherers          PREVIEW ─────────► FINAL ──────────────────────────►
Class-File API            PREVIEW ─────────► FINAL ──────────────────────────►
Module imports            PREVIEW ─────────► PREVIEW ───────► FINAL ──────────►
Compact source files      PREVIEW ─────────► PREVIEW ───────► FINAL ──────────►
Primitive patterns        PREVIEW ─────────► PREVIEW ───────► PREVIEW ───────►
Vector API                INCUBATOR ─────────────────────────────────────────►
```

This is a **status timeline**, not a guarantee that all syntax and binaries are identical across releases. Always consult the **JEP/Javadoc for the exact version you are using** when running preview/incubator examples.

## 3. Designing a Separated Practice Directory Layout

Example **recommended project layout** (these files are not created automatically when reading this lesson):

```text
java-version-labs/
├── README.md
├── samples/
│   ├── java23/
│   │   ├── standard/
│   │   │   └── DocMarkdownExample.java
│   │   └── preview/
│   │       ├── GatherersExample.java
│   │       └── ModuleImportExample.java
│   ├── java24/
│   │   └── stable/
│   │       └── GatherersExample.java
│   ├── java25/
│   │   └── stable/
│   │       └── ModuleImportExample.java
│   └── java27/
│       └── stable/
│           └── ModuleImportExample.java
├── out/
│   ├── 23-standard/
│   ├── 23-preview/
│   ├── 24-stable/
│   ├── 25-stable/
│   └── 27-stable/
└── docs/
    └── 23/
```

**Two key rules:**

1. **Separate output directories**: never compile JDK 23 preview classes into the same folder as JDK 24 final classes. Always specify `-d` explicitly and clean each profile's output when rebuilding.
2. **Sources can match while build conditions differ**: a `GatherersExample.java` file may keep identical contents yet require preview flags on JDK 23 while JDK 24 uses the final API.

If you want fewer files, you can place `samples/shared/GatherersExample.java` for **API-compatible snippets across two versions** and define **two separate build targets**. Duplicating identical source files is not mandatory; **separating compiler/runtime profiles is mandatory**.

### Never Mix Build Caches and Outputs Across Toolchains

Avoid:

- Running two versions of `javac` into the **same** `classes/` directory without cleaning.
- Mixing Java 23 preview code inside `src/main/java` alongside a Java 25 production target build.
- Sharing Javadoc caches/artifacts for outputs generated by different doclet versions.
- Changing `JAVA_HOME` while the IDE, Gradle daemon, or test runner still uses another JDK.
- Putting `--enable-preview` into **global JVM flags** for every application instead of an isolated experiment profile.

## 4. Check Your Toolchain Before Running Any Example

### 4.1. Checking JDKs in the Terminal

```bash
java -version
javac -version
javadoc --version
java -XshowSettings:properties -version
```

`java -version` identifies the **runtime launcher**, `javac -version` identifies the **compiler**, and `javadoc --version` shows the documentation generator version. **All three tools can come from three different JDKs** if PATH/JAVA_HOME are inconsistent.

**Linux/macOS:**

```bash
command -v java
command -v javac
command -v javadoc
```

**Windows PowerShell:**

```powershell
Get-Command java -All
Get-Command javac -All
Get-Command javadoc -All
```

**Do not infer the compiler version from the IDE project language level**. An IDE may display "Java 23" as the language level while running tests on JDK 25 or using a build tool daemon on JDK 27.

### 4.2. Selecting via Absolute Path When Multiple JDKs Are Installed

Assume an administrator has installed valid JDKs and set environment variables `JDK23_HOME`, `JDK24_HOME`, `JDK25_HOME`, and `JDK27_HOME` pointing to the **root directory of each JDK**. These are **illustrative custom variable names**, not standard variables created automatically by Java.

**Bash on Linux/macOS:**

```bash
"$JDK23_HOME/bin/java" -version
"$JDK23_HOME/bin/javac" -version

"$JDK24_HOME/bin/java" -version
"$JDK25_HOME/bin/java" -version
"$JDK27_HOME/bin/java" -version
```

**PowerShell on Windows:**

```powershell
& "$env:JDK23_HOME\bin\java.exe" -version
& "$env:JDK23_HOME\bin\javac.exe" -version
& "$env:JDK24_HOME\bin\java.exe" -version
& "$env:JDK25_HOME\bin\java.exe" -version
& "$env:JDK27_HOME\bin\java.exe" -version
```

If these variables are undefined or a JDK is not installed, **install from a trusted vendor**, and verify the vendor/build and update policy before running. Do not download unverified JDK 23 archives from third-party aggregator links just to run an exercise. For older JDK 23/24 installations, prefer an **isolated test environment** and do not run Internet-facing production systems on an unpatched runtime.

### 4.3. Checking Bundled Modules and Runtime Tools

For APIs residing in JDK modules:

```bash
"$JDK23_HOME/bin/java" --list-modules
"$JDK23_HOME/bin/javac" --help
```

A **custom runtime image** built with `jlink` may omit JDK-specific modules (such as incubator modules or `jdk.javadoc` for doc generation). Do not assume matching the major version guarantees all tools are present; verify the runtime image and full JDK when exercises require `javac`/`javadoc`.

## 5. Compiler Rules: `--release`, Preview, and Class-File Version

### 5.1. What Does `--release N` Do?

`javac --release N` selects the **allowed syntax/language rules**, the **target platform APIs**, and the **class-file target** of release `N`. It does **not**:

- Turn a JDK 27 compiler into a JDK 23 compiler.
- Create a JDK 23 runtime on your machine.
- Re-enable **old Java 23 preview features**.
- Prove that a JAR is compatible with every provider, OS, or Unicode/TZDB dataset.

**For example**, from JDK 27 you can compile **standard Java source** targeting release 23 if the compiler still supports that target:

```bash
"$JDK27_HOME/bin/javac" --release 23 -d out/23-standard \
    samples/java23/standard/DocMarkdownExample.java
```

This is valid only when the code uses **final APIs/syntax from Java 23**. You cannot use a JDK 27 compiler to build **Java 23 preview features** merely by passing `--enable-preview --release 23`.

### 5.2. Enabling Preview for the Exact Version

**On JDK 23**, when an example uses a JDK 23 preview feature:

```bash
"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-preview samples/java23/preview/ModuleImportExample.java

"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-preview ModuleImportExample
```

**On JDK 24**, a feature still in preview **must use the JDK 24 compiler and release 24**; if the feature **is already final**, do not add preview flags just because the source originated in Java 23.

```bash
# JDK 24: Module import is still in preview.
"$JDK24_HOME/bin/javac" --enable-preview --release 24 \
    -d out/24-preview samples/java23/preview/ModuleImportExample.java
"$JDK24_HOME/bin/java" --enable-preview \
    -cp out/24-preview ModuleImportExample
```

**On JDK 25 and JDK 27**, module import **is final**, so compiling and running **do not require preview**:

```bash
"$JDK25_HOME/bin/javac" --release 25 \
    -d out/25-stable samples/java23/preview/ModuleImportExample.java
"$JDK25_HOME/bin/java" -cp out/25-stable ModuleImportExample

"$JDK27_HOME/bin/javac" --release 27 \
    -d out/27-stable samples/java23/preview/ModuleImportExample.java
"$JDK27_HOME/bin/java" -cp out/27-stable ModuleImportExample
```

**Note:** The two compile commands targeting `out/25-stable` and `out/27-stable` demonstrate **reusing the same source when syntax remains compatible**. If syntax changed after a preview round, update the source to match the target release's JEP before compiling.

### 5.3. Class-File Major/Minor Versions and Compatibility

| JDK | `.class` major version | Standard class file minor | Preview-dependent class file minor |
| --- | ---: | ---: | ---: |
| **23** | **67** | `0` | **65535** |
| **24** | **68** | `0` | **65535** |
| **25** | **69** | `0` | **65535** |
| **27** | **71** | `0` | **65535** |

A **preview-dependent** class file has minor version `65535` and can only run on a JVM of the **same major version** as that preview, with `--enable-preview` enabled. Never assume a **Java 23 preview `.class`** will run on **Java 25** just because JDK 25 supports the finalized API: you must **recompile from source** on JDK 25 against the final API.

**Inspect class-file versions with `javap`:**

```bash
"$JDK23_HOME/bin/javap" -verbose \
    -classpath out/23-preview ModuleImportExample
```

Look for `major version: 67` and `minor version: ...`. Never patch class-file bytes manually to "change the version"; doing so does not update the constant pool, bytecode, APIs, or preview semantics.

## 6. Standard Feature Since Java 23: Markdown in Javadoc

**JEP 467 — Markdown Documentation Comments** has been **standard since Java 23** and continues to work well on modern JDKs. Write documentation comments using consecutive **`///`** lines. This is **not a preview feature**.

Create **`samples/java23/standard/DocMarkdownExample.java`**:

```java
/// A small example to verify **Markdown in Javadoc**.
///
/// ## Objectives
///
/// - Support lists and **emphasis** using Markdown.
/// - Keep Java code compatible from Java 23 onward.
///
/// Use {@link #twice(int)} to double a number.
public final class DocMarkdownExample {

    private DocMarkdownExample() {}

    /// Doubles the input value.
    ///
    /// @param number integer to compute
    /// @return input multiplied by two
    public static int twice(int number) {
        return Math.multiplyExact(number, 2);
    }

    public static void main(String[] args) {
        System.out.println(twice(21)); // 42
    }
}
```

Compile, run, and generate documentation with **JDK 23**:

```bash
"$JDK23_HOME/bin/javac" --release 23 -d out/23-standard \
    samples/java23/standard/DocMarkdownExample.java
"$JDK23_HOME/bin/java" -cp out/23-standard DocMarkdownExample

"$JDK23_HOME/bin/javadoc" -d docs/23 -encoding UTF-8 \
    samples/java23/standard/DocMarkdownExample.java
```

Expect the program to print **`42`**, and the Javadoc page to render **headings, lists, and API links**. No `--enable-preview` is needed, and no `jdk.incubator.vector` is needed.

**Tip to avoid errors:** `///` lines must be contiguous. A blank line inside a documentation comment should be **`///`** rather than a completely empty line; otherwise, the parser splits it into two comment groups and retains only the group closest to the declaration.

**Key distinction:** Markdown in **documentation comments** (`///`) is a **javadoc tool** feature; it does not mean arbitrary Markdown strings inside `/** ... */` will be processed as CommonMark. When code must support JDKs earlier than 23, determine the appropriate **javadoc tool version**.

## 7. Stream Gatherers Example: Preview in 23, Final from 24

**JEP 473** brought **Stream Gatherers** to **second preview** in JDK 23. **JEP 485** finalized the feature in JDK 24. `Gatherers.windowFixed(int)` creates non-overlapping windows for batch processing, a common requirement in modern pipelines.

Create **`samples/java23/preview/GatherersExample.java`**:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GatherersExample {
    public static void main(String[] args) {
        List<List<String>> windows = Stream.of(
                "A", "B", "C", "D", "E")
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(windows);
        // [[A, B], [C, D], [E]]
    }
}
```

### Running As-Is on JDK 23

```bash
"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-preview samples/java23/preview/GatherersExample.java
"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-preview GatherersExample
```

### Re-Running on JDK 24 (Final API)

```bash
"$JDK24_HOME/bin/javac" --release 24 \
    -d out/24-stable samples/java23/preview/GatherersExample.java
"$JDK24_HOME/bin/java" -cp out/24-stable GatherersExample
```

**No preview flag on JDK 24 because `Stream.gather`/`Gatherers` is standard.** If using JDK 25 or 27 for the same code targeting the stable API:

```bash
"$JDK25_HOME/bin/javac" --release 25 \
    -d out/25-stable samples/java23/preview/GatherersExample.java
"$JDK25_HOME/bin/java" -cp out/25-stable GatherersExample
```

**Expected:** all three runs print **`[[A, B], [C, D], [E]]`**. This is the **expected output according to the API contract**, not output captured from your local machine.

**Source compatibility note:** This example intentionally uses only the subset of APIs preserved when Gatherers became final. For **custom Gatherers** written against an earlier preview, compare the final Javadoc/JEP before copying source code rather than assuming all preview signatures remained unchanged.

## 8. Module Imports Example: Preview Through Java 24, Final from Java 25

**JEP 476 (Java 23)** introduced importing packages exported by a module using `import module ...`. **Java 24** continued the preview under **JEP 494**. In **Java 25**, **JEP 511** made the syntax permanent.

Create **`samples/java23/preview/ModuleImportExample.java`**:

```java
import module java.base;

public class ModuleImportExample {
    public static void main(String[] args) {
        List<String> versions = List.of(
                "Java 23", "Java 24", "Java 25", "Java 27");
        System.out.println(versions);
    }
}
```

`List` comes from package `java.util` exported by `java.base`. When writing `import module java.base;`, public types in packages exported by that module are imported on demand according to the specification rules. This is **not** equivalent to `java --add-modules java.base`, nor does it **require** the source file to belong to a named module.

### Compile and Run Command Table

| JDK | Compile | Run |
| --- | --- | --- |
| **23** | `javac --enable-preview --release 23 ...` | `java --enable-preview ...` |
| **24** | `javac --enable-preview --release 24 ...` | `java --enable-preview ...` |
| **25** | `javac --release 25 ...` | `java ...` |
| **27** | `javac --release 27 ...` | `java ...` |

The exact commands for JDK 23/24/25/27 were shown in **Section 5.2**. Because the feature has been final since Java 25, **do not add `--enable-preview` for Java 25/27 just because the filename still sits under the original example's `preview` directory**.

### When Should Module Imports Be Used?

- In lessons or small programs, `import module java.base;` reduces boilerplate `import` lines.
- In larger codebases requiring strict control over dependencies and type collisions, explicit `import java.util.List;` and specific imports remain easier to read.
- When mixing multiple module imports, type names can **collide** across packages; Java applies import shadowing/ambiguity rules and does not resolve collisions arbitrarily.
- Do not confuse a **module import declaration** with a **module dependency**: the module must still be present and resolved in the module graph when needed, especially for modules outside `java.base`.

## 9. Other Java 23 Features: Keep Previews and Incubators Isolated

You do not need full code listings for every JEP to see why **profiles must stay separate**:

### 9.1. Class-File API

- Java 23: **JEP 466, second preview**, package `java.lang.classfile`.
- Java 24: **JEP 484, final API**; used in tools that generate, parse, and transform bytecode.
- Java 25/27: uses the standard API, though API additions and class-file format updates in newer JDKs must still be verified against Javadoc.

When writing a tool or plugin that emits `.class` files, distinguish the **JDK API version** from the **generated class-file version**; a Java 23 JVM cannot run a class designed for Java 27's class-file major 71. Inspect output with `javap -verbose` and run smoke tests on the target runtime.

### 9.2. Compact Source Files / Instance Main

Java 23 used the name and spec of **JEP 477 (third preview)**; Java 24 had **JEP 495 (fourth preview)**; from Java 25 onward, **JEP 512 finalized it** as **Compact Source Files and Instance Main Methods**. Do not treat minimal `main()` snippets from an old preview as an unchanged source contract on Java 25+.

For production code needing a stable entry point across multiple JDKs, you can still use:

```java
public class Main {
    public static void main(String[] args) {
        System.out.println("Portable entry point");
    }
}
```

This snippet uses standard Java syntax and requires no preview flags on JDK 23/24/25/27.

### 9.3. Primitive Patterns and Vector API

**Primitive patterns** entered preview in Java 23 (**JEP 455**) and **are still preview in JDK 27 (JEP 532, fifth preview)**. Maintain **per-JDK source/test profiles** to test conversions, exhaustiveness, dominance, and syntax according to each release's JEP. **Do not turn Java 23's `--enable-preview` into a shared switch for JDK 27** and assume source compatibility.

**Vector API** is an **incubator module**: `jdk.incubator.vector`. Example **specific to JDK 23**:

```bash
"$JDK23_HOME/bin/javac" --add-modules jdk.incubator.vector \
    -d out/23-vector VectorDemo.java

"$JDK23_HOME/bin/java" --add-modules jdk.incubator.vector \
    -cp out/23-vector VectorDemo
```

`VectorDemo.java` here is an **illustrative placeholder name**, not a pre-existing file in the lesson; create your own when practicing the Vector module. **Do not add `--enable-preview` simply because the Vector API is incubating.** Incubator rounds in JDK 24/25/27 may alter APIs; check the exact JEP/Javadoc for each release.

### 9.4. Structured Concurrency and Scoped Values

Java 23 previewed **Structured Concurrency** (JEP 480, third preview) and **Scoped Values** (JEP 481, third preview). **Scoped Values became final in Java 25 (JEP 506)**, whereas **Structured Concurrency remains preview in Java 27 (JEP 533, seventh preview)**.

When studying them, **do not lump both APIs together as "final since 25"**. In particular, `StructuredTaskScope` APIs changed between preview iterations, so write examples **matching the exact release** and test them separately; only adopt preview features in production when preview constraints and deployment policies permit.

## 10. Maven Configuration: Separate Modules/Profiles by JDK

In Maven, configurations should reflect both the **Java release** and the **preview status** of each module. For example, a **`pom.xml` dedicated to a Java 23 preview experiment** may declare:

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <maven.compiler.enablePreview>true</maven.compiler.enablePreview>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>23</release>
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.3</version>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**This is a configuration snippet to place inside `<project>` in a POM**, not a standalone XML file. `enablePreview` in the Maven Compiler Plugin has been supported since **version 3.10.1**; `<argLine>` in Surefire ensures the **test JVM** also enables preview when preview classes exist.

**Do not reuse that exact configuration for stable Java 24/25/27 builds.** For instance, since `Stream Gatherers` is final in Java 24, a module containing `GatherersExample` should set `<release>24</release>` and **`<enablePreview>false</enablePreview>`** or remove preview settings altogether. The same applies to final module imports in Java 25/27.

**Maven Toolchains:** `maven.compiler.release` **does not choose the JDK binary**. In multi-JDK setups, configure **Maven Toolchains Plugin** and module/job toolchains, or launch Maven with the appropriate JDK and inspect logs to confirm which compiler was actually used. For tests, verify the **Surefire JVM** via toolchains; do not assume changing `<release>23</release>` guarantees tests run on JDK 23.

**When a project already configures JaCoCo/coverage or other `argLine` flags**, merge `--enable-preview` into the existing arguments instead of overwriting all JVM args. **Choose plugin versions per your organization's build and security policy**, rather than treating the illustrative versions above as "latest forever."

## 11. Gradle Configuration: Using Java Toolchains

Gradle allows selecting the **compiler JDK** and setting `--release`; distinguish carefully:

- **`java.toolchain.languageVersion`**: selects the **JDK toolchain** used for compile/test/javadoc according to configuration.
- **`options.release`**: constrains the **language/API/class-file target**.
- **`--enable-preview`**: enabled only when the example uses a **preview feature of the actual compiling JDK**.

### Gradle Groovy DSL for Java 23 Preview

Example **`build.gradle` for a subproject demonstrating a JDK 23 preview**:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(23)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 23
    options.compilerArgs += ['--enable-preview']
}

tasks.withType(Test).configureEach {
    jvmArgs '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--enable-preview'
}
```

Gradle must **support running on the Gradle daemon's JVM** and be able to locate or provision the JDK 23 toolchain; use a **compatible Gradle wrapper** version. A JDK toolchain **does not appear magically** if it is not installed or provisioned; builds should fail clearly rather than silently falling back to the wrong JDK.

### Gradle Groovy DSL for Stable Java 25 Examples

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
    // DO NOT add --enable-preview for finalized APIs.
}
```

For a stable Java 24 target, change **both** `languageVersion` and `options.release` to **24**. For stable Java 27, change them to **27** and confirm the **Gradle wrapper** supports the required toolchain and daemon. Do not switch to 27 in a build whose source still relies on **Java 23 preview syntax that no longer matches the spec**.

**If a Java 27 module actually uses preview primitive patterns**, create a **dedicated profile** with `options.release = 27` and `options.compilerArgs += ['--enable-preview']`, and pass the flag to `Test` and `JavaExec` accordingly. Never enable preview globally for all subprojects.

For a **specific Gradle `JavaExec` task** needing a runtime different from the default toolchain, you can specify the launcher via **`javaToolchains.launcherFor { languageVersion = JavaLanguageVersion.of(27) }`**. That selects the **execution JDK** per task; **do not** use it to run classes compiled with **Java 23 preview** on JDK 27. For finalized/portable code, recompile for the target release or produce standard class files with appropriate compatibility.

### IDEs and Gradle/Maven Run Different JVMs

In IntelliJ IDEA, Eclipse, or VS Code, distinguish **Project SDK/JDK**, **language level**, **Gradle JVM/Maven runner**, **toolchain**, and **test JVM**. A project showing "Java 23" in the editor while the compilation task actually uses JDK 25 can produce confusing errors. Use `java -version`, build-tool output, and the terminal to verify **which JDK is actually running**, not just UI settings.

## 12. Environment Diagnostic Program: Which Runtime Is Running?

The pure Java snippet below uses no preview features and works across all target JDKs. Create **`VersionAudit.java`**:

```java
public final class VersionAudit {
    public static void main(String[] args) {
        System.out.println("java.version: "
                + System.getProperty("java.version"));
        System.out.println("java.vendor: "
                + System.getProperty("java.vendor"));
        System.out.println("java.home: "
                + System.getProperty("java.home"));
        System.out.println("java.vm.name: "
                + System.getProperty("java.vm.name"));
        System.out.println("Runtime.feature: "
                + Runtime.version().feature());
        System.out.println("os.arch: "
                + System.getProperty("os.arch"));
    }
}
```

Compile and run **each profile separately**, for example:

```bash
# JDK 23:
"$JDK23_HOME/bin/javac" --release 23 -d out/23-standard \
    VersionAudit.java
"$JDK23_HOME/bin/java" -cp out/23-standard VersionAudit

# JDK 27: same source, separate output.
"$JDK27_HOME/bin/javac" --release 27 -d out/27-stable \
    VersionAudit.java
"$JDK27_HOME/bin/java" -cp out/27-stable VersionAudit
```

**Expected:** `Runtime.version().feature()` prints **23** when invoked with `$JDK23_HOME/bin/java`, and **27** when invoked with `$JDK27_HOME/bin/java`. If not, inspect environment variables or the actual launcher path.

**Limitation:** `Runtime.version().feature()` reports the running JDK runtime; **it does not prove which release the `.class` file was compiled for**. Inspect the class-file version with `javap -verbose`.

## 13. CI Testing by Release: More Than a Single `mvn test`

### 13.1. Recommended CI Matrix

| Job / profile | Compiler and runtime | Primary examples | Required flags |
| --- | --- | --- | --- |
| `java23-standard` | **JDK 23** | Markdown Javadoc, `VersionAudit` | `--release 23`; **no preview** |
| `java23-preview` | **JDK 23** | `GatherersExample`, `ModuleImportExample` | `--enable-preview --release 23`, and `java --enable-preview` |
| `java24-gatherers-final` | **JDK 24** | `GatherersExample` | `--release 24`; **no preview** |
| `java24-module-import-preview` | **JDK 24** | `ModuleImportExample` | `--enable-preview --release 24`, run with preview |
| `java25-final` | **JDK 25** | Gatherers, module import, Javadoc | `--release 25`; **no preview** |
| `java27-final` | **JDK 27** | Gatherers, module import, Javadoc | `--release 27`; **no preview** |
| `java27-primitive-preview` | **JDK 27** | Dedicated primitive-pattern code per **JEP 532** | `--enable-preview --release 27`, run with preview |
| `java27-vector-incubator` | **JDK 27** | Dedicated Vector code per **JEP 537** | `--add-modules jdk.incubator.vector`; API may change |

The **Java 23** jobs exist to reproduce the historical release for learning and migration verification, **not** as a long-term deployment platform for new applications. Production CI must include at least the **supported runtime JDK** targeted by the product.

### 13.2. PASS Criteria for Each Job

1. Log `java -version`, `javac -version`, `java.home`, and **JDK vendor/build**.
2. Clean the job's own output directory before compiling.
3. Match compiler flags to the feature status **of that exact release**.
4. Run/test commands must invoke a **compatible JDK**, never picking an arbitrary binary from PATH.
5. Verify program output and Javadoc HTML (where applicable).
6. For previews, verify **class-file major/minor**, and never deploy preview artifacts onto a different JDK.
7. Manage dependency, plugin, and toolchain versions via lockfiles or build policy, with cache keys **including JDK major version**.

### 13.3. Additional Checks When Upgrading from 23 to 25/27

- **Compile correctness:** does old preview code still compile against the final API? Pay special attention to Class-File API and Structured Concurrency.
- **Runtime behavior:** do custom Stream Gatherers, virtual threads, JFR, GC, and native libraries behave as expected?
- **Documentation:** does `///` Markdown Javadoc render cleanly on the newer doclet, with valid links, `@param`, and Unicode?
- **Library compatibility:** do transitive dependencies support Java 25/27, their class-file major versions, and corresponding annotation processors?
- **Native/FFM/JNI:** verify permissions such as `--enable-native-access` on the current JDK rather than copying flags from examples that do not use native code.
- **Security and data:** Unicode/TZDB data, TLS/JCA providers, and warnings around `sun.misc.Unsafe` can change across JDK upgrades.

**Do not blindly copy all Java 23 JVM flags to Java 27**. Flags or workarounds addressing older behavior may become obsolete or conflict with the newer runtime. Always check release notes and test against the actual JDK.

## 14. Diagnosing Common Errors

| Symptom | Possible Cause | Current Resolution |
| --- | --- | --- |
| `preview features are disabled by default` on JDK 23 | Preview not enabled when using `import module` or Gatherers | `javac --enable-preview --release 23` + `java --enable-preview`, using **JDK 23** |
| `invalid source release 23 with --enable-preview` on JDK 25/27 javac | Preview only supports **the compiler's own release** | Use JDK 23 compiler to reproduce preview 23, or migrate source to final APIs on the newer JDK |
| `UnsupportedClassVersionError` running JDK 27 `.class` on JDK 23 | Major version 71 is newer than 67 | Recompile with `--release 23` if source/APIs allow |
| `UnsupportedClassVersionError` with JDK 23 preview class on JDK 25 | Preview class minor 65535 and major only run on the **exact release** | Recompile with JDK 25 against the final API |
| `NoClassDefFoundError` or preview API error | Mixing old and new build outputs or missing feature flag | Clean profile output; use matching JDK and flags |
| `NoClassDefFoundError: java/util/stream/Gatherers` on JDK 23 | Compile/run mismatch on preview/runtime | Verify JDK 23 preview and module/API availability |
| `cannot find symbol: import module` | Running compiler older than 23 or preview disabled | Confirm `javac -version`; use JDK 23/24 preview or JDK 25+ final |
| `module not found: jdk.incubator.vector` | Runtime image lacks the incubator module | Use a JDK distribution providing Vector API or remove incubator dependency |
| Javadoc `///` fails to render properly | Using `javadoc` older than JDK 23, split comments, incompatible tool/doclet | Use JDK 23+ `javadoc` and keep `///` comment blocks contiguous |
| `mvn test` passes while manual `java` fails | Maven compiler/test JVM differs from local launcher | Log toolchain, Surefire `argLine`, and actual `java` executable |
| Gradle build uses unexpected JDK despite changing `JAVA_HOME` | Daemon/toolchain/IDE Gradle JVM differ | Check Gradle toolchain and daemon JVM, not just environment variables |
| Preview and incubator lumped under one flag | Two mechanisms use different flags | Preview: `--enable-preview`; incubator: `--add-modules` |
| JDK 27 still requires preview for primitive patterns | Feature not yet final (JEP 532) | Use exact JDK 27 preview source/flags; do not assume "final syntax" |
| Non-LTS Java 23 deployed to new Internet-facing production | Older release is past regular updates | Select a supported JDK; migrate study examples to a stable production baseline |

## 15. Practice Exercises and Checklist

### Exercise 1 — Check the Actual Version

Run `VersionAudit` with JDK 23 and JDK 27. `Runtime.feature` must report **23** and **27** respectively. With identical source producing different outputs, the difference is **runtime**, not a Java language bug.

### Exercise 2 — Distinguish Feature Status

Run `GatherersExample` on JDK 23 and 24 and verify both print `[[A, B], [C, D], [E]]`. Why do the flags differ? **JDK 23 preview, JDK 24 final**.

### Exercise 3 — Module Import Across Four JDKs

Run `ModuleImportExample` on JDK 23/24/25/27. Record compiler flags: **23/24 preview**, **25/27 final**. If a JDK 25 build still passes `--enable-preview`, verify whether another **different preview feature** actually needs it or if it was copied blindly from JDK 23.

### Exercise 4 — Inspect Class-File Versions

Run `javap -verbose` on the outputs of `ModuleImportExample`. The JDK 23 preview class uses major **67** and minor **65535** if preview-dependent; the JDK 25 final class uses major **69**, minor **0**. Never copy artifacts from one profile to another.

### Exercise 5 — Markdown Javadoc

Generate docs for `DocMarkdownExample` on JDK 23 and then on JDK 27, **using two separate output folders**. Verify headings, `{@link}`, and `@param` render cleanly, comparing the generated HTML without expecting byte-for-byte identical output.

### Exercise 6 — JDK 27 Does Not Mean Everything Is Final

Are primitive patterns final in Java 27? **No**, still **fifth preview under JEP 532**. Is Vector API final? **No**, still incubating in JDK 27 under JEP 537.

### Checklist Before Running a Lesson or Merging Code

- [ ] Identified the exact **compiler JDK, runtime JDK, Javadoc generator**, and CI build JDK.
- [ ] Separated `samples/java23/...` from `java24/25/27` sources whenever syntax or APIs require different profiles.
- [ ] Separated output directories `out/23-preview`, `out/24-stable`, `out/25-stable`, `out/27-stable`.
- [ ] Used `--release N` to disallow overly new APIs, **not** as a substitute for a real JDK.
- [ ] Compiled **JDK N** previews with **JDK N's** `javac`, and ran on the matching release with `--enable-preview`.
- [ ] Did not enable preview for **Markdown Javadoc**, **JDK 24+ Stream Gatherers**, or **JDK 25+ module imports** just because the lesson started on Java 23.
- [ ] Used `--add-modules jdk.incubator.vector` matching the exact version for Vector incubator and tested its API.
- [ ] Never attempted to run **JDK 23 preview class files** directly on JDK 25/27.
- [ ] Configured explicit Maven/Gradle/IDE toolchains with matching compile and test flags.
- [ ] Configured CI with clear per-version jobs (**JDK 23/24/25/27**); production runs on a supported JDK.
- [ ] Did not treat "compiles successfully" as sufficient; tested Javadoc, preview semantics, providers, native behavior, and runtime behavior.
- [ ] Did not present legacy/preview Java 23 examples as new production guidance when final APIs exist on modern JDKs.

## Valid Official References

1. [Oracle Java 23 — Preview Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html): rules for enabling preview at compile/runtime and per-release compatibility.
2. [Oracle Java 23 — `javac`](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) and [Oracle Java 27 — `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`/`--enable-preview`/`-d`.
3. [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): `///` final since JDK 23; [Javadoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html).
4. [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) and [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): preview/incubator status and changes across releases.
5. [Oracle — Preview API List for Java 23](https://docs.oracle.com/en/java/javase/23/docs/api/preview-list.html): `ClassFile`, `Gatherers`, `ScopedValue`, and JDK 23 preview APIs.
6. [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html), [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): status of module imports, compact source files, and primitive patterns.
7. [OpenJDK — JEP 467 (Markdown Javadoc)](https://openjdk.org/jeps/467), [JEP 473 (Gatherers, Preview)](https://openjdk.org/jeps/473), [JEP 485 (Gatherers Final)](https://openjdk.org/jeps/485).
8. [OpenJDK — JEP 466 (Class-File API Preview)](https://openjdk.org/jeps/466), [JEP 484 (Class-File API Final)](https://openjdk.org/jeps/484).
9. [OpenJDK — JEP 476 (Module Imports Preview)](https://openjdk.org/jeps/476), [JEP 494 (Second Preview)](https://openjdk.org/jeps/494), [JEP 511 (Module Imports Final)](https://openjdk.org/jeps/511).
10. [OpenJDK — JEP 512 (Compact Source Files Final)](https://openjdk.org/jeps/512), [JEP 506 (Scoped Values Final)](https://openjdk.org/jeps/506), [JEP 532 (Primitive Patterns Fifth Preview)](https://openjdk.org/jeps/532), [JEP 537 (Vector API Twelfth Incubator)](https://openjdk.org/jeps/537).
11. [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html), [Gradle — Building Java Projects (Preview Features)](https://docs.gradle.org/current/userguide/building_java_projects.html): toolchains, `options.release`, and flags for compile/test/run.
12. [Apache Maven — Compiler Plugin `enablePreview`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): enabling preview in Maven projects and plugin version requirements.
