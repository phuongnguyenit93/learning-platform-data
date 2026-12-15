# Setting the Java Language Level Based on the Official Features Actually Used

## 1. Goal: the minimum Java level must accurately reflect the released code

In a Java project, the label “**learning Java 14**”, the JDK name installed on the machine, the `source` level in the IDE, and the deployment JVM version **are not automatically the same number**. To assert that an artifact is compatible with Java N, you must know which **language syntax, platform APIs, class files, and dependencies the code actually uses**, especially distinguishing **finalized (*final/permanent*) features** from **preview** features in older Java versions.

Typical examples:

- `switch expression`, `case ... ->` labels, and `yield` became **official language features starting in Java 14**.
- `text blocks` using triple double quotes `"""` only became official in **Java 15**; in Java 14 they were still in preview.
- `record` and pattern matching for `instanceof` became official in **Java 16**; Java 14 only had preview versions.
- `sealed class/interface` became official in **Java 17**.
- Pattern matching in `switch` and record patterns became official in **Java 21**.
- `Stream.toList()` is a **library API introduced in Java 16**, not language syntax. A file that only uses Java 14 syntax yet calls this API still **cannot run on Java 14** because that API does not exist.

**Core principle:** choose the **lowest release level that satisfies all official features and APIs that the source code actually uses**, and verify class files and dependencies on the target runtime. In pipelines using a newer JDK to compile for an older Java version, prefer `javac --release N` rather than only `-source N -target N`.

This lesson focuses on **features and tools that are still currently supported**. Java 14 preview versions are only mentioned to **avoid choosing the wrong compatibility level**; using old preview syntax as the foundation for a new product is not recommended.

## 2. Five types of “Java version” to separate

| Concept | Example | Question answered | Limitation |
| --- | --- | --- | --- |
| **Build JDK** | `javac 24.0.2` | What compiler, tools, and compile-time APIs are available on the machine? | Does not automatically prove the artifact runs on an older JVM |
| **Source/language level** | Java 14 | What language syntax does the compiler accept? | Not sufficient to restrict APIs used from a newer JDK |
| **API release level** | Java 14 | Is referencing `java.*`/JDK APIs introduced after release 14 allowed? | Does not control all behavior of external libraries |
| **Bytecode/class-file target** | major version `58` | Can the JVM read the class file format? | Readable bytecode does not guarantee APIs/dependencies exist |
| **Actual minimum runtime** | JVM 14/17/21 | Do the artifact, its dependencies, and configuration run on the target runtime? | Must be verified by running tests on the corresponding JVM |

There is another very important layer: **dependency and framework versions**. You may emit a class file targeting Java 14 while depending on a JAR that only supports Java 17; JVM 14 still cannot run the full application.

### 2.1. Mental formula

```text
Actual minimum release version
  >= latest OFFICIAL syntax version in source
  >=? (evaluated independently) latest JDK API version used by source
  >=? (evaluated independently) minimum runtime version of dependencies
  >=? (evaluated independently) VM/native/tooling requirements of the artifact

Final decision = the strictest compatibility level
                 across the entire product chain.
```

The two `>=?` operators remind us that these are **separate conditions**, not automatic arithmetic comparisons. An application may use no new syntax and still require JDK 21 because of an API or library; conversely, code using Java 14 syntax can run on newer JDKs without needing preview.

### 2.2. “Building with JDK 24” does not mean “Java 24 language”

A newer JDK compiler can compile for an older level using `--release`, as long as that release is still in the list supported by the compiler. Verified practical example:

```bash
javac --release 14 -d out14 Switch14Demo.java
```

Even though the `javac` command is executed on **JDK 24.0.2**, the compiler applies **Java 14 grammar, APIs, and class-file target** to the source file. If the source code uses a feature that only became official in Java 16, this build step fails instead of automatically “downgrading” the feature.

## 3. Table of official language features for choosing the level

| Feature | Status at Java 14 | **Minimum official version** | Is `--enable-preview` needed when used at the official level? |
| --- | --- | --- | --- |
| Local variable type inference `var` | Already official | Java **10** | No |
| Using `var` for lambda parameters | Already official | Java **11** | No |
| `switch expression`, `case ->`, `yield` | **Official** | Java **14** — JEP 361 | No |
| Text blocks `"""..."""` | **Second preview** | Java **15** — JEP 378 | No from 15 onward |
| Record classes `record Point(...)` | **First preview** | Java **16** — JEP 395 | No from 16 onward |
| Pattern matching for `instanceof` | **First preview** | Java **16** — JEP 394 | No from 16 onward |
| Sealed classes/interfaces | Not yet official | Java **17** — JEP 409 | No from 17 onward |
| Record patterns | Not yet official | Java **21** — JEP 440 | No from 21 onward |
| Pattern matching for `switch` | Not yet official | Java **21** — JEP 441 | No from 21 onward |
| Unnamed variables/patterns `_` | Not yet official | Java **22** — JEP 456 | No from 22 onward |

This information is based on Oracle Java SE 26's **Java Language Changes Summary** table and each feature's JEP. If the Java version you are using does not include the feature you need in official form, there are two clear paths:

1. **Keep the old baseline and write code using available syntax/APIs.**
2. **Raise the baseline** to the first Java version where the feature was finalized (or a higher version due to product policy).

**Do not use “the feature was previewed in Java 14” as a way to claim that production code is Java 14 compatible.** A feature may be modified during preview before becoming final; preview artifacts are also tied to a specific JVM version.

### 3.1. Language features differ from library APIs and tools

| Item used | Category | Level to watch |
| --- | --- | --- |
| `case 1 -> "one"` | `switch` syntax | Official Java 14 |
| `record User(String name) {}` | Class declaration syntax | Official Java 16 |
| `"hello".strip()` | `String` library method | API from Java 11 |
| `Stream.of(1, 2).toList()` | `Stream` library method | API from Java 16 |
| `Thread.ofVirtual()` | Virtual thread builder API | Java 21 |
| `jpackage` | Packaging tool | Introduced in JDK 14 as incubating; production-ready from JDK 16 |
| `--release 14` | `javac` option | Constrains syntax + JDK APIs + bytecode |

The fact that a **tool** such as `jpackage` appeared in a given Java version **does not mean** the program's source code automatically has that language level. The release-selection rule must be applied to **actual code, APIs, and product runtime**, not just lesson names or JEP numbers.

## 4. The most accurate way to set compatibility level: `javac --release N`

When building on a JDK that supports the target, use:

```bash
javac --release 14 -d out14 Switch14Demo.java
```

`--release 14` instructs the compiler to simultaneously:

1. Use the **language rules** of Java 14.
2. Generate **class files** for Java 14.
3. Compile against the **Java SE and JDK APIs provided in Java 14** as defined by the tool.

For example, code calling `Stream.toList()` must be rejected by the compiler with `--release 14`, because that method appeared after Java 14. **That is the key difference that distinguishes `--release` from merely setting `-source` and `-target`.**

### 4.1. `--release` and `-source/-target` are not equivalent

| Compiler setting | Checks old syntax? | Sets bytecode target? | Constrains old JDK APIs? | Recommendation |
| --- | --- | --- | --- | --- |
| `javac --release 14` | Yes | Yes | **Yes** | **Preferred** |
| `javac -source 14 -target 14` | Yes | Yes | **Not guaranteed automatically**; can reference newer build JDK APIs | Avoid as the sole choice |
| `javac` without options | Matches running JDK | Matches running JDK | Matches running JDK | Insufficient if product requires an older runtime |
| IDE selects “Language level 14” but build pipeline does not lock release | Depends on IDE/build | Depends on build | May differ between IDE and CI | Synchronize configuration in the build |

Both Oracle `javac` and Gradle recommend `--release` for strict cross-compilation when available. You cannot combine `--release` with `-source` or `-target` in a single `javac` invocation.

**Applicability condition:** the compiler only supports **a specific set of older versions**, not necessarily every release that ever existed. Check:

```bash
javac -version
javac --help
```

If the build JDK does not support the chosen target, choose an appropriate JDK toolchain; do not add incompatible flags to force the compiler to accept an unsupported release.

### 4.2. What `--release` does not guarantee

`--release` controls the compiler's **syntax, bytecode, and Java SE/JDK APIs**; it does **not**:

- Guarantee that every third-party dependency is compiled for Java 14.
- Create a JVM 14 or automatically run tests on Java 14.
- Guarantee compatibility with native libraries, JNI, OS, CPU architecture, or container configuration.
- Prevent the application from using reflection, dynamic class loading, or service providers to access a newer-only API at runtime.
- Guarantee identical semantic behavior of external libraries across all JDKs.
- Turn an old preview feature into an official feature.
- Automatically configure the test runtime, packaging runtime, or production JDK.

Therefore, **compiling with `--release 14`** is a **necessary** condition, not a **sufficient** one to declare the entire product compatible with JVM 14.

## 5. Complete example: `switch expression` using only features official from Java 14

Save as **`Switch14Demo.java`**:

```java
public class Switch14Demo {
    static String category(int number) {
        return switch (number) {
            case 0 -> "zero";
            case 1, 2 -> {
                yield "small";
            }
            default -> "other";
        };
    }

    public static void main(String[] args) {
        System.out.println("switch14="
                + category(0) + ","
                + category(2) + ","
                + category(9));
    }
}
```

### 5.1. Why does this code fit Java 14?

- `switch` is used as an **expression** returning a `String`.
- `case 0 ->`, `case 1, 2 ->` labels and `yield` are syntax that became **permanent** in Java 14.
- `String`, `int`, and `System.out.println` require no APIs newer than Java 14.
- It does not use records, text blocks, pattern matching, sealed types, or preview features.

### 5.2. Compile and run

```bash
javac --release 14 -d out14 Switch14Demo.java
java -cp out14 Switch14Demo
```

**Verified stdout:**

```text
switch14=zero,small,other
```

