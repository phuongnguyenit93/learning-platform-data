# Distinguishing Compiler Version, `--release` Level, and JVM Runtime Behavior

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Clearly understand three versions that can differ in a Java project: the `javac` compiler version, the target platform version selected during compilation via `--release`, and the JVM version actually running the program. Learn how to pick the right compatibility level, inspect class files, check APIs by version, and test runtime behavior of Java 18 changes on modern JDKs.

## 1. Three Different Questions Commonly Collapsed Into One

A project can be compiled by JDK 27, target Java 18 APIs and class files, and then run on a Java 25 JVM. This can be a completely valid intentional setup.

Separate three questions:

1. **Which compiler compiled the code?** Answer with `javac --version`, executable path, vendor, and build.
2. **Against which Java platform was the code compiled?** Answer with `javac --release N` and class file/API checks.
3. **Which JVM actually executes the program?** Answer with `java --version`, `java.home`, and runtime properties.

Example:

~~~text
JDK used to build:        27
javac:                    27.0.x
--release:                18
Class file major version: 62
JVM running the app:      25.0.x
~~~

Proper interpretation:

- The compiler is javac 27.
- Source code is checked against Java 18 language rules, references Java 18 platform APIs, and produces Java 18-compatible class files.
- The program is executed by JVM 25; runtime behavior is JDK 25's behavior, not an emulated Java 18 JVM.

**`--release 18` does not install Java 18, does not change `java -version`, does not select the running JVM, and does not emulate all Java 18 runtime behavior.**

This is especially important when studying Java 18 changes:

| Topic | Deciding component |
|---|---|
| Syntax and compilation rules | Compiler together with source/release level |
| Whether an API may be referenced at compile time | Platform APIs selected via `--release` |
| Class file format version | Compiler target/release level |
| UTF-8 default charset (JEP 400) | Executing JVM/runtime |
| Simple Web Server (JEP 408) | JDK distribution providing and running `jwebserver` |
| `{@snippet}` in Javadoc (JEP 413) | JDK distribution providing and running `javadoc`/standard doclet |
| Resolver SPI (JEP 418) | API present in compile platform and resolver initialized in runtime JVM |
| Core reflection using MethodHandle (JEP 416) | Runtime JDK's reflection implementation; public API remains per specification |

## 2. Compiler and Runtime Versions Can Differ

### 2.1. `javac --version` Is Not `java --version`

`javac` is the compiler, while `java` is the launcher that starts the JVM. The two commands can come from different JDKs if `PATH`, `JAVA_HOME`, IDE settings, or build tools are out of sync.

~~~shell
javac --version
java --version
~~~

Example:

~~~text
javac 27.0.x
openjdk 25.0.x 2026-...
OpenJDK Runtime Environment ...
OpenJDK 64-Bit Server VM ...
~~~

This output can mean the compiler is JDK 27 while the default runtime is JDK 25. It is not automatically an error. Determine whether the project intentionally uses different toolchains or accidentally picks executables from two installations.

To see the actual runtime used by the JVM:

~~~shell
java -XshowSettings:properties -version
~~~

Key properties:

| Property | Meaning |
|---|---|
| `java.version` | Java runtime version |
| `java.runtime.version` | Full runtime version, usually including patch/build |
| `java.vendor` | Runtime vendor |
| `java.home` | Runtime home of the running JVM |
| `os.arch` | Architecture reported by the runtime |

You can print these values right inside a program:

~~~java
public class RuntimeIdentity {
    public static void main(String[] args) {
        System.out.println("java.version = "
                + System.getProperty("java.version"));
        System.out.println("java.runtime.version = "
                + System.getProperty("java.runtime.version"));
        System.out.println("java.vendor = "
                + System.getProperty("java.vendor"));
        System.out.println("java.home = "
                + System.getProperty("java.home"));
    }
}
~~~

This code tells you **which JVM ran the class**. It does not tell you which compiler produced the class file; to know that, inspect build logs, `javac` version, and bytecode output.

### 2.2. Why Not Look Only at the Major Version Number?

A newer compiler can produce class files for an older release. Conversely, an older compiler cannot automatically understand newer syntax or APIs just because another machine's runtime was upgraded.

