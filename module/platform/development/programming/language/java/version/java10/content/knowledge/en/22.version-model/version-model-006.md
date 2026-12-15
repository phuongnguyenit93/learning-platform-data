# Distinguishing Java Language Version, API Version, and Target JVM When Building Applications

## 1. Why can a Java project "compile successfully yet fail at runtime"?

Suppose a development team uses **JDK 24** to compile, while the production server still runs **Java 17**. The source code uses only Java 17 syntax, and the compiler produces `.class` files compatible with Java 17. Will the program definitely run on the server?

**Not necessarily.** If the build accidentally references a **JDK API added after Java 17**, the `.class` file may have the right bytecode version, yet at execution time on JDK 17 the JVM fails to find that method or class.

To evaluate Java compatibility, you must separate at least four things:

1. **JDK version used to build:** the compiler and platform libraries present on the build machine, e.g., JDK 21 or JDK 24.
2. **Source language version (*source/language level*):** syntax and language features allowed in source code, e.g., `var`, records, switch expressions.
3. **Permitted API version:** the JDK library classes, methods, and constants the program may call, e.g., `List.copyOf` or `String.indent`.
4. **Class-file / target JVM version (*bytecode target*):** the `.class` format emitted and the lowest JVM level able to understand that format.

In addition, there are the **actual JVM running the application**, **dependency libraries**, modules, native libraries, operating system, and runtime capabilities. The first four axes form the foundation so you do not misinterpret `javac` flags and build settings.

**Main message:** "code written in Java 17 syntax," "using only APIs present in Java 17," and "producing class files for JVM 17" are **three different commitments**. In practice, use `javac --release 17` when you need to enforce all three commitments together for Java platform APIs.

## 2. Four versions to recognize

| Axis | Question to answer | What controls it? |
| --- | --- | --- |
| **Compiler JDK** | Which JDK does `javac` belong to? | The JDK selected by PATH/toolchain/IDE/build tool |
| **Language/source** | Up to which version may source use syntax? | `--source N` or `--release N` |
| **JDK API** | Up to which version may source use Java SE/JDK APIs? | **`--release N`** (or an appropriate platform API when configured manually) |
| **Class/JVM target** | Which major version will `.class` use? | `--target N` or `--release N` |
| **Runtime deployment** | Which JVM actually runs the application? | Actual `java` / container image / server JDK; **not decided by the compiler** |

For example, a project may have:

```text
Compiler JDK:    24
Language level:  17
JDK API level:   17
Class target:    17 (major 61)
Runtime JVM:     17 or newer, depending on deployment environment
```

When building with a compiler supporting target 17:

```bash
javac --release 17 Main.java
```

`--release 17` enforces **Java 17 language rules**, **Java 17 supported platform APIs**, and **Java 17 target class format**. However, this command **does not run or test** the application on a real Java 17 JVM, nor does it guarantee all external dependencies are compatible.

**Distinguish build JDK from runtime JDK:** a newer compiler can emit older class files, and the production JVM does not need to match the compiler's version as long as actual compatibility conditions are satisfied.

## 3. Language version: what syntax is allowed?

The language version determines **which source constructs the compiler accepts**.

Examples of standardized language milestones still in use:

| Example | Stable introduction milestone | Category |
| --- | --- | --- |
| Local variables declared with `var` | Java **10** | **Language** |
| Switch expressions | Java **14** | **Language** |
| Records | Java **16** | **Language** |
| Pattern matching for `instanceof` | Java **16** | **Language** |
| Sealed classes | Java **17** | **Language** |
| Pattern matching for `switch` | Java **21** | **Language** |

Example of `var`:

```java
var count = 3; // Java 10+
```

This is an illustrative statement inside a method; `var` cannot be used for field declarations in the same way. If the source target is lower than 10, local-variable `var` syntax is not accepted as a Java 10 feature.

Example of a record:

```java
record Point(int x, int y) {}
```

Records became a standard language feature in Java 16. Thus:

- With `javac --release 11`, the record code above is **not accepted**.
- With `javac --release 17`, the syntax above **is accepted**.

**Do not confuse APIs with syntax:** `List.copyOf` is not a new keyword or language construct. It is a **JDK library method**, so calling it falls under the **API** axis. Conversely, `record` and `var` require the compiler to understand the corresponding syntax.

## 4. API version: which classes and methods exist?

Java continually adds APIs in `java.*`, `javax.*`, or JDK modules. Source code may be valid in **syntax** yet invoke a **method that does not exist** on the target runtime.

