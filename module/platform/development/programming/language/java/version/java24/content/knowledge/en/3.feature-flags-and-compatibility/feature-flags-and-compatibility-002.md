# Enabling Preview in Source-File Mode and JShell on Java 24

## Lesson Objectives

In Java 24, you can run a source file directly with `java FileName.java` or try expressions in JShell. Both approaches are very convenient for exploring new features, but if an example uses a **Java 24 preview feature**, you must enable `--enable-preview` for the right tool and the right JDK version. This lesson belongs to the **Feature Flags and Compatibility** chapter and focuses on operations, operating conditions, and verification methods rather than merely memorizing a command option.

After reading this, you will be able to:

1. Distinguish between **running a source file directly** (source-file mode), **JShell REPL**, and **enabling preview**.
2. Run a Java 24 program using *Simple Source Files and Instance Main Methods* (JEP 495) with `java --enable-preview`.
3. Try *Module Import Declarations* (JEP 494) in both source-file mode and JShell 24.
4. Troubleshoot errors related to option placement, JDK version, compile/runtime phases, and preview status changes after Java 24.

> **Version scope:** The examples labeled *preview* below refer to **JDK 24**. This is valid when you need to test or maintain code targeting Java 24; you should not keep a preview requirement for a feature that has already become official on a newer JDK. Java 24 is not an LTS release, so choosing a runtime for production requires checking which JDK versions are currently vendor-supported and receiving active security updates.

## 1. Three Independent Concepts to Understand

| Concept | What Does It Do? | Does It Require `--enable-preview` by Default? |
| --- | --- | --- |
| **Source-file mode** | `java` compiles the source to run it immediately without manually invoking `javac`; in Java 24 it also supports running multi-file programs with interdependent source files | **No**. Only enable preview if the source code uses a preview feature |
| **JShell** | A REPL environment to enter and evaluate individual expressions, declarations, statements, or code snippets | **No**. Enable preview when you want to test snippets using preview features of the JDK running JShell |
| **Preview feature** | A language feature or API that has an experimental implementation and specification, but may change before becoming official | **Yes**. Must be enabled for the relevant compile and run steps, matching the exact version |

For example, `java Hello.java` is a stable way to run source files, not a Java 24 preview feature. Similarly, `jshell` has been an official tool for many releases before Java 24. `--enable-preview` unlocks experimental capabilities **of the current release**; it does not automatically upgrade syntax or turn preview APIs into permanent APIs.

In **JDK 24**, suitable examples for practicing this flag include:

- **JEP 494 — Module Import Declarations (Second Preview):** `import module java.base;` brings public types from packages exported by the module into import scope.
- **JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview):** writing `void main()` at file level without an explicit class declaration.
- **JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)** and **JEP 492 — Flexible Constructor Bodies (Third Preview):** other language features requiring checking the exact Java 24 syntax.
- **JEP 478 (KDF API), JEP 487 (Scoped Values), JEP 499 (Structured Concurrency):** APIs that remain in the preview group in JDK 24; their status may differ in newer releases.

Conversely, **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)**, virtual thread pinning improvements (JEP 491), AOT class loading/linking (JEP 483), and ML-KEM/ML-DSA algorithms (JEP 496/497) are official capabilities added in JDK 24; do not enable `--enable-preview` merely because you use one of them. Also do not confuse the preview flag with `--add-modules` used for an incubator module, or dedicated JVM flags for an experimental mechanism.

Reference sources: [Oracle — Preview Features for JDK 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html), [Java 24 Language Changes](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html), [JDK 24 Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html).

## 2. Lock In JDK 24 Before Practicing

Run the following three commands in the same terminal used for the lesson:

```bash
java --version
javac --version
jshell --version
```

Expected example: all three tools report major version **24**. If any command reports 21, 25, or another version, fix the executable path, IDE SDK/JDK configuration, or terminal environment before testing Java 24 snippets. A machine can have multiple JDKs installed simultaneously; `java`, `javac`, and `jshell` do not necessarily come from the same installation source.

**Important rule:** A newer JDK may support `--source 24` or `--release 24` for *official* Java 24 code, but **that does not mean** you can re-enable Java 24 preview features on that JDK. Each release's previews only work with that corresponding JDK. When moving to another JDK, you must recompile against the specification/options and feature status of the target release.