| Compiler | Compilation level | Runtime | Possible outcome |
|---|---|---|---|
| JDK 27 | Default Java 27 | JDK 27 | Compiles and runs on the current platform |
| JDK 27 | `--release 18` | JDK 25 | Runs if code/dependencies do not require a runtime newer than Java 25 and satisfy other constraints |
| JDK 27 | `--release 18` | JDK 18 | Class file/API target Java 18; runtime 18 can run it, but should not be used as a regularly patched daily environment since line 18 is end-of-support |
| JDK 25 | `--release 18` | JDK 25 | Suitable model for building and running apps targeting Java 18 APIs on a modern LTS runtime |
| JDK 25 | Default Java 25 | JDK 18 | Cannot run if class files have a major version newer than JVM 18 supports |

When upgrading, record **compiler version**, **release target**, and **runtime version** separately in CI logs. Simply writing "project uses Java 18" leaves reviewers unsure whether you mean compiler, API baseline, class files, or runtime.

## 3. Distinguishing `--source`, `--target`, and `--release`

This is the most important part of compatibility configuration.

### 3.1. `--source`: Accepted Language Rules

`--source N` tells the compiler to parse and check source code according to the language rules of release N. It controls syntax and source-level language semantics.

For example, a modern compiler can accept Java 18 source:

~~~shell
javac --source 18 Example.java
~~~

This option **does not automatically restrict library APIs** visible to the compiler. If the compiler runs on JDK 27, by default it can still see JDK 27 APIs.

### 3.2. `--target`: Generated Class File Format

`--target N` tells the compiler to emit class files compatible with release N:

~~~shell
javac --target 18 Example.java
~~~

It does not automatically pick the Java 18 API set. A class file can carry version 18 while still referencing a method introduced only in Java 21 or 27 if the compiler compiled against the newer JDK's APIs.

When using `--source` and `--target` for release 9 or later, `javac` documentation requires supplying appropriate platform classes via `--system`. Otherwise, the compiler can compile against the installed JDK's APIs and produce class files that fail on the target platform.

### 3.3. `--release`: Selecting Source, Class File, and Platform APIs Together

`--release N` is the recommended way to compile for a specific Java release:

~~~shell
javac --release 18 Example.java
~~~

Per the `javac` tool specification, the compiler:

- Applies Java language rules of the specified release.
- Generates class files targeting that release.
- Compiles against the exported Java SE and JDK APIs of that release.

Thus, `--release` solves the problem that combining `--source` and `--target` alone does not: **preventing code from accidentally referencing APIs newer than the target release**.

| Option | Controls source language | Controls class file | Constrains platform APIs by release |
|---|---:|---:|---:|
| `--source N` | Yes | No | No, if used standalone |
| `--target N` | No | Yes | No |
| `--source N --target N` | Yes | Yes | Not automatically; must supply matching platform classes |
| `--release N` | Yes | Yes | Yes, per release N APIs |

Do not combine `--release` with `--source`/`-source` or `--target`/`-target` in the same `javac` invocation.

### 3.4. Example of a Misconfiguration That Slips Past Compilation

Suppose you compile with JDK 27, yet the application must run on Java 18. The method `List.getFirst()` only exists starting in Java 21:

~~~java
import java.util.List;

public class UsesJava21Api {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình");
        System.out.println(names.getFirst());
    }
}
~~~

If you only use source/target 18 on a newer compiler:

~~~shell
javac --source 18 --target 18 UsesJava21Api.java
~~~

The compiler may accept it because `List.getFirst()` is present in the JDK 27 the compiler uses. The generated class file still targets version 18. If run on Java 18, the JVM can load the class file, yet when linking/invoking the method absent from Java 18's `List`, it will throw `NoSuchMethodError`.

If you use the proper release level:

~~~shell
javac --release 18 UsesJava21Api.java
~~~

The compiler rejects it because `List.getFirst()` does not belong to the Java 18 platform. The bug is caught early, right during the build step.

**Conclusion:** An older class file target does not mean older API compatibility. Use `--release` to constrain source, bytecode, and platform APIs together.

