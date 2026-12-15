# Distinguishing Compilability from Minimum Runtime Version in Java

## 1. Goal and questions to answer

A Java program **compiling successfully** does not mean it will run on every Java version. During compatibility testing, you must distinguish:

1. **Build JDK:** the actual version of `javac`, for example JDK 24.
2. **Target language, API, and class-file level:** configuration `javac --release 17`.
3. **Minimum runtime the product commits to support:** for example JVM Java 17, which must be tested on a real Java 17.
4. **Actual deployment runtime:** `java` from PATH, a service/container image, or a custom runtime packaged by `jlink/jpackage`.

The first three concepts are often conflated into a single sentence: “the application uses Java 17”. In reality, the same source code can build on JDK 24, emit Java 17 class files, yet still have a dependency or API call requiring Java 21. When run on Java 17, the program will fail even though compilation previously passed.

**Core principle:** use `--release` to control language, bytecode, and JDK APIs at compile time; then **run the actual artifact on the lowest runtime** to confirm the compatibility level the product advertises. The two steps complement each other; neither replaces the other.

This content uses **official features still supported in modern Java**, prioritizing Java 17+. Java 14 is only the curriculum context; this lesson does not use incubator APIs or legacy compiler tricks to solve modern compatibility.

## 2. Four layers of the compatibility contract

| Layer | Example | Meaning |
| --- | --- | --- |
| **Compiler/build JDK** | JDK 24, `javac -version` | Tool that generates bytecode and checks source code |
| **Compile target** | `--release 17` | Restricts syntax, JDK APIs, and class format to Java 17 |
| **Minimum runtime** | Java 17 | Lowest JVM that **must run properly** as committed |
| **Deployed runtime** | Java 17/21/24 or runtime inside app image | Environment that actually loads classes and calls libraries |

A team can use JDK 24 to build while setting `--release 17` and still support Java 17. Conversely, software packaged with JDK 24 **without specifying `--release`** normally generates JDK 24 default bytecode, so Java 17 cannot run it.

“Minimum runtime” also means **the level supported by the developers**, not necessarily the oldest version on which the program happens to start. An organization may intentionally support only Java 21+ due to security, patch, or operational policy, even if a given class runs on Java 17.

### Three things successful compilation does not guarantee

- Does not prove every **dependency** also has valid class-file major versions on the older JVM.
- Does not prove **APIs loaded at runtime** (reflection, `ServiceLoader`, plugins, JNI) exist on the older JVM.
- Does not prove OS/container environment, module path, TLS, file permissions, and business paths run correctly.

Therefore, **compile checks**, **artifact inspection**, and **runtime tests** must be separated into distinct steps.

## 3. Class file major version: the JVM format boundary

`javac` produces `.class` files. Each file carries `major_version`, indicating the class-file format version.

| Java | Major version |
| --- | ---: |
| Java 11 | 55 |
| Java 14 | 58 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 22 | 66 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |

According to the Java Virtual Machine Specification, JVM Java 17 accepts regular class files up to major **61**; JVM Java 21 up to **65**; JVM Java 24 up to **68**.

A major 68 class file cannot be loaded on Java 17, regardless of whether the source only uses a few simple operations. That case typically results in **`UnsupportedClassVersionError`**.

### How to inspect major version

~~~bash
javap -verbose -classpath out17 CompatibilityDemo
~~~

In the output you can find:

~~~text
major version: 61
~~~

This is the verified output of the `--release 17` compiled example in Section 5.

If an application contains many classes, inspect **all classes that may be loaded**, not only the main class. A JAR built from multiple modules or a fat JAR can mix class files from multiple Java versions.

To list contents:

~~~bash
jar --list --file application.jar
~~~

This is an illustrative command; `application.jar` must be an actually built file. For a class inside a JAR:

~~~bash
javap -verbose -classpath application.jar com.example.Main
~~~

Replace the class name with the real fully qualified name in the artifact. `javap` checks class format and bytecode; **it does not automatically prove API or runtime behavior compatibility**.

