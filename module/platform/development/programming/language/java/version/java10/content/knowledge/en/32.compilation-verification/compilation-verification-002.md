# Compiling Java 10 Features with the Appropriate Source Version

## 1. Goal and Key Conclusion

When writing an application that uses **language features or APIs introduced in Java 10**, you must configure the **compiler** so that source code is checked against the intended Java version, produces the appropriate **class files**, and does not accidentally call APIs that exist only in newer JDKs.

**Preferred configuration for source targeting Java 10, when the current compiler supports release 10:**

~~~bash
javac --release 10 -encoding UTF-8 -d out10 SourceTenDemo.java
~~~

What `--release 10` means according to current `javac` documentation:

1. **Grammar and language rules** matching Java SE 10.
2. **Bytecode/class-file format** targeting Java 10 (**major version 54**).
3. **Java SE and JDK platform API surface** available for release 10, preventing accidental calls to APIs introduced in JDK 11 or later.

**Do not treat `-source 10 -target 10` as equivalent to `--release 10`.** The two older options only constrain language syntax and bytecode target; if compiled with a newer JDK, they may still allow calls to newer Java APIs that do not exist in a Java 10 JVM. This is a common cause of `NoSuchMethodError` or `NoClassDefFoundError` at deployment time.

**This does not mean you must install JDK 10 to run `javac --release 10`.** A newer JDK can compile targeting Java 10 **if** that release is still among its supported values. On the tested JDK 24.0.2, `--release 10` works. For other JDKs, check `javac --help` rather than assuming every future release retains all older targets.

Lesson objective: accurately understand how to choose source/release, distinguish **compiler JDK**, **language level**, **target bytecode**, **API level**, and **runtime JDK**, test Java 10's `var`, and configure modern Maven/Gradle builds.

## 2. Five Version Concepts That Must Be Separated

Suppose a build machine has JDK 24, the code uses `var`, and the application is expected to run on a Java 10 JVM.

| Concept | Practical Question | Example |
| --- | --- | --- |
| **Compiler JDK** | Which JDK is actually providing `javac`? | JDK 24 |
| **Source/language level** | Which release's syntax constructs are valid? | Java 10 |
| **Target class-file level** | Which JVM supports the `.class` major version? | Major **54** |
| **Platform API level** | Which release's JDK classes/methods does the compiler allow calling? | Java 10 with `--release 10` |
| **Runtime JDK** | Which JVM actually loads and executes the application? | JVM 10 or a compatible newer JVM |

**Common mistake:** seeing `major version: 54` and claiming every API in the program "is guaranteed to run on Java 10." **The class-file version addresses only part of compatibility**; you must still control Java platform APIs, third-party libraries, module boundaries, and runtime behavior.

Diagram:

~~~text
Build machine: JDK 24
        |
        v
javac --release 10
        |
        +-- Java 10 language rules
        +-- Java 10 platform API surface
        +-- class file major version 54
        |
        v
SourceTenDemo.class
        |
        +-- JVM 10: class format can be read
        +-- JVM 11, 17, 21, 24, 26: class format is normally supported
        |
        v
Actual execution still depends on libraries, APIs, and environment
~~~

Newer JDKs normally support bytecode from older JDKs, but **do not turn this diagram into a guarantee that every Java 10 application behaves identically on every newer JVM**: libraries, system properties, native code, reflection, security policies, and the environment can still cause differences.

## 3. What Important Features Did Java 10 Add for This Compilation Lesson?

### 3.1. `var` for Local Variables (JEP 286)

Java 10 introduced **Local-Variable Type Inference** into the language. You can write:

~~~java
var title = "Java 10";
var count = 3;
var names = new java.util.ArrayList<String>();
~~~

The compiler infers a **static type at compile time** from the initializer expression. `var` **is not dynamic typing** and does not turn Java into an untyped runtime language.

For example, the variable `title` above has type `String`, so you cannot arbitrarily assign an `Integer` object of a different type to it later.

According to current Java documentation, `var` is a **restricted type name**, not a general Java keyword. It has permitted positions and disallowed positions.

### 3.2. Positions Where `var` Can Be Used in Java 10

~~~java
// Local variable with initializer
var amount = 100;

// Traditional for-loop control variable
for (var i = 0; i < 3; i++) {
    System.out.println(i);
}

// Enhanced-for variable
for (var item : java.util.List.of("A", "B")) {
    System.out.println(item);
}
~~~

`var` can be used in certain other local positions with an initializer, such as resources in `try-with-resources` according to Java 10's supported semantics.

### 3.3. Positions Invalid for `var` in Java 10

~~~java
// NOT valid declarations:
var field = "x";                  // class field
var compute() { return 1; }      // method return type
void take(var param) { }         // method parameter
var missing;                      // missing initializer
var unknown = null;              // insufficient type to infer
~~~

These are **intentional counterexamples**, not code to paste into a compilable program.

### 3.4. `var` in Lambda Parameters Is a Java 11 Feature, Not Java 10

The syntax:

~~~java
java.util.function.Function<String, Integer> length =
        (var text) -> text.length();
~~~