## 4. Proving an API Was Introduced in Java 18

`java.net.spi.InetAddressResolverProvider` was added in Java 18 via JEP 418. Minimal example:

~~~java
import java.net.spi.InetAddressResolverProvider;

public class ResolverApiSince18 {
    public static void main(String[] args) {
        System.out.println(
                InetAddressResolverProvider.class.getName());
    }
}
~~~

On a modern JDK, try two compilation levels:

~~~shell
javac --release 17 ResolverApiSince18.java
javac --release 18 ResolverApiSince18.java
~~~

Expected results:

| Command | Result | Explanation |
|---|---|---|
| `javac --release 17` | Compile fails | The API did not exist in Java 17 |
| `javac --release 18` | Compile succeeds | The API exists in Java 18 and the compiler supports release 18 |

When compiled with `--release 18`, the class file targets major version 62. A Java 17 JVM supports at most major 61, so running it on Java 17 will be rejected with `UnsupportedClassVersionError` before any logic executes.

On Java 21/25/27 JVMs, class file version 62 is supported. However, if the application has dependencies or configurations requiring newer runtime features, class file acceptance alone does not guarantee the entire application will succeed.

### 4.1. Inspecting Class Files With `javap`

After compiling successfully:

~~~shell
javap -verbose ResolverApiSince18
~~~

Look for the line:

~~~text
major version: 62
~~~

Common reference table:

| Java release | Class file major version |
|---|---:|
| Java 17 | 61 |
| Java 18 | 62 |
| Java 21 | 65 |
| Java 25 | 69 |
| Java 27 | 71 |

The class file version is part of the bytecode format specified by the JVMS. A JVM can reject class files with a major version higher than it supports. Conversely, older class files can normally be accepted by newer JVMs, though that does not guarantee referenced APIs still exist or that every runtime behavior is unchanged.

## 5. Class File Compatibility Does Not Mean Full Runtime Compatibility

There are at least three compatibility layers to check:

### 5.1. Bytecode Format Compatibility

The JVM must understand the class file's major/minor version. For example:

- Java 18 produces class file major 62.
- Java 17 does not support major 62.
- Java 21 and later support major 62.

If a class file is too new, an error typically happens immediately during class loading:

~~~text
UnsupportedClassVersionError
~~~

This is a **class file version** issue, not yet an API or application-logic bug.

### 5.2. API Compatibility at Linkage Time

A class file can carry a version supported by the JVM while still referencing a method or class missing on that runtime.

Example with `List.getFirst()`:

- A target-18 class file can be generated when a newer compiler sees Java 21 APIs.
- JVM 18 accepts class file major 62.
- When the call to `List.getFirst()` is linked/executed, runtime 18 lacks that method.
- The program fails with `NoSuchMethodError`.

Similarly, referencing a missing API class can cause `NoClassDefFoundError`. That is why constraining APIs with `--release` matters more than merely lowering the class file target.

### 5.3. Runtime Behavior

Even when both bytecode and APIs are compatible, behavior is still determined by the executing runtime, JVM options, OS, and environment.

Several Java 18 changes illustrate this clearly:

| Change | Does compiler/release decide? | Does runtime/tool decide? |
|---|---|---|
| JEP 400 — default charset | No; `--release 18` does not change JVM charset | Yes; `Charset.defaultCharset()` and runtime config decide |
| JEP 408 — Simple Web Server | No; compiler release does not pick the tool | Yes; which JDK runs `jwebserver` and which modules are present |
| JEP 413 — Javadoc snippets | No; compile release does not pick the doclet | Yes; the `javadoc`/standard doclet version processing comments |
| JEP 418 — resolver SPI | Yes; whether the API exists in the release's platform APIs | Yes; which provider is registered, selected, and used in the JVM |
| JEP 416 — core reflection | Introduces no new source API | Yes; the runtime JDK determines internal core reflection implementation |

Therefore, `javac --release 18` does not mean "every program behavior will match Java 18 identically." It creates only a **compile-time compatibility boundary** per the option's documented contract.

## 6. Example: Same Bytecode, Default Charset Depends on Runtime JVM