### Why is class major 61 not enough?

A major 61 class can contain a call to a method that only appeared in Java 21, if compiled on JDK 24 with the wrong configuration. JVM 17 loads the class format successfully, but **cannot find the method during resolution**. In that case the typical error is `NoSuchMethodError`, not `UnsupportedClassVersionError`.

In short: major version is the **first gate**, not a minimum-runtime certificate.

## 4. Use javac --release instead of only -source/-target

Recommended command for Java code that must run on Java 17+:

~~~bash
javac --release 17 -encoding UTF-8 -d out17 CompatibilityDemo.java
~~~

`--release 17` controls three aspects:

1. **Language level:** only syntax features available in Java 17.
2. **Target class file:** emits format suitable for Java 17, typically major 61.
3. **Platform API:** checks direct calls against the **public, supported Java SE/JDK APIs for Java 17**, not implicitly allowing newer APIs from the build JDK.

Specifically, point (3) separates `--release` from:

~~~bash
javac -source 17 -target 17 -d outLoose NewApiPitfall.java
~~~

`-source 17` mainly constrains language; `-target 17` mainly constrains class format. On a newer JDK, they can still use **platform APIs of the newer JDK** when system modules are not configured properly. This is a pitfall tested with a Java 21 API program in Section 6.

### Things to note about --release

- `--release` does not install JRE 17, select the user's JVM, or create a Java 17 runtime.
- Do not combine `--release 17` with `-source 17` or `-target 17` in the same command.
- `javac` versions only support a certain set of earlier releases; run `javac --help` to see the list supported on the active JDK.
- `--release` restricts access to internal APIs not exported in the target release; do not try to disable checks with `--add-exports`.
- `--release` **does not recompile third-party libraries** and does not guarantee those libraries are Java 17 compatible.
- `--release` does not detect all reflection, dynamic loading, JNI, or semantics/behavior changes across runtimes.

If you want to use a feature from Java 21, you must **raise the minimum runtime to Java 21** or design a separate optional implementation, rather than bypassing the compiler and still advertising Java 17 support.

## 5. Complete example: build on JDK 24, run with Java 17 and 21

Create **`CompatibilityDemo.java`**:

~~~java
import java.util.List;

public class CompatibilityDemo {
    record Line(String sku, long unitCents, int quantity) {}

    public static void main(String[] args) {
        List<Line> lines = List.of(
            new Line("A", 1250, 2),
            new Line("B", 350, 3)
        );

        long sum = 0;
        for (Line line : lines) {
            sum = Math.addExact(
                sum,
                Math.multiplyExact(
                    line.unitCents(), (long) line.quantity()
                )
            );
        }

        System.out.println("total-cents=" + sum);
        System.out.println("record-type=" + Line.class.isRecord());
        System.out.println("runtime-at-least-17=" +
            (Runtime.version().feature() >= 17));
    }
}
~~~

This is a **standalone Java 17+ program**. Records, `List.of`, `Math.addExact`, and `Class.isRecord()` are all APIs/features already present in Java 17.

Commands:

~~~bash
javac --release 17 -encoding UTF-8 -d out17 CompatibilityDemo.java
javap -verbose -classpath out17 CompatibilityDemo
java -cp out17 CompatibilityDemo
~~~

**`javap` printed**:

~~~text
major version: 61
~~~

**Actual stdout verified on Java 17 and Java 21**, after compiling with JDK 24:

~~~text
total-cents=3550
record-type=true
runtime-at-least-17=true
~~~

Explanation:

- Total = `1250 × 2 + 350 × 3 = 3550` cents.
- `Line` is a record; `Line.class.isRecord()` returns `true`.
- `Runtime.version().feature()` returns the feature version of the **running** JVM, not the compiler that produced the class.
- On both Java 17 and Java 21, the condition `>= 17` is true.
- Most importantly: the code **actually ran** on the lowest runtime in the test claim (Java 17).

**A `Runtime.version()` check inside `main` is not a compatibility guarantee.** If the bytecode is too new, an older JVM cannot load the main class, so this check code will never execute.