has been supported since **Java 11 under JEP 323**, **not Java 10**. Therefore, `javac --release 10` must reject this syntax, whereas `javac --release 11` can compile it.

**Do not assume every use of `var` appeared in Java 10 just because JEP 286 was released then.** Use `--release 10` to detect this boundary automatically.

## 4. New Java 10 APIs Are Also Part of Compatibility Requirements

Beyond syntax, Java 10 also added APIs that a compilation lesson needs to illustrate:

~~~java
var snapshot = java.util.List.copyOf(source);
var selected = java.util.Optional.of("ready").orElseThrow();
~~~

- `List.copyOf(Collection)`: since **Java 10**, creates a `List` unmodifiable via `List` mutators and disallowing `null` elements.
- No-arg `Optional.orElseThrow()`: since **Java 10**, returns the value if present or otherwise throws `NoSuchElementException`.

Conversely:

~~~java
"   ".isBlank();
~~~

is the **`String.isBlank()` API from Java 11**. When compiling for Java 10, the compiler must detect that this API is absent.

This shows that the lesson **must not lock down only `var` syntax**. A program that uses no Java 11 syntax at all can still accidentally call a **Java 11 API** and fail on a Java 10 runtime.

## 5. `javac --release 10`: The Most Suitable Choice

The command:

~~~bash
javac --release 10 -encoding UTF-8 -d out10 SourceTenDemo.java
~~~

enforces three constraints simultaneously:

- **Language**: Java 10 syntax and earlier features.
- **Class-file target**: emits bytecode for Java 10.
- **Java platform APIs**: allows only Java SE/JDK APIs defined and exported for release 10.

The Oracle Java SE 26 `javac` documentation specifies that APIs are checked against the indicated release; `--release` **does not allow using options that break encapsulation to access JDK internal packages not exported in the target release**.

### Checking Whether the Compiler Supports `--release 10`

~~~bash
javac -version
javac --help
~~~

Look for the **Supported releases** line in the `--help` output. On JDK 24.0.2 in the test environment, release 10 is supported.

**Do not assume target "10" will be supported forever by every newer `javac`.** The Java SE 26 documentation states that the current compiler supports the current release and **a limited number of previous releases**, with the exact list obtained from command-line help.

### Why Not Use `-source 1.10`?

Since Java 9, releases are written as numbers like **9, 10, 11, 17**. Current configuration should be:

~~~text
--release 10
~~~

Do not use old version strings or invented forms like `1.10` to target Java 10. Pre-Java 9 version syntax is not appropriate for this release.

### Do Not Mix with `--source` or `--target`

~~~bash
javac --release 10 --source 10 SourceTenDemo.java
~~~

With current `javac`, this is an **option error**: `--release` cannot be used together with `--source` or `--target`.

Pick **one approach**:

~~~text
Preferred:
    --release 10

Only when there is a special reason, use:
    --source 10 --target 10
    + bind the exact Java 10 platform libraries
~~~

If `--release 10` is specified, you neither need nor are allowed to add `--target 10` just to "make sure the bytecode is right."

## 6. Comparing `--release 10` with `--source 10 --target 10`

| Feature | `--release 10` | `--source 10 --target 10` |
| --- | --- | --- |
| Accepts only Java 10 syntax or older | Yes | Yes |
| Produces Java 10 target class files | Yes | Yes |
| Restricts Java SE/JDK APIs to release 10 | **Yes** | **Not guaranteed**, if newer platform APIs are visible |
| Prevents `String.isBlank()` from Java 11 | **Yes** | No, if the compiler uses a newer JDK's APIs |
| Suitable for modern cross-compilation | **Recommended** | Only for special needs with explicit platform library control |
| Requires `--source`/`--target` alongside | No; in fact they conflict | Two flags specify two separate axes |
| Prevents all incompatible third-party libraries | **No** | No |
| Automatically tests on a real JVM 10 | **No** | No |

### Mechanism of "API Leak" When Setting Only Source/Target

Suppose you compile on JDK 24 and use `String.isBlank()` (Java 11):

~~~java
public final class ApiElevenDemo {
    public static void main(String[] args) {
        var text = "   ";
        System.out.println("blank=" + text.isBlank());
    }
}
~~~

- `javac --release 10 ApiElevenDemo.java`: **does not compile**, because the Java 10 platform API lacks `String.isBlank()`.
- `javac --source 10 --target 10 ApiElevenDemo.java` on JDK 24: **can compile successfully**, because Java 10 source allows `var`, and the compiler sees `String.isBlank()` from JDK 24's platform libraries.
- The class file from the second command still has **major version 54**.
- Running on **JDK 24**, it prints `blank=true`.
- Running on an **actual Java 10 JVM** when execution reaches the `String.isBlank()` call, the method does not exist, leading to a typical linkage error such as `NoSuchMethodError`.

**The compilation was tested on JDK 24.0.2 and run on JDK 24 itself. No JVM 10 was present in the test, so the runtime failure on Java 10 is explained by the API/linkage difference rather than claiming direct observation on JDK 10.**

`javac` also emits a warning when source 10 is used **without specifying matching system modules/platform classes**: there is a risk of generating class files that do not run properly on JDK 10.