This demo was compiled on **OpenJDK 24.0.2** with `--release 14` and run on **JVM 24.0.2**. This proves the compiler accepts the **Java 14 specification** and the class runs on the newer JDK; **it is not a direct test on JVM 14**, because the test environment was not running JVM 14.

### 5.3. Checking bytecode major version

```bash
javap -verbose -classpath out14 Switch14Demo
```

In `javap` output there is the line:

```text
major version: 58
```

Java 14 uses class-file **major version 58**. You can inspect this quickly with `javap -verbose`, but **a matching class-file version does not guarantee compatible link/runtime APIs and dependencies**. If a project must support Java 14, the test suite must be run on a real Java 14 according to the compatibility matrix.

## 6. Text blocks: previewed in Java 14 but official from Java 15

Save the file **`TextBlock15Demo.java`**:

```java
public class TextBlock15Demo {
    public static void main(String[] args) {
        String text = """
                hello
                world
                """;
        System.out.println("text15=" + text.replace("\n", "|"));
    }
}
```

### 6.1. Checking a lower level

```bash
javac --release 14 TextBlock15Demo.java
```

**Expected and verified result:** non-zero exit code; the JDK 24 compiler reports:

```text
error: text blocks are not supported in -source 14
  (use -source 15 or higher to enable text blocks)
```

This is proof that **choosing the official Java 14 language level does not allow text block syntax**. Although Java 14 had text blocks in preview, a stable Java 14 program must not rely on a historical preview version.

### 6.2. Compiling at the first official level

```bash
javac --release 15 -d out15 TextBlock15Demo.java
java -cp out15 TextBlock15Demo
```

**Verified stdout:**

```text
text15=hello|world|
```

The bytecode has `major version: 59`. The Java 15 milestone is the official outcome of **JEP 378**.

**Key takeaway:** if a lesson or product uses text blocks, **choose at least Java 15** for that official feature, even if the remaining statements only need Java 14. Do not choose Java 14 and automatically add `--enable-preview` as a default release solution.

## 7. Record classes: official from Java 16

Save as **`Record16Demo.java`**:

```java
public class Record16Demo {
    record Point(int x, int y) {}

    public static void main(String[] args) {
        System.out.println("record16=" + new Point(3, 4));
    }
}
```

### 7.1. Rejected at level 14

```bash
javac --release 14 Record16Demo.java
```

JDK 24 reported the expected error:

```text
error: records are not supported in -source 14
  (use -source 16 or higher to enable records)
```

### 7.2. Succeeds at level 16

```bash
javac --release 16 -d out16 Record16Demo.java
java -cp out16 Record16Demo
```

**Verified stdout:**

```text
record16=Point[x=3, y=4]
```

Java 16 class files have **major version 60**. Records were proposed as preview in Java 14/15 but became **official in Java 16 (JEP 395)**. Creating a `record` in new source code must count toward a **minimum language level of 16**, regardless of having only two `int` fields.

### 7.3. Records also involve APIs

In addition to `record` syntax, Java 16 provides reflection features to identify records and the record class contract. Do not evaluate compatibility based solely on whether the compiler understands the syntax; reflection code, serialization libraries, and dependency version compatibility also need to be tested on the target JVM.

## 8. Pattern matching for `instanceof`: official from Java 16

Save as **`Pattern16Demo.java`**:

```java
public class Pattern16Demo {
    public static void main(String[] args) {
        Object value = "java";
        String result = value instanceof String text
                ? "length=" + text.length()
                : "none";
        System.out.println("pattern16=" + result);
    }
}
```

The command:

```bash
javac --release 14 Pattern16Demo.java
```

is rejected on JDK 24 with the message:

```text
error: pattern matching in instanceof is not supported in -source 14
  (use -source 16 or higher to enable pattern matching in instanceof)
```

The official command:

```bash
javac --release 16 -d out16 Pattern16Demo.java
java -cp out16 Pattern16Demo
```

produces the output:

```text
pattern16=length=4
```

**Distinguish carefully:**

```java
if (value instanceof String) {
    String text = (String) value;
    // ...
}
```

Traditional `instanceof` + casting existed before Java 14. The **`instanceof String text`** syntax binding a pattern variable is a different feature that only became official in Java 16. Do not assign a language level based on a familiar keyword; inspect the **actual syntactic construct**.

## 9. Sealed classes: official from Java 17

Save the file **`Sealed17Demo.java`**:

```java
sealed interface Shape permits Circle {}

record Circle(int radius) implements Shape {}

public class Sealed17Demo {
    public static void main(String[] args) {
        Shape shape = new Circle(7);
        System.out.println("sealed17="
                + shape.getClass().getSimpleName());
    }
}
```

The example combines:

- `sealed interface`, `permits`: **official from Java 17**.
- `record`: official from Java 16.

The combined milestone must be **max(17, 16) = 17**.

```bash
javac --release 17 -d out17 Sealed17Demo.java
java -cp out17 Sealed17Demo
```

**Verified stdout:**

```text
sealed17=Circle
```

`javap -verbose` reports class-file **major version 61**. With `--release 14`, the compiler reports that sealed classes are not supported in source 14. Do not attempt to treat the Java 15/16 preview mode as a stable mechanism equivalent to Java 17.