### How to invoke the right Java on a machine with multiple JDKs

If the build team configured two environment variables `JAVA17_HOME` and `JAVA21_HOME` pointing to the root directories of those JDKs on Windows PowerShell:

~~~powershell
& (Join-Path $env:JAVA17_HOME "bin\java.exe") -cp out17 CompatibilityDemo
& (Join-Path $env:JAVA21_HOME "bin\java.exe") -cp out17 CompatibilityDemo
~~~

These two environment variables **must be configured beforehand**; the example does not assume they exist on every machine. On Linux/macOS, use the path to `bin/java` of the corresponding JDK. Always verify:

~~~bash
java -version
javac -version
~~~

inside the exact shell/container/runner used to build or test. PATH can differ from JAVA_HOME; verify the **actual executable path** when multiple JDKs might be present.

## 6. Tested pitfall: a Java 17 class calling Java 21's List.getFirst()

`java.util.List.getFirst()` was added in **Java 21**. It does not exist in Java 17.

Create **`NewApiPitfall.java`**:

~~~java
import java.util.List;

public class NewApiPitfall {
    public static void main(String[] args) {
        System.out.println(List.of("old", "new").getFirst());
    }
}
~~~

### 6.1. -source/-target is not enough to restrict APIs

Compile with **JDK 24**:

~~~bash
javac -source 17 -target 17 -encoding UTF-8 -d outLoose NewApiPitfall.java
~~~

In testing, the program **compiled cleanly**, with a warning from `javac` that the location of system modules is not set for `-source 17` and `--release 17` is recommended.

Run:

~~~bash
javap -verbose -classpath outLoose NewApiPitfall
~~~

Result:

~~~text
major version: 61
~~~

**Yet on a real Java 17 runtime**, it **cannot run**, failing with:

~~~text
java.lang.NoSuchMethodError: 'java.lang.Object java.util.List.getFirst()'
~~~

The stack trace and signature formatting in the message may vary across JDK vendors; the `NoSuchMethodError` type and the missing-method cause are what matter.

That exact same class file **runs successfully on Java 21**, printing:

~~~text
old
~~~

Why?

1. The call syntax `list.getFirst()` is valid in Java 17 language syntax: it is just a method call.
2. `-target 17` emits class major 61.
3. The JDK 24 compiler sees `List.getFirst()` in the JDK 24 API, so compilation succeeds.
4. Runtime Java 17 understands class major 61, but **has no `getFirst()` method on `List`**.
5. When executing the call, the JVM throws `NoSuchMethodError`.

Thus, **a class-file version equal to Java 17 does not mean a minimum runtime of Java 17**.

### 6.2. --release 17 catches the new API at compile time

Recompile:

~~~bash
javac --release 17 -encoding UTF-8 -d outStrict NewApiPitfall.java
~~~

Experimental result on JDK 24: **compile fail**, because the compiler cannot find `getFirst()` in the Java 17 API set.

~~~text
error: cannot find symbol
  symbol:   method getFirst()
  location: interface java.util.List<String>
~~~

This is an **excerpt of the core information**, not the full output, as source paths and caret positions depend on the environment.

If the contract is Java 17, use an API present in Java 17; for a list guaranteed non-empty:

~~~java
List<String> names = List.of("old", "new");
System.out.println(names.get(0));
~~~

This is an **illustrative code snippet**, not a standalone file. `get(0)` behaves differently when the list is empty, so API choice must match the contract.

### 6.3. Actual test table

| Operation | Compile/class result | Java 17 | Java 21 |
| --- | --- | --- | --- |
| JDK 24 `--release 17`, `CompatibilityDemo` | PASS, major 61 | PASS | PASS |
| JDK 24 `-source 17 -target 17`, `NewApiPitfall` | PASS, major 61 | **NoSuchMethodError** | PASS, prints `old` |
| JDK 24 `--release 17`, `NewApiPitfall` | **Does not compile** | Never reaches run | Never reaches run |
| JDK 24 default compile `CompatibilityDemo` | PASS, major 68 | **UnsupportedClassVersionError** | **UnsupportedClassVersionError** |

