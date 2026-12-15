# Distinguishing Source Language Configuration from Platform API Selection in Java

## 1. The Problem: Code with Java 10 Syntax May Not Run on Java 10

Consider the following code:

~~~java
public class Example {
    public static void main(String[] args) {
        var text = "  Java  ";
        System.out.println(text.strip());
    }
}
~~~

- `var` declares a local variable with an inferred type; this is a **Java 10 language feature** (JEP 286).
- `String.strip()` is a **standard library API method added in Java 11**.
- A JDK 17 compiler can understand that **syntax** and find `strip()` in the Java 17 library.
- However, a Java 10 JVM lacks `String.strip()`. If you only emit Java 10 bytecode while still linking against the Java 17 API, the application can fail with `NoSuchMethodError` when that call is reached.

This is a failure to distinguish **source syntax level** from **the platform APIs available on the target runtime**.

Key principle:

> **Valid syntax in a Java release does not prove that every class or method being called exists in that same release.**

To build an artifact targeting a specific Java runtime, you must verify **three layers**:

1. **Source language level**: which Java syntax features is the source code allowed to use?
2. **Class-file target level**: which JVM version can read the generated `.class` file format?
3. **Platform API level**: at compile time, which Java SE/JDK release's classes, methods, and fields may the code reference?

Beyond those three layers, you must also consider **third-party libraries**, **the actual runtime**, and application conditions such as the operating system, module configuration, or native libraries.

This lesson belongs to **Compilation and Verification** in the **Java 10** module. However, the core guidance uses `javac --release` and build tools **still supported on modern JDKs**. Java 10 is used to explain the introduction of `var` and compatibility failures, not recommended as a production runtime to deploy today.

## 2. Foundational Concepts

### 2.1. Source Level: What Syntax Does the Compiler Accept?

The `javac` command provides the option:

~~~text
--source <release>
-source <release>
~~~

For example, on a compiler supporting this target:

~~~bash
javac --source 17 MyProgram.java
~~~

`--source 17` instructs the compiler to enforce **Java 17 language rules**. It checks features such as switch expressions, records, pattern matching per the corresponding language level, reserved keyword usage, and syntax introduced after that level.

However, `--source` **does not automatically set the platform APIs** to Java 17 if you are running a JDK 25 compiler. Without configuring the platform APIs, the compiler can still see classes/methods from **the compiler's own platform** and accept a call that does not exist on the target runtime.

Nor does `--source` **automatically require every dependency** to support Java 17.

### 2.2. Class-File Target: Which JVM Can Read the Bytecode?

Option:

~~~text
--target <release>
-target <release>
~~~

Example:

~~~bash
javac --source 17 --target 17 MyProgram.java
~~~

`--target 17` produces bytecode using the class-file version for Java 17. JVMs older than Java 17 cannot read class files with major version 61.

Reference table of several **class-file major versions**:

| Java release | Class-file major |
| ---: | ---: |
| Java 8 | 52 |
| Java 9 | 53 |
| Java 10 | 54 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |
| Java 26 | 70 |

Note that a class with **major version 54** is a **necessary condition** for a Java 10 JVM to understand that bytecode format, **not a sufficient condition** to guarantee that the APIs called by the class exist in Java 10.

`--target` also does not alter dependency JARs, native libraries, or deployment environments. If an external JAR contains a class-file major version that is too new, an older runtime can still throw `UnsupportedClassVersionError` when loading that class.

### 2.3. Platform API Level: Does the Class/Method Exist in the Target Release?

Examples of APIs with specific release milestones:

| API / Component | Available Since | Notes |
| --- | ---: | --- |
| `java.util.List.of(...)` | Java 9 | Factory creating an unmodifiable list |
| `String.strip()` | Java 11 | Removes leading/trailing whitespace using Unicode semantics |
| `String.isBlank()` | Java 11 | Checks whether a string contains only whitespace |
| `Files.readString(Path)` | Java 11 | Reads a file into a string |
| `Stream.toList()` | Java 16 | Terminal operation returning an unmodifiable list |
| `java.util.HexFormat` | Java 17 | Converts hexadecimal data |

A program using only Java 10 syntax can still call `String.strip` or `Stream.toList` if the compiler sees Java 17+ APIs. **Platform API selection** must be constrained explicitly to avoid errors when deploying on Java 10.

### 2.4. Compiling JDK vs. Running JVM

Distinguish between:

- **Build JDK/toolchain**: the JDK providing `javac`, Java compiler APIs, annotation processors, and CI tools.
- **Target platform release**: the Java release the artifact claims to support.
- **Test JDK**: the actual JDK used to run unit/integration tests.
- **Production JVM**: the JVM version/build/vendor that will execute the artifact.

For example: using JDK 21 to compile with `--release 17`. Here the compiler is JDK 21, while source, bytecode, and platform APIs of the application target Java 17.

However, to confirm the real application operates properly, you must still **test on JVM 17** with real dependencies and configuration.

## 3. `--source`, `--target`, and `--release`: How Do They Differ?

Oracle Java SE 17/25/26 `javac` documentation describes:

