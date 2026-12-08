# Distinguishing source, target, and release when targeting a Java version

## 1. Goal: compiling with a newer JDK while running on an older Java version

A team is using JDK 17 for Maven builds, yet the product needs to run on Java 8. Merely seeing `BUILD SUCCESS` or seeing `java -version` return **17** on the build machine is not enough to conclude the application runs on Java 8. There are at least three independent questions:

1. **Which Java syntax features may the source code use?** For example, can it use `record`, `var`, `switch` expressions, or lambdas?
2. **Which JVM version is the `.class` file generated for?** Can Java 8 load that class file, or will it throw `UnsupportedClassVersionError`?
3. **Does the compiled code reference Java SE APIs introduced after the target version?** For example, `String.isBlank()` only exists since Java 11; Java 8 does not provide that method.

Three options in the Java compiler and **Maven Compiler Plugin** correspond directly to these three questions:

- **`source`**: restricts the **Java syntax and language features** accepted by the compiler.
- **`target`**: sets the **bytecode format version** (class-file version) generated.
- **`release`**: selects **a Java platform version** covering **language, bytecode, and the allowed standard API set**.

In typical Maven applications compiled with JDK 9 or later, **prefer `maven.compiler.release`** when targeting a specific Java version. Setting only `source`/`target` can generate older-format bytecode while still referencing APIs that do not exist at all on the target JVM.

**Rule of thumb:** `source` asks *"which Java grammar is the code written in?"*; `target` asks *"which JVM can read the class format?"*; `release` asks *"against which Java platform contract is this code compiled?"*.

## 2. Comparison table: source, target, and release

| javac option | Maven Compiler Plugin | Primary control | Does not guarantee by itself |
| --- | --- | --- | --- |
| **`-source 8`** / **`--source 8`** | `maven.compiler.source=8` or `<source>8</source>` | Java 8 language syntax/semantics. | Java 8 class files or Java 8-only APIs if set individually. |
| **`-target 8`** / **`--target 8`** | `maven.compiler.target=8` or `<target>8</target>` | Generated class-file level. | Referenced APIs actually exist in Java 8. |
| **`--release 8`** | `maven.compiler.release=8` or `<release>8</release>` | Java 8 language, Java 8 bytecode, and Java 8 platform APIs supported by the tool. | Third-party dependencies are Java 8-compatible or all runtime paths have been tested. |

**Do not equate Maven version, JDK running Maven, and target Java version.** Maven 3.9.x, JDK 17, and Java release 8 are three independent parameters:

~~~text
Maven runtime         Maven 3.9.x
JDK running Maven     JDK 17
Maven Compiler        maven-compiler-plugin 3.13.0
Target Java           8
javac option          --release 8
.class major version  52
Must test on          Actual Java 8 (if product supports Java 8)
~~~

This is a **configuration scenario**, not verbatim Maven output.

**`release` does not mean the build must run on the exact target JDK.** JDK 17 can compile targeting Java 8 as long as that `javac` still supports release 8. However, an even newer JDK may not support arbitrarily old releases; check the list of releases supported by `javac`.

## 3. Looking at javac before configuring Maven

Maven Compiler Plugin ultimately invokes a compiler (typically `javac` / the Java Compiler API). Therefore, it helps to understand `javac`'s mechanism first.

Suppose we have **Hello.java**:

~~~java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello Java");
    }
}
~~~

With JDK 17 active, you can compile with:

~~~bash
javac -source 8 -target 8 Hello.java
~~~

or preferably:

~~~bash
javac --release 8 Hello.java
~~~

Both can produce `Hello.class` carrying **major version 52**, the Java 8 class format. However, their **API enforcement semantics differ**, even though this simple example shows no difference because `System.out.println` has existed for a long time.

On JDK 17, run:

~~~bash
javap -verbose Hello.class
~~~

and look for the line:

~~~text
major version: 52
~~~

This is the expected value when the class is successfully compiled for a Java 8 target. `javap` can print a large amount of additional metadata.

**Note:** `javac --release 8` is a `javac` option introduced in **JDK 9**. You cannot pass that flag directly to **JDK 8's `javac`** because JDK 8 does not recognize `--release`.

### Source only controls syntax

The following example uses **record**, introduced to standard Java after Java 8:

~~~java
public record User(String name) {
}
~~~

This is an **illustrative snippet**, not part of the runnable project in Section 7. On JDK 17, if you attempt to use `-source 8` to compile a file containing `record`, the compiler will reject that language feature. **Changing `-target 8` does not turn `record` into Java 8 syntax.**

Similarly, `-source 8` allows lambdas because lambdas appeared in Java 8, but disallows `var` for local variables introduced in Java 10 or newer language features.

### Target only controls the class file format