| Illustrative API | Available since | Why verify? |
| --- | --- | --- |
| `List.of(...)` | Java 9 | List factory API |
| `List.copyOf(...)` | Java **10** | API to create an unmodifiable List from a Collection |
| `Collectors.toUnmodifiableList()` | Java **10** | Collector API |
| `String.isBlank()` | Java **11** | String API |
| `String.indent(int)` | Java **12** | String API |
| `Stream.toList()` | Java **16** | Stream API |
| `Thread.ofVirtual()` | Java **21** | Virtual-thread creation API |

These versions indicate when each API was introduced, not a claim that every application must use the latest JDK. **If running on Java 11**, calling `String.indent(2)` is invalid because Java 11 **does not have this method**, even though method-invocation syntax is completely compatible with Java 11.

Example:

```java
class ApiCheck {
    static String indent(String text) {
        return text.indent(2); // String.indent(int) added in Java 12
    }
}
```

This program **does not require Java 12 syntax**. It uses only familiar older language constructs, yet **depends on a Java 12+ JDK API**.

Another counterexample:

```java
var unique = java.util.List.copyOf(source);
```

This statement simultaneously requires **Java 10 language** (for `var`) and **Java 10 API** (for `List.copyOf`). If you replace `var` with an explicit type, the API constraint remains: you cannot use `List.copyOf` on a Java 9 runtime merely by changing syntax.

### Do not look only at the class name

A class may have existed from the earliest days while **a new method on that class** was added in a recent JDK. For example, `String` has existed since early Java versions, yet `String.indent` was added in Java 12. Thus "the `String` class has existed for ages" **does not prove** all methods on `String` exist on an older runtime.

## 5. Target JVM: `.class` file format

The Java compiler translates source into bytecode and metadata inside `.class` files. Each class file carries a **major version** indicating the format the JVM must support.

Under the current Java Virtual Machine Specification:

| Java SE | Class file major | Note |
| --- | ---: | --- |
| Java 10 | **54** | Milestone for the Java 10 module |
| Java 11 | **55** | Java 11 runtime |
| Java 17 | **61** | Java 17 runtime |
| Java 21 | **65** | Java 21 runtime |
| Java 25 | **69** | Java 25 runtime |
| Java 27 | **71** | Java 27 runtime |

Example when using a compiler supporting release 17:

```bash
javac --release 17 Hello.java
javap -verbose Hello
```

Output of `javap -verbose` includes lines like:

```text
major version: 61
```

The major line can be inspected for any class file without guessing from JAR names or IDE settings.

**Meaning:** A Java 11 JVM does not understand Java 17's major 61 class format and throws `UnsupportedClassVersionError`. Conversely, a newer JVM generally supports older class-file formats, yet **it must still provide the compatible APIs/libraries and behavior the program needs**.

**Do not misunderstand:** `major 55` means the class is packaged in Java 11 format; **it does not mean the program uses only Java 11 APIs**. That is the exact pitfall when setting only `-target 11` without restricting platform APIs.

## 6. `--source`, `--target`, and `--release` have different roles

### 6.1. `--source N`: restricts syntax

```bash
javac --source 17 MyApp.java
```

`--source 17` tells the compiler to parse code under Java 17 language rules. It **does not enforce a Java 17 JDK API boundary**, and does not replace choosing the target JVM.

In modern guidance, `--source` alone should not be treated as a complete runtime compatibility policy.

### 6.2. `--target N`: sets the class-file target

```bash
javac --source 17 --target 17 MyApp.java
```

The `--target 17` option instructs the compiler to generate class files readable by a Java 17 JVM. It **does not guarantee code references only methods that existed in Java 17** if the compiler is running with newer platform libraries.

`--target` must **not be lower than** `--source` under supported compiler rules. Never try to "write Java 21 source while forcing target Java 17" expecting the compiler to downgrade new language features arbitrarily.

### 6.3. `--release N`: sets all three platform compatibility layers

```bash
javac --release 17 MyApp.java
```

`--release` simultaneously controls:

1. Accepted **language rules**.
2. **Public, supported, documented Java SE/JDK APIs** for that release.
3. **Class-file format** corresponding to that release.

This is the recommended option when the goal is **building on a newer JDK to run on an older Java platform**. It was added in JDK 9 and remains the current tool.

**Do not combine `--release` with `--source` or `--target` in the same command**: the `javac` documentation specifies those options cannot be used together.

For example, if Java 17 is the minimum requirement:

```bash
javac --release 17 MyApp.java
java MyApp
```

To genuinely ensure Java 17 production support, you still need to **run tests on a Java 17 JVM** and audit dependencies/runtime. `--release` is a strong compile-time safeguard, **not a system-wide guarantee**.

## 7. Demonstrating the dangerous `-source` + `-target` trap when building on a newer JDK