| Option | Restricts Source Syntax | Restricts Class-File Version | Restricts Java Platform APIs |
| --- | --- | --- | --- |
| `--source 17` | **Yes** | Not the full target contract | **Not guaranteed** |
| `--target 17` | Does not fully enforce target source rules | **Yes** | **No** |
| `--source 17 --target 17` | **Yes** | **Yes** | **Not guaranteed** |
| `--release 17` | **Yes** | **Yes** | **Yes**, per documented APIs of release 17 |
| Using actual JDK 17 to compile and run | JDK 17 understands 17 syntax | Output matches compiler 17 | Compilation sees JDK 17 APIs |

**Conclusion:** When using a **newer JDK to build an artifact targeting an older runtime**, generally prefer:

~~~bash
javac --release 17 -d out MyProgram.java
~~~

The `--release` option sets **all three constraints simultaneously**: language level, class-file target, and **the supported Java SE/JDK APIs for the chosen release**.

### 3.1. `--release` Is Not Mere Shorthand for "source + target"

The following claim is **incorrect**:

~~~text
--release 17  ==  --source 17 --target 17
~~~

The left side also locks down **platform APIs**. The right side can compile code calling APIs newer than 17 when run on a newer JDK compiler without specifying matching Java 17 platform classes.

`--release` builds on the cross-compilation capability introduced by **JEP 247 — Compile for Older Platform Versions** (Java 9). `javac`'s internal mechanism supplies valid API signatures for the releases supported by the compiler.

### 3.2. `--release` Does Not Guarantee Compatibility for the Whole Application

`--release 17` does **not** automatically:

- Check the class-file version and APIs of **all third-party JARs** at runtime.
- Downgrade a dependency from Java 21 to Java 17.
- Guarantee JNI/native libraries run on the target OS/CPU.
- Guarantee reflection or dynamic class loading accesses only 17 APIs.
- Guarantee configuration resources, network services, databases, or module access match.
- Guarantee that a method with a valid API behaves identically across every vendor/build.
- Guarantee code generated by a build tool outside `javac` follows the same target.
- Replace integration tests and deployment smoke tests.

It is a **very useful compile-time constraint**, not an end-to-end compatibility certificate.

### 3.3. Which Releases Are Supported?

Each `javac` supports the current release and **a limited set of older releases**. Do not assume a very recent JDK will permit `--release 10` forever, or that an older compiler can select a release newer than itself.

To check the exact compiler in use and its supported values:

~~~bash
javac -version
javac --help
~~~

If you get `release version 10 not supported`, the reason is that **the compiler used does not support that release**; it does not mean Java 10 concepts were erased from Java. Choose **a toolchain/compiler supporting the target release** or adjust compatibility requirements per product policy.

## 4. Java 10: `var` Syntax and `String.strip` API from Java 11

### 4.1. Placing the Two Concepts Side by Side

Consider the program:

~~~java
public class SourceApiMismatchDemo {
    public static void main(String[] args) {
        var input = "  Java  ";
        System.out.println(input.strip());
    }
}
~~~

`var` was introduced in Java 10 for **local-variable type inference**. It is not a runtime type `var`; the compiler infers `String`.

`String.strip()` was introduced in **Java 11**. It cannot be called on Java 10's `java.lang.String`.

On **JDK 17** (or a newer compiler that still accepts Java 10 source/target), the command:

~~~bash
javac --source 10 --target 10 -d out-mismatch SourceApiMismatchDemo.java
~~~

can **compile successfully** because:

1. `var` syntax is valid at source level 10.
2. The compiler produces a Java 10 class file (major 54).
3. Running on JDK 17, the compiler still sees `String.strip()` in the **current platform API** because `--release 10` was not applied.
4. Compilation success does not imply a Java 10 runtime has that method.

`javac` may print warnings about the module system or target platform when using `--source`/`--target`. The wording and number of warnings depend on the JDK; do not treat warning text as canonical stdout.

### 4.2. `--release 10` Catches the Error Early

With **JDK 17 `javac`**, you can run:

~~~bash
javac --release 10 -d out10 SourceApiMismatchDemo.java
~~~

Expected result: **compilation fails** because `String.strip()` **is not in the Java 10 API**. The compiler typically reports it cannot find the corresponding `strip()` method; exact diagnostic text varies across JDK versions and locales, so **do not treat any verbatim error log as immutable output**.

This illustrates the practical benefit of `--release`: **preventing accidental use of post-target APIs right at compile time**.

Note: `--release 10` works only when `javac --help` confirms the compiler supports 10. This example uses JDK 17 so practice remains clear without maintaining an obsolete Java 10 runtime.

### 4.3. What Happens When Running on a Modern JVM?

If you compile with JDK 17 and run on a Java 17 runtime:

~~~bash
java -cp out-mismatch SourceApiMismatchDemo
~~~

then `String.strip()` **does** exist, so the program prints:

~~~text
Java
~~~

However, if you take that same major 54 class file to a Java 10 JVM, calling `String.strip()` can cause:

~~~text
java.lang.NoSuchMethodError: ... java.lang.String.strip()
~~~

This is an **illustrative error shape**, not a guarantee that the exact message or stack trace matches every HotSpot build.

