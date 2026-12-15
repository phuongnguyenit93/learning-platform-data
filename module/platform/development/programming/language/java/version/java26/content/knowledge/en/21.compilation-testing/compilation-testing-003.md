# Compiling Stable Java 26 Examples Separately from Java 27 Preview Features

> **Updated: 27-11-2026.** JDK 26 and JDK 27 are two separate releases. Code using stable Java 26 APIs and language features should be compiled against the Java 26 baseline with `--release 26`. Code using Java 27 preview features must be compiled with the JDK 27 compiler using `--enable-preview --release 27` and run on the JDK 27 runtime with `--enable-preview`. Do not mix both kinds of class files into the same output directory or release artifact.

## 1. Goals and Principles

A Java 26 learning repository may contain several categories of examples:

- Examples using stable APIs introduced in Java 26.
- Examples using features finalized in earlier releases that continue to work in Java 26.
- Examples experimenting with Java 26 preview features.
- Examples testing new or re-previewed features in Java 27.
- Examples using incubator modules, if present in the target JDK.

These groups have different compilation and runtime contracts. Adding `--enable-preview` across the entire project is poor practice: that flag enables preview features for the exact JDK release in use and binds the resulting class files to that release.

After this lesson, you will be able to:

- Distinguish stable, preview, and incubator APIs/language features.
- Use `--release` to lock the language rules, platform APIs, and bytecode target together.
- Compile stable Java 26 examples with either JDK 26 or JDK 27.
- Compile Java 27 preview examples with the JDK 27 compiler and run them on the JDK 27 runtime.
- Understand why preview class files are not cross-release compatible artifacts.
- Separate source sets, output directories, modules, and CI jobs.
- Verify the active compiler/runtime JDK, class-file versions, and common configuration mistakes.

## 2. Distinguishing the Three Feature States

| State | Meaning | How to Compile |
|---|---|---|
| Final / stable | An official, permanent part of Java SE or the JDK API. | No `--enable-preview` required; choose the baseline with `--release`. |
| Preview | Fully specified for feedback, not yet a permanent API/language commitment; may change, re-preview, or be withdrawn. | Use the compiler for that exact release with `--enable-preview` and matching `--release`; runtime of the same release also requires `--enable-preview`. |
| Incubator | Experimental API/module delivered in an incubator module; may change or be removed. | Besides selecting the release, configure module path / `--add-modules` per the module documentation and target runtime. |

Preview and incubator are not two names for the same state:

- Preview can cover language features, VM features, or preview APIs in the Java SE namespace.
- Incubators are typically packaged in a separate module, such as `jdk.incubator.*`; the module must be added to the application's module graph.
- A single release can include both preview features and incubator modules.
- A preview feature may become stable in a later release, but older preview code still needs to be recompiled for the new release.

Never infer that a feature is stable simply because a higher JDK number exists. Always check the release notes, JEPs, and API documentation of the target release.

## 3. Java 26 and Java 27: Language Status You Should Know

Java SE 26 did not promote a new language feature to final in the language summary table. Its prominent language feature is **Primitive Types in Patterns, `instanceof`, and `switch` — JEP 530, fourth preview**.

Java SE 27 continues previewing this feature under **JEP 532, fifth preview**. The design may be refined between the two releases. Therefore:

- Examples using syntax finalized by Java 26 can be compiled with `--release 26`.
- Examples using primitive type patterns per JEP 530 must use JDK 26 with preview flags if you want to verify Java 26 preview semantics.
- Examples using JEP 532 must use JDK 27 with preview flags.
- Do not take JDK 26 preview class files and expect JDK 27 to run them just because a feature of the same name is still in preview.

Several previously previewed features are now stable, such as module import declarations, compact source files/instance main methods, and flexible constructor bodies in Java 25. They do not need `--enable-preview` when compiled for Java 26/27. Do not keep enabling preview simply because a feature had a preview phase in the past.