`-target 8` requests a class file format compatible with Java 8. It **does not turn JDK 17's Java runtime library into Java 8's library** and does not alter the APIs visible to the compiler from the running JDK. This is why the counterexample in Section 5 is so important.

### Release controls platform APIs

With `--release 8`, `javac` uses Java 8 API information supplied by the tool. Methods, classes, or modules introduced in Java 9, 11, 17, etc. **are not treated as Java 8 APIs** during compilation. Consequently, errors occur **at compile time**, rather than letting an apparently valid build crash when executed on JVM 8.

## 4. Table of common bytecode major versions

Each class file contains a **major version** field indicating the minimum class format a JVM must understand.

| Target Java | Class major version | Notes |
| --- | ---: | --- |
| Java 8 | **52** | Common target for libraries needing Java 8 support. |
| Java 9 | **53** | Java Platform Module System introduced. |
| Java 11 | **55** | A common LTS version. |
| Java 17 | **61** | A common LTS version. |
| Java 21 | **65** | A newer LTS version. |

For example, a class file with major **61** cannot be loaded by a Java 8 JVM (which only understands up to major 52). The JVM typically reports:

~~~text
java.lang.UnsupportedClassVersionError: ... has been compiled by a more recent version of the Java Runtime
~~~

This is an **abbreviated error pattern**; the full message can include major versions, class names, and a stack trace.

However, **major 52 does not prove the application will definitely run on Java 8**. The class might call an API absent from Java 8, or a bundled dependency might carry a higher class major version. You must verify **bytecode, Java APIs, and external libraries**.

## 5. Core counterexample: source 8 + target 8 still accepts Java 11 APIs

Create **NewApiProbe.java** separate from the sample project in Section 7:

~~~java
public class NewApiProbe {
    public static void main(String[] args) {
        System.out.println(" ".isBlank());
    }
}
~~~

The **`String.isBlank()`** method was introduced in **Java 11**. On JDK 17, try both compilation approaches.

### Approach A — only source and target

~~~bash
javac -source 8 -target 8 NewApiProbe.java
~~~

**On JDK 17, this may compile successfully** despite targeting Java 8 bytecode, because the compiler sees JDK 17 APIs which include `String.isBlank()`. You may see a warning such as:

~~~text
warning: [options] bootstrap class path not set in conjunction with -source 8
~~~

Do not rely on the exact warning text, as it varies by JDK and flags. Inspect the class file:

~~~bash
javap -verbose NewApiProbe.class
~~~

The output shows **major version: 52**, yet if you run that class on a **real Java 8 runtime**, the call to `String.isBlank()` does not exist in Java 8's `java.lang.String`. The JVM may throw:

~~~text
java.lang.NoSuchMethodError: java.lang.String.isBlank()Z
~~~

This is an **illustrative runtime linkage error signature**; exact JVM phrasing may vary. Meanwhile, running on Java 17 prints `true`.

### Approach B — using release

~~~bash
javac --release 8 NewApiProbe.java
~~~

The compiler on JDK 17 will **reject** the code because `String.isBlank()` does not belong to Java 8. The message typically includes:

~~~text
cannot find symbol
  symbol:   method isBlank()
~~~

This is the primary reason to use **`--release 8`** instead of only `-source 8 -target 8` when you need to guarantee code only references Java 8 platform APIs.

**Do not add `NewApiProbe.java` into `src/main/java` of the runnable project below** while the POM sets release 8; it will intentionally break the build. Section 5 is an **independent experiment to observe the difference**.

### Why can the error slip past unit tests too?

If CI builds on JDK 17 with `source 8 + target 8` and also runs tests on JDK 17, `String.isBlank()` still exists so tests pass. When the major-52 class file is deployed to a Java 8 machine, the API is absent and it crashes at runtime.

**`--release 8` catches this at compile time**, though it does not solve every compatibility category. You still need to test the product on the target JVM and inspect transitive dependencies.

## 6. Configuring source, target, and release in Maven Compiler Plugin

Common properties of the **Maven Compiler Plugin**:

| POM property | Plugin parameter | Meaning |
| --- | --- | --- |
| `<maven.compiler.source>8</maven.compiler.source>` | `<source>8</source>` | Passes the `-source` language option to the compiler. |
| `<maven.compiler.target>8</maven.compiler.target>` | `<target>8</target>` | Passes the `-target` class-file target option. |
| `<maven.compiler.release>8</maven.compiler.release>` | `<release>8</release>` | Uses `--release 8` on supporting `javac`/JDKs. |
| `<project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>` | Plugin encoding configuration | Stabilizes reading source code containing non-ASCII characters (such as Vietnamese). |

### Preferred approach: set `release` in properties

~~~xml
<properties>
    <maven.compiler.release>8</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