With the Java 9+ module system, where appropriate you can supply matching platform classes for `--source`/`--target` via `--system`, but **`--release` is simpler and less error-prone** when the goal is simply Java 10 compatibility.

## 7. Complete, Compilable, and Runnable Java 10 Example

Save the file **`SourceTenDemo.java`** with the following content:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

public final class SourceTenDemo {

    public static void main(String[] args) {
        // Java 10: local-variable type inference.
        var source = new ArrayList<String>();
        source.add("Java");
        source.add("10");

        // Java 10 API: unmodifiable snapshot.
        var snapshot = List.copyOf(source);

        // Mutating source does not change elements in snapshot.
        source.set(0, "Changed");

        var chars = 0;
        for (var word : snapshot) {
            chars += word.length();
        }

        // Java 10 API: no-arg Optional.orElseThrow().
        var selected = Optional.of("ready").orElseThrow();

        System.out.println(
                "snapshot=" + String.join(" ", snapshot));
        System.out.println("chars=" + chars);
        System.out.println("optional=" + selected);
        System.out.println("elements=" + snapshot.size());
    }
}
~~~

### Step 1 — Create the Output Directory

~~~bash
mkdir out10
~~~

This command works in bash/zsh and PowerShell when the directory does not yet exist. `javac -d` should point to the prepared output directory.

### Step 2 — Compile with a Newer Compiler Supporting Release 10

~~~bash
javac --release 10 -encoding UTF-8 -d out10 SourceTenDemo.java
~~~

**Expected result:** compilation succeeds and `out10/SourceTenDemo.class` is created. `-encoding UTF-8` keeps source encoding consistent across machines and CI. This demo uses only ASCII in string literals, but Vietnamese or non-ASCII code requires declaring encoding explicitly.

### Step 3 — Run with the Installed JVM

~~~bash
java -cp out10 SourceTenDemo
~~~

**`stdout` actually verified on JDK 24.0.2:**

~~~text
snapshot=Java 10
chars=6
optional=ready
elements=2
~~~

Explanation:

1. `List.copyOf(source)` creates a list unmodifiable via its own mutators; calling `source.set(0, ...)` afterward does not change `snapshot` from `"Java"` to `"Changed"`.
2. `chars=6` because `"Java".length()==4` and `"10".length()==2`. This counts UTF-16 code units; for ASCII data it matches visible characters.
3. `Optional.of("ready").orElseThrow()` returns `ready`.
4. `snapshot.size()==2`.

**Do not claim the example ran on a real Java 10 JVM:** the experiment used **compiler and runtime JDK 24**. `--release 10` produces output targeting Java 10; strict compatibility requirements need an additional integration test on the target runtime.

### Step 4 — Inspect the Class-File Version

~~~bash
javap -verbose -classpath out10 SourceTenDemo
~~~

Look for the line:

~~~text
major version: 54
~~~

**Directly verified:** this command showed **major version 54** after compiling with `javac --release 10`.

According to the Java Virtual Machine Specification **Java SE 26**, Java 10 maps to **class file major 54**; Java 11 corresponds to 55, Java 17 to 61, Java 21 to 65, Java 24 to 68, and Java 26 to 70.

**Warning:** a `.class` file of version 54 can still call an API available only in Java 11 if you only used `-source/-target`. Therefore, **checking the major version alone is not enough to prove API compatibility**; use `--release` and test on the target runtime.

## 8. Negative Test: `--release 9` Must Reject Java 10 Code

Test with the same `SourceTenDemo.java`:

~~~bash
javac --release 9 SourceTenDemo.java
~~~

On the tested JDK 24.0.2, the compiler **returns an error**. Reasons include:

- Using `var` in local declarations, new syntax from Java 10.
- Calling `List.copyOf` and no-arg `Optional.orElseThrow()`, new APIs from Java 10.

Depending on the JDK/compiler, diagnostics may include a warning about `var` being treated as a type name in a Java 9 context, followed by `cannot find symbol` errors; **do not copy a single verbatim log** expecting every compiler version to print identically. What you must assert is a **non-zero exit code**.

### Why Is This Test Valuable?

It confirms that the code genuinely depends on the **Java 10 milestone**. If the program also compiled successfully with `--release 9`, your source might only use older features (which is not wrong, but does not prove Java 10 is the minimum required release).

On the other hand, when targeting Java 10 and accidentally using Java 11 syntax, `--release 10` blocks it at compile time.

## 9. Negative Test: Java 11 APIs Must Not Leak into Release 10

Save **`ApiElevenDemo.java`**:

~~~java
public final class ApiElevenDemo {

    public static void main(String[] args) {
        var text = "   ";
        System.out.println("blank=" + text.isBlank());
    }
}
~~~

**Using the right approach:**

~~~bash
javac --release 10 ApiElevenDemo.java
~~~

**Expected result:** the compiler rejects it because `String.isBlank()` is not found in the Java 10 API.

**Using the approach lacking API constraints:**

~~~bash
mkdir outLeak
javac --source 10 --target 10 -d outLeak ApiElevenDemo.java
~~~