This error demonstrates an artifact that **has a compatible class file but lacks a runtime API**. The JVM can still load the class, then fails at the point where it actually resolves the nonexistent method.

### 4.4. From Two Separate Targets to One Unified Configuration

~~~text
JDK 17 compiler
    |
    +-- --source 10 --target 10
    |      Language grammar: Java 10
    |      Class-file format: Java 10
    |      Platform API: may still be JDK 17
    |      => String.strip() can slip past compilation
    |
    +-- --release 10
           Language grammar: Java 10
           Class-file format: Java 10
           Platform API: Java 10
           => String.strip() is rejected at compile time
~~~

This is the most important distinction of this topic, and it applies identically when building on JDK 25 while targeting JDK 17, provided the compiler supports `--release 17`.

## 5. Runnable Java 17+ Example: Java 10 Syntax with a Java 11 API

Save the file **`SourceApiMismatchDemo.java`**:

~~~java
import java.util.List;

public class SourceApiMismatchDemo {

    public static void main(String[] args) {
        // var is source syntax introduced in Java 10.
        var raw = "  Java  ";

        // List.of is a Java 9 API, already present in Java 10.
        var languages = List.of("Java", "Kotlin");

        // strip appeared only starting in the Java 11 API.
        String cleaned = raw.strip();

        System.out.println("normalized=" + cleaned);
        System.out.println("count=" + languages.size());
        System.out.println("first=" + languages.get(0));
        System.out.println("languageFeature=var");
        System.out.println("apiFeature=String.strip");
    }
}
~~~

**Compile with JDK 17 or newer supporting release 17:**

~~~bash
javac --release 17 -encoding UTF-8 -d out17 SourceApiMismatchDemo.java
java -cp out17 SourceApiMismatchDemo
~~~

**Exact stdout:**

~~~text
normalized=Java
count=2
first=Java
languageFeature=var
apiFeature=String.strip
~~~

### 5.1. Why Does It Run Smoothly on JDK 17?

- `var raw` infers `String` under Java 10+ syntax.
- `List.of(...)` is an API present since Java 9; it returns a two-element list.
- `String.strip()` has existed since Java 11 and remains supported in Java 17.
- `--release 17` allows all of those features.
- The program does not depend on environment, clock, filesystem, or network, so stdout is deterministic.

### 5.2. Now Try Compiling for Java 10

On **JDK 17**, try:

~~~bash
javac --release 10 -d out10 SourceApiMismatchDemo.java
~~~

The command **must fail at compile time** because `strip()` does not exist in the Java 10 platform API, even though `var` and `List.of` are valid for this release.

Compare with using source/target only:

~~~bash
javac --source 10 --target 10 -d out-unsafe SourceApiMismatchDemo.java
~~~

On JDK 17, this command **can succeed** and generate a Java 10 class file. Do not interpret **compile success** as "Java 10 APIs were verified"; compilation is seeing JDK 17 APIs.

**Do not run Java 10 in production just to observe this error.** If a real project requires a supported runtime, pick a target such as Java 17/21/25 and apply the same `--release` verification technique.

### 5.3. Fixing the Code for Genuine Java 10 Compatibility

Replace:

~~~java
String cleaned = raw.strip();
~~~

with:

~~~java
String cleaned = raw.trim();
~~~

`String.trim()` existed prior to Java 10. However, `trim` and `strip` **are not completely equivalent regarding Unicode whitespace rules**. Make this substitution only when that behavior satisfies product requirements.

This is critical during migration: fixing an **API availability** error must not inadvertently alter application semantics.

## 6. Second Example: `--release 10` for Code Using Only Java 10 APIs

The next program uses:

- `var`: Java 10 language feature.
- `List.of`: Java 9 API.
- `String.join`: pre-Java 10 API.
- No `String.strip` or post-Java 10 APIs.

Save **`PortableJava10Demo.java`**:

~~~java
import java.util.List;
import java.util.Locale;

public class PortableJava10Demo {

    public static void main(String[] args) {
        var names = List.of("Ada", "Lin");

        System.out.println(
                "names=" + String.join(",", names));
        System.out.println("count=" + names.size());
        System.out.println("firstUpper="
                + names.get(0).toUpperCase(Locale.ROOT));
    }
}
~~~

Compile on **JDK 17 `javac`**:

~~~bash
javac --release 10 -encoding UTF-8 -d out10 PortableJava10Demo.java
java -cp out10 PortableJava10Demo
~~~

**Exact stdout on Java 17+:**

~~~text
names=Ada,Lin
count=2
firstUpper=ADA
~~~

### 6.1. What Is Verified?

`--release 10` ensures the compiler permits only Java 10 syntax and Java platform APIs appropriate for release 10, while generating a Java 10 target class file.

The program runs on Java 17 because the newer runtime supports the compiled bytecode constructs and older APIs in use.

However, running on Java 17 **does not replace** testing on Java 10 if the application has a real Java 10 compatibility requirement. Java 10 is no longer a widely maintained production runtime choice; for new systems, choose a still-supported JDK release per organizational policy.

### 6.2. Why Use `Locale.ROOT`?

