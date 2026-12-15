# Requirements for Compiling and Running Previews on the Same JDK Version

## 1. Objectives and Lesson Scope

A Java **preview feature** is a feature designed and implemented completely enough for users to evaluate, yet **not yet a permanent part of Java SE**. Its syntax, API, and behavior may change, become standardized, or even be withdrawn from the JDK in subsequent releases. Therefore, for code using a **Java 23 preview**, the first question is not just "did we add `--enable-preview`?"—it is also **"`javac` and `java` are running which JDK version?"**.

This lesson belongs to the **Practice Environment** chapter of module **`JAVA_VERSION_JAVA23`**. The module examines improvements introduced around Java 23 that remain useful in modern Java, especially **Markdown Javadoc, tooling, libraries, and language evolution**. Accordingly, this lesson uses Java 23 **to understand and reproduce previews on their exact release**, while recommending that new production code **prefer standardized features on a supported JDK**.

After this lesson, you will be able to:

1. Understand why **having the compiler and runtime from the same release** is mandatory when testing a Java 23 preview.
2. Compile properly using **`javac --enable-preview --release 23`** and run using **`java --enable-preview`**, both from **JDK 23**.
3. Identify class files using a Java 23 preview by **major `67`, minor `65535`** and explain why they cannot run as-is on JDK 24+.
4. Try the **`import module java.base;`** example: preview in Java 23 (**JEP 476**), **final since Java 25 (JEP 511)**.
5. Use source-file mode and JShell properly, understanding their version constraints and where outputs live.
6. Diagnose compile errors, `UnsupportedClassVersionError`, JDK mismatches, and cases where `--enable-preview` is not the fix.
7. Design CI checks distinguishing **historical preview code for study** from **standardized code for deployment on newer JDKs**.

### 1.1. Core Rule to Remember

**To use a preview feature of Java version `N`:**

```text
Compiler: javac from JDK N
          + --enable-preview
          + --release N (or -source N)

Runtime:  java from JDK N
          + --enable-preview

Class file using a preview language/VM feature of N:
          major = 44 + N   (Java 23 → 67)
          minor = 65535
          only a JVM of exact release N with preview enabled may load it
```

For **Java 23**, `N = 23`. **You cannot take `javac` from JDK 25, pass `--enable-preview --release 23`, and ask the compiler to reproduce Java 23 previews**: a compiler only supports previews **of its own release**.

**Version note:** Java 23 was a six-month feature release from 2024 and should not be assumed to be a vendor-supported production runtime. If you only need a capability already standardized in Java 25+, use a **currently supported JDK** and its **stable** syntax and APIs.

## 2. How Preview Differs from Standard and Incubator Features

| Status | Meaning | How to enable / use |
| --- | --- | --- |
| **Standard/permanent** | Part of Java SE/JDK API or standardized language | Does not need `--enable-preview` for this feature |
| **Preview language feature** | Non-permanent language syntax bound to a release | `javac --enable-preview --release N`, `java --enable-preview` on **JDK N** |
| **Preview API** | API marked preview, subject to change in the next release | Consult Javadoc for the exact JDK; pass `--enable-preview` per JDK and tool rules |
| **Incubating module/API** | Experimental module outside standard Java SE | Usually needs `--add-modules jdk.incubator....`; **different** from `--enable-preview` |
| **Experimental VM option** | Experimental JVM option, not a Java language preview | Syntax and support depend on the JVM; **not enabled automatically by `--enable-preview`** |

**`--enable-preview` does not mean "turn on all new features."** Java 23 also includes standard features (needing no preview flag) and incubator modules requiring different flags. Consult the **JEP and Javadoc for your exact JDK** before deciding on flags.

### 2.1. Java 23 Is an Introduction Milestone, Not Today's Stability Level

| Capability around Java 23 | Status in Java 23 | Current Status for Learning/Adoption |
| --- | --- | --- |
| **Module Import Declarations — JEP 476** | Preview | **Final in Java 25, JEP 511**; primary sample in this lesson uses it |
| **Implicitly Declared Classes and Instance Main Methods — JEP 477** | Third Preview | Evolved into **Compact Source Files and Instance Main Methods**, final **Java 25, JEP 512**, with API/syntax adjustments |
| **Flexible Constructor Bodies — JEP 482** | Second Preview | **Final in Java 25, JEP 513** |
| **Class-File API — JEP 466** | Second Preview | **Standard API in Java 24, JEP 484** |
| **Stream Gatherers — JEP 473** | Second Preview | **Standard API in Java 24, JEP 485** |
| **Scoped Values — JEP 481** | Third Preview | **Standard API in Java 25, JEP 506**; check signature/API changes |
| **Structured Concurrency — JEP 480** | Third Preview | **Still preview in Java 27, JEP 533**; do not copy Java 23 API verbatim into new code |
| **Primitive Types in Patterns, `instanceof`, and `switch` — JEP 455** | First Preview | Preview through **Java 27/JEP 532**; **on 09/11/2026 OpenJDK announced plans to withdraw it from JDK 28**, so not recommended for production reliance |
| **Markdown Documentation Comments — JEP 467** | **Standard Java 23 feature** | Continues to work with `javadoc` on newer JDKs, **no preview needed** |

**Update as of 29/11/2026:** an announcement from the Amber/OpenJDK group on **09/11/2026** stated plans to **stop developing Primitive Types in Patterns** and remove it from **JDK 28**. JDK 28 is not the JDK used in this lesson; this is a **published plan**, not a claim that JDK 27 has already removed the feature. Examples in this lesson **do not rely on primitive patterns**, aligning with the goal of focusing on durable knowledge.

**Do not confuse milestones after upgrading:** a Java 23 program using `import module` can be **re-written or freshly compiled** on Java 25 without preview, yet **bytecode carrying the Java 23 preview marker does not automatically become standard Java 25 code**.

## 3. Environment Setup: Verify the Exact Toolchain

### 3.1. What Is Needed for This Practice?