The results above were verified with **OpenJDK 24 compiler, Java 17 runtime, and Java 21 runtime**. These are verified experimental findings, not speculation.

## 7. Another pitfall: default compilation on JDK 24 creates class major 68

If `--release` is omitted:

~~~bash
javac -encoding UTF-8 -d out24 CompatibilityDemo.java
~~~

then JDK 24 `javac` defaults to targeting JDK 24, even though the source uses no features newer than Java 17.

Inspect:

~~~bash
javap -verbose -classpath out24 CompatibilityDemo
~~~

Verified:

~~~text
major version: 68
~~~

When run on Java 17, the JVM cannot load class major 68 and throws **`UnsupportedClassVersionError`**. The test message explains that the Java 17 JVM only supports class file versions up to **61.0**, whereas the new class is **68.0**.

Important difference:

| Error | Did the JVM load the class format? | First suggested action |
| --- | --- | --- |
| `UnsupportedClassVersionError` | No, version too new | Fix release/bytecode or choose a newer JVM |
| `NoSuchMethodError` | Possibly yes, but the target method is absent | Inspect actual JDK APIs/dependencies of the runtime |

Both can happen when a program “compiles fine on my machine” yet fails when deployed to another machine.

## 8. Minimum runtime cannot be inferred from major version alone

To declare a minimum runtime, you must inspect:

1. **Class major version** of the app, generated classes, and dependencies.
2. **Java/JDK APIs** used by the code directly or via libraries.
3. **Modules** available in the runtime (such as `java.sql`, `java.net.http`, `jdk.management`).
4. **External libraries**, including dynamically loaded ones.
5. **Reflection**, `Class.forName`, `ServiceLoader`, MethodHandles, and code generation.
6. **Native libraries** and OS/CPU architecture/ABI conditions.
7. **Preview features** and JDK-specific functionality if any.
8. **Runtime behavior**: TLS/security providers, encoding, locale, file system, container limits.
9. **Deployment path**: JAR run with installed Java, container runtime, `jlink` image, or `jpackage` app image.

A practical testing formula is:

~~~text
Compile with --release <baseline>
    + Inspect class files/dependencies
    + Verify required JDK APIs/modules
    + Test on a real <baseline> JVM
    + Test packaged artifact on target OS/container
    = Evidence of <baseline> runtime support
~~~

The above is a **testing workflow**, not an absolute mathematical proof for every application branch. You must choose test scope covering the supported functionality.

### Third-party dependency raising the minimum Java level

A main application at major 61 may reference a library at major 65. When a Java 17 JVM has to load a class from that library, **`UnsupportedClassVersionError`** still occurs.

Or a major 61 library might have been built on a newer JDK while calling a Java 21 API due to misconfigured `-source/-target`. In that case, linkage errors can occur later.

`--release 17` **does not modify third-party JAR bytecode**. When upgrading dependencies, read release notes for minimum Java version and re-run the test matrix.

### What jdeps helps with and what it does not

Example commands:

~~~bash
jdeps --recursive --summary application.jar
jdeps --jdk-internals application.jar
~~~

`jdeps` analyzes **static dependencies**, modules, and JDK internal API access in bytecode. When external JARs reside on the classpath/module path, pass full dependency locations using the options of that JDK's `jdeps`.

It **cannot guarantee finding all** classes loaded via reflection, ServiceLoader, JNI, or plugins. `jdeps` output is diagnostic input, **not a substitute for real runtime testing**.

## 9. Is detecting Java version via Runtime.version() enough?

Java allows:

~~~java
int feature = Runtime.version().feature();
System.out.println(feature);
~~~

This is a **code snippet**. The printed value is the feature version of the running runtime, not the JDK used to compile.

However, if a major 68 main class is handed to JVM 17, the class **cannot be loaded**, so `main` never runs to reach this check. Therefore:

- `Runtime.version()` is useful for displaying or deciding optional behavior **after the app has loaded**.
- Do not use it in place of `--release`.
- Do not use `if (feature >= 21)` and assume code containing Java 21 APIs is automatically safe on JVM 17.
- If a Java 21-only feature is needed, separate a conditionally loaded implementation, control class linkage, and test on both JVM 17 and JVM 21.
- If the application **requires** Java 21, it is simpler to declare minimum Java 21, use `--release 21`, and test on JVM 21.

## 10. Preview features are not a way to downgrade runtime

Some language/JVM features were shipped as previews before becoming final. Previews carry `--enable-preview` rules and **class file minor version 65535** per the JVM Specification.

Do not assume code compiled with preview on a newer JDK will run with an older preview runtime or every newer runtime. If minimum runtime needs high stability:

- Prefer features **already final** at the baseline.
- Do not use incubator/preview APIs just to write new-style code and then advertise older Java support.
- Inspect `major_version` and `minor_version` if an artifact uses preview.
- Test with the **exact required JVM version and preview flag**.
- When building for multiple versions, consider runtime-separated modules or libraries rather than sprinkling preview across the codebase.

For example, `record` became official in Java 16, so it is valid with a Java 17 baseline. It is not a stable feature of Java 14. Conversely, `List.getFirst()` only appeared in Java 21 even though method call syntax has existed for a long time.

## 11. Multi-release JAR: using newer APIs while keeping an older baseline

**Multi-release JAR** is an official mechanism in the JAR File Specification for providing multiple implementations compatible with different Java versions.

Example manifest:

~~~text
Multi-Release: true
~~~

and layout:

~~~text
com/example/Feature.class
META-INF/versions/21/com/example/Feature.class
~~~

Suppose the root class is compiled for Java 17 and the class in `META-INF/versions/21` uses Java 21 APIs:

- JVM Java 17 uses the **root** class version.
- JVM Java 21+ can choose the appropriate versioned class, picking the highest version not exceeding the JVM.
- JAR structure and metadata must be exact; there are consistency constraints on **public/protected API** across variants.
- Each variant must be compiled with the appropriate release and tested on the target JVM.
- Simply placing a class under `META-INF/versions/21` **does not automatically fix** dependencies or baseline compatibility.

This is an **illustrative artifact layout**, not a complete MR-JAR build script. Unless you need to distribute a library supporting multiple Java versions, using a single unified baseline release is usually easier to operate.

With `jdeps` inspecting a multi-release JAR, check the `--multi-release` option of the JDK version in use to analyze the right runtime view.

## 12. Maven: compiler release differs from the JVM running tests

In **`pom.xml`**, you can configure:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

This is a **configuration snippet**, requiring an appropriate version of Maven Compiler Plugin.

It defines the compile target, **not that `mvn test` is definitely running on Java 17**.

A Maven workflow:

1. Check `mvn -version` and the JDK Maven actually uses.
2. Set compiler release 17.
3. Choose dependency versions that still support Java 17.
4. Run unit/integration tests in a CI job using a **real JVM 17**.
5. Also run jobs on Java 21 and other committed supported Java versions.
6. Test the final JAR/container/app image, not only `target/classes`.

Maven Toolchains can help pin the JDK used by plugins. If the build toolchain and test runtime use two different JDKs, state each explicitly rather than letting PATH decide silently.

### Gradle: toolchain and release must each be understood separately

Example **`build.gradle.kts`** when wanting a JDK 17 compiler:

~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

This is a **Kotlin DSL snippet** in a project already using the Java plugin.

- `toolchain` selects the JDK to run the corresponding build tasks.
- `options.release.set(17)` sets the source/API/bytecode target.
- The test runtime still needs to be configured and verified via toolchain/test launcher or CI job.
- If the build compiler runs on a newer JDK, you can still set release 17, but you must verify the compiler supports that release.

**The minimum Java to run the active Gradle/Maven version is a separate matter from the minimum Java to run the built application.** Do not confuse build tool requirements with artifact compatibility policy.