## 10. Subtle case: Java 14 syntax, but API requires Java 16

Save as **`Api16Demo.java`**:

```java
import java.util.stream.Stream;

public class Api16Demo {
    public static void main(String[] args) {
        System.out.println("api16="
                + Stream.of("A", "B").toList());
    }
}
```

This code contains no `record`, text block, sealed class, or new syntax. However:

- `Stream.of(...)` appeared in Java 8.
- `Stream.toList()` is a **`Stream` API method added in Java 16**.
- Therefore, **the older syntax level is not enough**: the minimum runtime for this API is **Java 16**.

### 10.1. Checking properly with `--release 14`

```bash
javac --release 14 Api16Demo.java
```

The JDK 24 compiler rejects it with the corresponding error:

```text
error: cannot find symbol
```

The cause is that `Stream.toList()` **does not exist in the Java 14 API**, not that the dot or Java method invocation syntax is invalid.

### 10.2. Compiling at Java 16 level

```bash
javac --release 16 -d out16 Api16Demo.java
java -cp out16 Api16Demo
```

**Verified stdout:**

```text
api16=[A, B]
```

This is the most important lesson when a project uses a newer Java to build: **even without using any new syntax, a newer JDK API can still push the minimum runtime upward**.

## 11. Pitfall: `-source 14 -target 14` can compile code that cannot run on Java 14

Still using `Api16Demo.java` above, try:

```bash
javac -source 14 -target 14 -d out-unsafe Api16Demo.java
```

**Verified on JDK 24.0.2: exit code = 0**, even though the code calls `Stream.toList()`, which only exists from Java 16. The compiler warns that the system modules location has not been configured compatibly:

```text
warning: [options] location of system modules is not set in conjunction with -source 14
  not setting the location of system modules may lead to class files that cannot run on JDK 14
    --release 14 is recommended instead of -source 14 -target 14 because it sets the location of system modules automatically
```

Inspect the bytecode:

```bash
javap -verbose -classpath out-unsafe Api16Demo
```

shows:

```text
major version: 58
```

**Why is this a dangerous bug?** The class file carries the **Java 14** version number (58) yet contains a call to a method **that does not exist in JDK 14**. When executed on JVM 14, resolving the call can lead to **`NoSuchMethodError`**; the class-file version alone **is not enough** to guarantee runtime API compatibility.

**Do not use a successful build on JDK 24 with `-source 14 -target 14` as proof of Java 14 support.** What you should use:

```bash
javac --release 14 Api16Demo.java
```

It rejects the code right at the build step, before delivering the artifact to users. This is also why modern Maven and Gradle recommend configuring **`release`**.

### 11.1. Another scenario: dependencies with a higher class-file major version

Suppose the main application compiles to class-file **58**, but a dependency library is published with class-file **61** (Java 17). JVM 14 still cannot load the Java 17 classes required by the application and may report **`UnsupportedClassVersionError`**.

`--release 14` **does not automatically verify whether the entire dependency graph** supports JVM 14. Use dependency audits, inspect JAR bytecode, and **run tests on a real JVM 14** if runtime 14 is a commitment.

## 12. Understanding preview properly so you do not ship the wrong Java level to production

### 12.1. Preview is not a permanent feature

Java uses the **preview** mechanism for language/VM features whose design is complete enough to try out but **have not yet become permanent**. A feature can change, repeat preview multiple times, be finalized, or be withdrawn.

In **Java 14**:

- `switch expressions` are already **final**: use normally in `--release 14` builds.
- `records` are still **preview**: only **final in Java 16**.
- `pattern matching instanceof` is still **preview**: only **final in Java 16**.
- `text blocks` are still **preview**: only **final in Java 15**.

Therefore, choosing “use Java 14 to run record code” via an old preview experiment is **not equivalent** to choosing “use record syntax standardized from Java 16”.

### 12.2. `--enable-preview` is bound to the exact JDK release

For a **preview feature of JDK version n**, compile experimentally with **JDK n compiler** using:

```text
javac --enable-preview --release n ...
java --enable-preview ...
```

This is a **symbolic command template**, where `n` must be replaced by the **release number of the JDK in use**, not the literal letter `n` or a wildcard. When compiling preview code, the corresponding runtime must also enable preview and use the appropriate release.

For instance, do not use the **JDK 24 compiler** to enable a historical preview from **Java 14**. Experiment:

```bash
javac --release 14 --enable-preview Switch14Demo.java
```

**JDK 24 rejected it**:

```text
error: invalid source release 14 with --enable-preview
```

Not because switch expressions need preview—in fact they **became final in 14**. The error comes from `--enable-preview` **not being able to enable a preview of a historical Java release** with a compiler of a different version.

### 12.3. Preview class files are strictly tied to the release

According to the JVM Specification, class files depending on preview features are normally marked with **minor version 65535** and the major version of the release that shipped the preview. These class files **cannot be loaded on a different JDK release** even if the newer JDK also has `--enable-preview`. Therefore, preview is not a reliable foundation to claim “compile once, run across Java versions”.