Suppose `ApiCheck.java` contains:

```java
public class ApiCheck {
    public static void main(String[] args) {
        System.out.println("x".indent(2).length());
    }
}
```

`String.indent` arrived in Java **12**. However, this code's syntax requires no Java 12 language feature.

On a **JDK 17 or newer compiler** supporting release 11:

```bash
javac --release 11 ApiCheck.java
```

**Result:** the compiler **rejects it**, because `String.indent(int)` does not exist in Java 11. Exact error wording varies by `javac` version, typically stating no suitable method was found on `String`.

Conversely:

```bash
javac -source 11 -target 11 ApiCheck.java
```

On a newer JDK that has `String.indent`, this command **compiles cleanly** and emits major 55 class files. The compiler accepts Java 11 syntax and generates Java 11 target bytecode, **yet still links against `String.indent` from the newer build JDK's libraries**.

When that class file runs on a **Java 11 JVM**, method linking cannot find `String.indent(int)` and the application throws **`NoSuchMethodError`** when execution reaches that call.

This is an **API compatibility error**, not a class-file major error. If tests check only `major 55` and declare Java 11 runtime support, they will miss this failure.

**Practical takeaway:** to enforce target platform APIs, prefer `--release 11` over `-source 11 -target 11`.

## 8. Example where a language feature differs from an API

Consider a record:

```java
record Point(int x) {}
```

With a compiler supporting both releases:

```bash
javac --release 11 Point.java
```

**Result:** fails because `record` was not a finalized language feature in Java 11.

```bash
javac --release 17 Point.java
```

**Result:** succeeds and emits Java 17 class format (`major 61`).

Unlike the `String.indent` example, the error here is **source/language level**, not API availability. Selecting `--release` checks both categories independently.

**Warning on preview features:** some language features go through a *preview* phase before becoming standard. Do not treat preview examples as syntax supported long-term across releases. For production software, prefer finalized features and follow documentation for the release in use. `--enable-preview` has its own rules and typically requires the exact matching JDK release; it is not a way to "downgrade" a new feature onto older JVMs.

## 9. Which JDK is the tool actually using?

Do not guess Java versions from IDE settings or `pom.xml` without inspecting the actual tools.

Inspection commands:

```bash
java --version
javac --version
javac --help
```

Meaning:

- `java --version`: Java launcher/runtime version of the current `java` command.
- `javac --version`: actual compiler version selected.
- `javac --help`: includes the list of **releases supported by this compiler** for `--source`, `--target`, and `--release`.

**Very important point for Java 10:** a modern compiler **is not required to support `--release 10` forever**. The `javac` Javadoc states that the compiler supports only **the current release and a limited number of previous releases**. Therefore, before using `--release 10` on a very new JDK, inspect `javac --help` and never assume a compiler can build every historical Java version.

Java 10 was an important feature milestone, yet for modern production apps you should choose a Java release maintained with security updates by your product and runtime vendor. This lesson uses Java 10 as a **version-model knowledge milestone**, not a recommendation for new deployments on a JDK 10 past its regular update lifecycle.

## 10. Build JDK, target runtime, and dependencies must align

Suppose an application has:

```text
Compiler JDK:          21
Application --release: 17
Actual runtime JVM:    17
Dependency A:          compiled for Java 17
Dependency B:          compiled for Java 21
```

Even though application source passes `--release 17`, **dependency B** can break the build or Java 17 runtime because it uses major 65 class files or Java 21 APIs.

`--release` restricts **Java platform APIs referenced from the source being compiled**; it **does not downgrade bytecode inside third-party JARs**. Depending on how the dependency is consumed, the compiler may fail reading newer class files, or the runtime may throw `UnsupportedClassVersionError` when loading dependency classes on an older JVM.

Factors to control:

- **Class-file version** of every JAR loaded on the target runtime.
- **Required APIs** of dependencies, including platform APIs called internally.
- **Minimum JDK version** declared by each library publisher.
- **JPMS/module descriptors**, service loading, reflection, agents, and class loading.
- **JNI/native libraries**, CPU/OS architecture, and actual runtime version.
- Behavioral, algorithmic, encoding, or locale differences when upgrading JDKs.

A dependency with older bytecode is **not automatically** safe on an older JVM if it reflects or invokes newer APIs at runtime. Checking bytecode is necessary, yet cannot replace **real execution tests**.

## 11. Recognizing compatibility errors at runtime