## 4. Role of `--release`

`javac --release N` sets three aspects at once:

1. Java language rules for release N.
2. Published Java SE/JDK API surface for release N.
3. Class-file target compatible with release N.

This is the preferred option when you need an artifact targeting a specific minimum JDK.

Example:

~~~text
javac --release 26 -d out/java26 src/java26/demo/UuidV7Example.java
~~~

Even if invoked from a JDK 27 compiler, `--release 26` tells the compiler to check code against Java 26 language rules and APIs. This is useful when a build server has JDK 27 installed while the application must still support a JDK 26 runtime.

### 4.1. Why Not Use Only `-source` and `-target`?

- `--source 26` selects Java 26 syntax/language rules.
- `--target 26` selects the Java 26 class-file target.
- Used alone, these two options do not ensure the compiler sees only APIs present in Java 26.

For example, code might compile on JDK 27 while calling a new JDK 27 API, even though the class file targets an older version. At runtime on JDK 26, the application can throw `NoSuchMethodError` or `NoClassDefFoundError`.

On JDK 9 and later, prefer:

~~~text
javac --release 26 ...
~~~

Do not combine `--release` with `--source` or `--target`; `javac` rejects that combination because `--release` already encompasses those settings.

### 4.2. Scope of `--release`

`--release 26` does not automatically guarantee that every external library is Java 26 compatible. It validates Java/JDK platform APIs; external dependencies must still be verified separately:

- Does the library version support Java 26?
- Does the dependency's bytecode run on the target runtime?
- Does the dependency call JDK APIs newer than the baseline?
- Are there annotation processors, compiler plugins, or agents requiring a newer JDK?

`--release` also disallows access to internal APIs not exported for the chosen release.

## 5. Stable Java 26 Example: UUIDv7

`UUID.ofEpochMillis(long)` is a Java SE API available since Java 26 (`Since: 26`). It is a stable example for checking whether the compiler truly uses the Java 26 API baseline.

Create `src/java26/demo/UuidV7Example.java`:

~~~java
package demo;

import java.util.UUID;

public class UuidV7Example {
    public static void main(String[] args) {
        long epochMillis = System.currentTimeMillis();
        UUID id = UUID.ofEpochMillis(epochMillis);

        System.out.println("UUID: " + id);
        System.out.println("Version: " + id.version());
    }
}
~~~

### 5.1. Compiling with JDK 26

In PowerShell:

~~~powershell
$JDK26 = "C:\Java\jdk-26"
& "$JDK26\bin\javac.exe" --release 26 -d out\java26 src\java26\demo\UuidV7Example.java
& "$JDK26\bin\java.exe" -cp out\java26 demo.UuidV7Example
~~~

### 5.2. Compiling with JDK 27 While Keeping the Java 26 Baseline

This is common on CI runners carrying a newer JDK than production:

~~~powershell
$JDK27 = "C:\Java\jdk-27"
& "$JDK27\bin\javac.exe" --release 26 -d out\java26 src\java26\demo\UuidV7Example.java
~~~

You can run this output on either Java 26 or Java 27:

~~~powershell
& "$JDK26\bin\java.exe" -cp out\java26 demo.UuidV7Example
& "$JDK27\bin\java.exe" -cp out\java26 demo.UuidV7Example
~~~

Both runtimes provide `UUID.ofEpochMillis()` and support the Java 26 class-file target.

### 5.3. Verifying That the Compiler Blocks Newer APIs

If source code calls a method introduced only in Java 27, compiling with `--release 26` must fail because that method does not exist in the Java 26 API. This check is intentional: a compile error catches code that accidentally depends on a newer JDK than the baseline.

Never delete `--release` just to make compilation pass. Decide explicitly on the minimum runtime your application must support, then adjust either the baseline or the API usage accordingly.

## 6. Java 27 Preview Example: Primitive Type Patterns