**Production workflow:** only use features that are already official at the committed baseline; if experimenting with a new preview, create a separate test environment/configuration branch, accept volatility, and do not call it a backward-compatible build.

### 12.4. Do not apply preview rules to every JEP

A JEP may describe a tool, library, GC, API incubation, or runtime mechanism rather than Java syntax. For example, `jpackage` appeared as incubating in JDK 14 and became a production-ready tool in JDK 16; this **does not permit** inferring that all Java sources of an app-image must use source level 16 or 14. Evaluate **source language**, **API calls**, and **tool/runtime packaging** separately.

## 13. Using bytecode version for quick checks (but not as sufficient proof)

| Java release | Class-file major version |
| --- | --- |
| Java 8 | 52 |
| Java 11 | 55 |
| Java 14 | 58 |
| Java 15 | 59 |
| Java 16 | 60 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |
| Java 26 | 70 |

You can inspect directly:

```bash
javap -verbose -classpath out14 Switch14Demo
```

Look for the line `major version: 58`. In CI, you can use a bytecode validation plugin to check both output artifacts and dependencies, but **it does not replace testing on the minimum JVM**.

### 13.1. Do not confuse class-file version with API support

Errors typically appear at different stages:

| Error | Possible cause |
| --- | --- |
| `error: records are not supported in -source 14` | Code uses syntax finalized in Java 16 while targeting 14 |
| `cannot find symbol: method toList()` | API `Stream.toList()` does not exist in release 14 |
| `UnsupportedClassVersionError` | Class-file version is newer than what the JVM can load |
| `NoSuchMethodError` | Bytecode references a method that does not exist in the loaded runtime class |
| `NoClassDefFoundError` | Required class is missing or fails to load at runtime |
| `ClassNotFoundException` | Looking up a class by name not found on classpath/module path as expected |
| `UnsupportedOperationException` | API/data structure behavior forbids the operation; **does not prove** a wrong Java release |

Do not automatically “bump the Java target” to fix every error. First identify whether the error belongs to syntax, API, dependency, packaging, or application logic.

## 14. Correct Maven configuration: set `maven.compiler.release`

In a **Maven** project, set in `pom.xml`:

```xml
<project>
  <!-- Other Maven project configuration elements go here. -->
  <properties>
    <maven.compiler.release>14</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
```

**This is an illustrative snippet, not a complete standalone `pom.xml`**: a real project must have appropriate model/version/groupId/artifactId. The `maven.compiler.release` property is supported by the modern Maven Compiler Plugin and corresponds to compiler `--release` when supported by the tool.

Check:

```bash
mvn -version
mvn clean verify
```

### 14.1. Configuring the plugin directly

If the project declares `maven-compiler-plugin` explicitly, you can configure:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <version>3.15.0</version>
  <configuration>
    <release>14</release>
  </configuration>
</plugin>
```

This is an example plugin version described in official Apache Maven documentation; the project needs to **verify actual plugin/toolchain versions**. Do not set `<release>14</release>` just so the label says “Java 14” if the source code actually uses features finalized in 16/17 or newer APIs.

**Important:** `maven.compiler.release` controls **main/test compilation** per the compiler plugin configuration, but **does not automatically force Maven Surefire to run unit/integration tests on JDK 14**. The JVM running Maven/CI and the test runtime must be configured separately when committing to Java 14 support.

### 14.2. API release does not resolve all external dependencies

Even when `mvn clean verify` succeeds on JDK 24, you still must audit dependencies, transitive dependencies, runtime-activated classes, and integration tests. If a library requires JVM 17, the application cannot be shipped for Java 14 merely by lowering the compiler's `<release>`.

## 15. Correct Gradle configuration: Java toolchain + `options.release`

In a **Gradle Kotlin DSL** project (`build.gradle.kts`):

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 14
}
```

Explanation:

- `toolchain.languageVersion = JavaLanguageVersion.of(17)`: selects **JDK 17 as the compiler/toolchain**.
- `options.release = 14`: instructs JavaCompile to apply **Java 14 language/API/class-file level**.
- Toolchain and release can differ. Selecting JDK 17 here **does not mean** the source code must use Java 17 features.
- Gradle must be configured to locate JDK 17 and use a compatible Gradle version; automatic toolchain download only works when an appropriate download source is configured.

See `Gradle Toolchains for JVM projects`. In **Gradle Groovy DSL** (`build.gradle`), setter syntax differs, but the meaning of `options.release` remains the same.

### 15.1. Why not only configure `sourceCompatibility/targetCompatibility`?

Those two properties are conceptually equivalent to `-source/-target`; they **do not automatically prevent** referencing newer APIs from a newer JDK compiler. Current Gradle recommends `options.release` for strict cross-compilation, combined with toolchains when build reproducibility is needed.

If you choose a minimum runtime of 17, use `options.release = 17` instead of 14; **choose the number from product requirements and the features actually used**.

### 15.2. IDE language level must stay in sync with the build file