| Symptom | Common cause | First check |
| --- | --- | --- |
| `UnsupportedClassVersionError` | JVM does not support **major version** of the class being loaded | `javap -verbose` on the class and `java --version` of the runtime |
| `NoSuchMethodError` | Method called by bytecode **is missing** from the class definition loaded at runtime | Actual JDK/dependency APIs, classpath/module path |
| `NoSuchFieldError` | Referenced field does not exist at runtime | Loaded library/class version |
| `NoClassDefFoundError` | JVM cannot find/initialize required class at runtime | Packaging, dependencies, modules |
| `ClassNotFoundException` | Dynamic lookup by name failed | Classloader, class name, runtime classpath |
| Syntax error at build time | Source uses features newer than `--source`/`--release` | Language level and compiler errors |
| JDK method not found when building with `--release` | API exists only in Java newer than release | Javadoc `Since` of method and `--release` value |
| Runs yet produces different results | Different API/locale/provider/runtime behavior or preview usage | Test on target JVM, check migration notes |

**`UnsupportedClassVersionError` and `NoSuchMethodError` are not the same.** One says "the JVM cannot read the class format"; the other says "linking reached the call site, but the corresponding member does not exist." Knowing the distinction helps diagnose the exact compatibility axis.

## 12. Complete Java 17+ program: verifying the three axes via the Java Compiler API

The program below uses **`javax.tools.JavaCompiler`** included in the JDK to compile small sources **entirely in memory**. It lets you observe the differences between:

- Record syntax disallowed under `--release 11` yet allowed under `--release 17`.
- The `String.indent` API (Java 12) blocked by `--release 11`.
- That same API **still accepted** by `-source 11 -target 11` when the compiler runs on a newer JDK.
- Real in-memory class-file major versions: Java 11 is **55**, Java 17 is **61**.

Create `JavaCompatibilityDemo.java`:

```java
import java.io.ByteArrayOutputStream;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.FileObject;
import javax.tools.ForwardingJavaFileManager;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class JavaCompatibilityDemo {

    record Result(boolean ok, int major, long errors) { }

    static Result compile(
            String name, String code, List<String> options)
            throws Exception {

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Need a JDK compiler");
        }

        var diagnostics = new DiagnosticCollector<JavaFileObject>();

        try (var standard = compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {

            var classBytes =
                    new HashMap<String, ByteArrayOutputStream>();

            // Write class files to memory instead of creating .class on disk.
            var memoryFiles =
                    new ForwardingJavaFileManager<
                            StandardJavaFileManager>(standard) {

                @Override
                public JavaFileObject getJavaFileForOutput(
                        Location location,
                        String className,
                        JavaFileObject.Kind kind,
                        FileObject sibling) {

                    return new SimpleJavaFileObject(
                            URI.create("mem:///"
                                    + className.replace('.', '/')
                                    + kind.extension),
                            kind) {

                        @Override
                        public OutputStream openOutputStream() {
                            var output = new ByteArrayOutputStream();
                            classBytes.put(className, output);
                            return output;
                        }
                    };
                }
            };

            var source = new SimpleJavaFileObject(
                    URI.create("string:///" + name + ".java"),
                    JavaFileObject.Kind.SOURCE) {

                @Override
                public CharSequence getCharContent(
                        boolean ignoreEncodingErrors) {
                    return code;
                }
            };

            boolean ok = compiler.getTask(
                    null,
                    memoryFiles,
                    diagnostics,
                    options,
                    null,
                    List.of(source)).call();

            int major = -1;
            if (classBytes.containsKey(name)) {
                byte[] bytes = classBytes.get(name).toByteArray();
                // Magic CAFEBABE (0..3), minor (4..5), major (6..7).
                major = ((bytes[6] & 0xff) << 8)
                        | (bytes[7] & 0xff);
            }

            long errors = diagnostics.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .count();

            return new Result(ok, major, errors);
        }
    }

    public static void main(String[] args) throws Exception {
        // Record is a standard language feature since Java 16.
        String syntax = "record Point(int x) {}";

        var syntax11 = compile(
                "Point", syntax, List.of("--release", "11"));
        var syntax17 = compile(
                "Point", syntax, List.of("--release", "17"));

        System.out.println(
                "record.release11=" + syntax11.ok());
        System.out.println(
                "record.release17=" + syntax17.ok());
        System.out.println(
                "record.release17.major=" + syntax17.major());

        // String.indent(int) is a JDK API added in Java 12.
        String newerAPI =
                "class ApiCheck { static String f(String s) { "
                + "return s.indent(2); } }";

        var safe = compile(
                "ApiCheck",
                newerAPI,
                List.of("--release", "11"));

        var unsafe = compile(
                "ApiCheck",
                newerAPI,
                List.of("-source", "11", "-target", "11"));

        System.out.println(
                "api.release11=" + safe.ok());
        System.out.println(
                "api.source11.target11=" + unsafe.ok());
        System.out.println(
                "api.source11.target11.major=" + unsafe.major());

        var simple = compile(
                "Hello",
                "class Hello { static int answer() { return 42; } }",
                List.of("--release", "11"));

        System.out.println(
                "safe.release11=" + simple.ok());
        System.out.println(
                "safe.release11.major=" + simple.major());

        boolean passed =
                !syntax11.ok()
                && syntax17.ok()
                && syntax17.major() == 61
                && !safe.ok()
                && unsafe.ok()
                && unsafe.major() == 55
                && simple.ok()
                && simple.major() == 55;

        System.out.println("tests=" + (passed ? "PASS" : "FAIL"));
    }
}
```