## 3. Enabling Preview in Source-File Mode

### 3.1. Command Structure

For a standard `.java` file, Java 24 uses:

```bash
java [options-for-java] FileName.java [program-arguments]
```

`java` compiles the source code automatically and runs the entry class. There is no need to emit `.class` files into the project directory in this workflow. When the source requires Java 24 preview features, there are two equivalent forms on **JDK 24**:

```bash
java --enable-preview FileName.java
java --enable-preview --source 24 FileName.java
```

On JDK 24, when `--enable-preview` is present without `--source`, the launcher implicitly selects release level **24** for compilation. Writing `--source 24` makes the target version explicit; and for filenames without a `.java` extension, `--source` also helps the launcher select source-file mode. All launcher options must appear **before** the source filename; arguments after `FileName.java` are passed to `main(String[] args)` if the entry point accepts parameters.

> **Correct:** `java --enable-preview --source 24 FileName.java alpha beta`  
> **Wrong intent:** `java FileName.java --enable-preview` — here the string `--enable-preview` is treated as an **application argument**, not enabling preview for compiling the source file.

### 3.2. Control Case: Source-File Mode Without Preview

Create `Hello24.java`:

```java
class Hello24 {
    public static void main(String[] args) {
        System.out.println("Running source file directly");
    }
}
```

Run:

```bash
java Hello24.java
```

Output:

```text
Running source file directly
```

This is standard Java syntax. Enabling `--enable-preview` is **not necessary** for this program.

### 3.3. Java 24 Preview Example: A File with Only `void main()`

Create `SimpleSource24.java` with the **entire contents** below:

```java
void main(String[] args) {
    System.out.println("Java 24 preview: " + args.length + " args");
}
```

No enclosing `class`, and `main` is not `static`: this is *Simple Source Files and Instance Main Methods* from **JEP 495 (Fourth Preview)** on Java 24. Run with JDK 24:

```bash
java --enable-preview --source 24 SimpleSource24.java alpha beta
```

Output:

```text
Java 24 preview: 2 args
```

If you omit `--enable-preview` when running on JDK 24, the built-in compiler will reject the preview syntax. Conversely, if using **JDK 25 or later**, look up *Compact Source Files and Instance Main Methods* for the target release: this feature became **official in Java 25 (JEP 512)**, so a simple example like the one above no longer requires the preview flag just for having `void main()`.

### 3.4. Java 24 Preview Example: `import module java.base`

Create `ModuleImport24.java`:

```java
import module java.base;

class ModuleImport24 {
    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 11, 29);
        List<String> topics = List.of("preview", "source-file");
        System.out.println(day + " / " + topics.size());
    }
}
```

`LocalDate` is in `java.time` and `List` is in `java.util`; both are exported by the `java.base` module. Java 24 accepts `import module` declarations when JEP 494 is enabled:

```bash
java --enable-preview ModuleImport24.java
```

Output:

```text
2026-11-29 / 2
```

Try again **on JDK 24** with `java ModuleImport24.java`: an error occurs because `import module` is still preview syntax in this release. Running `java --enable-preview --source 24 ModuleImport24.java` produces the same successful output. On JDK 25, this feature became standard via **JEP 511**; therefore do not use Java 24 preview rules to describe Java 25.

### 3.5. Comparison with Compiling to Class Files

Source-file mode performs compilation implicitly at launch time; whereas for real builds/packaging, you normally invoke `javac` and then run the class:

```bash
javac --enable-preview --release 24 ModuleImport24.java
java --enable-preview ModuleImport24
```

In the `javac` command, `--enable-preview` must accompany `--release 24` or `-source 24`. When running compiled classes that use preview features, the runtime also needs `--enable-preview`. In source-file mode, **a single** `java --enable-preview ...java` command handles both compilation and execution with preview enabled.

A class compiled using a Java 24 **preview language feature** may carry class-file version **68.65535** (68 is Java 24 major, 65535 is the preview dependency marker); you can inspect it with:

```bash
javap -verbose ModuleImport24.class
```