To **reproduce a Java 23 preview**, you need:

- A trusted **JDK 23** installation containing `java`, `javac`, `javap`, and `jshell`.
- A Bash or PowerShell terminal with permission to create a **dedicated practice folder**.
- The Java sources in the examples—no Maven/Gradle dependencies or third-party APIs required.
- The ability to point **JAVA_HOME/PATH** to that exact JDK 23 during your practice session.

When **applying finalized features** in a product, pick an **organization-supported JDK**, such as JDK 25/27 at the time of study, per system vendor/support policy; never force a modern application back onto JDK 23 simply because a lesson is labeled Java 23.

### 3.2. Check Actual Versions, Not Folder Names

On Linux/macOS:

```bash
java --version
javac --version
jshell --version
command -v java
command -v javac
echo "$JAVA_HOME"
```

On Windows PowerShell:

```powershell
java --version
javac --version
jshell --version
Get-Command java,javac,jshell | Select-Object Name,Source
$env:JAVA_HOME
```

**It is not enough** if `java --version` says 23 while `javac --version` says 25 (or vice versa). `JAVA_HOME`, `PATH`, IDE toolchains, Maven/Gradle daemons, and CI agents can all pick **different JDKs**.

Example of the expected environment:

```text
openjdk 23.x.x ...
javac 23.x.x
jshell 23.x.x
```

Patch version and vendor may vary, but the **feature release must be 23**. For reliable practice, prefer **the same JDK distribution** for compile, test, and run; avoid changing `PATH` globally when other Java applications are running.

### 3.3. Configuring PATH for a Single Terminal Session

In the examples below, replace `/path/to/jdk-23` with a **valid installed JDK directory on your machine**; this is an illustrative path, not a system default:

```bash
export JAVA_HOME="/path/to/jdk-23"
export PATH="$JAVA_HOME/bin:$PATH"
java --version
javac --version
```

On Windows PowerShell (path is illustrative only):

```powershell
$env:JAVA_HOME = 'C:\jdks\jdk-23'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"
java --version
javac --version
```

These changes apply only to the **current terminal session** and child processes. Avoid altering system-wide Java configuration just to reproduce an experiment. When multiple runtimes coexist, invoke `$JAVA_HOME/bin/javac` and `$JAVA_HOME/bin/java` directly to avoid version mix-ups.

### 3.4. Pre-Flight Checklist

| Condition | Check | If Not Met |
| --- | --- | --- |
| Matching compiler | `javac --version` shows 23 | Switch JDK/toolchain |
| Matching runtime | `java --version` shows 23 | Switch runtime before testing preview |
| JShell available | `jshell --version` shows 23 | Invoke exact `$JAVA_HOME/bin/jshell` |
| `javap` available | `javap -help` runs | Requires a full JDK, not a minimal runtime |
| Writable output location | Personal project folder | Use a separate practice folder |
| No stale build artifacts | Separate `out23` and `out25` | Selectively clean demo outputs or create a new directory |
| Aware of JEP status | Compare Java 23 and deployment JDK | Do not carry old preview syntax verbatim into production |

**On the authoring verification machine**, the JDK available on PATH was **OpenJDK 25.0.1**. Therefore, the Java 23 preview instructions follow the **Oracle JDK 23 specification**, while commands verified live used **the syntax already standardized in JDK 25**; we do not claim to have executed Java 23 without a Java 23 runtime.

## 4. Main Practice: `import module java.base;`

### 4.1. Why Choose Module Import?

`import module java.base;` was introduced in **JEP 476 — Module Import Declarations (Preview)** in Java 23. It imports on demand the public top-level types from packages exported by module `java.base`, reducing individual import statements. **Since Java 25 (JEP 511)**, this syntax is a **permanent feature**.

It serves two learning goals simultaneously:

1. **Historical Java 23 reproduction**: at that time, compiling and running this syntax required preview.
2. **Modern JDK adoption**: recompiling the source on JDK 25+ **without `--enable-preview`**.

### 4.2. Creating `ModuleImportDemo.java`

In a separate practice directory, create **`ModuleImportDemo.java`**:

```java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        List<String> words = List.of("java", "23", "preview");
        String result = words.stream()
            .map(String::toUpperCase)
            .collect(Collectors.joining(" "));
        System.out.println(result);
    }
}
```

**What to observe:** the example has **no** `import java.util.List;` or `import java.util.stream.Collectors;`. Both types are visible via `import module java.base;`. The Java compiler still enforces **module readability, exports, and type-name conflicts**—this statement **does not open private or internal JDK packages**.

Expected output:

```text
JAVA 23 PREVIEW
```

### 4.3. Compiling on **JDK 23**: Requires Both `--enable-preview` and `--release 23`

```bash
# Both java and javac below must come from JDK 23.
javac --enable-preview --release 23 \
    -Xlint:preview \
    -encoding UTF-8 \
    -d out23 \
    ModuleImportDemo.java
```

On Windows PowerShell, run on **one line**:

```powershell
javac --enable-preview --release 23 -Xlint:preview -encoding UTF-8 -d out23 ModuleImportDemo.java
```

Here:

- `--enable-preview`: allows **JDK 23 preview features**.
- `--release 23`: sets **source, class-file target, and Java SE API level 23**; it does not just label the file 23.
- `-Xlint:preview`: asks the compiler for additional **warnings/details on preview usage**; diagnostic wording can vary across JDK releases.
- `-encoding UTF-8`: ensures consistent source decoding across operating systems.
- `-d out23`: writes class files to a dedicated output folder; **never mix with `out25`**.

**Important:** `-source 23` can be used with `--enable-preview` when compiling on JDK 23, but `--release 23` is usually **safer for reproducible builds** because it also constrains Java SE APIs. `--release` **does not** verify whether dependencies outside the standard library actually match the target runtime.

### 4.4. Running on **JDK 23**: Enable Preview Again

```bash
java --enable-preview -cp out23 ModuleImportDemo
```