Compile and run on **JDK 17 or newer** with the Java Compiler API and support for targets `11`/`17`:

```bash
javac JavaCompatibilityDemo.java
java JavaCompatibilityDemo
```

Verified output on JDK 24:

```text
record.release11=false
record.release17=true
record.release17.major=61
api.release11=false
api.source11.target11=true
api.source11.target11.major=55
safe.release11=true
safe.release11.major=55
tests=PASS
```

**Why are those lines important?**

1. `record.release11=false`: the compiler rejects record syntax under Java 11 language level.
2. `record.release17=true`: the same source is accepted under Java 17 language level.
3. `record.release17.major=61`: the class file is emitted for Java 17.
4. `api.release11=false`: `String.indent` is blocked by Java 11 platform APIs.
5. `api.source11.target11=true`: using only `-source 11 -target 11` lets the newer compiler reference the Java 12 API.
6. `api.source11.target11.major=55`: the class file still shows Java 11; **a low major does not prove API compatibility**.
7. `safe.release11=true` and `safe.release11.major=55`: source using only matching syntax/APIs builds cleanly for Java 11.
8. `tests=PASS` prints when all conditions above hold.

**Note:** the sources compiled by the program are **in-memory strings**, so you do not create physical `Point.java`/`ApiCheck.java` files. This example uses the Compiler API to **verify the principle**, not as a recommendation to replace Maven/Gradle in production projects. Only `JavaCompatibilityDemo.java` needs to be created to run the full program.

## 13. Maven configuration: using `maven.compiler.release`

In a Maven project using a modern compiler plugin, you can declare the required Java level:

```xml
<project>
    <!-- Other project configuration -->
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
</project>
```

This XML snippet illustrates only **the relevant configuration part**; it is not a complete standalone `pom.xml`.

When Maven Compiler Plugin runs with a compiler supporting `--release 17`, that configuration translates into the corresponding requirement, restricting:

- Source language up to Java 17.
- Permitted JDK APIs up to Java 17.
- Class-file target Java 17.

**But which JDK is Maven running on?** Check:

```bash
mvn -version
```

This reports the Java runtime used by Maven. If you need a specific compiler JDK regardless of the JDK running Maven, configure Maven toolchains/plugins appropriately. `maven.compiler.release` **does not automatically install or select the right compiler JDK on every system**.

In CI, inspect both the Maven JDK and the JVM used for tests/runtime, not just the release property in the POM.

## 14. Gradle configuration: toolchain and `options.release` are two separate things

Modern Gradle supports **Java toolchains** to pick the JDK actually used to compile, run tests, and execute certain JVM tasks. Meanwhile, `JavaCompile.options.release` constrains **language/API/class-file target**.