Such a class can only be loaded by a Java 24 JVM with preview enabled; Java 25+ JVMs will not directly load Java 24 preview class files, even with `--enable-preview`. **Recompile the code on the target JDK** and fix any specification changes if you want to upgrade. See [JVMS 24 §4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) and [JDK 24 ClassFileVersion Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html).

## 4. Enabling Preview in JShell on JDK 24

### 4.1. Starting a JShell Session with Preview

In a terminal pointing to **JDK 24**, run:

```bash
jshell --enable-preview
```

This option lets JShell compile and execute snippets depending on **Java 24** preview features. You do not need to add `--source 24` to the `jshell` command; `--source` is an option of the `java` source launcher, while JShell options must follow [The jshell Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jshell.html).

In the REPL, try sequentially (lines starting with `jshell>` are the **prompt**, not text to type):

```text
jshell> import module java.base;

jshell> LocalDate.of(2026, 11, 29)
$1 ==> 2026-11-29

jshell> /imports

jshell> /exit
```

The `import module java.base;` statement is part of **JEP 494** preview in Java 24. `LocalDate.of(...)` produces a deterministic result suitable for self-verification. `/imports` (typed without a leading space) lists active imports; the list may include imports from the startup script as well as those you entered manually. The ID `$1` may differ depending on previously executed snippets.

**Control test:** Start `jshell` **without** `--enable-preview` and try `import module java.base;` on JDK 24 to observe the error caused by preview being disabled. However, ordinary expressions such as `1 + 2`, `Math.max(3, 7)`, and `List.of(1, 2)` still run in JShell without preview enabled: they are stable syntax/APIs that do not depend on the flag.

### 4.2. Testing via JShell Scripts for Reproducibility

JShell can load `.jsh` scripts containing snippets and JShell commands. Example contents of an illustrative `preview-demo.jsh` file:

```java
import module java.base;
LocalDate.of(2026, 11, 29)
List.of("Java", "24").size()
```

Run the script with preview-enabled JShell 24:

```bash
jshell --enable-preview preview-demo.jsh
```