Output:

```text
JAVA 23 PREVIEW
```

**`javac`'s preview flag is not automatically carried over to `java`.** Every newly launched JVM process for running or testing needs its own runtime configuration. A unit test runner, IDE, or application server may launch a **different VM** than the terminal where you compiled.

### 4.5. Inspecting the Class File with `javap`

```bash
javap -verbose -classpath out23 ModuleImportDemo
```

Look for these two lines:

```text
minor version: 65535
major version: 67
```

This is the standard marker for a **class using a preview language feature in Java 23**. Major **67** corresponds to Java 23. Minor **65535** indicates the class depends on preview features **of that exact release**.

On PowerShell, you can filter the output:

```powershell
javap -verbose -classpath out23 ModuleImportDemo | Select-String 'minor version','major version'
```

**Important distinction:** `--enable-preview` grants permission to **use preview features**; **not every class** in a project built with that flag automatically gets minor 65535. For a class **actually relying on a preview language feature** such as `import module` in Java 23, the compiler emits the preview marker. When code uses only stable APIs or depends on a preview API differently, inspect the artifact instead of guessing from a global build flag.

### 4.6. Moving Source to Java 25+: No Preview Needed

Because `import module` became final in Java 25, projects running on **JDK 25+** can **recompile from source**:

```bash
# Both javac and java are JDK 25 (or a newer supported release).
javac --release 25 -d out25 ModuleImportDemo.java
java -cp out25 ModuleImportDemo
```

Output remains:

```text
JAVA 23 PREVIEW
```

With JDK 25 `javac` and `--release 25`, the generated class has **major 69, minor 0** assuming no other preview features are used. **Do not keep `--enable-preview` simply because the syntax used to be preview in Java 23**: module import's status on Java 25 is standard.

**Verified on OpenJDK 25.0.1 in JShell:** `import module java.base;` is accepted **without a preview flag**, and using `List` and `Collectors` yields `JAVA 23 PREVIEW`. Running on JDK 25 only confirms **the syntax is now standard**; it does not replace the JDK 23 `javac` and `java` checks in Sections 4.3–4.5.

## 5. Four Negative Tests: Missing Flags or Wrong Versions

Understanding **expected failures** matters more than "copy-pasting a working command." Commands in this section use **`ModuleImportDemo.java` from Section 4** and the **specified JDKs**. Do not treat them as scripts to run blindly on a production JVM.

### 5.1. Case A — Preview Omitted When Compiling on Java 23

```bash
# On JDK 23: intentionally OMIT --enable-preview
javac --release 23 -d out-no-preview ModuleImportDemo.java
```

**Expected:** the compiler rejects `import module java.base;` at source level 23 when preview is disabled; the diagnostic typically states that it is a preview feature.

**Fix:** compile with JDK 23's `javac --enable-preview --release 23 ...`—**do not simply delete the import statement** as a permanent workaround. If the app has already moved to JDK 25+, the alternative is **compiling the source for Java 25** where the syntax is final.

### 5.2. Case B — Compiled with Preview, Run on Java 23 Without It

```bash
# Requires out23/ModuleImportDemo.class built on JDK 23 in Section 4.
java -cp out23 ModuleImportDemo
```

**Expected:** `UnsupportedClassVersionError` or an equivalent diagnostic about **preview features disabled**. Format **67.65535** explicitly indicates the class depends on a Java 23 preview feature; VM 23 **will not enable it automatically**.

**Fix:** run with:

```bash
java --enable-preview -cp out23 ModuleImportDemo
```

If this happens in a test runner rather than the CLI, the JVM running **tests** also needs `--enable-preview`. Setting the flag on the compile task **is not enough** for the test-runtime task.

### 5.3. Case C — Newer Compiler JDK Cannot Reproduce Older JDK Previews

```bash
# On JDK 25: intentionally invalid test to show the limit.
javac --enable-preview --release 23 \
    -d out-wrong ModuleImportDemo.java
```

**Expected:** the compiler rejects the request to use **release 23 preview features** under release 25 `javac`. `--enable-preview` enables only **previews of the running compiler JDK itself**, not a "preview compiler for all earlier releases."

**Right approach:**

- To reproduce **Java 23 preview**: use **JDK 23** compiler + 23 flags.
- To **use finalized module imports**: use **JDK 25+** compiler and an appropriate source level (e.g., `--release 25`) **without preview**.

### 5.4. Case D — Newer JVM Will Not Run a Java 23 Preview Class

```bash
# Class in out23 was compiled on JDK 23, with version 67.65535.
# Running this on a JDK 25 JVM is an intentional failure test.
java --enable-preview -cp out23 ModuleImportDemo
```

**Expected:** `UnsupportedClassVersionError` because a **Java 23 preview class file (67.65535)** is invalid on a Java 25 JVM. Even when Java 25 has preview enabled for **JDK 25 preview features**, it refuses preview class files **from JDK 23**.

Per **JVMS `4.1`**, class files with **minor=65535** are bound strictly to the **Java SE release matching their major version**. This is stronger than a warning that "preview APIs may break": the JVM **intentionally refuses to load** preview-marked classes from a different Java SE release.

**Proper fix:** keep the **original source**, update syntax/APIs for the newer JDK, **recompile**, and run full tests. **Never** change byte `67` to `69` or flip `minor=65535` to `0` in a hex editor; the compiler and verifier must validate full bytecode compatibility.

### 5.5. Matrix of the Four Scenarios

| `javac` | `java` | Flags | Expected Result |
| --- | --- | --- | --- |
| **23** | **23** | Both compile and run use `--enable-preview` | **PASS** for Java 23 preview code |
| **23** | **23** | Missing compile flag | **FAIL at compile time** |
| **23** | **23** | Compile has flag, runtime lacks flag | **FAIL loading class 67.65535** |
| **23** | **25** | Both have preview flag | **FAIL loading class 67.65535** on a different release JVM |
| **25** | **25** | `--release 25`, **no** preview, recompiled final source | **PASS** using `import module` |
| **25** | **25** | `--enable-preview --release 23` | **FAIL at compile time** requesting old release preview |