While IntelliJ IDEA, Eclipse, or other IDEs only control highlighting/inspections, the real build depends on the Maven/Gradle compiler. Avoid letting this happen:

```text
IDE language level = 14
Build release     = 17
CI compiler       = 24 default
Production JVM    = 14
```

without a consistent rule. If the IDE and build tool conflict, code can look “valid” in the IDE while failing in CI/runtime. Pick a single **source of truth** such as `pom.xml`/`build.gradle.kts` and configure the IDE to import from the build tool.

## 16. Multi-layer compatibility testing

A reliable pipeline should include at least:

1. **Compilation gate**: compiler runs `--release N`, preview disabled on the stable baseline.
2. **Dependency gate**: JARs and transitive dependencies support JVM N; inspect class-file versions and used APIs.
3. **Runtime gate**: run unit/integration smoke tests on the **lowest supported JVM**, not just the newer build JDK.
4. **Newer runtime gate**: also run on newer/long-term-supported JDKs to catch behavior changes or removed options.
5. **Packaging gate**: the packaged image/container/runtime has the right JDK and required modules, without version mixing in CI.
6. **Release evidence**: record build metadata for source release, compiler version, target runtime, dependency baseline, and test results.

### 16.1. Example matrix for a project intentionally supporting Java 14

| Environment | Purpose | Expectation |
| --- | --- | --- |
| JDK 24 compiler with `--release 14` (if still supported) | Block newer syntax/APIs | `Switch14Demo` PASS; `Record16Demo` FAIL |
| Real JVM 14 | Verify minimum runtime | Artifact and dependencies run on JVM 14 if genuinely committed |
| JVM 17/21/25 (per supported systems) | Check forward compatibility | No runtime API/logic/packaging errors |
| Static/dependency scan | Inspect both libraries and binaries | No class-file major version exceeding the minimum runtime |
| Reflection/JNI/OS tests | Parts `--release` does not fully control | Run on real platforms |

**Deployment note:** Java 14 is a **non-LTS** release with a limited historical update lifecycle. Unless there is a legacy compatibility requirement, choose a **JDK baseline currently maintained within your organization's systems**, typically a supported LTS release such as Java 17, 21, or 25. The goal of this lesson is to **choose the right level**, not necessarily to keep 14 for every new product.

### 16.2. Running tests on a newer JDK does not prove they run on an older JDK

`javac --release 14` produces class-file 58. When running:

```bash
java -cp out14 Switch14Demo
```

if `java` in PATH is JDK 24, this test **runs on JDK 24**. Check `java -version` and configure a **real JDK 14** if committing to runtime 14.

**Do not claim you tested on JVM 14** merely because you used compiler option `--release 14` or saw `major version 58`. The demos here only verify compiling for target Java 14 and running on the available JDK 24.

## 17. Summary of the direct test suite executed

On **OpenJDK 24.0.2**, six example files were compiled using `javac --release ...`. Comparison results:

| Source file | `--release 14` | Official release tested successfully | Output/characteristics |
| --- | --- | --- | --- |
| `Switch14Demo.java` | **PASS** | **14** | `switch14=zero,small,other`, major 58 |
| `TextBlock15Demo.java` | FAIL: text blocks not final in 14 | **15** | `text15=hello|world|`, major 59 |
| `Record16Demo.java` | FAIL: records not final in 14 | **16** | `record16=Point[x=3, y=4]`, major 60 |
| `Pattern16Demo.java` | FAIL: pattern instanceof not final in 14 | **16** | `pattern16=length=4`, major 60 |
| `Sealed17Demo.java` | FAIL: sealed not final in 14 | **17** | `sealed17=Circle`, major 61 |
| `Api16Demo.java` | FAIL: API `Stream.toList` does not exist in 14 | **16** | `api16=[A, B]`, major 60 |

Additional checks:

- `javac -source 14 -target 14 Api16Demo.java` on JDK 24: **exit 0**, still produces **major version 58** despite referencing a Java 16 API; the compiler warns to use `--release 14`.
- `javac --release 14 --enable-preview Switch14Demo.java` on JDK 24: **rejected**, because the compiler does not allow enabling preview for a historical release.
- Each program was run on **JVM 24** after successful compilation and produced exact stdout as recorded.

These are **empirical results on JDK 24**, not a guarantee that every JDK version will print identical punctuation in error messages. Different compiler versions may alter message wording, but **feature release boundaries and `--release` semantics** remain the contracts to rely on.

## 18. Process for choosing a Java baseline based on official features

### Step 1 — Record the exact source constructs in use

Read the code/build sources instead of relying on project names, commit messages, or the IDE's Java version. Identify whether there are:

- `switch expression` and `yield`?
- Text blocks?
- Records, pattern matching for `instanceof`?
- Sealed classes, record patterns, pattern `switch`?
- Newer or preview features?

Build a table mapping feature → **first release where it became final**. If a feature is only preview on the current baseline, **do not treat it as final**.

### Step 2 — Check the JDK APIs used

Inspect imports and method calls, especially APIs added after the baseline. For example:

- `String.strip` (Java 11) does not force a baseline higher than 14.
- `Stream.toList` (Java 16) forces a Java 16 baseline if called directly.
- `Thread.ofVirtual` (Java 21) forces a Java 21 baseline if that API is used.

Use `javac --release N` as a **compiler filter** to catch mismatches rather than only checking method lists manually.

### Step 3 — Check the dependency graph

A project might use a newly updated library that only supports JDK 17+. Ask:

- Which library versions have the corresponding minimum Java runtime?
- Do transitive dependencies have newer class-file versions?
- Does the framework require newer runtime APIs during class loading or reflection?
- Do native libraries/JNI support the target host OS/architecture?

Do not infer from your own source only using `switch expression` that the entire application is definitely Java 14 compatible.

### Step 4 — Choose the release as the **maximum value** among real requirements

Example:

```text
switch expression        → Java 14
text block               → Java 15
record                   → Java 16
sealed interface         → Java 17
API Thread.ofVirtual()   → Java 21
dependency runtime >= 17 → Java 17

If all are used, minimum runtime is at least = Java 21
```

This is a problem of choosing the **minimum level that satisfies everything**. If the company requires Java 17 but you need virtual threads, you must **change the implementation** or **raise the minimum runtime**—you cannot simply set `--release 17` to make a new API exist.

### Step 5 — Lock the version and test for real

- Maven `<maven.compiler.release>N</maven.compiler.release>` or Gradle `options.release = N`.
- Choose a compiler/toolchain supporting N.
- Build without preview on the stable baseline.
- Run tests on a real JVM N.
- Verify bytecode and dependencies.
- Also test other JDKs per the product matrix.

### Step 6 — Maintain documentation by release, not by generic labels

When code starts using records or a new API, immediately update the support matrix documentation, build config, and CI. A lesson title like “Java 14” only indicates the **teaching context**; it cannot replace evidence that the code actually uses the right release.

## 19. Common mistakes

### Mistake A — Using `--release 14` for code containing records

**Wrong about the official baseline:** records only became final in Java 16. The compiler will reject it. Fix by converting to a regular Java class when you need to stay on 14, or raising the min runtime/source release to 16+.

### Mistake B — Seeing text blocks previewed in Java 14 and assuming `--release 14` is valid

No. Stable `--release 14` does not support text blocks as a permanent feature. Use 15+ or regular string syntax if 14 is required.

### Mistake C — Every `switch` requires Java 14

No. Traditional `switch statement` has existed for a long time. **`switch expression` + `case ->` + `yield` under the new model is the official Java 14 feature**.

### Mistake D — Every `instanceof` requires Java 16

No. Traditional `instanceof` has existed for a long time; a pattern variable like `instanceof String s` only became final in Java 16.

### Mistake E — Looking only at the class-file major version

Insufficient. Major 58 can contain a call to `Stream.toList` from a newer JDK if the compiler used `-source/-target` without locking APIs.

### Mistake F — Setting only `-source/-target`

Does not properly lock JDK platform APIs; can produce class files that look compatible yet do not actually run on a lower JVM. Use `--release`.

### Mistake G — Setting `--enable-preview` and calling that build permanent

Preview is tightly bound to a release, can change, and requires the exact preview JDK/runtime. For products needing stable compatibility, use features already final at the target.

### Mistake H — Setting release to the build JDK instead of the product runtime

Building on JDK 24 does not force the product to use language 24; if Java 17 is needed, configure `--release 17`, then test on JVM 17.

### Mistake I — Treating JDK 14 being “old” as a reason to skip compatibility testing altogether

If the application **genuinely still has a contract to run on Java 14**, it must be tested with Java 14, while documenting maintenance/security risks and having a roadmap to upgrade to a supported JDK. Conversely, do not force Java 14 as the minimum for a new project just because the course is named Java 14.

### Mistake J — Ignoring runtime dependencies

A main class version 58 is not enough when a transitive JAR uses major 61 or a Java 17-only API. Test the actual dependency graph and runtime.

### Mistake K — IDE displays fine, but CI builds differently

IDE source level and build tool compiler release must match. CI should read configuration from Maven/Gradle and print compiler/runtime versions for troubleshooting.

### Mistake L — Not distinguishing JVM APIs from release tools

`jpackage` is a packaging tool, not main Java syntax. An app using Java 14 switch can be packaged by a newer JDK, but the **runtime bundle** must be compatible with the app's APIs/bytecode and deployment policy.

### Mistake M — Believing compiling on a newer JDK with `--release 14` has tested JVM 14

Not yet. Compiler checks are strong, but do not replace runtime tests. Run the test suite on a **real JDK 14** if you must support it, and also verify dependencies and native integration.

## 20. Self-assessment exercises

**Question 1.** A class only uses `switch expression`/`yield` and calls no newer APIs. Choose the minimum official language level?

**Answer:** Java **14**.

**Question 2.** Add a text block to the class in question 1. New level?

**Answer:** Java **15**. Text blocks were preview in 14 but permanent in 15.

**Question 3.** Add `record Point(int x, int y)`. New level?

**Answer:** Java **16**. Records only became permanent from Java 16.