`String.toUpperCase(Locale.ROOT)` ensures deterministic example output, avoiding uppercase differences across locales such as Turkish. This is a small detail, yet helpful when documenting **exact stdout** in learning materials or CI tests.

### 6.3. Inspecting the Class-File Version

Use the JDK's `javap`:

~~~bash
javap -verbose out10/PortableJava10Demo.class
~~~

In the class-file info section, you will see:

~~~text
major version: 54
~~~

This is Java 10's major version. Note that the remaining lines of `javap -verbose` vary by compiler and environment; there is no need to compare the entire output.

For a file compiled successfully with `--release 17`, the class-file major will be **61**. Reading the major version alone **does not** tell you whether referenced platform APIs were properly constrained.

## 7. Example of a Newer API Without Newer Syntax

Even without `var`, you can run into the exact same bug.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

public class SimpleApiGap {
    public static void main(String[] args)
            throws Exception {
        String data = Files.readString(
                Path.of("notes.txt"));
        System.out.println(data.length());
    }
}
~~~

In this example:

- The class/method/exception syntax is completely traditional.
- `Files.readString` and `Path.of` are **Java 11** APIs.
- If you specify source/target 8 or 10 on a modern JDK **without locking down platform APIs**, the code can compile even though the old runtime lacks those methods.
- `javac --release 10` rejects those Java 11 APIs on a compiler supporting release 10.

This is **illustrative code that depends on environment data**, because `notes.txt` must exist. No exact stdout is listed for it; the complete runnable examples in sections 5 and 6 require no external file.

### 7.1. Common Runtime Errors

| Symptom | What Likely Went Wrong | Example |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Class-file major is newer than JVM capability | Java 17 class running on Java 11 |
| `NoSuchMethodError` | Bytecode calls a method missing in loaded runtime | `String.strip` on Java 10 |
| `NoClassDefFoundError` | Required class cannot be found during linking/loading | Missing runtime dependency |
| `ClassNotFoundException` | Reflective loader cannot find requested class name | `Class.forName` with missing class |
| `IllegalAccessError` | Access control/linkage mismatch | Changed package/module visibility |
| `NoSuchFieldError` | Binary signature/field mismatch | Compiled against newer dependency, older library at runtime |

Not all of these errors come from `--source`/`--target`; dependencies, JAR shadowing, module path, class loaders, and package relocation can also cause them. Diagnose the exact error and classpath before changing compiler flags.

## 8. Why Does `--release` Check Platform APIs Too?

### 8.1. Background: JEP 247

**JEP 247 — Compile for Older Platform Versions** added `--release` to `javac` in Java 9. Previously, cross-compiling with `-source`/`-target` required configuring matching platform classes manually, or the compiler could accidentally use newer APIs.

`--release` gives the compiler a **view of the public, documented APIs** present in the target release, in addition to choosing language grammar and class-file version.

When specifying:

~~~bash
javac --release 17 -d build/classes MyProgram.java
~~~

the compiler rejects calls to Java platform APIs introduced after Java 17. This is especially useful when **CI runs on JDK 25** while the product still targets **JDK 17**.

### 8.2. It Is Not Bytecode Rewriting

`--release` does not rewrite calls to newer APIs into equivalent implementations for older JVMs. Since `String.strip` does not exist on Java 10, `--release 10` **fails compilation** rather than synthesizing a Java 10 version of `strip`.

Proper fixes are:

- Use an API that exists in the target release and verify semantics match.
- Write and test a custom replacement implementation.
- Select a dependency supporting that release.
- Raise the **runtime baseline** on schedule when newer features are required.

### 8.3. Module System and API Exports

Since Java 9, the Java Platform Module System organizes APIs into modules with explicit exports.

When using `--release` for a module-enabled release, the compiler also restricts Java SE/JDK APIs to that release's exports. Per Oracle `javac` docs, `--add-exports` cannot be used to **widen** packages in Java SE/JDK/system modules that are unexported in the target release's platform API view.

**Do not use internal APIs such as `sun.*` or `com.sun.tools.javac.*` as a workaround** to build a "Java 10 compatible" app. Internal APIs can change and are not guaranteed by the Java SE contract.

### 8.4. Do Not Use `--release` Together with `--source`/`--target`

The following commands are **invalid**:

~~~bash
javac --release 17 --source 17 MyProgram.java
javac --release 17 --target 17 MyProgram.java
~~~

Per `javac` documentation, `--release` cannot be combined with `--source` or `--target`. One option already covers both responsibilities plus API checking, so do not duplicate them.

### 8.5. Preview Language Features

`--enable-preview` is used when intentionally developing with a preview feature supported by the JDK. Source/release constraints for preview depend on the current compiler; typically preview applies only to **the compiler's current release**, not an arbitrary older release.

Do not treat `--enable-preview` as a trick to bypass `--release 17` and sneak Java 25 APIs into a Java 17 artifact. Preview features also require runtime flags and carry the risk of changing across releases.

## 9. Java Platform APIs Differ from Third-Party Dependencies

`--release 17` restricts **Java SE/JDK platform** APIs. It does not guarantee every dependency on `--class-path` or `--module-path` is compatible with Java 17.

Illustrative scenario:

~~~text
App:
  --release 17
  compiles to class-file major 61

Dependency util.jar:
  compiled with Java 21
  has class-file major 65

Runtime:
  Java 17

App classes can be read by the JVM,
but when loading a class from util.jar with major 65,
the Java 17 runtime can report UnsupportedClassVersionError.
~~~

A dependency can also be compiled to bytecode 17 while **calling an API available only on Java 21** if the JAR author misconfigured their build similarly.

### 9.1. Inspect the Entire Dependency Graph

- Choose dependency versions declaring a matching **minimum supported Java version**.
- Check transitive dependencies and code-generation plugins.
- Have CI resolve dependencies from repositories with appropriate locks/version control.
- Verify runtime module/classpath aligns with the release configuration.
- Run integration tests on the **lowest** runtime the application claims to support.
- If building a fat JAR or shaded JAR, check that packaged classes have valid major versions and dependencies are not silently replaced with wrong versions.

The compiler cannot prove that every reflective call, dynamic proxy, service loader, or native library will run on the target JDK.

### 9.2. Library APIs Have a Different Lifecycle from Java SE APIs

A library might expose the same `Client.send()` method signature across versions while its implementation relies on a newer JDK API. Simply calling `Client.send()` in your source does not guarantee the current JAR actually runs on the lowest supported JDK.

Thus, there are **two distinct tasks**:

1. Constrain Java SE platform APIs with `--release`.
2. Constrain dependencies and behavior via dependency metadata, CI tests, and static checks when needed.

### 9.3. Reflection Can Bypass Static `--release` Checks

~~~java
Class<?> type = Class.forName(
        "some.optional.platform.ClassName");
~~~

The class name is a string; the compiler cannot resolve arbitrary runtime values. `--release` is not a full reflection graph analyzer. Code must check runtime feature availability or use proper abstractions for optional features.

**Do not use reflection blindly to evade release checks.** Which releases a program runs on must be verified on that JVM.

## 10. Configuring Maven to Distinguish Language and API Properly

With modern Maven Compiler Plugin, Apache Maven documentation recommends using the `maven.compiler.release` property or `release` configuration for Maven 3; Maven 4 introduces declaring source target versions in a `sources` structure, depending on the plugin version.

Partial **Maven 3 POM** configuration:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>platform-api-check</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Meaning:** Maven invokes `javac` with target release 17, enforcing Java 17 source grammar, bytecode, and Java platform APIs. This configuration does not force Maven itself to run on JDK 17: Maven may run under JDK 21/25 or use a separate toolchain.

In real projects, always pin a Maven Compiler Plugin version suitable for your environment/CI and inspect the effective POM. The snippet above is a minimal POM illustrating compiler settings, omitting test plugins, dependencies, and application packaging.

### 10.1. Setting Only Source and Target in Maven Is Not Enough

Example:

~~~xml
<properties>
    <maven.compiler.source>17</maven.compiler.source>
    <maven.compiler.target>17</maven.compiler.target>
</properties>
~~~

This expresses syntax/bytecode only and **does not automatically constrain Java platform APIs** when building with a newer JDK. Therefore, prefer `maven.compiler.release` when enforcing an API target.

### 10.2. Maven Toolchains Differ from `release`

Maven Toolchains select a **specific JDK to run the compiler/tools**, whereas `release` selects the **source+bytecode+platform API view** of the artifact.

Example:

~~~text
Build toolchain: JDK 21
maven.compiler.release: 17

Compiler executes using JDK 21
Source grammar: Java 17
Class-file: Java 17
Java platform API: Java 17
~~~

Both mechanisms complement one another. Toolchains control the compiler environment; `release` protects the artifact's compatibility target.

### 10.3. Maven 4 Introduces `sources/targetVersion`

Apache Maven Compiler Plugin 4.x docs introduce the form:

~~~xml
<sources>
    <source>
        <targetVersion>17</targetVersion>
    </source>
</sources>
~~~

This syntax requires **Maven 4 and compiler plugin 4.x**. Do not drop it into a Maven 3 POM without upgrading the build stack. For Maven 3 projects, `maven.compiler.release` remains clear and supported.

## 11. Configuring Gradle: Toolchain and `options.release` Do Two Different Things

Gradle provides **Java toolchains**, `sourceCompatibility`, `targetCompatibility`, and `JavaCompile.options.release`. According to current Gradle documentation, for safe cross-compilation you should **combine toolchain and release** rather than setting only source/target.

Example **build.gradle.kts**:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Meaning:

- Toolchain requests the **JDK 21 compiler**.
- `options.release = 17` requests compiling against Java 17 language rules, class-file target 17, and **Java 17 platform APIs**.
- The project still needs compatible dependencies and Java 17 runtime tests.

This snippet uses current **Gradle Kotlin DSL**. How Gradle discovers/downloads JDK toolchains can depend on configured repositories, CI environment, and appropriate permissions; do not assume auto-download works on every machine.

### 11.1. `sourceCompatibility` Does Not Replace `release`

~~~kotlin
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
~~~

These two properties map to `-source` and `-target`. They **do not lock down platform APIs** like `options.release`. When compiling with JDK 21, a project can accidentally call a Java 21 API unavailable on runtime 17.