**Distinction:** a **67.0** file compiled on Java 23 **without preview** normally runs on newer JVMs under compatibility rules, provided code and dependencies remain valid. The "exact same release only" restriction applies to **class files with minor 65535**, not all class files with major 67.

## 6. Source-File Mode: Running a Java 23 Preview Without Invoking `javac` Manually

In **Java 23**, the `java` launcher can compile and run a `.java` file directly via **source-file mode**. This is a handy way to try a single small file:

```bash
# Everything runs on JDK 23; ModuleImportDemo.java from Section 4.
java --enable-preview --source 23 ModuleImportDemo.java
```

Output:

```text
JAVA 23 PREVIEW
```

Since **JDK 23**, `java --enable-preview ModuleImportDemo.java` (omitting `--source`) can also default to the **current JVM's release**, though **writing `--source 23` explicitly is clearer** when documenting a Java 23 environment.

### 6.1. What Does Source-File Mode Actually Do?

```text
       ModuleImportDemo.java
                |
  java --enable-preview --source 23
                |
         compile in memory
                |
          launch main()
                |
          JAVA 23 PREVIEW
```

The launcher handles the relevant compile options, compiles the source in memory, and loads the class to execute it; **it does not write `ModuleImportDemo.class` like the standard `javac -d out23` workflow**. Therefore:

- To inspect **`major/minor` via `javap`**, use the **`javac` to `out23`** flow in Section 4.
- To quickly test preview syntax in one file, use **source-file mode**.
- To build artifacts/JARs in CI, use a **reproducible build workflow**, not source-file mode as a packaging step.

### 6.2. Do Not Confuse `--source 23` with a Java 23 Preview Environment

`java --source 23 ModuleImportDemo.java` **without `--enable-preview`** will reject `import module` under Java 23. Conversely, running `java --enable-preview --source 23 ...` with **JDK 25** does not provide Java 23 previews, because **both the runtime and compiler of source-file mode remain JDK 25**.

**Rule:** source-file mode simplifies **how compilation is invoked**; it does **not** remove the requirement that the compiler and runtime match the preview's release.

## 7. JShell and Javadoc: Preview Support Without Cross-Version Magic

### 7.1. JShell Uses the Running JDK Itself

With **JDK 23**:

```bash
jshell --enable-preview
```

At the `jshell>` prompt, enter:

```java
import module java.base;
List<String> names = List.of("java", "23");
names.stream().map(String::toUpperCase).toList();
```

Output looks like:

```text
names ==> [java, 23]
$... ==> [JAVA, 23]
```

`jshell --enable-preview` enables **previews of that JShell version**, which here must be **JDK 23**. In **JDK 25 JShell**, `import module` is already standard and works directly **without enabling preview**.

**Do not verify preview class-file constraints by counting `.class` files generated by JShell**: snippets use their own compilation and classloading mechanism. Use `javac` + `javap` when you want to observe the **67.65535** marker directly.

### 7.2. Javadoc Also Supports `--enable-preview`

If you need to generate API docs for source using Java 23 preview syntax:

```bash
# On JDK 23, in a separate practice project:
javadoc --enable-preview --source 23 \
    -encoding UTF-8 \
    -d docs23 \
    ModuleImportDemo.java
```

On **Windows PowerShell**, use one line:

```powershell
javadoc --enable-preview --source 23 -encoding UTF-8 -d docs23 ModuleImportDemo.java
```

`javadoc` is a separate tool yet follows **that JDK's preview release**. Generating docs **does not allow** a JDK 25 VM to run Java 23 preview class files. If you only want docs for **finalized** code, use a current JDK without `--enable-preview`.

### 7.3. Markdown Javadoc Dates from Java 23 but **Is Not Preview**

**JEP 467 — Markdown Documentation Comments** was **standardized in Java 23**. It is a prime example of a Java 23 feature that **applies immediately** on newer JDKs **without preview flags**.

Example `MarkdownDocsDemo.java`:

```java
/// A small example of Markdown documentation comments.
///
/// This API returns a **greeting** and can be documented with
/// regular Markdown such as lists and links.
public class MarkdownDocsDemo {
    /// Returns a greeting for the supplied name.
    ///
    /// @param name the displayed name
    /// @return a friendly greeting
    public static String hello(String name) {
        return "Hello, " + name;
    }

    public static void main(String[] args) {
        System.out.println(hello("Java 23"));
    }
}
```

On **JDK 23**, compile and run normally:

```bash
javac --release 23 MarkdownDocsDemo.java
java MarkdownDocsDemo
javadoc -d docs-markdown MarkdownDocsDemo.java
```

Program output:

```text
Hello, Java 23
```

**No `--enable-preview` is needed** for `///` comments. This proves why, before copying a set of JVM flags, you need to know **the status of each feature**.

## 8. Version Boundaries in IDEs, Build Tools, and CI

### 8.1. Three Places Where Different JDKs Are Often Selected

```text
               Java 23 preview source
                        |
                [build tool / IDE]
                 compiler JDK ?  <--- version = 23?
                        |
                   class 67.65535
                        |
                [unit/integration tests]
                 test JVM JDK ?  <--- version = 23?
                        |
                 --enable-preview ?
                        |
                    [application]
                 runtime JDK ?   <--- version = 23?
                        |
                 --enable-preview ?
```

Even when an IDE sets **Project SDK 23**, a Gradle daemon, Maven runner, or external terminal may use another JDK. **Every process that produces or loads preview class files** must be checked individually: compile, unit tests, integration tests, Javadoc, app launch, and any profiler/agent loading classes in the JVM.

### 8.2. Configure at Each Responsibility Boundary, Not Just One Global Flag