## 13. jlink, jpackage, and containers do not automatically select minimum Java

Scenario:

1. `javac --release 17` produces class major 61.
2. Run `jpackage --type app-image` using JDK 24.
3. Do not pass `--runtime-image`.

`jpackage` can invoke `jlink` to create a runtime **based on the build JDK (24)**. The application inside the app image runs with that runtime; **it does not automatically become runtime 17** just because the bytecode target is 17.

Distinguish:

| Tool | Controls |
| --- | --- |
| `javac --release 17` | Language, JDK APIs, and class files |
| `jlink` | Set of modules and Java runtime image version being linked |
| `jpackage` | Launcher, app image/installer, bundled runtime |
| Container base image | Actual Java runtime present in the container, if not bundling a separate runtime |

With an app image bundling a runtime, end users **do not need a global Java installation**. The deployment questions then become which runtime is embedded, which OS/architecture is supported, and who is responsible for security runtime updates.

With a directly executed JAR, the `java` chosen via service config/PATH/JAVA_HOME/container directly determines the real Java runtime.

**Testing the packaged artifact** is essential. Running code in the IDE does not prove that the final jpackage image, shaded JAR, or container matches the tested environment.

## 14. Runtime errors to diagnose accurately

| Error | Common cause | Action |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Class file major/minor not supported by JVM | Check runtime version, `javap -verbose`, and build release |
| `NoSuchMethodError` | Runtime lacks the method signature used at compile time | Check JDK APIs and actual loaded dependency version |
| `NoSuchFieldError` | Field existed at compile time but absent at runtime link | Analyze binary compatibility/classpath |
| `NoClassDefFoundError` | Dependent class failed to load or initialize | Inspect JAR/module path and `Caused by` |
| `ClassNotFoundException` | Dynamic class loading by name failed | Check class loader, JARs, and plugin config |
| `java.lang.module.FindException` | Missing required module or module resolution failure | Inspect `module-info.java`, jlink image/module path |
| `UnsatisfiedLinkError` | JNI/native library incompatible or missing | Check OS/arch/ABI/library path |
| `InaccessibleObjectException` | Reflection violates module encapsulation | Use public API or design proper module access |
| Wrong output without exception | Runtime/OS/locale/provider semantics differ | Integration testing, logs, and environment diagnostics |

**`NoSuchMethodError` is not always caused by an overly old JDK.** It also happens due to library version conflicts, classpath shadowing, or binary-incompatible JARs. Investigate method signature, actual module/JAR, and runtime loader before concluding.

## 15. CI matrix to certify minimum runtime

Suppose the product advertises **Java 17+**:

| Job | Build | Runtime tests | Goal |
| --- | --- | --- | --- |
| Compile baseline | Current JDK, `--release 17` | — | Block syntax/API/bytecode above level 17 |
| Lowest runtime | `--release 17` artifact | **Java 17** | Confirm the most critical compatibility claim |
| Next runtime | Same artifact | Java 21 | Catch behavior differences on newer JVMs |
| Current runtime | Same artifact | Build/newer JDK | Detect recent changes |
| Dependency/plugin checks | Packaged artifact | **Java 17** | Load plugin, reflection, and JNI paths |
| Container/app-image tests | Actual release image | Image's runtime | Confirm real OS/modules/runtime |

To provide CI evidence:

~~~bash
java -version
javac -version
javap -verbose -classpath out17 CompatibilityDemo
~~~

With Maven/Gradle, also log the build tool version and job JDK. A job label saying “test on Java 17” is not enough if PATH points to JDK 24's `java`; check the executable.

**At minimum, test on the lowest JVM.** Tests run only on JVM 24 will not catch the `List.getFirst()` bug in a major 61 artifact built with `-source/-target`.

### Essential test paths

- Launch the app entry point and exercise critical flows.
- Unit and integration tests for APIs, database, network, TLS, and serialization.
- Load plugins, reflection, `ServiceLoader`, and code-generated classes.
- Test native/JNI and resources across different runtimes/OSes.
- Test module resolution when running inside a jlink image.
- Test the final packaged artifact, not just classes in the build directory.
- Test error-handling paths, startup/shutdown, scheduled jobs, and worker threads.