This is a **POM snippet**, not standalone XML. With an appropriately managed/versioned Maven Compiler Plugin, it instructs `javac` on JDK 9+ to compile for Java 8 release.

### Or configure the plugin directly

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>8</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This approach works well when you want centralized configuration on the plugin or multiple intentional compiler options. In multi-module projects, you can pin the version in the parent's `pluginManagement` while configuring the active plugin in the appropriate module or shared location.

### Legacy approach: source and target

~~~xml
<properties>
    <maven.compiler.source>8</maven.compiler.source>
    <maven.compiler.target>8</maven.compiler.target>
</properties>
~~~

This configuration sets language level and bytecode format, **not the Java 8 API contract** when compiled on a newer JDK. Apache Maven Compiler Plugin recommends `release` whenever the plugin and JDK support it.

### Should you declare all three?

**With JDK 9+ `javac`**, the command-line option **`--release` cannot be used simultaneously with `-source` or `-target`**. Therefore, modern POMs only need `maven.compiler.release` when setting a single Java level.

**Intentional exception:** starting from Maven Compiler Plugin **3.13.0**, with the default `javac` compiler ID, the `release` property on **JDK 8** is translated by the plugin into `source`/`target`. Maven documentation allows declaring all three with the same version **8** so one POM supports both JDK 8 builds and JDK 9+ builds; the plugin knows how to select the appropriate arguments. **Do not apply that rule directly to raw `javac` commands or other compilers/plugins.**

### Do not rely on implicit defaults

Maven Compiler Plugin **3.13.0** defaults to `source=1.8` and `target=1.8` if unconfigured; other plugin versions may change defaults. `mvn --version` reporting JDK 17 **does not mean the default compiler target is 17**. A POM that wants a clear Java target contract should **explicitly configure `release` and pin the plugin version**, rather than relying on the implicit defaults of a given plugin release.

## 7. Java 17 build project targeting Java 8: runnable POM and source code

We use **JDK 17 to execute the build**, while the product consists of classes using **Java 8 language/APIs**. The example includes Maven Compiler Plugin `3.13.0`, one main Java class, and one JUnit Jupiter test.

Structure:

~~~text
java-target-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/target/LegacyApp.java
    └── test/java/vn/example/target/LegacyAppTest.java
~~~

### 7.1. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>java-target-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>8</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</groupId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Explanation:**

1. **`maven.compiler.release=8`** tells the Compiler Plugin to use Java 8 as the target platform; when building on JDK 17 with `javac`, the plugin uses `--release 8` semantics.
2. **`maven.compiler.release` does not change the JVM running Maven**: to know which JDK that is, run `mvn --version`.
3. **`maven-compiler-plugin` version 3.13.0** supports the `release` property and documented JDK 8 handling.
4. JUnit Jupiter `5.10.2` has **test** scope; it is not a runtime dependency of the main class.
5. Surefire executes tests in the `test` phase, and the JAR Plugin packages the project's classes/resources during `package`.
6. **The project JAR does not configure `Main-Class`**, so execution uses `java -cp ... <fully-qualified-class>`, not `java -jar`.

**Do not take this example as a claim that every JUnit version supports Java 8.** When targeting older Java versions, verify the minimum Java version of **each dependency and test tool version**. JUnit 5.10.x belongs to a line supporting Java 8, while newer major versions may have higher requirements.

### 7.2. src/main/java/vn/example/target/LegacyApp.java

~~~java
package vn.example.target;

import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

public final class LegacyApp {
    private LegacyApp() {
    }

    public static String labels() {
        List<String> names = Arrays.asList("maven", "java");
        return names.stream()
                .map(name -> name.toUpperCase(Locale.ROOT))
                .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) {
        System.out.println("Java 8 target OK: " + labels());
    }
}
~~~

The code uses **lambdas, the Stream API, and Collectors**, all present in Java 8. It avoids `List.of(...)` (Java 9), `String.isBlank()` (Java 11), records, or newer Java syntax. Therefore, this source compiles with `--release 8` as long as the current JDK still supports release 8.

### 7.3. src/test/java/vn/example/target/LegacyAppTest.java

~~~java
package vn.example.target;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyAppTest {
    @Test
    void joinsUppercaseLabels() {
        assertEquals("MAVEN, JAVA", LegacyApp.labels());
    }
}
~~~

The test uses standard JUnit Jupiter APIs, but note that tests execute in the JVM launched by **Surefire**. It **does not automatically switch to JDK 8** just because the compiler targets Java 8.

### 7.4. Build and run with JDK 17

In the `java-target-demo` directory:

~~~bash
mvn --version
mvn -B clean verify
java -cp target/classes vn.example.target.LegacyApp
~~~

**Exact stdout of the final Java command alone**, excluding Maven logs:

~~~text
Java 8 target OK: MAVEN, JAVA
~~~