JDK 27 continues previewing primitive types in pattern matching under JEP 532. The example below uses a primitive `double` as a `switch` selector and primitive type patterns in guarded cases.

Create `src/preview27/demo/PrimitivePatternPreview.java`:

~~~java
package demo;

public class PrimitivePatternPreview {
    static String doubleToRating(double rating) {
        return switch (rating) {
            case 0d -> "0 stars";
            case double d when d > 0d && d < 2.5d ->
                    d + " is not good";
            case double d when d >= 2.5d && d < 5d ->
                    d + " is better";
            case 5d -> "5 stars";
            default -> "Invalid rating";
        };
    }

    public static void main(String[] args) {
        System.out.println(doubleToRating(0d));
        System.out.println(doubleToRating(1.5d));
        System.out.println(doubleToRating(4d));
        System.out.println(doubleToRating(5d));
    }
}
~~~

The `case double d when ...` syntax belongs to Java 27 preview in this example. Do not drop the preview flag simply because the source looks like everyday Java syntax.

### 6.1. Compiling Preview Code with the JDK 27 Compiler

~~~powershell
$JDK27 = "C:\Java\jdk-27"
& "$JDK27\bin\javac.exe" --enable-preview --release 27 -d out\preview27 src\preview27\demo\PrimitivePatternPreview.java
~~~

Use the exact `javac` from JDK 27. `--enable-preview` enables preview features only for the release provided by that compiler; it does not mean "enable all previews of every JDK."

### 6.2. Running with the JDK 27 Runtime

~~~powershell
& "$JDK27\bin\java.exe" --enable-preview -cp out\preview27 demo.PrimitivePatternPreview
~~~

Preview must be enabled at both compile time and runtime. Enabling it only at compile time is not enough.

### 6.3. Do Not Use the JDK 27 Compiler to Emulate Java 26 Preview

The following combination is not a valid way to compile Java 26 preview code:

~~~text
javac-from-jdk-27 --enable-preview --release 26 ...
~~~

`--enable-preview` is bound to the current compiler release's preview features. To test Java 26 JEP 530 preview, use JDK 26 `javac` and JDK 26 `java`:

~~~powershell
$JDK26 = "C:\Java\jdk-26"
& "$JDK26\bin\javac.exe" --enable-preview --release 26 -d out\preview26 src\preview26\demo\PrimitivePatternPreview.java
& "$JDK26\bin\java.exe" --enable-preview -cp out\preview26 demo.PrimitivePatternPreview
~~~

This is a separate exercise targeting the Java 26 preview language. When testing Java 27's fifth preview, compile against JDK 27 and review the changes in JEP 532.

## 7. Class-File Compatibility Rules

Every class file contains a major version and a minor version. Each Java release has its own major version:

| Java SE | Class-file major version |
|---|---:|
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

A stable class file compiled for Java 26 normally has version `70.0`. A class file using Java 27 preview features has version `71.65535`.

The minor version `65535` marks the class file as depending on preview features of that release. The JVM enforces both conditions:

- The runtime must be the exact release that defined the preview feature.
- The runtime must be launched with `--enable-preview`.

A Java 27 preview class file cannot run on JDK 26 because its major version is higher than the runtime supports. Nor can it be carried forward to JDK 28 and run with `--enable-preview`; preview class files are tied to the release that produced them.

### 7.1. Inspecting with `javap`

~~~powershell
& "$JDK27\bin\javap.exe" -verbose -classpath out\java26 demo.UuidV7Example | Select-String "major version|minor version"
& "$JDK27\bin\javap.exe" -verbose -classpath out\preview27 demo.PrimitivePatternPreview | Select-String "major version|minor version"
~~~

Expected results:

| Artifact | Major | Minor | Preview Dependent? |
|---|---:|---:|---|
| `out/java26` | 70 | 0 | No |
| `out/preview27` | 71 | 65535 | Yes, Java 27 preview |

If the output does not match expectations, double-check the compiler invoked, `--release`, source set, and output directory.