Without sufficient coverage, describe the verified scope rather than claiming **every feature** is compatible.

## 16. Diagnostic workflow when deployment fails

### A. Class-file version error

If logs show:

~~~text
UnsupportedClassVersionError: ... class file version 68.0
... runtime only recognizes versions up to 61.0
~~~

Actions:

1. Run `java -version` right inside the failing container/service.
2. Use `javap -verbose` to inspect the actually packaged classes.
3. Identify whether the main class or a dependency produced major 68.
4. If the contract is Java 17, fix the compile release, pick Java 17-compatible dependencies, rebuild, and test on Java 17.
5. If the contract is upgraded to Java 24, update docs/CI/deployment runtime accordingly.

Do not manually patch the major byte in a `.class` file; bytecode or APIs may no longer be valid.

### B. NoSuchMethodError despite major 61

Check whether the named method is a **JDK method or dependency method**. Look up the exact Java 17 Javadoc; if the method only appeared in Java 21, use an older API or raise the minimum. If the method belongs to a library, verify the runtime JAR version and eliminate duplicate classes.

`--release 17` catches calls to newer JDK APIs **directly in source** at compile time; it does not automatically catch all dynamically loaded classes.

### C. App runs locally but fails in container/app image

Check which runtime, modules, architecture, and native libraries the image has. A trimmed runtime may lack modules even though a full JDK 17 works. Even with the same Java major version, two environments can differ in filesystem, certificates, locale, and permissions.

## 17. Common misconceptions to avoid

| Misconception | Reality |
| --- | --- |
| “JDK 24 compiler means runtime must be Java 24.” | You can target Java 17 with `--release 17` and test on JVM 17. |
| “Compiler pass proves minimum runtime.” | Compilation does not replace runtime tests. |
| “-source 17 and -target 17 equal --release 17.” | They can allow newer JDK APIs into major 61 classes. |
| “Major 61 is guaranteed to run on Java 17.” | Can still fail with `NoSuchMethodError` from newer APIs. |
| “List.getFirst() existed before because List is old.” | That method is new from **Java 21**. |
| “Only need to check main class major version.” | Dependencies and plugins also have their own class files. |
| “--release 17 downgrades third-party JAR bytecode.” | No, dependencies must be compatible independently. |
| “Runtime.version() in main fixes a too-new class.” | Older JVMs may fail to load the main class. |
| “Preview from an old JVM runs on every newer JVM.” | Preview has specific version/flag rules. |
| “Maven compiler release 17 makes mvn test run on Java 17.” | Test runtime depends on CI/toolchain. |
| “App compiled with release 17 makes jpackage embed runtime 17.” | Bundled runtime is chosen independently from compiler release. |
| “Java in container equals host Java.” | Container runtime is determined by image/container config. |
| “NoSuchMethodError always means too-old JVM.” | Can be caused by library version conflicts. |
| “Testing JDK 24 is enough to claim Java 17.” | Must test on a **real JVM 17**. |

## 18. Checklist before publishing a minimum Java version

1. Have you defined the **minimum runtime**, supported vendors/OS/architectures?
2. Have you run `javac -version` and verified the CI JDK?
3. Have you set `--release` to the right baseline rather than only `-target`?
4. Have you inspected class major/minor versions of the actual artifact?
5. Are there JDK API calls introduced only after the baseline?
6. Have you checked the **minimum Java of dependencies**, plugins, and generated code?
7. Have you tested loading reflection/ServiceLoader/JNI on the lowest JVM?
8. Does the runtime have the required modules, especially in a jlink image?
9. Are any preview/experimental APIs introducing version restrictions?
10. Have you run integration tests on a **real lowest JVM**?
11. Have you tested newer JVMs that the product claims to support?
12. Have you tested the final packaged JAR/app image/container?
13. Have you checked OS/architecture, TLS, native libs, and permissions?
14. Are compiler JDK, release target, dependency versions, and runtime versions recorded in CI logs?
15. When upgrading dependencies or toolchains, do you re-run the entire matrix?