On JDK 24.0.2, the second command **compiles successfully** with a warning about system modules. Inspecting it:

~~~bash
javap -verbose -classpath outLeak ApiElevenDemo
~~~

shows:

~~~text
major version: 54
~~~

When run on **JDK 24**:

~~~bash
java -cp outLeak ApiElevenDemo
~~~

produces:

~~~text
blank=true
~~~

**Lesson:** the compiler accepts Java 10 source syntax and emits class-file version 54, but **does not lock down the platform API**. If that bytecode is deployed onto a Java 10 JVM, `String.isBlank()` does not exist. Use `--release 10` to prevent this error during the build.

**Do not recommend the second compilation approach in new projects.** It is strictly a negative/contrast lab to demonstrate that `--source/-target` is insufficient.

## 10. Java 10 vs. Java 11 Boundary Test: Lambda with `var`

Save **`LambdaVarDemo.java`**:

~~~java
import java.util.function.Function;

public final class LambdaVarDemo {

    public static void main(String[] args) {
        Function<String, Integer> length =
                (var s) -> s.length();

        System.out.println("length=" + length.apply("Java"));
    }
}
~~~

With Java 10:

~~~bash
javac --release 10 LambdaVarDemo.java
~~~

**Expected result:** compilation fails, because `var` in lambda parameters was added in **Java 11**, not Java 10.

With Java 11:

~~~bash
mkdir out11
javac --release 11 -d out11 LambdaVarDemo.java
java -cp out11 LambdaVarDemo
~~~

**`stdout` verified on JDK 24:**

~~~text
length=4
~~~

**Do not infer from "Java 11 has `var` in lambdas" that "Java 10 also allows `var` in all parameters."** Java 10 allows **local-variable** type inference; lambda parameter support is a separate JEP in a different release.

## 11. Why Not Use `--enable-preview` for Java 10?

Some modern Java features are released in **preview** state and later finalized. However, **Local Variable Type Inference (`var`) in Java 10 is a standard feature**; no preview flag is needed.

The command:

~~~bash
javac --release 10 --enable-preview SourceTenDemo.java
~~~

on the tested JDK 24.0.2 **was rejected**. With that compiler, preview is only supported for the **current release 24**, not an older target like 10.

**Do not use preview flags to "unlock all features in older releases."** Compile with the exact `--release` you need to support and only use preview for the current JDK intentionally, with managed risk and the matching release at runtime.

When studying Java 10, `--release 10` alone suffices to use the features and APIs standardized in that release.

## 12. How Does Bytecode Compatibility Differ from API Compatibility?

A class file has a header containing **major/minor versions**. The JVM uses this to know whether it supports the class format.

| Java release | Class-file major |
| --- | --- |
| Java 8 | 52 |
| Java 9 | 53 |
| **Java 10** | **54** |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 24 | 68 |
| Java 26 | 70 |

**On an older JVM:** a major 54 class file cannot be loaded by a Java 9 JVM, which supports at most major 53. The typical error is `UnsupportedClassVersionError`.

**On a newer JVM:** the JVM can usually read a major 54 class file, but the program can still fail due to libraries, native dependencies, internal APIs, security policies, or changed runtime behavior.

**If using `-source 10 -target 10` on a newer JDK:** the compiler still produces major 54, yet **may emit a reference to a Java 11 method**. When a Java 10 JVM tries to link the nonexistent method, it fails with a **linkage error** even though the class-file header was accepted.

Therefore, three layers of verification are needed:

1. Compiler reports using **`--release 10`**.
2. `javap` confirms **major 54**.
3. Testing **on an actual Java 10 runtime** if that is a mandatory compatibility requirement, together with appropriate dependencies and workload.

## 13. Does Compiling with a Newer JDK Mean Using New Features?

**Not necessarily.** You can have JDK 17, 21, 24, or 26 installed to run builds while still enforcing language/API target 10.

Example:

~~~bash
javac --release 10 SourceTenDemo.java
~~~

If the compiler supports release 10, it validates against Java 10 rather than allowing `String.isBlank()` or `(var x) -> ...` lambda syntax from Java 11 just because it runs on JDK 24.

This is very useful when:

- A library project still needs to publish artifacts compatible with an older runtime.
- CI runs on a newer JDK with active maintenance/security patches.
- You need to prevent developers from accidentally using APIs newer than the compatibility contract.

**However, the compiler JDK and runtime JDK remain two different components.** Using JDK 24 to compile with `--release 10` is not equivalent to running unit/integration tests on a Java 10 JVM.

### Do Not Force Java 10 into Production Just for This Lesson

Java 10 is a historical release, not a current LTS branch. For new applications, choose a **supported, security-patched JDK** as the target runtime according to organizational policy.

Only set `--release 10` when Java 10 compatibility is a genuine, governed requirement with a testing plan. If a product requires Java 17 or 21+, trying to "force down to Java 10" prevents using needed modern APIs and creates support risks.

**Lesson goal:** how to compile properly **when** Java 10 compatibility is needed, not to promote deploying an obsolete runtime.

## 14. Blocked APIs and the Limits of `--release`