| Component | What Must Be Configured | What to Verify |
| --- | --- | --- |
| **Compiler/Javac** | **JDK 23** toolchain, `--enable-preview --release 23` | `javac --version`, preview warning |
| **Test JVM** | **JDK 23** runtime, `--enable-preview` | Test classes with minor 65535 load properly |
| **JavaExec/application** | **JDK 23** runtime, `--enable-preview` | Startup succeeds without preview-disabled error |
| **IDE Run/Debug** | JDK 23, VM option `--enable-preview` | IDE does not run JDK 25 against 67.65535 output |
| **Source-file mode** | JDK 23 `java` launcher, `--enable-preview --source 23` | Source-file behavior matches javac+java |
| **JShell** | JDK 23 JShell + `--enable-preview` | Preview snippet accepted by compiler 23 |
| **Javadoc** | JDK 23 Javadoc + `--enable-preview --source 23` | Docs generated; not confused with compiler output |
| **New production environment** | Supported JDK/toolchain + **finalized APIs** | Never ship 67.65535 classes to a JVM 25+ runtime |

**Gradle/Maven:** projects can use Java Toolchains / Compiler Plugin to choose `languageVersion/release = 23`, add preview compiler arguments to **compile tasks**, and add VM flag `--enable-preview` to **test/run tasks**. Because **DSL and plugin versions change**, consult the official documentation of the **exact plugin version you are using**. Setting **`sourceCompatibility = 23` alone does not enable preview**, and adding `argLine=--enable-preview` for tests **does not make the compiler accept preview syntax**.

### 8.3. CI: Separate the "Java 23 Reproduction" Lane from the "Modernization" Lane

An easy-to-audit CI matrix:

| Lane | Compiler/runtime | Sources and flags | Goal |
| --- | --- | --- | --- |
| **Historical preview lab** | **JDK 23** / JDK 23 | `--enable-preview --release 23` + runtime `--enable-preview` | Accurately test reproducing Java 23 examples |
| **Migration review** | JDK 25+ | Update sources to finalized APIs | Catch old preview code that no longer fits |
| **Modern stable build** | A **supported JDK** | Target `--release` + **no preview** when using final `import module` | Produce long-term deployable artifacts |
| **Future compatibility** | Approved newer JDKs | Compile/run/test each version and dependency | Detect API changes, withdrawn previews, or toolchain mismatches |

**Do not run a Java 23 preview lane on a JDK 25 agent by changing a number in `--release`.** Failure there is **by design in JEP 12 and the JVMS**, not a Gradle/Maven bug.

## 9. Diagnosing Preview Errors by Symptom

### 9.1. Preview Not Enabled in the Compiler

Typical message:

```text
error: ... is a preview feature and is disabled by default
error: use --enable-preview to enable ...
```

**Cause:** source uses preview syntax/API of the current compiler release while the compiler is running in standard mode.

**Resolution:** verify **which release** the feature is preview in, verify `javac --version`, then pass **`--enable-preview --release <same-release>`**. If the feature is already **final**, prefer **raising the source/build target** rather than prolonging old preview usage.

### 9.2. `--enable-preview` Combined with the Wrong `--release`

Error looks like:

```text
error: invalid source release ... with --enable-preview
       (preview language features are only supported for release ...)
```

**Cause:** running a newer **JDK N** `javac` while requesting **another release's preview**. Even when a compiler still supports `--release 23` for **standard Java 23**, it **does not** support `--enable-preview --release 23` if the compiler itself is JDK 25.

**Resolution:** choose a **JDK 23 toolchain** for the Java 23 preview lab, or **migrate the code** and compile without preview on a JDK where the feature is standard.

### 9.3. Right Compiler Version, but JVM Missing `--enable-preview`

Typical error:

```text
java.lang.UnsupportedClassVersionError:
  Preview features are not enabled for ...
  (class file version 67.65535).
```

**Cause:** a JDK 23 runtime encountered a class marked **67.65535** for preview, without preview enabled.

**Resolution:** add `--enable-preview` to the **JVM process running that class**—whether unit tests, application launcher, or service, not just the compile task.

### 9.4. Wrong JVM Release

Symptom may be `UnsupportedClassVersionError` with a message like:

```text
Preview features are not supported for class file version 67.65535.
... recognizes preview features for class file version 69.65535.
```

**Cause:** a **Java 23** preview class file was passed to a **Java 25** JVM. The JVM refuses to load preview classes from another release. Passing `--enable-preview` on Java 25 **cannot convert marker 67.65535 into 69.65535**.

**Resolution:** recompile from source against the target JDK's syntax/APIs, verifying source compatibility and dependencies. **Never edit header bytes** to bypass the loader.

### 9.5. JVM Too Old for a Standard Class

Example:

```text
class file version 69.0
runtime only supports up to version 67.0
```

**Cause:** built targeting Java 25 and executed on a Java 23 runtime—a **bytecode too new** error, **not necessarily related to preview**.

**Resolution:** use a matching JDK runtime or recompile with `--release 23` **only when using standard Java 23 sources/APIs**. You cannot force new Java 25 features/APIs onto Java 23 with `--target`.

### 9.6. `ClassNotFoundException` or `Could not find or load main class`

This is usually a wrong **classpath, module-path, or output directory**:

```bash
# If compiled with -d out23:
java --enable-preview -cp out23 ModuleImportDemo
```

If a class belongs to package `demo`, run it as `demo.ModuleImportDemo` with the classpath root pointing to the **parent directory of `demo/`**. **Do not** add `--enable-preview` to fix a missing-class error.

### 9.7. IDE Runs Fine While Test Runner Fails

The IDE may use `javac 23` and `java 23` while the Maven/Gradle test JVM actually runs `java 25` or omits `--enable-preview`. Check:

- Which toolchain produced the **class file**? `javac --version`.
- Actual class version? `javap -verbose`.
- Which VM does the test runner use? Log startup version + VM args.
- Did the runtime receive `--enable-preview`?
- Is a build cache reusing preview classes from an earlier release?