JEP 400 sets the default charset to UTF-8 in default configurations starting in Java 18. This is runtime behavior. It can be shown with a class that calls no new APIs:

~~~java
import java.nio.charset.Charset;
import java.util.Arrays;

public class RuntimeCharset {
    public static void main(String[] args) {
        System.out.println(Charset.defaultCharset());
        System.out.println(Arrays.toString("é".getBytes()));
    }
}
~~~

Compile with a modern compiler targeting Java 17 APIs:

~~~shell
javac -encoding UTF-8 --release 17 RuntimeCharset.java
~~~

Then run the class file on two different JVMs:

~~~shell
/path/to/jdk-17/bin/java RuntimeCharset
/path/to/jdk-25/bin/java RuntimeCharset
~~~

In a typical Java 17 configuration, the default charset depends on the environment. On JDK 18 and later, the default charset is normally UTF-8 unless a supported compatibility configuration is set. Thus, the exact same class file can print different charset values when run on different runtimes.

The test uses `Arrays.toString` to observe bytes, avoiding dependence on how a terminal renders accented characters. The specific Java 17 output depends on OS/locale; do not assume every Java 17 machine uses Windows-1252 or another fixed charset.

**What this proves:** `--release 17` does not emulate Java 17's default charset behavior. The running JVM decides.

## 7. Runtime Version Determines the JDK's Reflection Implementation

JEP 416 reimplemented core reflection on top of method handles in JDK 18. However:

- `Method` and `Method.invoke` existed before Java 18.
- `MethodHandle` existed since Java 7.
- `Method.invoke`'s public contract still returns `Object` and wraps target exceptions in `InvocationTargetException`.
- The JDK using `MethodHandle` internally is a runtime implementation detail.

If you build on JDK 27 with `--release 18`, the class file can still call `Method.invoke` per contract. When running on JDK 25, the core reflection implementation is JDK 25's. The compiler cannot force the runtime back to Java 18 internals.

Do not use the historical flag `-Djdk.reflect.useDirectMethodHandle=false` to ask a modern JDK to run the old reflection implementation: starting in JDK 22, the old implementation was removed and that flag has no effect. When debugging, focus on the public contract, module access rights, and the actual runtime.

## 8. Preview Features Are a Special Case, Not a Compatibility Baseline

Preview features follow a different lifecycle than stable APIs:

- Must be explicitly enabled at both compile time and runtime.
- Tied to a specific release.
- May change, become finalized, or be removed.
- Class files depending on one release's preview are not a general compatibility artifact for newer JDKs.

For example, on JDK 27, if genuinely studying a preview feature of Java 27 itself:

~~~shell
javac --enable-preview --release 27 PreviewExample.java
java --enable-preview PreviewExample
~~~

Both compiler and runtime must support preview for the exact same release. Do not take a Java 21 preview class file and expect it to run on a Java 25 JVM simply because the runtime is newer. The JVMS specifies that class files with minor version `65535` depending on preview are bound to their corresponding release.

For this module, prioritize Java 18 changes that were released stably and still apply. Do not treat historical preview/incubator examples from an old release as required foundational knowledge for modern JDKs.

## 9. Choosing the Right Compilation Level in Maven and Gradle

### 9.1. Maven Compiler Plugin

When a project requires a Java 18 API baseline while building with a newer JDK, configure `release`:

~~~xml
<properties>
    <maven.compiler.release>18</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

`maven.compiler.release` instructs the Maven Compiler Plugin to pass the corresponding release level to the compiler. Use a plugin version supporting your current JDK/compiler and check build logs to confirm the actual compiler used. If using Maven Toolchains, the toolchain can pick a compiler JDK different from the JVM running Maven.

Check with:

~~~shell
mvn -version
mvn -X compile
~~~

Debug output helps identify the compiler, toolchain, and passed arguments. You do not need `maven.compiler.source` and `maven.compiler.target` separately when the goal is constraining platform APIs; prefer `maven.compiler.release`.

### 9.2. Gradle Java Toolchain and `release`

Groovy DSL example using JDK 25 as the toolchain with a Java 18 API baseline:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 18
}
~~~

The two settings serve different roles:

- `toolchain.languageVersion` selects the compiler/toolchain JDK.
- `options.release` selects the target platform the compiler must obey.

Verify your Gradle version supports the chosen JDK toolchain and inspect:

~~~shell
./gradlew --version
./gradlew compileJava --info
~~~

Do not set only `sourceCompatibility`/`targetCompatibility` and assume APIs are constrained to that release. Use `options.release` when you need to guarantee code does not call APIs newer than your baseline.

### 9.3. Build JVM vs. Application Runtime JVM

Maven or Gradle can run on one JDK, use another toolchain to compile, and deploy the application on a third JDK. These are distinct roles:

~~~text
JDK running Maven/Gradle
        |
        v
Toolchain javac 27
        |
        | --release 18
        v
Class file major 62 + API baseline 18
        |
        v
Application run by JVM 25
        |
        v
Runtime behavior of JDK 25
~~~

This configuration is valid if dependencies, plugins, bytecode, and runtime are all compatible. If the build tool runs on JDK 17 while the compiler toolchain is JDK 27, that can also be valid; verify build tool and plugin requirements.

## 10. Testing the Compile/Runtime Matrix

A project targeting Java 18 while deploying across multiple runtimes should check at least two dimensions:

| Dimension | What to check | How to execute |
|---|---|---|
| Compile baseline | Does not reference APIs newer than Java 18 | `javac --release 18` |
| Class file | Bytecode at level 18 | `javap -verbose`, major version 62 |
| Primary modern runtime | Runs cleanly on the project's LTS | Smoke/integration tests on JDK 21/25 |
| New feature runtime | Catch changes early | Optional job on a feature-release JDK if needed |
| JDK tools | Javadoc and Simple Web Server from the expected JDK | `javadoc --version`, `jwebserver --version` |
| Runtime behavior | Charset, resolver, reflection on the actual JVM | Test on the exact target runtime and configuration |

Sample matrix:

~~~text
Compiler: JDK 27
Compile API/source/class target: --release 18
Primary runtime: JDK 25 LTS
Additional runtime: JDK 21 LTS (if project still supports it)
Optional early compatibility: JDK 27
Javadoc tool: record version separately
jwebserver tool: record version separately
Preview features: not used in baseline
~~~

You do not necessarily have to run every test on every major JDK if costs are high. However, you must run tests at least on the primary production runtime and keep compatibility tests for platforms you commit to supporting. If code uses a Java 18 API such as the resolver SPI, do not claim support for a Java 17 runtime.

## 11. Common Errors and How to Classify Them

| Error | Phase | Common cause | Resolution |
|---|---|---|---|
| Compiler reports `cannot find symbol` for a Java 18 API under `--release 17` | Compile time | API did not exist in release 17 | Use a Java 18+ baseline if the project requires that API |
| `UnsupportedClassVersionError` | Class loading | Class file is newer than the JVM supports | Pick a newer runtime or compile to a lower target with `--release` |
| `NoSuchMethodError` | Linkage/runtime | Bytecode references a method absent in runtime | Check API baseline; replace source/target with `--release` |
| `NoClassDefFoundError` | Loading/linkage | Class missing from runtime/module path/classpath | Check API availability, modules, and dependencies |
| Code compiles, yet charset differs at runtime | Runtime | Different JVM runtime, JEP 400, or charset config | Check `Charset.defaultCharset()` and use explicit charsets at data boundaries |
| Snippets do not render as expected | Javadoc tool | `javadoc` is too old or using a different doclet | Check JDK/tool version and standard doclet |
| `jwebserver` not found | Tool/runtime image | Wrong JDK invoked or image lacks `jdk.httpserver` | Check tool path, module, and full JDK |
| Internal reflection behavior differs after upgrade | Runtime | Core reflection implementation varies by JDK | Rely on `java.lang.reflect` contract, not implementation details |
| Preview class does not run on another JDK | Class loading | Preview class file is tied to the release it was compiled for | Use stable APIs or compile/run preview on the exact same release |

Classify an error before fixing it. Do not fix an API error merely by lowering the class file target; nor switch JVM runtimes before identifying which API or behavior the application actually requires.