## 19. Practice exercises with answers

### Exercise 1 — JDK 24 compile, Java 17 run

**Prompt:** An app only uses Java 17 APIs; the build machine is JDK 24. Which compiler command should be used?

**Answer:** `javac --release 17 ...`, then run the program with a real Java 17. Verify major 61 bytecode and dependencies.

### Exercise 2 — Major version error

**Prompt:** A major 68 class file runs on Java 21.

**Answer:** Java 21 only supports up to major 65. To support Java 21 you must compile/package for Java 21 and use compatible APIs; do not manually edit the major number.

### Exercise 3 — Class major 61 yet NoSuchMethodError

**Prompt:** `NewApiPitfall` class major 61 built on JDK 24 with `-source 17 -target 17` calls `List.getFirst()`.

**Answer:** The method appeared in Java 21, so Java 17 lacks the API. `--release 17` will block compilation. This is not a class format error.

### Exercise 4 — Green Maven CI

**Prompt:** Maven sets `maven.compiler.release=17` but all tests run on Java 24.

**Answer:** Java 17 compatibility is not yet proven. Add a job running real tests on Java 17, and verify dependencies and the final artifact.

### Exercise 5 — Third-party plugin

**Prompt:** `App.class` is major 61, `Plugin.class` is major 65.

**Answer:** When Java 17 needs to load the plugin, it can throw `UnsupportedClassVersionError`. You must choose a Java 17-compatible plugin or raise the minimum runtime.

### Exercise 6 — Java version check

**Prompt:** A major 65 app adds `if (Runtime.version().feature() < 21)` at the top of `main`, then tries running on Java 17.

**Answer:** JVM 17 cannot load a major 65 class; the check inside `main` does not run. To show a clean message before loading newer code, you need a lower-compatible bootstrap/launcher or an external runtime check outside the JVM.

### Exercise 7 — Multi-release JAR

**Prompt:** A JAR has root classes targeting 17, `META-INF/versions/21` containing classes using Java 21, and manifest `Multi-Release: true`.

**Answer:** Java 17 uses the root; Java 21+ can use the matching versioned class. Both must be built/tested on the right versions and follow public API constraints.

### Exercise 8 — Packaging with jpackage

**Prompt:** App compiled with release 17, then packaged with JDK 24 `jpackage` without passing `--runtime-image`.

**Answer:** The app image can embed a runtime from JDK 24. Release 17 describes the bytecode/API target, not which runtime is bundled into the image.

### Exercise 9 — Build a test matrix

Run `CompatibilityDemo.java` and `NewApiPitfall.java` from this lesson yourself with the four configurations in Section 6.3. Record:

- `javac` version/flags.
- Compile pass/fail.
- Class major version.
- Java 17/Java 21 run pass/fail.
- Exception type when failing and why.

Compare with the verified results, then write a **minimum runtime** statement based on evidence rather than the build directory name.

## 20. Currently applicable official documentation

- [Oracle JDK 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` vs `--source/--target`, platform API restriction, cross-compilation.
- [Oracle JDK 17 — javac Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): configuring Java 17 target.
- [Java Virtual Machine Specification 26 — Class-file versions](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-1.html): major table 55, 58, 61, 65, 68, 69, 70.
- [Java Virtual Machine Specification 25 — ClassFile structure](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.1): major/minor version, preview.
- [Oracle JDK 21 — List.getFirst()](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#getFirst()): API available from Java 21, used in the pitfall scenario.
- [Oracle JDK 25 — javap Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): inspecting metadata/class versions.
- [Oracle JDK 25 — jdeps Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): dependency analysis and multi-release JARs.
- [Oracle Java 17 — JAR File Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html): `Multi-Release: true` and `META-INF/versions/N`.
- [Apache Maven Compiler Plugin — Setting --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): configuring `maven.compiler.release`.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): configuring Java compiler/toolchain/test runtime.