`--release` restricts **Java platform APIs** by version. The Oracle Java SE 26 documentation describes APIs in Java SE and JDK modules exported for the target release; internal/undocumented packages are not permitted simply because the compiler runs on a newer JDK.

Example:

~~~java
// Java 11 API:
"  ".isBlank();    // rejected under --release 10
~~~

### Warning About Java Internals

Internal packages such as `sun.*` or `jdk.internal.*` are not public contracts to import arbitrarily. Certain `--add-exports` flags can break encapsulation when compiling for the current release, but **`--release` targeting a modular release does not permit using `--add-exports` to widen the packages exported by the target release's Java SE/JDK modules**.

**Do not resolve a Java 10 compile error by bypassing module boundary checks or indiscriminately opening internal packages.** If a public API is needed, find an option supported in Java 10 or raise the declared minimum release.

### A Dependency Is Not a Java Platform API

`--release 10` **does not automatically verify that all third-party libraries** have class files and APIs compatible with Java 10. If a dependency was built for Java 17, the app may fail to load it on JVM 10 even if your own source compiled with `--release 10`.

**Therefore, inspect dependencies** (transitive dependencies, classifiers, shaded JARs), class-file major versions, compatibility matrices, and runtime tests. You can use `jdeps` as an additional check, though it does not cover every call path via reflection, service loading, or JNI.

## 15. Java Platform Module System When Targeting Java 10

Java 9 introduced the **Java Platform Module System (JPMS)**. Because Java 10 includes JPMS, a Java 10 application can use `module-info.java`, module path, and `requires` for modules appropriate to the release.

**Illustrative** example:

~~~java
module example.demo {
    requires java.base;
}
~~~

This is only a **`module-info.java` fragment**, not a runnable program with classes and packages. `java.base` is implicitly read by modules, so `requires java.base` is not required; it merely illustrates JPMS syntax.

### Issues When Compiling a Modular App

- Platform modules introduced **after Java 10** will not be available under `--release 10`.
- `--module-path` is for dependencies distributed as modules; `--class-path` is for traditional classpath dependencies.
- A module trying to access an unexported internal JDK package will be checked against module boundaries.
- You must test the **module graph**, packaging, and startup command; having a major 54 file does not prove module dependencies fit.

**Do not use legacy pre-module JDK flags** like bootclasspath tricks to force platform APIs, because Java 10 belongs to the modular era. If using `--source`/`--target` for a special reason, the Java SE 26 `javac` documentation prescribes `--system` for JDK 9+ platform classes; the simpler option remains `--release 10`.

## 16. Maven: Declaring the Right Target Release

In a Maven project using the modern **Maven Compiler Plugin**, the clearest approach is setting the `maven.compiler.release` property:

~~~xml
<project>
  <!-- Other project/model/dependencies sections per project -->
  <properties>
    <maven.compiler.release>10</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.16.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

This is a **configuration snippet illustrating `pom.xml` structure**, not a complete standalone POM ready to build without basic metadata, dependencies, and source files. Plugin version `3.16.0` is an example based on referenced Maven Compiler Plugin documentation; in real use, choose a plugin version meeting project policy and verify current documentation.

### Why Use `maven.compiler.release=10`?

With a `javac` that supports release 10, the Maven Compiler Plugin passes the corresponding configuration to:

- Allow only Java 10 syntax/source level.
- Emit target 10 bytecode.
- Use the Java 10 platform API surface.

Replacing it with:

~~~xml
<properties>
  <maven.compiler.source>10</maven.compiler.source>
  <maven.compiler.target>10</maven.compiler.target>
</properties>
~~~

sets only language/bytecode level and **is insufficient to prevent API leaks from a newer JDK**. Maven documentation recommends `release` over `source`/`target` when available.

### Distinguishing the Maven JVM from the Java Compiler/Toolchain

- `mvn -version` shows the JVM running Maven and environment info.
- The Compiler Plugin can invoke another JDK's `javac` when configured with toolchains or fork.
- `maven.compiler.release=10` only constrains source/API/bytecode; **it does not change the JVM running Maven** and does not create a Java 10 runtime for testing.

**Do not assume plugin changes verify compatible dependencies.** Use appropriate dependency checks and integration tests.

## 17. Gradle: Toolchains and `options.release` Serve Two Different Goals

Modern Gradle recommends using a **Java toolchain** to select compiler/runtime tools, and **`options.release`** to enforce a specific API/language/bytecode release.

Example **`build.gradle.kts`**:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(10)
    options.encoding = "UTF-8"
}
~~~

Meaning:

- Toolchain **JDK 17** uses the compiler from JDK 17 (when environment/Gradle is configured accordingly).
- `options.release.set(10)` compiles source/API/bytecode for Java 10, provided that `javac` supports target 10.
- Gradle build/test tasks can use the configured toolchain, but **tests run on JDK 17 do not replace tests on a Java 10 JVM**.

**Use a Gradle version that supports the build JDK and the project's Kotlin DSL syntax.** The snippet above illustrates configuration for the Gradle Java plugin, not a standalone runnable project without source files.

### Why `sourceCompatibility/targetCompatibility` Are Not Enough