**Question 4.** With `if (obj instanceof String s)`, what is the minimum?

**Answer:** Java **16** for pattern matching instanceof; plain `instanceof String` without a pattern has no such requirement.

**Question 5.** A project has a record and a sealed interface. Minimum level?

**Answer:** Java **17**. Take the maximum level among the required features.

**Question 6.** A program uses no new syntax but calls `Stream.toList()`. What will `--release 14` do?

**Answer:** Reject it because the API does not exist in Java 14. Calling this method directly requires Java 16+ or replacing it with an API available on the baseline.

**Question 7.** Why can `javac -source 14 -target 14` cause runtime errors?

**Answer:** Those two options only control syntax and class-file target; they do not automatically block APIs only present in the newer compiler JDK. The artifact can link against a method absent in the older runtime.

**Question 8.** A class has `major version 58`. Can you declare the whole app runs on JVM 14?

**Answer:** No. You must inspect dependent classes, platform APIs, and run on a real JVM 14.

**Question 9.** Why can't you use `--enable-preview --release 14` with the JDK 24 compiler?

**Answer:** Preview can only be enabled for the release matching the running compiler. JDK 24 cannot be used to enable historical Java 14 preview features; the compiler rejects it.

**Question 10.** Where should Maven and Gradle lock the release?

**Answer:** Maven uses `maven.compiler.release` or compiler plugin `release` configuration. Gradle uses `options.release`, usually combined with a Java toolchain.

**Question 11.** Compiling with `--release 14` on JDK 24 and running on JDK 24 succeeds. What verification is still missing if Java 14 must be supported?

**Answer:** Running unit/integration smoke tests on a **real JVM 14**, checking dependencies, and verifying native/OS behavior.

**Question 12.** What if the product requires JVM 17, but code calls `Thread.ofVirtual()`?

**Answer:** That is a Java 21 API; either raise the minimum runtime to Java 21 or rewrite the code to use an API valid in Java 17. It cannot be solved with `-source 17 -target 17`.

## 21. Checklist for compatibility testing

- [ ] Know the exact lowest JDK runtime the **product** must support.
- [ ] Distinguish build JDK, language level, platform API release, class-file target, and runtime JVM.
- [ ] List used syntax by the **version where it became permanent**, not by its first preview.
- [ ] Java 14: `switch expression/yield` are permanent; records/pattern instanceof/text blocks were still preview there.
- [ ] For text blocks choose at least Java 15, records and instanceof patterns Java 16, sealed types Java 17.
- [ ] Also scan **JDK API method calls**, e.g., `Stream.toList` requires Java 16.
- [ ] Use `javac --release N` or Maven/Gradle equivalents; never only `-source/-target`.
- [ ] Do not enable `--enable-preview` when building a stable baseline that does not use preview.
- [ ] Verify the compiler supports target N with `javac --help`; do not assume every JDK retains all historical targets.
- [ ] Use `javap -verbose`/bytecode tools to inspect class-file major version, without treating it as final proof.
- [ ] Verify transitive dependencies and plugin/framework runtime requirements.
- [ ] Run tests on the actual minimum JVM; a newer build JDK does not substitute for this test.
- [ ] Also test on newer JDKs supported by the product, and on the right OS/container.
- [ ] Keep IDE and CI aligned with Maven/Gradle toolchains/build config.
- [ ] Record compiler/runtime versions, source release, and test evidence in the release.
- [ ] For new projects, prefer a JDK version still supported by the vendor/organization instead of keeping an old non-LTS release by default.
- [ ] Whenever adding new features/APIs, update the release baseline, CI matrix, and support documentation.

## 22. Applicable official documentation

1. [Oracle Java SE 26 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-summary.html): table of permanent/preview features from Java 9 to Java 26, including switch 14, text blocks 15, record/instanceof 16, sealed 17, pattern switch 21.
2. [Oracle Java SE 25 — `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): exact definitions of `--release`, `-source`, `-target`, platform API compatibility, and cross-compilation limits.
3. [Oracle Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): non-permanent nature, compile/runtime flags, and JDK-release binding.
4. [OpenJDK — JEP 361: Switch Expressions](https://openjdk.org/jeps/361): permanent feature in Java 14.
5. [OpenJDK — JEP 378: Text Blocks](https://openjdk.org/jeps/378): permanent feature in Java 15.
6. [OpenJDK — JEP 395: Records](https://openjdk.org/jeps/395): permanent feature in Java 16.
7. [OpenJDK — JEP 394: Pattern Matching for instanceof](https://openjdk.org/jeps/394): permanent feature in Java 16.
8. [OpenJDK — JEP 409: Sealed Classes](https://openjdk.org/jeps/409): permanent feature in Java 17.
9. [Apache Maven Compiler Plugin — Setting `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): configuring `maven.compiler.release` and its limitations.
10. [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): combining toolchains with `options.release`, and warnings on `sourceCompatibility/targetCompatibility`.
11. [The Java Virtual Machine Specification — Class-file Versions](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-4.html): `major_version`, `minor_version`, and bytecode/preview rules.