Example `build.gradle.kts` (Kotlin DSL):

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
```

This is an **illustrative Gradle snippet**, requiring a project with the Java plugin and a recent Gradle version; it is not Java code. Meaning:

- **Toolchain 21:** requests JDK 21 compiler for building.
- **Release 17:** source is checked against Java 17, Java 17 platform APIs, major 61 class files.

Do not confuse the two settings:

| Setting | Picks actual JDK used to build? | Blocks platform APIs newer than target? |
| --- | --- | --- |
| Gradle **toolchain** | Yes | **Not automatically**, if picking a newer compiler without an older release |
| `options.release.set(17)` | No | **Yes**, as supported by compiler |
| `sourceCompatibility` + `targetCompatibility` | No | **Does not provide the same API guarantee as `--release`** |

Therefore, projects wanting to build with a newer JDK while running on an older Java may need **toolchain + release combined**. Production projects still need tests on the target JVM and dependency checks.

Do not assume the JVM running the Gradle daemon is the same JDK as the compiler toolchain; inspect specific configurations/tasks to see which tool is used.

## 15. A sound configuration scenario: build JDK 21, deploy Java 17

Suppose a product has settled on Java 17 as its **minimum runtime level**.

Reasonable workflow:

1. Choose a compiler JDK supported by the build tool, e.g., JDK 21.
2. Configure `--release 17` for the application's Java source.
3. Use syntax available up to Java 17: records, sealed classes, etc., as needed.
4. Use **Java SE/JDK APIs available only up to Java 17**; the compiler will block e.g., Java 21's `Thread.ofVirtual()` when building with `--release 17`.
5. Pick dependencies whose minimum Java level is compatible with 17.
6. Run unit tests and a smoke/integration pass on a **real Java 17 JVM**.
7. Package/deploy with the tested configuration, avoiding situations where local uses JDK 21 while production only has 17.

Example of a Java 21 API that **requires no Java 21 syntax**:

```java
class TaskLauncher {
    void launch(Runnable task) {
        Thread.ofVirtual().start(task);
    }
}
```

`Thread.ofVirtual()` was added to the API in Java 21. Even though this source looks familiar in Java 17, it **cannot build with `--release 17`**. That is intentional so runtime constraints are caught early.

Conversely, if targeting **Java 21**, use `--release 21` on a compiler supporting release 21, and verify both libraries and deployment match.

## 16. What role does Java 10 play in the version model?

Java 10 clearly illustrates that **language, APIs, and class files** can change together in one release without being one and the same concept.

| Java 10-related item | Type of change |
| --- | --- |
| `var` for local variables | **Language feature** |
| `List.copyOf`, `Set.copyOf`, `Map.copyOf` | **Library API** |
| `Collectors.toUnmodifiableList/Set/Map` | **Library API** |
| Parameterless `Optional.orElseThrow()` | **Library API** |
| Class file `major 54` | **Bytecode/JVM target format** |

Java 10 example:

```java
var names = List.copyOf(source);
```

- `var` requires language level 10+.
- `List.copyOf` requires JDK API 10+.
- If built and targeted at Java 10, emitted class files have major 54.
- Yet *running on Java 10 today* also involves update safety, supportability, and environment requirements; do not choose an unsupported runtime just to reproduce syntax.

On newer JDKs, **Java 10-compatible source can run on newer runtimes** when its APIs and behavior remain compatible. The goal of studying the Java 10 module is mastering features that remain in use and forward-compatible, not keeping production on an outdated runtime.

## 17. What `--release` guarantees and what it does not

### `--release N` guarantees within Java SE/JDK compilation scope

- Applies language rules for release `N`.
- Emits class files targeting `N`.
- Restricts references to **public, supported Java SE/JDK APIs** of release `N`.
- Helps detect accidental calls to Java APIs newer than the minimum requirement.

### `--release N` does not automatically guarantee

- Third-party dependencies were built for the right target or avoid newer JDK APIs.
- Older runtimes have matching libraries, native libraries, modules, and classloaders.
- Compatibility under reflection/dynamic loading, service providers, or JNI.
- Behavioral differences across JDK vendors or timezone/locale data versions.
- Preview features can be backported arbitrarily onto older releases.
- Performance, security quality, or ongoing patches on the target runtime.
- **Test execution on JVM `N`** (the compiler does not start JVM `N`).

Thus, `--release` is an important **compile-time** guardrail, not a runtime compatibility certificate for the entire system.

**Note on modules and internal APIs:** `--release` allows only published/supported platform APIs for the release; you cannot use `--add-exports` to "extend" the target release's Java SE/JDK API set under the module system in `--release` mode. In new code, avoid depending on JDK-internal packages to bypass version checks.

## 18. Do not assume "latest JDK" always supports very old Java targets

Java SE ships new releases periodically. Each release's `javac` retains only a limited set of supported values for `--source`, `--target`, and `--release`. Supported releases **change across JDKs**.

Therefore, the command:

```bash
javac --release 10 OldExample.java
```

**Can be used only if the running compiler itself still lists release 10 as valid.** On some newer JDKs, it may no longer be accepted. The solution is not switching arbitrarily to `-source 10 -target 10`, which may both be unsupported and fail to guard APIs.

When you genuinely must maintain an older platform due to customer requirements:

- Use a **compiler/toolchain compatible** with that target.
- Pin build environment versions carefully, watching security updates.
- Audit API/dependency levels for the supported runtime.
- Run at least smoke/integration tests on the target runtime.
- Plan runtime upgrades and retire unmaintained dependencies.

For new projects, pick a JDK version **actively maintained with updates and supported by the project's ecosystem**, typically a suitable LTS release. Do not treat "JDK 10 still illustrates the Java 10 lessons" as a reason to run production on JDK 10.

## 19. Inspecting class-file and runtime info in CI

You can verify builds with:

```bash
java --version
javac --version
javac --help
javap -verbose com.example.Main
```

On the last line, assuming `com.example.Main` is compiled and on the classpath, `javap -verbose` prints the class's `major version` as read by the tool.

A simple Java app can also print runtime info:

```java
public class RuntimeInfo {
    public static void main(String[] args) {
        System.out.println(
                "feature=" + Runtime.version().feature());
        System.out.println(
                "classFormat=" + System.getProperty("java.class.version"));
    }
}
```

Save this as `RuntimeInfo.java` and run on JDK 17+:

```bash
javac --release 17 RuntimeInfo.java
java RuntimeInfo
```

**Output depends on the actual executing JVM.** For instance, a Java 17 JVM prints `feature=17` and `classFormat=61.0`; a Java 24 JVM prints `feature=24` and `classFormat=68.0`. The `java.class.version` property reflects **the class-file level supported by the JVM**, not the major version of **every class in the application**. To inspect a specific artifact, examine the file with `javap -verbose`.

This is a clean way to diagnose "CI uses JDK A while production container uses JDK B" without mixing up version categories.

## 20. Suggested compatibility test matrix

A project can establish a policy:

| Check | Example with minimum runtime Java 17 | Purpose |
| --- | --- | --- |
| Compile | JDK 21 compiler, `--release 17` | Enforce syntax/APIs/class files |
| Unit tests | Java 17 JVM | Catch runtime failures at target level |
| Integration tests | Java 17 JVM with production dependencies | Catch library and configuration mismatches |
| Forward compatibility | Java 21/25 JVM if supported by product | Catch changes when upgrading runtime |
| Classfile inspection | `javap -verbose` on key classes/JARs | Verify actual major versions |
| Build metadata | Log `java --version`, `javac --version`, toolchain | Reproduce build environment |
| Runtime monitoring | Record container/server JDK vendor/version | Diagnose deployment incidents |

**No single compiler flag replaces all of these tests.** Even if every class is major 61, failures can still occur when runtime 17 loads a library referencing a missing API or when production lacks a module or native dependency.

If an application supports only Java 21+, choose `--release 21` and run tests on Java 21 accordingly. The goal is **configuring honestly to match your support commitment**, rather than picking a low number to "support many JVMs" without actually testing them.

## 21. Common misconceptions

| Misconception | Why is it wrong? | Fix |
| --- | --- | --- |
| "`--target 17` means using only Java 17 APIs." | `--target` sets only class-file format | Use `--release 17` |
| "`--source 17` means every JDK method exists since Java 17." | Source language differs from APIs | Enforce APIs with `--release` |
| "A major 55 class definitely runs on a Java 11 JVM." | May reference `String.indent`/newer APIs and fail linking | Build with `--release 11` + test on runtime 11 |
| "A JDK 21 compiler forces the program to require JVM 21." | Compiler 21 can emit older target class files | Configure `--release` appropriately |
| "A JDK 21 compiler automatically uses 17 APIs with `-target 17`." | May link newer APIs from JDK 21 boot modules | Prefer `--release 17` |
| "`record` is just a library API." | Record is a compiler-recognized language feature | Set appropriate language level |
| "`List.copyOf` is just Java 10 syntax." | It is a Java 10 API method | Check API level |
| "`--release` downgrades all JAR dependencies to an older version." | Does not transcompile dependencies | Inspect JARs separately and run tests |
| "JVM 17 can read a major 65 class file because the code uses only Java 17 features." | Major 65 class format is Java 21 | Recompile with target 17 or upgrade runtime |
| "Combining `--release 17` and `--target 17` is safer." | `javac` disallows combining them | Use only `--release 17` |
| "Every new JDK includes `--release 10`." | Compilers support a limited set of older releases | Check `javac --help` |
| "Passing compilation guarantees production will run." | Runtime/dependencies/OS are untested | Test on the exact target JVM |
| "`java.class.version` is the major version of the class file I just built." | It reflects the format level supported by the current JVM | Use `javap -verbose` on artifacts |
| "Selecting toolchain 21 is enough to build 17-compatible artifacts." | Toolchain selects compiler, does not restrict APIs | Combine toolchain 21 + `--release 17` |
| "Java 10 is a good version for new production." | Java 10 is no longer a normally maintained runtime | Learn enduring features, deploy on a supported JDK |

## 22. Self-check exercises

### Exercise 1: which levels do two snippets require?

```java
var names = java.util.List.copyOf(source);
```

**Answer:** requires Java 10+ `var` syntax and Java 10+ `List.copyOf` API. Inside a method with an appropriate `source`, only Java 10+ source levels accept it; the target JVM must support the corresponding format and API or newer.

### Exercise 2: building with `-source 11 -target 11`

```java
class ApiCheck {
    static String render(String s) {
        return s.indent(2);
    }
}
```

If compiled with a JDK 17 compiler using `-source 11 -target 11`, can it compile?

**Answer:** Yes. JDK 17 has `String.indent`, and those flags check only source syntax and class target, so compilation can succeed producing major 55. When executed on a Java 11 JVM, `String.indent` is missing and throws `NoSuchMethodError`. Use `--release 11` to catch the error at build time.

### Exercise 3: records and APIs

Why does `record Point(int x) {}` fail with `--release 11`?

**Answer:** Because the Java 11 **language/source level** did not yet include records as a standard feature, not because target Java 11 cannot read Java 17 class files. `--release 17` accepts record syntax and emits major 61.

### Exercise 4: newer compiler with older runtime

Someone sets JDK 21 to compile with `--release 17`, then adds a third-party library requiring Java 21. Will runtime 17 definitely run it?

**Answer:** No. `--release` does not recompile or downgrade dependencies' APIs/bytecode. You must verify the library's minimum Java level and run tests on a Java 17 JVM.

### Exercise 5: major version

A `.class` file has `major version: 65`. Which Java version does it correspond to? Can JVM 17 read it?

**Answer:** Major 65 is a Java **21** class file. A Java 17 JVM supports formats up to major **61**, so it cannot read major 65; attempting to load it throws `UnsupportedClassVersionError`.

### Exercise 6: keeping Java 17 APIs while using a JDK 24 compiler

Which command expresses intent better: `javac -source 17 -target 17 App.java` or `javac --release 17 App.java`?

**Answer:** `javac --release 17 App.java`, because it restricts Java 17 platform APIs as well, not just syntax and class format. Testing on the production runtime is still required.

## 23. Project Java-version decision checklist

1. **Identify the lowest supported runtime** based on customer requirements and security maintenance.
2. **Choose a compiler/toolchain** capable of building for that release.
3. **Set `--release N`** (or Maven/Gradle equivalent) instead of setting only source/target.
4. **Check `javac --help`** to verify the compiler still supports release N.
5. **Check syntax**: does source use `var`, records, sealed classes, or features newer than N?
6. **Check APIs**: what `@since` do methods/classes have? Are any Java APIs newer than N used?
7. **Inspect class major** of built artifacts rather than inferring from IDE settings alone.
8. **Inspect dependencies** and each library's minimum bytecode/API requirement.
9. **Run unit/integration tests on the real JVM N**, not solely on the build JDK.
10. **Verify container/production JDK**, modules, native libraries, and JVM flags.
11. **Do not overuse preview features** if supporting multiple runtime versions.
12. **Track JDK upgrades** and secure maintenance rather than keeping an unpatched runtime because of old config.
13. **Document separately** language/API/bytecode/runtime in build docs to prevent confusing numbers.
14. **Re-test when upgrading compilers**: newer compilers may change warnings/behavior while release target and runtime support must stay aligned with policy.

## Conclusion

In modern Java, **language version**, **permitted API version**, and **target JVM/class-file version** are three **distinct concepts**, even when they share the same release number.

- `--source N` limits **language syntax**.
- `--target N` sets **bytecode format**.
- **`--release N` controls syntax, supported Java SE/JDK APIs, and class-file target together**, making it the preferred option when enforcing platform compatibility.

The `String.indent` case highlights the hazard: a newer compiler can emit **major 55** class files with `-source 11 -target 11` while still referencing a **Java 12 API**, causing Java 11 runtime failures. `--release 11` catches that early.

Ultimately, `--release` neither controls third-party dependencies nor runs tests on the target JVM for you. **True compatibility** requires building for the right target, auditing dependencies, and **testing on the exact runtime your product commits to support**.

## Official references

- [Oracle Java SE 27 — `javac` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `--source`, `--target`, permitted APIs, supported-release limits, and Java Compiler API.
- [Java Virtual Machine Specification, Java SE 27 — classfile major versions](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html): table of Java versions and class-file majors 54, 55, 61, 65, 69, 71.
- [Java SE 17 — `String.indent(int)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#indent(int)): API introduced in Java 12, used to illustrate differences between language/target/API.
- [Java SE 21 — `Thread.ofVirtual()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html#ofVirtual()): Java 21 API, disallowed in a `--release 17` build.
- [Maven — Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html): `maven.compiler.release` configuration and differences from source/target.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): differences between compiler toolchain, `options.release`, and source/target compatibility.
- [Oracle Java SE 27 — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): recommendation to use `--release` when building for older platforms.
- [OpenJDK — JEP 247, Compile for Older Platform Versions](https://openjdk.org/jeps/247): design basis of `javac --release`.