If `mvn clean verify` succeeds, main/test sources compiled and matching JUnit tests ran. This **is not yet a test on a Java 8 runtime** if Maven/Surefire ran on JDK 17. To assert Java 8 support, add an execution on real Java 8 or an appropriate CI matrix.

### 7.5. Inspect the class-file version

After building:

~~~bash
javap -verbose target/classes/vn/example/target/LegacyApp.class
~~~

Look in the output for:

~~~text
major version: 52
~~~

Java 8 corresponds to major version **52**. In Windows PowerShell, you can filter by string:

~~~powershell
javap -verbose target\classes\vn\example\target\LegacyApp.class | Select-String "major version"
~~~

On Linux/macOS:

~~~bash
javap -verbose target/classes/vn/example/target/LegacyApp.class | grep "major version"
~~~

This confirms the **bytecode format**, not dependency API compatibility or execution on real Java 8.

### 7.6. Run on the target JVM to verify

If a machine/runner has JDK 8 installed and the **JAVA8_HOME** environment variable points to the JDK 8 directory, on Linux/macOS you can run:

~~~bash
"$JAVA8_HOME/bin/java" -cp target/classes vn.example.target.LegacyApp
~~~

On a genuine Java 8 runtime, the expected stdout is still:

~~~text
Java 8 target OK: MAVEN, JAVA
~~~

In Windows PowerShell, when **JAVA8_HOME** is properly set:

~~~powershell
& "$env:JAVA8_HOME\bin\java.exe" -cp target\classes vn.example.target.LegacyApp
~~~

**Only running on a genuine Java 8 runtime confirms this main class works on Java 8.** The example needs no third-party runtime dependencies, so the classpath only needs `target/classes`. When a real application has dependencies, the launcher must supply the proper runtime JARs and each dependency must be verified to be compatible with the target JVM.

## 8. When targeting Java 11, Java 17, or Java 21

The principle stays the same: set **`maven.compiler.release`** to the lowest Java version the product **commits to support** and ensure the JDK compiler in use supports that release.

Example for a project requiring **Java 17**:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

When built on JDK 17 or a newer JDK still supporting release 17, the compiler enforces Java 17 language, bytecode, and platform APIs. If the code uses records, text blocks, or standardized Java 17 features, they are valid; to use Java 21 features, the corresponding release is required.

Example for **Java 11**:

~~~xml
<properties>
    <maven.compiler.release>11</maven.compiler.release>
</properties>
~~~

The code may use Java 11 APIs such as `String.isBlank()`, while APIs introduced only in Java 17/21 are disallowed during compilation under release 11.

**Do not assume `release=21` works when Maven uses JDK 17.** A JDK 17 compiler knows nothing about Java 21, so it typically reports:

~~~text
error: release version 21 not supported
~~~

This indicates the selected `javac` **does not support the requested release**. You must use a JDK 21 compiler or newer supporting 21, either via Maven Toolchains or by upgrading the JDK running Maven per policy.

### Java 8 version numbering difference

With modern `javac`, specify **`release=8`**, **`source=8`**, **`target=8`** using the modern numbering; do not use `release=1.8`. Some older tools and configuration files use `1.8` syntax for `source`/`target`, whereas Apache Maven recommends the modern value `8` for `release`. For Java 9 and later, use release numbers `9`, `11`, `17`, `21` as shown in the examples.

## 9. `release` does not change the JDK running Maven

You can distinguish three roles:

~~~text
JDK running Maven
  |
  +-- runs Maven Core and plugins (must meet their minimum version requirements)
  |
  +-- Maven Compiler Plugin invokes javac
          |
          +-- selected javac (can be another JDK's compiler via toolchain)
          |
          +-- --release 8
                  |
                  +-- Java 8 syntax
                  +-- Java 8 class-file version
                  +-- Java 8 platform API signatures
~~~

Merely setting `maven.compiler.release=8` **does not downgrade Maven's JDK** to 8 and does not cause Maven to download JDK 8.

Check with:

~~~bash
mvn --version
java -version
javac -version
~~~

If the outputs differ, `JAVA_HOME`, `PATH`, Maven Wrapper, the IDE, or Toolchains configuration may be selecting a different runtime/compiler. **`mvn --version` matters because it reveals the Java runtime Maven actually uses**; `java -version` in a shell only describes the `java` binary found on the shell `PATH` at that moment.

### Toolchains: compiling with a JDK different from Maven's JVM

Maven Toolchains allows certain plugins, including the supporting Compiler Plugin, **to use a different tool JDK than the JDK running Maven**. For instance, Maven Core and other plugins run on JDK 17, while the Compiler Plugin is directed to use JDK 21 to build `release=21`.

This requires configuring a toolchain and having the JDK genuinely installed, not just adding a `release` line. When a plugin does not support toolchains or none is configured, it may keep using Maven's Java. A toolchain also **does not automatically make Surefire tests run on that same JDK**; check test JVM configuration and CI setup.

**Pick the right tool for the job:**

- Want to generate Java 8 classes with JDK 17: **`release=8`**.
- Want to build Java 21 features while Maven runs on JDK 17: need a **JDK 21 compiler**, via Toolchains or upgrading Maven's runtime appropriately.
- Want to confirm the app runs on Java 8: **execute the app/tests on Java 8**, not merely check class major version.
- Need a plugin that requires JDK 17 to execute: Maven or the plugin runtime must meet that requirement; `release=8` does not satisfy a plugin's runtime requirement.

## 10. JDK 8 exception: plugin 3.13.0 has a fallback mechanism

**JDK 8 lacks `javac --release`.** Before understanding the plugin's capability, a paradox easily arises: "If the software needs to run on Java 8, why wouldn't a POM with `maven.compiler.release=8` work when built with JDK 8?"

Apache Maven Compiler Plugin partially bridges this difference:

- With **Compiler Plugin 3.13.0 or newer** and the default **`javac`** compiler ID, when building on **JDK 9+**, the `release` property produces the corresponding `--release`.
- When building on **JDK 8**, the plugin can translate `release` to matching `source`/`target`, since JDK 8 **does not support `--release`**.
- With **Compiler Plugin older than 3.13.0** or a compiler other than `javac`, a JDK-based profile may be needed so `release` is only enabled when `javac` supports it.

Example configuration for **intentionally supporting builds on both JDK 8 and newer JDKs**:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>8</release>
                <source>8</source>
                <target>8</target>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This is only a **build/plugin snippet** (not a full POM). Apache Maven documentation describes this pattern for Compiler Plugin 3.13.0+ with the default compiler. **Do not combine all three flags directly in a JDK 9+ `javac` command**: `javac` rejects `--release` alongside `-source`/`-target`. The plugin selects the appropriate flags based on the running JDK.

When building on **real JDK 8** with `source`/`target` 8, the compiler only sees the APIs of the JDK 8 installation in use; even without `--release`, that still prevents accidental usage of Java 11 standard APIs. However, the project must still confirm that dependencies and plugin versions support JDK 8.

### Profile pattern for older plugins

If forced to use Compiler Plugin older than 3.13.0 (or a non-`javac` compiler), Maven docs illustrate enabling `release` conditionally:

~~~xml
<profiles>
    <profile>
        <id>javac-release</id>
        <activation>
            <jdk>[9,)</jdk>
        </activation>
        <properties>
            <maven.compiler.release>8</maven.compiler.release>
        </properties>
    </profile>
</profiles>
~~~

This is **only an illustrative configuration snippet** and must be paired with appropriate `source/target=8` for JDK 8. In modern systems, prefer upgrading the compiler plugin to a supported version and minimizing complex profile conditions whenever possible.

## 11. Can a single project use multiple Java levels?

Modules within the same reactor can have **different releases** if individual modules have separate compatibility requirements, for instance:

~~~text
multi-module-build/
├── pom.xml                  manages plugin versions
├── common-api/              release 8
├── service/                 release 17
└── application/             release 17
~~~

This is valid by design as long as dependencies flow in the compatible direction. **A release-8 module cannot depend on a library compiled to Java 17 class files if it must run on Java 8.** Conversely, a Java 17 module can use a Java 8 library if APIs and dependencies align.

Maven can manage the Compiler Plugin version in the parent:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Each child can set an appropriate `maven.compiler.release`. Avoid overriding `release` across multiple profiles without documented conditions; CI and local builds could otherwise emit different class-file versions.

**`pluginManagement` only manages default versions/config**; it does not automatically create goal executions. For `jar` packaging, the Compiler Plugin is typically already bound to the `compile`/`testCompile` lifecycle phases; `pluginManagement` supplies the version when the plugin is invoked.

To inspect the effective configuration of **a specific module**, run:

~~~bash
mvn -pl common-api help:effective-pom -Doutput=effective-common-pom.xml
mvn -pl service help:effective-pom -Doutput=effective-service-pom.xml
~~~

These commands assume the reactor has modules with those names or paths. Do not inspect only the parent's effective POM and assume every child shares the same `release`.

## 12. Release for main sources and test sources

Maven Compiler Plugin provides distinct goals:

- **`compiler:compile`**: compiles `src/main/java` in the appropriate packaging's `compile` phase.
- **`compiler:testCompile`**: compiles `src/test/java` in the `test-compile` phase.

Depending on the plugin version, `testCompile` can use dedicated properties such as **`maven.compiler.testRelease`**, **`maven.compiler.testSource`**, and **`maven.compiler.testTarget`** to override the target level for test sources. Without such an override, the general compiler/plugin configuration applies as defined by that plugin version.

In the Section 7 example, the project sets `maven.compiler.release=8`; both main and test code only use Java 8-compatible syntax. **JUnit 5.10.x supports Java 8**, so the example's test sources compile under Java 8 release even if Surefire runs on a newer JVM.

In practice, a **library published for Java 8** sometimes uses a test harness needing Java 17 APIs. In such cases, you can set `maven.compiler.testRelease=17` if the Compiler Plugin supports it and the JDK compiler is sufficiently new. However:

1. Java 17 test classes **will not run on JVM 8**.
2. CI must run tests under a JVM compatible with the test class versions.
3. This does not prove the main artifact is Java 8-compatible if runtime dependencies still require newer Java.
4. When Java 8 support is a release criterion, you still need a test or smoke-test step on a **real Java 8 runtime**.

**Do not use a higher `testRelease` to hide errors in main code**: code in `src/main/java` intended for Java 8 must be compiled targeting Java 8 and use only matching APIs.

## 13. Three other pitfalls that --release does not solve by itself

### 13.1. Third-party dependencies using higher bytecode

Suppose your project sets `release=8`, yet dependency `library-x.jar` was compiled with class major 61 (Java 17). Maven accepting the dependency coordinates **does not make that JAR Java 8-compatible**.

Failures can occur:

- At compile time if `javac` must read class files newer than the compiler in use.
- On Java 8 at runtime when a dependency class is loaded, throwing `UnsupportedClassVersionError`.
- When a transitive library version changes or packaging pulls in newer classes, even if your project's source code is unchanged.

Check the **minimum Java version** of dependencies in official docs/release notes, inspect the dependency tree, and **test on the target JVM at runtime**. `--release` primarily guards **versioned Java platform API usage**, not full compatibility auditing of every third-party JAR.

### 13.2. JDK APIs vs. third-party APIs

`--release 8` checks Java 8 platform APIs provided by `javac`. It **cannot know** whether a third-party library you call maintains binary compatibility with another version in production, or whether a third-party method only exists in a newer library release.

For instance, `com.vendor.Library.newMethod()` compiles if the classpath contains the newer version, while a runtime carrying an older version throws `NoSuchMethodError`. That is a **dependency version/binary compatibility** issue requiring runtime dependency verification, which `release` alone cannot solve.

### 13.3. Reflection, native libraries, and runtime environment

An application can use reflection to invoke newer APIs by string name, load services via `ServiceLoader`, use JNI, or depend on native libraries. `--release` does not catch every dynamic behavior of that sort.

Run **integration/smoke tests** on the target runtime, especially when supported Java versions are a product commitment. Compile-time API compatibility is essential, but never replaces testing in a real environment.

### Multi-release JARs and the Java Platform Module System

Some dependencies ship as **multi-release JARs**, containing JVM-version-selected classes under `META-INF/versions`. A single JAR may provide different implementations for Java 8, 11, 17, etc., so reading one class file or inspecting one major version does not reflect all runtime behavior. Check library documentation and test on supported JVMs.

With JPMS/module-path in Java 9+, module resolution, exports, and opens rules also differ from the traditional classpath. `release` governs versioned platform APIs, not application module-path conflicts.

## 14. Maven commands to inspect the actual configuration

### 14.1. Identify the JDK running Maven

~~~bash
mvn --version
~~~

Output typically shows the Maven version, Java version, and Java home. Do not rely solely on `java -version`, as Maven may be launched by an IDE, wrapper, or script with a different `JAVA_HOME`.

### 14.2. Inspect the effective POM

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

In the generated file, search for:

~~~xml
<maven.compiler.release>8</maven.compiler.release>
~~~

and the effective Compiler Plugin version/configuration. This is a **single sample line**, not the entire effective POM. If configuration is managed in a parent or profile, the effective POM shows the final values received by the module.

**Do not edit the generated `effective-pom` file**; edit the actual source POM, parent, or profile defining the option. In multi-module builds, run the command in the target module or pass `-pl`/`-f`.

### 14.3. Evaluate a property

~~~bash
mvn help:evaluate -Dexpression=maven.compiler.release -q -DforceStdout
~~~

If using the sample POM and a supporting Help Plugin, the output will be:

~~~text
8
~~~

You can inspect other properties as needed:

~~~bash
mvn help:evaluate -Dexpression=maven.compiler.source -q -DforceStdout
mvn help:evaluate -Dexpression=maven.compiler.target -q -DforceStdout
~~~

If the POM only sets `release`, the `source`/`target` properties **do not necessarily evaluate to a value**; that is not an error. The goal is to verify the effective `release` and confirm the Compiler Plugin receives the intended configuration.

### 14.4. Read compiler logs

~~~bash
mvn -B -ntp -X clean compile
~~~

Look for lines mentioning Compiler Plugin, `release`/`source`/`target`, and compiler arguments. Log output varies with Maven, Compiler Plugin, fork configuration, and compiler backend. **Do not expect every log to print `javac --release 8` verbatim** if the plugin uses the in-process Java Compiler API.

### 14.5. Verify the class file

~~~bash
javap -verbose target/classes/vn/example/target/LegacyApp.class
~~~

**Major 52** confirms the application's class file was generated for a Java 8 target. Another class having a different major version could be from another module, generated sources, or an unexpectedly shaded/packaged dependency. Inspect the artifact from the right module and build version rather than reading stale `.class` files from an earlier build.

### 14.6. Test on the real runtime

Run the application on the target Java version, run integration tests, and compare logs. If CI only uses a newer JDK, use a **CI matrix with JDK 8** (for artifacts compiled targeting Java 8) or an appropriate staging environment. Do not ship a Java 8 artifact to production merely because compiler logs show `--release 8` without checking dependencies.

## 15. Common errors and fixes

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `release version 21 not supported` | Current `javac` does not support target Java 21. | Use a sufficiently new JDK compiler and check Maven Toolchains / `mvn --version`. |
| `invalid target release: 17` | Compiler does not support target 17. | Verify the actual compiler JDK, not just the target property. |
| `source release 17 requires target release 17` | `source` and `target` are incompatible. | Pick a valid `source`/`target` pair or use a single `release`. |
| `record`/`var` rejected | `source` set lower than the language feature's version. | Rewrite code for target Java or raise `release` per product policy. |
| `cannot find symbol: isBlank()` with `--release 8` | API introduced in Java 11. | Use a Java 8 API or intentionally raise the Java target. |
| Build passes, yet Java 8 JVM throws `NoSuchMethodError` | Newer API used due to `source`/`target` alone, or different runtime dependency version. | Use `release`, check runtime classpath, test on Java 8. |
| JVM throws `UnsupportedClassVersionError` | Class file major version exceeds what the JVM supports. | Recompile with proper `release` and inspect dependency bytecode. |
| Main compiles for Java 8, yet tests only run on JDK 17 | Test framework/`testRelease` requires Java 17. | Separate test harness while keeping a Java 8 smoke test, or choose compatible test dependencies. |
| `source`/`target` and `release` configuration conflict | `javac --release` cannot be combined directly with `-source/-target`. | Prefer `release` on JDK 9+; understand the plugin 3.13.0 JDK 8 exception properly. |
| `--release` unrecognized | Invoking JDK 8 `javac` directly or using another compiler backend. | Use JDK 9+ or appropriate fallback/`source-target` for the environment and plugin version. |
| `maven.compiler.release=8` yet class is major 61 | Module/profile ignored config, stale build output, or different compiler. | `mvn clean compile`, effective POM, Compiler Plugin logs, `javap` on the right class. |
| Maven Core/plugin fails to run on older JDK | Maven/Plugin runtime has its own Java requirement. | Upgrade Java running Maven or choose a compatible plugin; `release` does not change Maven's JVM. |
| Third-party library still fails on Java 8 | Dependency uses major >52 or newer runtime APIs. | Pick a library version supporting Java 8 and test on real Java 8. |
| Maven Compiler Plugin uses unexpected `source`/`target` | Plugin/config not pinned; defaults vary by version. | Pin plugin version and declare `maven.compiler.release` explicitly. |

Do not fix `UnsupportedClassVersionError` by arbitrarily changing `target` and ignoring the APIs or dependencies in use. Identify **which class failed**, its major version, whether it belongs to your module or a third-party JAR, and the **actual runtime JVM**.

## 16. Before–after example for a project needing Java 8 support

### Before: building on JDK 17 with only source/target set

~~~xml
<properties>
    <maven.compiler.source>8</maven.compiler.source>
    <maven.compiler.target>8</maven.compiler.target>
</properties>
~~~

Consequence: the compiler can accept code calling Java 11 APIs like `String.isBlank()`, produce major 52, and pass unit tests on JDK 17. Production on Java 8 crashes at runtime.

### After: using release as the contract

~~~xml
<properties>
    <maven.compiler.release>8</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

When compiled with JDK 17 and a compatible Compiler Plugin, calling Java 11 APIs is rejected at compile time. The team does not need to deploy a broken build to a Java 8 environment to catch that **platform API error**.

**Still required:**

1. Pin a verified Maven Compiler Plugin version.
2. Check minimum JDK requirements of Maven, Compiler Plugin, and other plugins.
3. Check version/bytecode/API compatibility of runtime dependencies.
4. Run actual tests/smoke tests on a Java 8 JVM.
5. Ensure packaging/launchers do not pull in classes from another module built for a higher Java version.

This is the practical compatibility process, rather than treating `release` as a switch guaranteeing "everything definitely runs on Java 8."

## 17. Checklist before claiming support for a Java target

1. **Identify the lowest Java target genuinely needing support**: Java 8, 11, 17, or 21; do not pick based on the newest JDK on a developer's laptop.
2. **Pin Maven/Compiler Plugin versions**; verify the plugin still supports the JDK running Maven and the chosen release.
3. **Set `maven.compiler.release` explicitly**; avoid relying on defaults or standalone `source`/`target` on newer JDKs.
4. **Inspect `mvn --version` and compiler runtime** to see which JDK executes the build.
5. **Verify language features** used in `src/main/java` belong to the Java target; do not use preview features excluded from the release without dedicated design.
6. **Verify Java platform APIs** via `--release`: APIs newer than the target Java version must be rejected by the compiler.
7. **Check class major versions** with `javap -verbose` or equivalent on the right module's artifact.
8. **Check direct and transitive dependencies** for minimum Java version, class files, and runtime compatibility.
9. **Evaluate `testRelease`/test JVM**: which JVM runs tests, and do test dependencies require a newer Java version?
10. **Run a clean build**: `mvn clean verify` from the managed POM/branch/CI.
11. **Run the application on the lowest supported JVM** with the exact distribution and runtime classpath.
12. **Inspect multi-module/parent/profiles** to ensure no module overrides `release` without documentation.
13. **If using Toolchains**, confirm the compiler JDK is genuinely selected and CI installs the proper toolchain.
14. **When raising the Java target**, document the minimum runtime change in release notes and verify customer environments remain compatible.
15. **Maintain a CI matrix** covering at least the standard build JDK and the lowest Java JVM the product commits to support.

## 18. Practice exercises

**Exercise 1 — measure the three properties.** On JDK 17, compile `Hello.java` with `-source 8 -target 8` and with `--release 8`, then run `javap -verbose`. Explain why both can produce major 52 without having the same API enforcement scope.

**Exercise 2 — newer API in older bytecode.** Compile `NewApiProbe.java` using `String.isBlank()` with `-source 8 -target 8`; observe that the compiler may accept it on JDK 17. Next, run with `--release 8` and inspect the compile error. If you have a Java 8 runtime, try running the older-bytecode build and distinguish `NoSuchMethodError` from `UnsupportedClassVersionError`.

**Exercise 3 — Maven POM and output.** Create the project in Section 7 and run `mvn clean verify`. Run `LegacyApp`, verify stdout **`Java 8 target OK: MAVEN, JAVA`**, and confirm class major 52.

**Exercise 4 — raising the Java target.** Change `maven.compiler.release` from 8 to 11 and add a `String.isBlank()` call in an experimental module. Explain why the Java 11 build compiles cleanly yet can no longer keep a Java 8 runtime guarantee.

**Exercise 5 — JDK compiler older than target.** In an environment with `javac 17`, try setting `release=21` in an experimental POM and read the error. Explain why a sufficiently new compiler is required rather than changing the Maven version or adding a dependency.

**Exercise 6 — runtime dependency.** Add a third-party library whose minimum Java runtime is newer than Java 8; inspect its class major version with `javap` and test on Java 8. Explain why `--release 8` does not automatically convert that dependency into Java 8 bytecode.

**Exercise 7 — multi-module.** Design a parent managing the Compiler Plugin, an API module targeting Java 8, and a service module targeting Java 17. Inspect each effective POM and describe the safe dependency direction between the two modules.

### Summary

**`source` restricts syntax, `target` restricts `.class` format, and `release` enforces syntax, class file format, and Java platform APIs for the target version.** When a Maven project needs to run on an older Java version while built with a newer JDK, `maven.compiler.release` is the approach recommended by Apache Maven.

Do not equate "compiler runs JDK 17," "class major 52," and "application definitely runs on Java 8." For a genuine compatibility commitment, **configure `release` properly, verify dependencies, use an appropriate compiler/JDK, and test on the lowest supported Java runtime**.

### Official Documentation

- [Apache Maven — Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html)
- [Apache Maven Compiler Plugin — Setting the --release of the Java Compiler](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven Compiler Plugin — Setting the -source and -target of the Java Compiler](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-source-and-target.html)
- [Apache Maven Compiler Plugin 3.13.0 — compiler:compile parameters](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.13.0/compile-mojo.html)
- [Apache Maven Compiler Plugin — Compile Using A Different JDK](https://maven.apache.org/plugins/maven-compiler-plugin/examples/compile-using-different-jdk.html)
- [Apache Maven Toolchains — Guide](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Oracle Java 17 — javac command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html)
- [Oracle Java 17 — javap command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html)