## 8. Separating Sources and Outputs from the Start

A clean directory layout:

~~~text
project/
  src/
    java26/
      demo/
        UuidV7Example.java
    preview26/
      demo/
        PrimitivePatternPreview.java
    preview27/
      demo/
        PrimitivePatternPreview.java
  out/
    java26/
    preview26/
    preview27/
~~~

Each source set has its own compiler/runtime settings and output directory:

| Source set | Compiler | Compile options | Runtime | Output |
|---|---|---|---|---|
| `java26` | JDK 26 or 27 | `--release 26` | JDK 26+ | `out/java26` |
| `preview26` | JDK 26 | `--enable-preview --release 26` | JDK 26 + `--enable-preview` | `out/preview26` |
| `preview27` | JDK 27 | `--enable-preview --release 27` | JDK 27 + `--enable-preview` | `out/preview27` |

Do not compile everything into a single `out/classes`. Doing so makes it easy for preview classes to slip into a stable JAR, test tasks to miss runtime flags, or release artifacts to accidentally depend on JDK 27.

If a preview example needs stable Java 26 classes, you can put `out/java26` on the classpath when compiling/running the preview module. Conversely, never let stable code depend on preview classes.

## 9. Verifying Which JDK Is Actually Used

Development machines often have multiple JDKs installed. `java` and `javac` are resolved via `PATH`, so the compiler and runtime may differ in version.

In PowerShell:

~~~powershell
where.exe java
where.exe javac
java -version
javac -version
~~~

These commands show which executables are found on `PATH`, but build scripts should use toolchains or explicit JDK paths. For example:

~~~powershell
$JDK26 = "C:\Java\jdk-26"
$JDK27 = "C:\Java\jdk-27"
& "$JDK26\bin\java.exe" -version
& "$JDK26\bin\javac.exe" -version
& "$JDK27\bin\java.exe" -version
& "$JDK27\bin\javac.exe" -version
~~~

Verify both compiler and runtime. Do not infer the `javac` version from `java -version`, or vice versa.

## 10. Maven Build Workflow

Place stable Java 26 examples and Java 27 preview examples in separate Maven modules, for example:

~~~text
examples/
  java26-stable/
    pom.xml
    src/main/java/...
  java27-preview/
    pom.xml
    src/main/java/...
~~~

### 10.1. Stable Java 26 Module

Configure Maven Compiler Plugin to target release 26:

~~~xml
<properties>
    <maven.compiler.release>26</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

You can build with either JDK 26 or JDK 27 as long as the compiler plugin uses the intended compiler and targets release 26:

~~~text
mvn -f examples/java26-stable/pom.xml clean verify
~~~

### 10.2. Java 27 Preview Module

The preview module must use a JDK 27 toolchain. Compiler configuration requires:

~~~xml
<configuration>
    <release>27</release>
    <compilerArgs>
        <arg>--enable-preview</arg>
    </compilerArgs>
</configuration>
~~~

The test runtime must also enable preview. For example, with Maven Surefire:

~~~xml
<configuration>
    <argLine>--enable-preview</argLine>
</configuration>
~~~

These snippets illustrate the options; place them inside the respective `maven-compiler-plugin` and `maven-surefire-plugin` blocks for that module. Use plugin versions that support JDK 27 and configure toolchains so Maven does not silently pick another JDK.

~~~text
mvn -f examples/java27-preview/pom.xml clean verify
~~~

Do not put `--enable-preview` into a shared parent POM used by stable modules. If the parent forces preview flags onto every module, stable modules acquire an unwanted preview dependency.

## 11. Gradle Build Workflow

Separate Gradle subprojects isolate toolchains, compiler options, and test runtimes cleanly.

### 11.1. Stable Java 26 Project