Or inside a session **already** started with `jshell --enable-preview`, type `/open preview-demo.jsh` to load the file. JShell preserves state across snippets; if verifying results independently, you can use `/reset` to clear snippet history and `/open` again. See [JShell Scripts](https://docs.oracle.com/en/java/javase/24/jshell/scripts.html) for how to load/save scripts.

### 4.3. Limitations to Remember in JShell

- **`jshell --enable-preview` is a tool startup option.** Valid options for `/env`, `/reset`, and `/reload` in JDK 24 documentation are primarily module/class path configurations; do not assume typing `/env --enable-preview` can enable this flag for a session started without preview. To be certain, exit and relaunch with `jshell --enable-preview`.
- **`--enable-preview` does not replace module path/class path.** If testing code that depends on external JARs or custom modules, you still need `--class-path`, `--module-path`, or `--add-modules` as appropriate; you can inspect the current settings with `/env`.
- **JShell is not a production build.** A working snippet does not prove the class/application compiles under your Maven/Gradle configuration, module path, runtime, and CI; continue testing in real build/launch modes.
- **Track versions.** The same snippet using a JDK 24 preview feature is not guaranteed to remain preview or keep the same API on another JDK. Check release-specific Javadoc and JEPs before switching environments.

## 5. Common Errors and Fixes

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `import module ...` is rejected on Java 24 | Preview not enabled when compiling/running source | Use `java --enable-preview File.java` or `javac --enable-preview --release 24 ...` and `java --enable-preview ...` |
| File with only `void main()` fails on Java 24 | `Simple Source Files` is a JDK 24 preview | Launch with `java --enable-preview --source 24 File.java`; verify the file is actually being compiled by JDK 24 |
| Placed `--enable-preview` after the filename and error persists | The launcher treats that string as an application argument | Move the flag **before** `File.java` |
| `jshell> import module java.base;` fails to run | Running JShell without preview enabled or not using JShell 24 | Exit session, check `jshell --version`, then run `jshell --enable-preview` with JDK 24 |
| `javac --enable-preview` reports missing version parameter | `javac` requires `--release`/`-source` matching the release | Use `javac --enable-preview --release 24 File.java` on JDK 24 |
| Compiled on JDK 24, running preview class on JDK 25+ errors | Preview class file is tied to the exact release that produced it | Rebuild on the target JDK; check whether syntax/API became final or stays preview |
| `--enable-preview` still cannot find `jdk.incubator.*` | Incubator modules require separate module resolution | Check if the module exists in the target JDK and use `--add-modules` appropriately; do not treat incubators as preview |
| API works in JShell, but application build fails | Class path/module path, SDK, or build config differs from REPL | Align JDK/flags/dependencies and retest via the real build command and runtime |

Exact error wording may vary across JDK vendors, patch levels, and snippet types; diagnose from the **actual command + actual version** rather than relying on verbatim error strings.

## 6. Compatibility with Releases After Java 24

Preview is a property of **each release**, not a permanent label for a feature's entire lifecycle:

| Feature | On Java 24 | On Java 25 | Upgrade Implication |
| --- | --- | --- | --- |
| `import module java.base;` (JEP 494 → JEP 511) | Second Preview, requires `--enable-preview` | Official | Recompile with JDK 25; this syntax alone no longer requires preview |
| `void main()` file without class declaration (JEP 495 → JEP 512) | Fourth Preview, requires `--enable-preview` | Official, named *Compact Source Files and Instance Main Methods* | Consult Java 25 docs for the new structure and retest entry points |
| Other preview APIs such as Java 24 Structured Concurrency | Preview, signatures may change | Must check status/API of the target release itself | Do not reuse binaries or assume identical signatures/stability |
| `java File.java` and JShell in general | Stable mechanism | Stable mechanism | Only remove or add flags based on **which preview features the code actually uses** |

If a program only uses Java 24 to **try out features before standardization**, treat the results as release experiments. If a program is headed for long-term operation, choose a supported JDK and re-verify source, binary, and behavioral compatibility on that release. For instance, `import module` and `void main` became official in Java 25; do not continue promoting them as "latest" previews in documentation for a current JDK.

## 7. Quick Verification Workflow Locally and in CI

For each code snippet that uses preview, record the **sample code**, **JDK**, and **run command**. A short verification loop:

1. **Pin the JDK:** verify `java --version`, `javac --version`, and `jshell --version` all report version 24 and the expected executable path.
2. **Confirm the feature:** check Java 24 JEPs/Javadoc to verify whether the example truly uses a preview feature or an already-final API; do not enable the flag merely because a feature appears in the JDK 24 release list.
3. **Test source-file mode:** run `java --enable-preview --source 24 File.java`, then omit the flag to observe the difference on the preview code.
4. **Test JShell:** run `jshell --enable-preview`, enter the snippet, record the output; compare against a `jshell` session without preview.
5. **Test explicit build:** for packaged code, run `javac --enable-preview --release 24 File.java` and `java --enable-preview ClassName`, and verify CI passes flags to both compile and runtime stages.
6. **Test the newer target release:** look up the target release's JEP/API status, recompile, check for source/binary errors, run regression tests, and remove the preview flag when **no remaining preview feature needs it**.

Stability, security support, or binary compatibility cannot be inferred merely from running an example in JShell or source-file mode. Keep **trying Java 24 syntax** clearly separated from deciding **which JDK to run in production**.

## Official Documentation to Use

1. [Oracle JDK 24 — The java Command: Using Source-File Mode](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs): rules for selecting source-file mode, `--source`, option placement, and `--enable-preview`.
2. [Oracle JDK 24 — The jshell Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jshell.html): `--enable-preview`, `/imports`, `/open`, `/env`, `/reset`, and `--class-path`.
3. [Oracle Java 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): preview lifecycle and how to enable it in `javac`, `java`, and `jshell`.
4. [Oracle JDK 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) and [JLS Preview JEP 494](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html).
5. [JLS 24 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://docs.oracle.com/javase/specs/jls/se24/preview/specs/simple-source-files-instance-main-methods-jls.html), referencing JEP 495.
6. [JDK 24 — Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html) and [JVMS 24 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html).
7. **Post–Java 24 comparison:** [Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) and [Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html).