## 12. Diagnostic Workflow for a Misbehaving "Java 18" Project

When an application fails on dev or production machines, collect the following in order:

1. `javac --version` and actual compiler path.
2. Full build command, especially `--release`, `--source`, `--target`, and `--enable-preview`.
3. `javap -verbose` on the failing class to check major/minor version.
4. `java --version` and `java.home` of the running process.
5. Which release introduced the failing API/method/class; cross-check the baseline Javadoc.
6. Classpath/module path and dependency versions.
7. If the failure involves runtime behavior, inspect vendor, patch, JVM options, OS/locale, and configuration.

Example of a well-grounded conclusion:

> "The code was compiled by javac 27 with `--source 18 --target 18`, giving the class file major version 62. However, the source references `List.getFirst()`, an API from Java 21. JVM 18 accepts major 62 yet lacks that method, causing `NoSuchMethodError`. Switch to `--release 18` and replace the call with an API from the baseline."

This conclusion pinpoints **compiler**, **target**, **API**, and **runtime**, instead of vaguely saying "Java 18 is incompatible."

## 13. Practice Exercises

### Exercise 1 — Identify Three Versions

On a machine with a modern JDK, run `javac --version`, `java --version`, and `RuntimeIdentity`. Record compiler version, runtime version, vendor, and `java.home`.

**Passing criteria:** Distinguish compiler from runtime; explain why the two versions can differ.

### Exercise 2 — Compare `--source`/`--target` With `--release`

Using `UsesJava21Api.java` from Section 3.4, compile with a newer compiler using:

~~~shell
javac --source 18 --target 18 UsesJava21Api.java
javac --release 18 UsesJava21Api.java
~~~

Record which command compiles and which rejects the newer API.

**Passing criteria:** Explain why an older class file target does not automatically restrict APIs; understand the role of `--release`.

### Exercise 3 — Read the Class File Version

Compile `ResolverApiSince18.java` with `--release 18`. Use `javap -verbose` to confirm major version 62. Try compiling with `--release 17`.

**Passing criteria:** Distinguish a compile-time API error from a class file version error when running on an older JVM.

### Exercise 4 — Prove the Runtime Decides Default Charset

Compile `RuntimeCharset.java` with `--release 17`. Run the same class file on a pre-Java 18 runtime if an appropriate test environment is available, and on a supported Java 18+ runtime.

**Passing criteria:** Explain why byte output can vary across JVMs even though the class file did not change; do not infer every API's charset from a single test.

### Exercise 5 — Check Build Tools

Configure Maven or Gradle to use a modern JDK toolchain while setting release baseline 18. Record compiler version, release parameter, test runtime version, and the JDK of `javadoc`/`jwebserver`.

**Passing criteria:** Do not confuse toolchain with target; know how to check the version of each tool and JVM runtime separately.

## 14. Official Documentation

1. [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): describes `--release`, `--source`, `--target`, `--system`, and `--enable-preview`.
2. [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): runtime launcher and execution options.
3. [The Java Virtual Machine Specification — Java SE 27, Chapter 1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html): relationship between Java SE releases and class file versions.
4. [The Java Virtual Machine Specification — Java SE 27, Chapter 4](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html): class file format, major/minor versions, and JVM acceptance rules.
5. [Java SE 27 ClassFile API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/ClassFile.html): class file version constants, including `JAVA_18_VERSION` and `PREVIEW_MINOR_VERSION`.
6. [JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247): design background of the `--release` option.
7. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): example of runtime behavior changed starting in Java 18.
8. [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): JDK tool with its own version.
9. [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): standard doclet and Javadoc.
10. [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): API introduced in Java 18.
11. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): reflection implementation change, not a source/target level change.
12. [Preview Features — JDK 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): compile/run conditions and preview lifecycle.

**Learning outcome to achieve:** Whenever a project says "Java 18," ask whether it means compiler, API baseline, class file, or runtime. Use `--release 18` to constrain source, bytecode, and platform APIs; use a modern supported JVM to execute and test runtime behavior. Record compiler, toolchain, and runtime versions separately so builds are reproducible and compatibility errors can be classified accurately.