Kotlin DSL example in `java26-stable/build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(26)
}
~~~

You may use toolchain 26 instead of 27. Using the JDK 27 compiler with release 26 checks API compatibility against Java 26.

### 11.2. Java 27 Preview Project

Example `java27-preview/build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
~~~

In a preview project, compile tasks as well as test and run tasks must enable preview. Configuring only `JavaCompile` allows compilation to succeed while tests fail when the JVM loads the class.

Apply this configuration strictly to the preview project. Keep stable modules on baseline 26 and avoid adding preview flags globally across all tasks.

## 12. Negative Testing to Verify Boundaries

A strong pipeline tests not only that valid commands succeed, but also that invalid commands are rejected.

| Test Case | Command / Condition | Expected Result |
|---|---|---|
| Stable Java 26 | JDK 27 `javac --release 26` | Compiles if source uses only Java 26 APIs or older. |
| Calling a Java 27-only API | JDK 27 `javac --release 26` | Compile error because the API is absent from baseline 26. |
| Java 27 preview missing compile flag | JDK 27 `javac --release 27` | Compile error when source uses preview features. |
| Java 27 preview with proper flags | JDK 27 `javac --enable-preview --release 27` | Compiles successfully. |
| Preview class run without preview flag | JDK 27 `java` | JVM refuses to load preview class. |
| Preview class run on matching runtime | JDK 27 `java --enable-preview` | Runs if classes and dependencies are valid. |
| Java 27 preview on JDK 26 | JDK 26 runtime | `UnsupportedClassVersionError`. |
| Java 26 preview on JDK 27 | JDK 27 runtime | Preview release mismatch; source must be recompiled for JDK 27 preview. |
| Stable Java 26 on JDK 27 | JDK 27 runtime | Runs if no out-of-baseline APIs are required. |
| Stable Java 26 on JDK 26 | JDK 26 runtime | Runs if dependencies are also compatible. |

### 12.1. Common Errors

**`error: preview features are not enabled`**

Source code uses preview features while the compiler lacks `--enable-preview`. Verify the release and compiler before adding the flag.

**`--enable-preview must be used with either -source or --release`**

A matching source/release must be specified. On JDK 27, use `--enable-preview --release 27`.

**`invalid source release: 27` or unsupported release**

The active compiler is not JDK 27, or that release is unsupported by the compiler. Check `javac` path and toolchain configuration.

**`class file has wrong version` / `UnsupportedClassVersionError`**

The runtime is too old for the class-file major version, or a preview class is running on the wrong release. Inspect with `javap -verbose` and select the proper runtime.

**`NoSuchMethodError` or `NoClassDefFoundError` on Java 26**

Code may have been compiled against JDK 27 APIs without `--release 26`, or a dependency requires a newer API than the runtime provides. Recompile with the proper release and inspect dependencies.

**Test compilation passes but test runtime fails**

The build enabled preview only for compilation. Add `--enable-preview` to the preview module's test JVM/`JavaExec` task.

**Stable JAR works on developer machine but fails in production**

The developer machine may run JDK 27 while production runs JDK 26; the compiler did not lock the API baseline or the JAR accidentally bundled preview classes. Verify release flags, dependencies, and artifact contents.

## 13. CI/CD Checklist

- [ ] Specify the JDK compiler and runtime for each source set.
- [ ] Stable Java 26 uses `--release 26`.
- [ ] Java 27 preview uses the JDK 27 compiler with `--enable-preview --release 27`.
- [ ] Java 27 preview runtime also uses JDK 27 with `--enable-preview`.
- [ ] Java 26 preview (if still tested) uses JDK 26 separately with `--release 26`.
- [ ] Separate output directories and artifacts between stable and preview.
- [ ] Never bundle preview classes into a stable production JAR.
- [ ] Never use `--source`/`--target` instead of `--release` when API locking is required.
- [ ] Check `java -version` and `javac -version` from the actual toolchain.
- [ ] Verify class-file major/minor versions using `javap -verbose`.
- [ ] Test negative cases for preview flags and mismatched runtime releases.
- [ ] Verify dependencies, annotation processors, and plugins support the target runtime.
- [ ] Recompile preview sources against the new release whenever a JEP is re-previewed.
- [ ] Do not enable preview globally on stable modules.
- [ ] Archive build logs recording compiler version, release flags, and runtime version.