**Do not fix by wiping the entire repository or changing system-wide `PATH`**. Replace only the stale build output and fix the misconfigured toolchain.

## 10. Automated Tests: Positive and Negative Cases

### 10.1. Test Cases for Java 23 Preview

| ID | Action | Expected Outcome |
| --- | --- | --- |
| **P01** | Both `java --version` and `javac --version` are 23 | Valid environment |
| **P02** | Compile `ModuleImportDemo.java` with `javac --enable-preview --release 23` | Compiles cleanly, possibly with preview warning/note |
| **P03** | Inspect output with `javap -verbose` | **major=67, minor=65535** |
| **P04** | Run with JDK 23 `java --enable-preview` | Prints `JAVA 23 PREVIEW` |
| **P05** | Compile on JDK 23 without preview | **Rejected** |
| **P06** | Run class 67.65535 on JDK 23 without preview | **Rejected** |
| **P07** | Run class 67.65535 on JDK 25 JVM even with preview enabled | **Rejected due to release mismatch** |
| **P08** | Run `java --enable-preview --source 23 ModuleImportDemo.java` on JDK 23 | Prints `JAVA 23 PREVIEW` |
| **P09** | Run `jshell --enable-preview` on JDK 23 | `import module java.base` snippet works |

In a pipeline, negative tests **should pass when the target command fails for the expected reason**. Do not mark `P05` or `P06` as overall CI `FAIL` when they verify **behavior designed to be rejected**.

### 10.2. Test Cases When Moving to JDK 25+

| ID | Action | Expected Outcome |
| --- | --- | --- |
| **M01** | Recompile `ModuleImportDemo.java` with `javac --release 25` | PASS **without** preview |
| **M02** | Run with JDK 25 `java` | PASS and prints `JAVA 23 PREVIEW` |
| **M03** | Check new class with `javap -verbose` | Major **69**, minor **0** if no other preview is used |
| **M04** | Compile/run `MarkdownDocsDemo.java` with `javac --release 23` on JDK 25 | `///` docs remain valid Java 23 syntax (no preview needed) |
| **M05** | Remove all `--enable-preview` flags from code using only finalized module imports | No preview-disabled errors occur |
| **M06** | Run regression tests + external dependencies | No remaining dependence on old preview APIs/semantics |

**Condition on M04:** the JDK 25 compiler must still support Java 23 source target (JDK 25 does); as future compilers drop support for older `--release` targets, verify `javac --help` and choose an appropriate toolchain. Do not assume an old target stays supported indefinitely in future JDKs.

### 10.3. Verifying Output Class Versions Deliberately

If you want CI to verify classes no longer carry preview markers, check **both major and minor**:

```bash
javap -verbose -classpath out25 ModuleImportDemo
```

On PowerShell:

```powershell
$details = javap -verbose -classpath out25 ModuleImportDemo
$details | Select-String 'major version','minor version'
```

Do not inspect only a `.jar` filename or manifest `Implementation-Version` and assume internal bytecode matches. A JAR can hold class files from multiple builds; multi-release JARs store classes under `META-INF/versions/`. For real products, verify **dependencies as well** and the toolchain producing each artifact.

### 10.4. Testing Stable Sources Without Preview

If a system must still target **Java 23 without permitting previews**, replace module import syntax with **long-standing standard imports**:

```java
import java.util.List;
import java.util.stream.Collectors;

public class StableImportDemo {
    public static void main(String[] args) {
        List<String> words = List.of("java", "23", "stable");
        String result = words.stream()
            .map(String::toUpperCase)
            .collect(Collectors.joining(" "));
        System.out.println(result);
    }
}
```

On JDK 23 or a compiler supporting `--release 23`:

```bash
javac --release 23 -d out-stable StableImportDemo.java
java -cp out-stable StableImportDemo
```

Output:

```text
JAVA 23 STABLE
```

The **67.0** output (no preview) normally runs on newer JVMs when dependencies remain compatible. On a Java 23 runtime, this program requires no `--enable-preview`.

**Sustainable learning habit:** understand preview markers and compiler/runtime flags, then **prefer standard code** in new software. That knowledge remains valid on current JDKs and serves well as preview features mature into final ones.

## 11. Important Limitations When Upgrading

### 11.1. Upgrading a JDK Is Not Just Changing Numbers in Compiler Flags

A Java 23 preview may change **API names, types, syntax, type-checking conditions, or utility methods** upon standardization:

- **Module import**: JEP 476 Java 23 preview → JEP 511 Java 25 final; this example recompiles directly.
- **Compact source files/instance main**: Java 23 JEP 477 preview had `java.io.IO` and implicit import mechanisms differing from Java 25 JEP 512 final, so **do not copy old `println(...)` snippets into new code ignoring those changes**.
- **Flexible constructor bodies**: JEP 482 Java 23 preview → JEP 513 Java 25 final; review the target release's restrictions.
- **Class-File API**: JEP 466 Java 23 preview → JEP 484 Java 24 final; preview API signatures may differ from the final API.
- **Stream Gatherers**: JEP 473 Java 23 preview → JEP 485 Java 24 final; test legacy snippets on the target JDK.
- **Scoped Values**: JEP 481 Java 23 preview → JEP 506 Java 25 final; the API model underwent adjustments.

**There is no guarantee of source or binary compatibility between a Java 23 preview and Java 25.** The right upgrade path is reading the corresponding release notes/JEPs, updating source, building with the newer compiler, and running tests on the newer JVM.

### 11.2. Do Not Rely on Previews Planned for Withdrawal

On **09/11/2026**, the OpenJDK Amber group announced plans to **discontinue development of primitive types in patterns, `instanceof`, and `switch`**, associated with JEPs 455/488/507/530/532, and **intends to remove them from JDK 28**. **Constant Patterns** are being explored as a different direction, though at the time of writing they are not a finalized replacement API.

Therefore:

- In new production code, **do not depend on JEP 455** as a durable feature.
- In existing code, preserve test cases and plan to **migrate type checks and switches** back to standard syntax when necessary.
- Do not assume `--enable-preview` in JDK 28 will keep enabling primitive patterns.
- When moving to future JDKs, consult the **actual JEP/changelog** rather than treating an announced plan as an already-shipped release note.

This clearly illustrates **that a preview can be withdrawn**, as **JEP 12 — Preview Features** has always allowed.

### 11.3. Never Use `--enable-preview` as a Security Boundary

`--enable-preview` only permits using the corresponding preview features. It does **not**:

- Grant access to internal JDK packages.
- Enable `native access` for restricted JNI/FFM methods.
- Create a safe sandbox for executing code downloaded from the Internet.
- Make unsupported cryptographic APIs/algorithms available.
- Fix missing JARs, missing module exports, classpath issues, or missing dependencies.
- Guarantee any preview feature will survive into future JDKs.

Real software still requires separate **authorization, OS process isolation, dependency validation, testing, and compatibility checks**.

## 12. Practice Questions and Answers

### Question 1 — Identifying the Toolchain

You run `javac --version` and see **25.0.1**, while `java --version` shows **23.0.x**. Should you use `javac --enable-preview --release 23` to compile a Java 23 preview feature?

**Answer:** no; the **JDK 25 compiler does not support Java 23 previews**. Either switch to a JDK 23 compiler or upgrade the source to use the feature finalized in JDK 25.

### Question 2 — Why Enable Preview Twice?

Compilation succeeded on JDK 23 with `--enable-preview`, yet running `java -cp out23 ModuleImportDemo` fails. Why?

**Answer:** the runtime is a separate JVM process; the class carries marker **67.65535**, so JVM 23 also requires `--enable-preview` at load time.

### Question 3 — Changing the JVM While Keeping the Old Class

`ModuleImportDemo.class` is **67.65535**. You copy it to a JDK 25 server and pass `java --enable-preview`. Will it run?

**Answer:** no; JVM 25 refuses to load preview class files tied to Java 23. **Recompile the source** on JDK 25 with `--release 25`, without preview for finalized `import module`.

### Question 4 — Comparing `--release` and `--source`

Why should `javac --enable-preview --release 23` be preferred over `-source 23` when building a practice artifact targeting Java 23?

**Answer:** `--release` enforces **source level, bytecode target, and Java SE API availability**; `-source` primarily controls syntax and may require extra compatibility setup. Even so, `--release` does not verify third-party dependencies outside Java SE.

### Question 5 — Finalized Feature

Does JDK 25 need `--enable-preview` to compile `import module java.base;`?

**Answer:** no; JEP 511 standardized it in Java 25. If a class file still carries marker 67.65535, it is a **stale artifact**—recompile it.

### Question 6 — Markdown Javadoc

Why do `///` documentation comments in Java 23 not require preview flags, even though they shipped alongside many preview features?

**Answer:** **JEP 467 was delivered as a standard feature in Java 23**. Release date and preview status are two independent properties.

### Question 7 — Source-File Mode

How do `java --enable-preview --source 23 ModuleImportDemo.java` and `javac -d out23 ...` differ in output and appropriate use cases?

**Answer:** source-file mode compiles in memory for quick runs; `javac -d` writes inspectable/packageable class files suited to CI and artifacts. Both still require **JDK 23** when the source uses a **JDK 23 preview**.

### Question 8 — Reading Error Messages

You encounter `UnsupportedClassVersionError` mentioning **class file version 67.65535**. What three questions should you ask before fixing it?

**Hint:** Which JVM version is running? Does that JVM have preview enabled? Was the class built with a **JDK 23 preview**, and does it still fit the current source/runtime?

### Question 9 — Choosing Long-Term Technology

In a new project in late 2026, should you pick **Java 25 final module imports**, **Java 23 standard Markdown Javadoc**, or **Java 27 preview primitive types in patterns** for stable core code?

**Answer:** prefer the two **finalized** features where appropriate; avoid depending on primitive patterns because OpenJDK has **announced plans to withdraw them from JDK 28**.

### Question 10 — Designing a Migration CI

Sketch a pipeline with a **historical lane** (JDK 23 with preview), a **modern lane** (JDK 25+ without preview for finalized features), and **negative tests**. For each lane, specify compiler/runtime, flags, expected class version, and why a failure counts as PASS or FAIL.

**Hint:** use tables P01–P09 and M01–M06, check with `javap`, never mix caches, and never use a JDK 25 compiler to emulate a JDK 23 preview.

## 13. Process for Upgrading Preview Code to a Supported JDK

When inheriting a repository containing Java 23 preview code, **do not start by adding `--enable-preview` everywhere**. Audit it first to see **which features are actually used** and their status on the target JDK.

### Step 1 — Audit Compiler and Artifacts

Collect:

- `java --version`, `javac --version`, `JAVA_HOME`, IDE SDK, test runner JVM.
- `--release`, `--source`, and preview flags in compile/test/run tasks.
- Class-file **major/minor** versions in build outputs and key dependencies.
- Runtime failures and the JDK versions end users must support.

**Do not assume an artifact uses preview just because a startup script passes `--enable-preview`.** The flag might be leftover after a feature became final. Conversely, a JAR may hold 67.65535 classes even after a run script drops the flag.

### Step 2 — Check JEPs and Status on the Target JDK

| If the repository uses... | What to do |
| --- | --- |
| `import module java.base;` | On **JDK 25+**, use the final syntax and recompile without preview |
| `///` Markdown Javadoc | Already Java 23 standard; no need to revert to legacy Javadoc comments |
| Implicit class / instance main per JEP 477 | Check **JEP 512** and Java 25 syntax/IO changes |
| Statements before `super(...)` in constructors | Check **JEP 513** and updated constructor body rules |
| Java 23 preview `java.lang.classfile` | Switch to the **Java 24+ standard** API and re-test source/binary |
| Java 23 preview `java.util.stream.Gatherer` | Use the **Java 24+ standard** API per JEP 485 |
| Preview `ScopedValue` | Use the **Java 25+ standard** API and update changed calls |
| Java 23 preview `StructuredTaskScope` | Check the **current JDK**; still preview in Java 27, do not assume old code compiles |
| Java 23 preview primitive patterns | Do not expand reliance; track the **JDK 28 withdrawal plan** and design alternatives |