### 11.2. A Gradle Toolchain Does Not Automatically Lower Platform APIs

If you configure only a JDK 21 toolchain without `release`, compilation tasks typically default to the JDK 21 toolchain's source/target or existing defaults. **Do not** assume a toolchain knows your app must support Java 17.

Two separate questions should be answered explicitly in build policy:

~~~text
Which JDK runs the compiler?       => toolchain
Which Java must the app run on?    => options.release
~~~

### 11.3. Do Gradle Source/Target Settings Still Have Uses?

Yes, in special cases or legacy projects. However, whenever `options.release` is available, it is normally the **clearer and safer** constraint for cross-compilation. Avoid mixing conflicting settings; pick a controlled baseline Java release.

## 12. Verifying Artifact and Runtime After Compilation

### 12.1. Check Which JDK Is Actually Running

Commands:

~~~bash
java -version
javac -version
javac --help
~~~

Run them both locally **and on CI**. Sometimes `java` points to JDK 17 while `javac` points to JDK 21 due to differing `PATH`/`JAVA_HOME`. A successful local build does not prove the production pipeline uses the same compiler.

### 12.2. Check Class-File Version

~~~bash
javap -verbose out17/SourceApiMismatchDemo.class
~~~

Look for:

~~~text
major version: 61
~~~

This means only that the class file uses the Java 17 format. It is not enough to prove API compatibility: verify compilation used `--release 17` (or matching runtime APIs) and that tests exist.

### 12.3. Inspect Dependencies

- Run Maven/Gradle dependency tree checks to catch unexpected JARs.
- Read the minimum Java runtime published by maintainers.
- Check class-file versions of packaged classes (using `javap`/build checks).
- Pay special attention to libraries using reflection, native code, or bytecode generation.
- If building a **multi-release JAR**, verify `META-INF/versions/` entries are not loaded on the wrong runtime.

### 12.4. Test on the Minimum Supported Release

If the product declares Java 17 support, CI should have a job **running tests on an actual JDK 17**. You can then add newer JDKs supported by your organization.

One strategy:

~~~text
Compile JDK 21 / --release 17
  |
  +-- Unit tests on JDK 17        [minimum runtime]
  +-- Integration tests on JDK 17
  +-- Tests on JDK 21             [newer supported runtime]
  +-- Security/dependency checks
  +-- Deployment smoke test
~~~

This catches many issues the compiler cannot foresee: incompatible libraries, module access, reflective calls, OS-dependent code, behavioral differences, and launcher configuration.

### 12.5. When Execution Fails, Classify the Cause Before Fixing

If you see `UnsupportedClassVersionError`, inspect the class-file major version and runtime version first; do not rush to rewrite source code.

If you see `NoSuchMethodError`, check:

1. Does the method belong to the Java platform or a third-party library?
2. Which JDK and flags compiled the code?
3. Where did the actual runtime load the class/method from?
4. Is there a dependency version mismatch between build and run?
5. Is reflection, a class loader, or a plugin shadowing the intended class?

Only after confirming **the platform API is newer than the runtime** should you attribute it directly to missing `--release` constraints.

## 13. Annotation Processing, Code Generation, and Other Boundaries

### 13.1. Annotation Processors Run on the Build JDK

Annotation processors may run on a newer compiler/JDK even when the app targets an older runtime. Two separate things must be verified:

- **Processor tool:** is it compatible with the compiler/build JDK?
- **Generated sources/classes:** do they conform to the target artifact's `--release`?

`--release` checks code compiled by `javac` in the configured compilation task, but cannot ensure third-party tools generating bytecode outside the compiler target the right version. If a framework generates classes at runtime with ASM/Byte Buddy, check target class-file versions and API dependencies.

### 13.2. Generated Code Using Newer APIs

An annotation processor might generate:

~~~java
// Java 17 code using a valid Java 17 API.
String hex = java.util.HexFormat
        .of().toHexDigits(255);
~~~

`HexFormat` was introduced in Java 17, so if targeting Java 11, `--release 11` must reject generated source referencing `HexFormat`. The project must choose a compatible generator or raise the runtime baseline.

### 13.3. JNI and Native Libraries

`--release` does not ensure matching C/C++ system library versions, ABIs, or architectures. If an application uses JNI, verify OS, libc, CPU architecture, and native resources separately.

### 13.4. Module Path and Classpath

`--release` locks down the **platform API view**, while classpath/module path hold separate libraries. A module may require a higher Java version than the target; compiler flags do not convert those modules into compatible versions.

When using Java modules, avoid applying `--add-exports` to bypass access controls into internal JDK APIs; in particular, with `--release` targeting JDK 9+, `javac` enforces restrictions on widening exports.

## 14. Easily Overlooked Limits of `--release`

| What `--release` Controls | What It Does Not Control |
| --- | --- |
| Target release Java grammar | Runtime configuration / environment data |
| Class-file target version | OS architecture and native libraries |
| Java SE/JDK platform APIs permitted by the compiler | Third-party APIs and transitive JARs |
| Platform modules/exports for the compile view | Reflection/dynamic loading not statically analyzable |
| Flagging post-target APIs in compiled source | Runtime API behavior across every vendor |
| Catching incompatible source at compile time | Business logic correctness |
| Blocking certain internal API uses | Security vulnerabilities in dependencies |
| Enabling reproducible compatibility policy | Running tests on the minimum runtime |