## 14. Practice Exercises

1. Create a stable Java 26 project and add the `UUID.ofEpochMillis()` example.
2. Compile with JDK 26 using `--release 26`, then run on JDK 26.
3. Use the JDK 27 compiler to compile the same source with `--release 26`.
4. Run the stable class compiled by JDK 27 on JDK 26.
5. Use `javap -verbose` to verify class-file major version 70 and minor version 0.
6. Create a Java 27 preview project using JEP 532 primitive patterns.
7. Compile with JDK 27 using `--enable-preview --release 27`.
8. Run on JDK 27 with `--enable-preview`.
9. Try running the preview class without the preview flag; record the error.
10. Try running the preview class on JDK 26; explain the version error.
11. Use `javap -verbose` to verify class-file major version 71 and minor version 65535.
12. Create a source calling a Java 27 API and attempt to compile with `--release 26`; explain why the compiler must reject it.
13. Create a separate Java 26 preview source and compile with JDK 26; compare it with the Java 27 preview source.
14. Configure two Maven modules or Gradle subprojects with independent toolchains and runtime flags.
15. Create separate stable and preview CI jobs; ensure preview artifacts are not published alongside stable artifacts.

Result tracking table:

| Artifact | Compiler | Compile flags | Runtime | Runtime flags | Result |
|---|---|---|---|---|---|
| Java 26 stable | JDK 26 | `--release 26` | JDK 26 | None | |
| Java 26 stable | JDK 27 | `--release 26` | JDK 26 | None | |
| Java 26 stable | JDK 27 | `--release 26` | JDK 27 | None | |
| Java 27 preview | JDK 27 | `--enable-preview --release 27` | JDK 27 | `--enable-preview` | |
| Java 27 preview | JDK 27 | `--enable-preview --release 27` | JDK 27 | None | Must be rejected |
| Java 27 preview | JDK 27 | `--enable-preview --release 27` | JDK 26 | `--enable-preview` | Must be rejected |

## 15. Configuration Selection Rules

| Goal | Recommended Configuration |
|---|---|
| Production library/application supporting Java 26 | `javac --release 26`, preview disabled. |
| Running Java 26 source on JDK 27 | JDK 27 `javac` + `--release 26`; Java 26 or newer runtime. |
| Testing Java 26 JEP 530 preview | JDK 26 compiler and runtime; enable preview on both. |
| Testing Java 27 JEP 532 preview | JDK 27 compiler and runtime; enable preview on both. |
| Using an incubator module | Match module name, module path, and `--add-modules` for the target JDK; keep separate from stable artifacts. |
| Upgrading preview to the next release | Read the new JEP, update source if needed, recompile with the new JDK, and run updated tests. |

Preview features are tools for experimentation and design feedback. When a production application needs long-term stability, prefer finalized APIs and language features. Whenever testing previews, isolate modules and artifacts, pin the matching toolchain/runtime release, and maintain a migration or removal plan in case the feature changes.

## Official References

- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [Java Language Changes Summary — Java SE 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-summary.html)
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [Primitive Types in Patterns, instanceof, and switch — JEP 530 / Java SE 26](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
- [Primitive Types in Patterns, instanceof, and switch — JEP 532 / Java SE 27](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html)
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [UUID API — Java SE 26, UUID.ofEpochMillis (Since 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/UUID.html)
- [JVM Specification — Java SE 27, Preview class-file restrictions and version numbers](https://download.java.net/java/early_access/jdk27/docs/specs/jvms/jvms-1.html)
- [JEP 12: Preview Language and VM Features](https://openjdk.org/jeps/12)