~~~groovy
sourceCompatibility = '10'
targetCompatibility = '10'
~~~

This is the historically supported compatibility style in Gradle, yet current Gradle documentation emphasizes that it **does not block using newer JDK APIs**. In new projects, `options.release = 10` (or Kotlin DSL `options.release.set(10)`) is preferred for release control.

**Do not assume a Java 17 toolchain can build every dependency/plugin** of the project. Toolchains control the compiler; compatibility of plugins, build JVM, and libraries must still be verified.

## 18. CI: A Reproducible Build Pipeline

A pipeline should verify **target release**, **compiler JDK**, and **runtime tests**:

~~~text
1. Pin compiler JDK version/build + build tool version
2. Resolve and pin/lock dependencies
3. Compile with --release 10
4. Run compile-negative tests for features/APIs >10 (if building lab checks)
5. Inspect class major=54
6. Scan dependency bytecode/API compatibility
7. Run unit tests on the build JDK
8. Run integration/smoke tests on the target runtime if required
9. Package, store build metadata/manifest
10. Deploy with a supported runtime and monitor logs
~~~

For **products with a Java 10 compatibility contract**, running tests on a Java 10 JVM may require an isolated environment approved by the organization because the older runtime lacks current security updates. **Do not use an unsupported old runtime in a public production environment just to satisfy a compatibility test**.

### What Should Be Recorded in the Build Report?

- `javac -version` of the compiler.
- `javac --help` if target release support must be verified.
- Effective `release` from CLI/Gradle/Maven.
- `javap -verbose` class-file major output.
- Dependency graph / version lock.
- JDK used to run tests.
- Smoke/integration test results on the target runtime.
- Artifact checksum, timestamp, or build metadata required for reproducibility.

Do not merely log "built on JDK 24" and infer "the app requires Java 24"; a JDK 24 compiler can perfectly well **target Java 10**.

## 19. When Is `--release 10` Still Not Enough to Guarantee Compatibility?

### 19.1. Third-Party Libraries

Your main source may compile for Java 10 while a dependency `some-library.jar` was compiled with class major 61 (Java 17). When Java 10 loads that class, the runtime can throw `UnsupportedClassVersionError`.

Inspect both **direct and transitive dependencies**. Do not inspect only your main class.

### 19.2. Reflection and Dynamic Linking

Code may call `Class.forName("...")`, use reflection to access a class, or load plugins via `ServiceLoader`. Dependencies discovered only at runtime may not be caught by `javac --release` or a static scan.

### 19.3. Native Code / JNI

Native binaries, DLL/SO files, CPU architecture, and OS version may differ. `--release 10` does not make native dependencies compatible across runtimes.

### 19.4. Security and Truststore Changes

TLS cipher suites, `cacerts`, provider policies, and algorithm restrictions can change across JDKs. Bytecode target 10 does not freeze those runtime behaviors.

### 19.5. Multi-Release JARs

A JAR may contain classes under `META-INF/versions/...` with different bytecode targets. Inspect main classes and **version-specific classes** when needed. Do not conclude from a single checked file.

### 19.6. Annotation Processing and Code Generation

Generated sources may contain syntax or APIs newer than Java 10. Compile generated output under the same release constraints, and remember an annotation processor itself might require a newer compiler JVM to run.

### 19.7. Module Graph and `ServiceLoader`

A target runtime may lack suitable modules/dependencies or have a different packaging structure. Test the module graph and actual startup, not only the build.

**Rule of thumb:** `--release 10` is a **very strong guardrail for Java platform compatibility**, but **not complete proof that the entire artifact and deployment will run on every Java 10 JVM**.

## 20. Common Compile Errors and How to Handle Them

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `var` unrecognized with `--release 9` | Java 9 lacks local-variable inference | If Java 10 is required, use `--release 10` |
| `cannot find symbol: isBlank()` with `--release 10` | `String.isBlank` is from Java 11 | Use an appropriate Java 10 API or raise minimum release |
| Lambda `(var x) -> ...` rejected on release 10 | `var` for lambda parameters is from Java 11 | Use `x -> ...` or raise target if allowed |
| `--release` with `--source`/`--target` fails | Conflicting options | Keep only `--release 10` |
| `--enable-preview` with `--release 10` rejected on newer JDK | Preview applies only to the compiler's current release | Do not use preview for Java 10 |
| `javap` shows major 68 instead of 54 | Compiled with default JDK 24 or wrong config | Verify effective `--release 10` and output directory |
| Java 9 runtime reports `UnsupportedClassVersionError` | Class major 54 cannot be read by JVM 9 | Run on JVM 10+ as required, or compile 9-compatible code |
| Java 10 runtime reports `NoSuchMethodError` | Newer API leaked via source/target or dependency | Compile with `--release 10` and inspect dependencies |
| `java -cp out10 ...` reports `ClassNotFoundException` | Wrong classpath, package name, or output directory | Check `-d`, package, and `-cp` |
| Compiler reports release 10 not supported | Target retired from selected compiler/JDK | Use a supporting toolchain, check `javac --help` |
| IDE compiles but CI fails | IDE and CI use different JDK/release | Pin project SDK, compiler release, and build tool config |
| CI passes but production fails | Runtime/dependencies were not verified | Smoke test on target + dependency scan |