### 14.1. `--release` Does Not Bundle the Target Java Runtime

The command:

~~~bash
javac --release 17 MyProgram.java
~~~

does not embed JDK 17 inside a JAR, install a JRE, or change `java -version`. Deployment still needs an appropriate JVM.

### 14.2. `--release` Does Not Freeze Java API Behavior

A method present since Java 8 can still have documented implementation/behavior changes or differences tied to OS, timezone, locale, and security policies. Compilation confirms only that the method/type is valid under the API model, not business behavior.

### 14.3. `--release` May Not Work for Very Old Targets

Each compiler has a finite list of supported releases. When a target is too old, you may need an appropriate toolchain or to raise the baseline. Do not drop `--release` simply to silence errors and claim the artifact is compatible.

### 14.4. `--release` and Internal APIs

`--release` exposes only documented, publicly supported platform APIs. It does not guarantee code relying on an internal package or JDK implementation detail will continue to compile. Such errors are usually **a signal to fix internal API dependencies**, not a reason to disable checks.

## 15. Guide to Migrating from `source/target` to `release`

### Step 1 — Inventory Current Versions

- Which JDK runs the build (JDK 17, 21, 25...)?
- Where are `--source` and `--target` configured (CLI/Maven/Gradle/IDE)?
- What is the minimum runtime promised by the product?
- Are there multi-release JARs or multiple modules with differing targets?
- Do dependencies require a newer JDK?

### Step 2 — Choose the Minimum Supported Java Runtime

For example, the system supports Java 17 and above. That decision should rest on maintenance policy, dependency support, and production environments, not merely because a developer happens to have JDK 25 installed.

### Step 3 — Switch Compiler Settings to `--release`

CLI:

~~~bash
javac --release 17 -d out17 MyProgram.java
~~~

Maven 3:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Gradle Kotlin DSL:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Select a compiler/toolchain that **supports** release 17; in complex builds, inspect effective compiler arguments.

### Step 4 — Fix Accidental API Usage

If code accidentally calls `String.formatted` (Java 15) while targeting Java 11, `--release 11` catches the error. Then:

- Replace with `String.format` if semantics match.
- Or raise the runtime baseline if the new feature is needed.
- Or maintain API compatibility via abstraction and explicitly versioned artifacts.

**Do not** revert to `--source 11 --target 11` just to let a post-11 call slip past compilation and fail upon deployment.

### Step 5 — Test on the Minimum Runtime and Update CI

Run unit/integration/smoke tests on the actual target JDK. Pay special attention to dynamically loaded modules, dependencies, and native libraries.

### Step 6 — Review Release Policy Periodically

When upgrading the compiler JDK, the list of supported `--release` values may change. Check `javac --help` in CI. Also review dependency minimum JDK requirements and support windows so builds do not succeed while targeting a runtime baseline no longer supported by your organization or vendors.

## 16. Common Misconceptions

| Misconception | Reality | Fix |
| --- | --- | --- |
| "`--source 10` means only Java 10 APIs are used." | Restricts language grammar only | Use `--release 10` on a supporting compiler |
| "`--target 10` guarantees any app runs on Java 10." | Class-file format only | Lock APIs and test runtime |
| "`--release` is just shorthand for source+target." | It also locks platform APIs | Prefer `--release` |
| "Code using only old syntax always runs on old Java." | It may call newer APIs | Check each method's API release |
| "Bytecode major 54 is enough to run on Java 10." | APIs/dependencies may be missing | Cross-compile with the right release |
| "A JDK 25 compiler naturally supports all prior releases." | Only a finite set is supported | Run `javac --help` |
| "`NoSuchMethodError` is always Java SE's fault." | May be a dependency version mismatch | Check classpath/runtime |
| "Toolchain 21 automatically enforces API 17." | Toolchain picks JDK, not release 17 | Configure release separately |
| "Maven source/target is enough to block new APIs." | Does not lock platform APIs | `maven.compiler.release` |
| "Gradle `targetCompatibility` guarantees old APIs." | No | `options.release` |
| "Release 17 downgrades a Java 21 dependency to 17." | Third-party JARs stay unchanged | Choose compatible dependencies |
| "Release 17 bundles JRE 17 in the artifact." | No | Deployment selects runtime |
| "Preview brings new APIs back to older JVMs." | Not a backporting mechanism | Use supported APIs |
| "`--release` and `--source` can be combined." | No | Use release alone |
| "Java 10 `var` is an `Object` type." | `var` is compile-time local type inference | Check the inferred type |
| "`List.of` is a newly added Java 10 API." | `List.of` is from Java 9 | Read the Javadoc `@since` field |
| "`String.strip` has existed since Java 10." | Added in Java 11 | Change API or raise target |
| "A newer runtime JVM always stays compatible with every lib." | Behavior/modules/dependencies can change | Use a test matrix |
| "Compiler success certifies production operation." | Compilation does not check production | Run integration/smoke tests |