### Step 3 — Update Source Before Removing Preview Flags

For `ModuleImportDemo`, on JDK 25+ you can keep the source as-is and run:

```bash
javac --release 25 -d out25 ModuleImportDemo.java
java -cp out25 ModuleImportDemo
```

For features with **changed API signatures**, update the source first. Do not strip `--enable-preview` in CI hoping the build turns preview APIs into standard ones. Removing the flag is the **result of completing migration**, not the migration step itself.

### Step 4 — Update Tests and Artifacts

1. Create a **new build output** separate from `out23`.
2. Inspect **major/minor** versions with `javap -verbose`.
3. Run unit/integration tests on the exact target JDK.
4. Verify classpath/module-path and third-party libraries.
5. If the product uses custom classloaders or bytecode instrumentation, test classloading and bytecode compatibility explicitly.
6. Never reuse cached 67.65535 JARs once the runtime moves to JDK 25.

### Step 5 — Choose a Long-Term Support Policy

Following your organization's policy, choose a **vendor-supported JDK** for deployment. If a Java 23 branch must remain for historical verification, isolate it in a clearly defined **compatibility/test lane** and do not treat it as a secure production platform.

**There is no guarantee a preview will ever be standardized.** The 2026 primitive patterns situation demonstrates why API stability must be verified against **JEPs and release notes at deployment time**, not merely because a feature "previewed for several releases."

## 14. Final Checklist Before Building/Running Java 23 Previews

```text
[ ] Confirmed whether the feature is a Java 23 preview or already standard
[ ] Using Java 23 preview only for reproduction labs; choosing a supported JDK for new projects
[ ] javac --version is JDK 23
[ ] java --version is JDK 23
[ ] JAVA_HOME/PATH and IDE/CI toolchains do not mix JDKs
[ ] javac --enable-preview --release 23 (or -source 23) used to compile
[ ] When passing --release 23 to javac, verified API availability for that release
[ ] javap -verbose on preview-using classes shows major 67, minor 65535
[ ] java --enable-preview used to load Java 23 preview classes
[ ] Test JVM, IDE launch, source-file mode, and JShell use the same release
[ ] Never ship 67.65535 classes as-is to Java 24/25/26/27 runtimes
[ ] Negative tests exist for missing compile/runtime flags and JVM mismatch
[ ] Do not confuse incubator --add-modules with preview --enable-preview
[ ] Do not pass preview flags for standard JEP 467 Markdown Javadoc
[ ] Once a feature is final, recompile with target JDK compiler and drop preview
[ ] Do not adopt primitive patterns as a stable new feature (JDK 28 withdrawal plan)
[ ] Never mix outputs/caches between out23 and out25
[ ] CI checks compiler version, runtime version, major/minor, and test results
[ ] Verify vendor release notes/JEPs when upgrading major JDK versions
```

## 15. Official References and Updated Sources

- [Oracle JDK 23 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html): rules for `javac --enable-preview --release N`, `java --enable-preview`, JShell/Javadoc, and cross-release incompatibility.
- [Oracle JDK 23 — `javac` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `--enable-preview` combined with `-source`/`--release` and build options.
- [Oracle JDK 23 — `java` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html): launcher, source-file mode, `--source`, `--enable-preview`, and classpath semantics.
- [Oracle JDK 23 — `jshell` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/jshell.html): `--enable-preview` for snippets of the matching release.
- [Oracle JDK 23 — Java Language Changes](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): Java 23 language previews and links to JEPs.
- [Oracle JDK 23 — Module Import Declarations](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html): `import module java.base;` preview example in Java 23.
- [Oracle JDK 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): features finalized through Java 25 and remaining previews in Java 27.
- [Oracle JVMS Java SE 23 — `4.1 ClassFile structure`](https://docs.oracle.com/javase/specs/jvms/se23/html/jvms-4.html): class major **67** and minor **65535** rule for preview class files.
- [Oracle JVMS Java SE 27 — `1.5 Preview Features`](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html#jvms-1.5): why a release's preview classfile can load only on that exact release.
- [OpenJDK JEP 12 — Preview Features](https://openjdk.org/jeps/12): preview lifecycle—finalization, re-preview, or withdrawal.
- [OpenJDK JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): origin of the Java 23 example.
- [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): **Java 25 final** status of module imports.
- [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): **Java 23 standard** feature, no preview required.
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): Java 25 final status and differences from JEP 477.
- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): Java 25 final status for constructor bodies.
- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484) and [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): two Java 23 preview APIs finalized in Java 24.
- [OpenJDK JEP 506 — Scoped Values](https://openjdk.org/jeps/506): Scoped Values API final in Java 25.
- [OpenJDK JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): Structured Concurrency still in preview in Java 27.
- [OpenJDK JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): preview status in Java 27.
- [OpenJDK Amber — Announcement withdrawing primitive patterns, 09/11/2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html): **plan** to halt development and remove the feature from JDK 28—essential context when weighing preview risk in late 2026.

**Summary:** To compile and run a **Java 23 preview**, you need the matching **JDK 23 `javac` + `--enable-preview --release 23`** and **JDK 23 `java` + `--enable-preview`**. Classes using a preview language feature typically carry version **67.65535** and **will not run on a different JVM release** even if preview is enabled there. `import module java.base;` is a valuable example because it was **standardized in Java 25**, so the solution for new projects is **recompiling on a supported JDK without keeping old preview flags**. Features already standard such as **JEP 467 Markdown Javadoc** need no preview; evolving or slated-for-withdrawal previews must be evaluated individually. **The right version, right status, and right deployment target** matter far more than simply toggling a JVM flag.