**Do not fix "API does not exist in Java 10" by removing `--release 10`.** That only hides the compile error and pushes the risk to runtime.

## 21. Distinguishing Compiler Errors, Class Loading Errors, and API Linkage Errors

### Compiler Error

For example, `String.isBlank()` under `--release 10`:

~~~text
Compilation failed
cannot find symbol: method isBlank()
~~~

This is an **illustrative error pattern**, not a character-for-character transcript of every compiler. Check the exit code and diagnostics of the running JDK.

### Class Format Loading Error

If the JVM does not support the `.class` major version:

~~~text
java.lang.UnsupportedClassVersionError
~~~

This is a **bytecode format** compatibility error and can occur before any method is invoked.

### Method Linkage Error

If the class format is acceptable but bytecode calls a method **absent at runtime**:

~~~text
java.lang.NoSuchMethodError
~~~

This can happen when code is compiled with older source/target and a newer API leaks in. The error may appear **when the code path executes and the method is linked**, not necessarily when the JVM first loads the class.

### Interpreting the Errors Correctly

- `UnsupportedClassVersionError`: class compiled for a JVM version that is too new.
- `NoSuchMethodError`: expected method is missing at runtime.
- `NoClassDefFoundError`: a class required by bytecode is unavailable or could not be initialized properly.
- `ClassNotFoundException`: class lookup (via reflective loading APIs) did not find the requested name.

**Do not infer the entire root cause from a single error name.** Check JVM version, classpath/module path, dependencies, and source/release configuration.

## 22. A Complete Verification Workflow on Your Machine

On a system with a newer JDK installed that supports release 10:

**Step 1 — Verify tools:**

~~~bash
javac -version
java -version
javac --help
~~~

**Step 2 — Create `SourceTenDemo.java` as in section 7, then compile:**

~~~bash
mkdir out10
javac --release 10 -encoding UTF-8 -d out10 SourceTenDemo.java
~~~

**Step 3 — Run with the current JVM:**

~~~bash
java -cp out10 SourceTenDemo
~~~

**Step 4 — Inspect bytecode:**

~~~bash
javap -verbose -classpath out10 SourceTenDemo
~~~

Locate `major version: 54`.

**Step 5 — Negative tests for syntax/API:**

~~~bash
javac --release 9 SourceTenDemo.java
javac --release 10 ApiElevenDemo.java
javac --release 10 LambdaVarDemo.java
~~~

These three commands **are designed to fail**. Do not treat them as something to "fix so the build goes green"; they verify the Java 9/10/11 boundaries.

**Step 6 — Check build tools:** Maven uses `maven.compiler.release=10`, Gradle uses `options.release.set(10)`.

**Step 7 — Runtime compatibility:** inspect dependencies and run tests on the appropriate target runtime; this is an additional step beyond `javac`.

### Separate Output Directories by Version

If compiling the same class name under multiple releases, use:

~~~text
out9/
out10/
out11/
~~~

Avoid leaving stale class files in the same directory and accidentally running the wrong artifact. In Maven/Gradle, `clean`, source sets, and test tasks must ensure output does not retain classes from another build config.

**You do not need to delete the entire repository** to inspect class-file versions; clean only the managed build output.

## 23. Self-Check Exercises

### Q1 — Right Tool

**Question:** On JDK 24, which flag should you use to compile code that uses `var` and restricts APIs to Java 10?

**Answer:** `javac --release 10` if supported by the compiler. It enforces Java 10 syntax, target class file, and platform APIs.

### Q2 — Is `--source` Enough?

**Question:** `javac --source 10 --target 10` produces class major 54; does that guarantee no Java 11 APIs are called?

**Answer:** No. Those two flags do not constrain platform APIs to release 10; `--release 10` or explicit matching platform libraries are needed.

### Q3 — Type of `var`

**Question:** After `var total = 5;`, can its type be changed to `String` in a later assignment?

**Answer:** No. The compiler inferred static type `int` at declaration; there is no dynamic typing.

### Q4 — Lambda

**Question:** Why is `(var value) -> value.length()` invalid under `--release 10`?

**Answer:** `var` in lambda parameters is **Java 11**, from JEP 323.

### Q5 — Java 10 APIs

**Question:** Can `List.copyOf` and no-arg `Optional.orElseThrow()` be used under `--release 10`?

**Answer:** Yes; both were introduced in Java 10.

### Q6 — Java 11 APIs

**Question:** Can `String.isBlank()` be used when targeting Java 10?

**Answer:** No. That API appeared in Java 11, so `--release 10` blocks it at compile time.

### Q7 — Bytecode

**Question:** Which class file major version corresponds to Java 10?

**Answer:** **54**.

### Q8 — Java 9 Runtime

**Question:** Can a major 54 class file run on JVM 9?

**Answer:** No; JVM 9 supports at most class major 53.

### Q9 — Flag Conflict

**Question:** Should you specify `--release 10 --source 10 --target 10` "to be sure"?

**Answer:** No. `--release` conflicts with `--source/--target`; `--release 10` alone suffices.