## 17. Code Review and CI Checklist

### Developer

- [ ] Identified the minimum Java runtime supported by the product.
- [ ] Distinguished source grammar, class-file target, and platform API.
- [ ] Used `javac --release` when building with a newer JDK for an older runtime.
- [ ] Did not assume `--source` restricts Java platform APIs.
- [ ] Did not assume `--target` downgrades dependencies.
- [ ] Checked API `@since` in Javadoc when suspecting a method is too new.
- [ ] Avoided unsupported internal APIs to bypass module exports.
- [ ] Checked annotation processors and generated code.
- [ ] Avoided Java preview features for a different baseline.
- [ ] Added unit tests for behavioral equivalence when replacing APIs.

### Build/CI

- [ ] Pinned build JDK/toolchain vendor and build when reproducibility matters.
- [ ] Ran `javac --help` to confirm the compiler supports the release.
- [ ] Configured `maven.compiler.release` or Gradle `options.release`.
- [ ] Avoided conflicting source/target and release settings.
- [ ] Built/tested with controlled dependency versions.
- [ ] Tested on the actual minimum supported runtime.
- [ ] Checked class-file versions of JARs (especially transitive/fat JARs).
- [ ] Checked runtime modules, classpath, and native dependencies.
- [ ] Avoided compiling on a newer JDK and deploying on an older JDK without tests.
- [ ] Documented policy when changing the minimum Java version.

### Self-Check Questions

**Q1.** What does `javac --source 17` restrict?

**A:** Java source syntax per the Java 17 language rules; it does not automatically lock down all compiler Java platform APIs to Java 17.

**Q2.** What does `javac --target 17` do?

**A:** Selects a class-file format compatible with Java 17; it does not prove used methods/classes exist in Java 17.

**Q3.** What does `javac --release 17` add compared to source/target?

**A:** Constrains the allowed Java SE/JDK platform APIs to release 17.

**Q4.** Why do `var` and `String.strip` form a Java 10 example?

**A:** `var` is Java 10 syntax; `String.strip` is a Java 11 API, so the code can be syntactically valid yet fail the Java 10 API target.

**Q5.** With JDK 17 `javac`, can `--source 10 --target 10` compile code calling `String.strip`?

**A:** Possibly yes, because the compiler sees newer APIs without being locked to Java 10.

**Q6.** Why does `--release 10` reject that same code?

**A:** The Java 10 platform API does not have `String.strip()`.

**Q7.** Does class-file major 54 guarantee an artifact runs on Java 10?

**A:** No. It indicates only that the class-file encoding matches; APIs or dependencies may still be absent.

**Q8.** Does `--release 17` check a third-party JAR compiled with Java 21?

**A:** It does not automatically safeguard the entire dependency graph; check JAR versions and run runtime tests.

**Q9.** Do Gradle toolchain JDK 21 and `options.release=17` conflict?

**A:** No. Toolchain picks the compiler JDK; release selects the Java 17 artifact target.

**Q10.** Does Maven `maven.compiler.source=17` replace `maven.compiler.release=17`?

**A:** No. The `source` property restricts syntax, whereas `release` includes platform APIs.

**Q11.** Why might a newer JDK not support `--release 10`?

**A:** Compilers support only the current and a limited number of previous releases; check `javac --help`.

**Q12.** To claim Java 17 support, what steps are needed besides compilation?

**A:** Run real tests on JDK 17, and verify dependencies, modules, native code, and deployment configuration.

## 18. Official and Currently Applicable Sources

- [Oracle Java SE 26 — The javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): modern contract of `--source`, `--target`, `--release`; API limits and cross-compilation.
- [Oracle Java SE 25 — The javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): option details and supported releases.
- [Oracle Java SE 17 — The javac Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): examples with JDK 17, especially comparing source/target vs. release 10.
- [OpenJDK JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247): origin and motivation for constraining platform APIs via `--release`.
- [OpenJDK JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): `var` introduced in Java 10.
- [Oracle Java SE 17 — String.strip()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#strip()): method marked `@since 11`.
- [Oracle Java SE 17 — List.of()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#of()): API available since Java 9.
- [Apache Maven — Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html): `maven.compiler.release` and limits of `source`/`target`.
- [Apache Maven Compiler Plugin 4.x — Setting the --release of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/set-compiler-release.html): distinguishing Maven 3 and Maven 4 configurations.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): toolchain vs. `options.release` vs. source/target compatibility.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): options for choosing Java versions and meaning of API compatibility.
- [Oracle Java SE 17 — javap](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html): inspecting class-file major versions.
- [Java Virtual Machine Specification — Class File Format](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html): `major_version`, `minor_version`, and JVM class-loading conditions.

**Remember:** `--source` controls **source language syntax**, `--target` controls **class-file format**, while `--release` controls **both together with Java platform APIs**. A program using only Java 10 syntax can still accidentally call a Java 11 API and fail on Java 10 if the build lacks API constraints. When building an application for a JVM older than the compiler, **prefer `--release`, confirm the compiler supports the target, inspect dependencies, and run tests on the actual minimum runtime**.