### Q10 — Build Tools

**Question:** What configuration should Maven/Gradle use to block newer Java APIs when targeting 10?

**Answer:** Maven `maven.compiler.release=10`; Gradle `options.release.set(10)` with an appropriate toolchain.

### Q11 — Newer Dependency

**Question:** Main source compiles with `--release 10`, but a dependency uses major 61. Is it safe on JVM 10?

**Answer:** No. JVM 10 cannot read major 61 dependency classes; you need a compatible dependency or a higher minimum runtime.

### Q12 — Runtime Testing

**Question:** Does compiling `--release 10` on JDK 24 and running successfully on JDK 24 prove it runs on a real JVM 10?

**Answer:** Not yet. The compiler checked Java platform APIs/language/bytecode, but runtime tests and dependency checks are still required if Java 10 compatibility is guaranteed.

### Q13 — Preview

**Question:** Do you need `--enable-preview` to use Java 10's `var`?

**Answer:** No; local-variable type inference has been a standard feature since Java 10.

### Q14 — Class-Major-Only

**Question:** Why isn't `javap major version: 54` enough to prove the application is truly Java 10 compatible?

**Answer:** Method references to Java 11 APIs or newer dependencies can still appear even in a major 54 file if compilation did not lock APIs with `--release`.

### Q15 — CI

**Question:** CI builds with JDK 21, local builds with JDK 17, both declaring `--release 10`. Is it still necessary to record the actual JDK version?

**Answer:** Yes. Pin toolchains/builds, verify supported targets and dependency/tool behavior so pipelines are reproducible and test results are unambiguous.

## 24. Checklist Before Publishing an Artifact Targeting Java 10

- [ ] Confirmed that the **Java 10 compatibility requirement** is genuine, not copied from an old config.
- [ ] Using a compiler JDK that supports `--release 10`.
- [ ] `--release 10` is present in `javac` or effective Maven/Gradle build config.
- [ ] Not mixing `--release` with `--source` or `--target`.
- [ ] Used `var` only in positions permitted in Java 10.
- [ ] Did not accidentally use `var` for lambda parameters (Java 11) or newer APIs.
- [ ] Verified `List.copyOf` and `Optional.orElseThrow()` are used per Java 10 APIs.
- [ ] Build contains no `String.isBlank()` or Java 11+ classes/modules outside the compatibility contract.
- [ ] Verified with `javap` that class major is **54**.
- [ ] Checked **all dependencies** (including transitive, generated code, shaded JARs).
- [ ] Checked module graph/classpath and JPMS constraints if using modules.
- [ ] Using consistent source encoding, e.g., UTF-8.
- [ ] No stale class files left in output after changing release.
- [ ] CI records compiler version, build tool version, and effective release.
- [ ] Unit tests run against the real build artifact.
- [ ] Runtime/integration tests run on the target JDK if strict compatibility is required.
- [ ] Not relying on JDK internals or APIs disallowed in the target release.
- [ ] Not equating compile success with runtime and production success.
- [ ] For new deployments, considered a **currently supported JDK** instead of the old Java 10 runtime.

## 25. Summary and Official Documentation

**To compile Java 10 features strictly within Java 10's source/API/bytecode boundaries, prefer `javac --release 10` on a compiler that supports release 10.** Java 10's `var` (JEP 286), `List.copyOf`, and no-arg `Optional.orElseThrow()` are accepted. Lambda `(var x) -> ...` syntax and `String.isBlank()` belong to Java 11 and are blocked when targeting Java 10.

**`--release 10` produces class-file major 54**, yet third-party dependencies and runtime tests must still be considered. `--source 10 --target 10` is insufficient to guarantee API compatibility. In modern Maven/Gradle, use the **release** properties instead of setting only source/target.

### Still-Applicable Official Sources

1. [Oracle Java SE 26 — `javac` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): `--release`, `--source`, `--target`, support for older releases, and Java platform API restrictions.
2. [OpenJDK — JEP 286: Local-Variable Type Inference](https://openjdk.org/jeps/286): `var` for local declarations since Java 10.
3. [OpenJDK — JEP 323: Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): adding `var` in lambda parameters in Java 11.
4. [Oracle Java SE 17 — Local Variable Type Inference](https://docs.oracle.com/en/java/javase/17/language/local-variable-type-inference.html): inferred static types and scope of `var`.
5. [Oracle Java SE 26 — JVMS, Java 10 class major 54](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html): mapping between release and class-file versions.
6. [Oracle Java SE 26 — `List.copyOf` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): "Since: 10".
7. [Oracle Java SE 26 — `Optional.orElseThrow()` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Optional.html#orElseThrow()): "Since: 10".
8. [Oracle Java SE 26 — `String.isBlank()` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#isBlank()): "Since: 11".
9. [Apache Maven Compiler Plugin — Set Compiler Release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): `maven.compiler.release` and why release is preferred.
10. [Apache Maven — Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html): source/target vs. release and compatibility.
11. [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): separating compiler toolchain and `options.release`.
12. [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): `sourceCompatibility`/`targetCompatibility` do not lock down old JDK APIs.
