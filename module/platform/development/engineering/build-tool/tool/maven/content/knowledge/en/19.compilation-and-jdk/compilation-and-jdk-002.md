# Maven: Configuring the Java Version with `maven.compiler.release`

> **Build Tool Maven · Compilation and JDK**  
> Hands-on guide for Maven 3.x, **JDK 17+**, and Maven Compiler Plugin **3.14.1**. Notes regarding JDK 8 and Maven 4 are clearly distinguished where needed.

## 1. Purpose of `maven.compiler.release`

In a Maven-based Java project, we generally need to answer three questions:

1. Which **Java syntax version** is the source code allowed to use?
2. Which **JVM version** can read the generated `.class` files?
3. Which **standard Java SE APIs** from which version is the code allowed to call?

The configuration:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

answers all three questions **at compile time using `javac` with `--release` support**. Maven Compiler Plugin uses the `maven.compiler.release` property value to pass `--release 17` to the Java compiler. As a result:

- The Java language is restricted to **source level 17**.
- Bytecode is generated for the **Java 17 class-file format**.
- Public **Java SE APIs** that the compiler permits referencing are restricted to Java 17 (preventing accidental use of Java 21 APIs when targeting Java 17).

**Key distinction:** `maven.compiler.release=17` does not mean Maven **automatically installs or selects JDK 17**. If the machine uses JDK 21, which supports target release 17, Maven can compile for Java 17 using JDK 21. If the compiler is only JDK 11, it cannot compile for a **future** release like 17. When you need to select the exact JDK executing the compiler, you must control `JAVA_HOME`, the CI image, or **Maven Toolchains**.

The first verification commands to run on any machine:

```bash
java -version
javac -version
mvn -version
```

Here, `mvn -version` typically reports the JVM that **Maven itself is running on**; if the compiler is selected via a toolchain or a separate fork, the actual JDK used for compilation may be **different**.

### Expected Learning Outcomes

- Write a valid Java 17 POM using `maven.compiler.release`.
- Distinguish `release` from `source`/`target` and from the Maven/JDK versions.
- Run the sample project and verify that the class file has `major version: 61` for Java 17.
- Understand why `--release 8` on JDK 17 rejects `List.of`, even though `-source 8 -target 8` may still compile that code.
- Troubleshoot `release version ... not supported`, `UnsupportedClassVersionError`, missing APIs, and IDE/CI using the wrong JDK.
- Know how to configure properties in a multi-module parent POM and when Toolchains are needed.

## 2. Where does Maven Compiler Plugin sit in the build?

Maven has **lifecycle phases** such as `validate`, `compile`, `test-compile`, `test`, `package`, and `verify`. For a `packaging=jar` project, Maven defines default lifecycle bindings to invoke the Compiler Plugin in the appropriate compilation phases:

- **`compiler:compile`**: compiles main code in `src/main/java` into `target/classes`.
- **`compiler:testCompile`**: compiles test code in `src/test/java` into `target/test-classes` (with the test classpath).

When running:

```bash
mvn clean compile
```

Maven runs phases up to `compile` of the default lifecycle after `clean`. The Compiler Plugin receives configuration parameters. The `maven.compiler.release` property maps to the **`release`** parameter of the compiler goal; it is not a Java runtime property or a direct flag for the application program.

A standard POM should **pin the Maven Compiler Plugin version**. Do not rely solely on the default/arbitrary plugin version from a Maven distribution or parent POM and expect every machine to interpret `release` identically.

### 2.1. Setting the property cleanly at the POM level

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

This is a **fragment** placed inside `<project>`. It only takes effect when the Maven Compiler Plugin executes with a version that supports the property. Starting from Maven Compiler Plugin **3.6**, the `release` parameter and `maven.compiler.release` property are supported; newer versions include additional compatibility handling for JDK 8.

### 2.2. Setting directly inside the plugin

A semantically equivalent approach:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is also a POM fragment, not a standalone file.

**Which approach should you choose?** For a project using a single common Java target, `<maven.compiler.release>17</maven.compiler.release>` is easy to read, easy to inherit from a parent, and easy to override via a Maven user property. For complex requirements across executions or toolchains, a `<configuration>` block may be more suitable.

**Avoid conflicting configuration:** do not set `maven.compiler.release=17` in one place and `<release>11</release>` or different `source`/`target` values in another, and then guess the result. When plugin configuration specifies an explicit value, Maven follows its own property interpolation and parameter injection rules; inspect the effective POM and compiler logs rather than assuming a universal override order.

## 3. Why is `--release` better than just `-source` and `-target`?

Before Java 9, developers typically used two `javac` flags:

- `-source N`: restricts syntax/language features to level N.
- `-target N`: selects the **bytecode format** compatible with the target JVM version.

However, these two flags **do not automatically restrict the API set of the current JDK**. You could compile on JDK 17 with `-source 8 -target 8`, accidentally call a method introduced in Java 9+, and hit a method/class linkage error when running on JVM 8.

`javac --release N` (introduced in **JDK 9**) simultaneously sets **language level, bytecode, and the set of Java SE platform APIs** to release N. It replaces having to manually configure bootclasspath/system paths to cross-compile to older Java versions in many cases.

| Aspect | `-source 8` | `-target 8` | `--release 8` on a supporting newer JDK |
| --- | --- | --- | --- |
| Restricts Java syntax | Yes | Not directly | **Yes** |
| Produces Java 8-compatible class files | Not primary role | **Yes** | **Yes** |
| Prevents using Java SE APIs introduced in Java 9+ | **Not guaranteed** | **No** | **Yes** |
| Means the compiler is running on JDK 8 | No | No | **No** |
| Means third-party libraries automatically support Java 8 | No | No | **No** |

With Maven Compiler Plugin, the legacy configuration:

```xml
<properties>
    <maven.compiler.source>8</maven.compiler.source>
    <maven.compiler.target>8</maven.compiler.target>
</properties>
```

does not provide the same API guarantee as:

```xml
<properties>
    <maven.compiler.release>8</maven.compiler.release>
</properties>
```

On JDK 9+ supporting release 8, the second approach is recommended. Apache Maven Compiler Plugin also recommends using `maven.compiler.release` instead of `source`/`target`-only configuration with modern plugin versions.

### 3.1. Standalone experiment: Java 8 syntax, Java 9 API

Create a **separate** test directory (no Maven needed) and the file `ApiProbe.java`:

```java
import java.util.List;

public final class ApiProbe {
    private ApiProbe() {
    }

    public static void main(String[] args) {
        System.out.println(List.of("a", "b").size());
    }
}
```

This is Java source using Java 8-compatible syntax, but calling `List.of` — an API **only available since Java 9**. Using **JDK 17**:

```bash
javac -source 8 -target 8 ApiProbe.java
java ApiProbe
```

Normally `javac` can compile this code (possibly emitting a warning about bootstrap class path/system modules path), because the visible APIs are still those of JDK 17. Running on JDK 17, stdout is:

```text
2
```

However, the class file built with `-target 8` only has the Java 8 **format**; if executed on JVM 8, `java.util.List` has no static `of` method, so executing that call will fail with an error like `NoSuchMethodError`. Passing on JVM 17 **does not prove** the application runs on JVM 8.

Now test **independently**, still using JDK 17:

```bash
javac --release 8 ApiProbe.java
```

This time the compiler must **reject using `List.of`** because that API does not belong to Java 8. You may see a message such as:

```text
error: cannot find symbol
    symbol:   method of(java.lang.String,java.lang.String)
    location: interface java.util.List
```

This is a **representative message excerpt** rather than a character-for-character guarantee of `javac` output; formatting varies by JDK. The experiment demonstrates that `--release` catches the issue **at compile time** instead of letting the application fail when deployed to an older JVM.

**Do not confuse with dependencies from Maven Central:** `--release` controls **Java SE platform APIs** and the compiler target; it does not verify the bytecode/API version of every third-party library. If a dependency was compiled for Java 21 while you use compiler/JDK 17, you can still encounter class-file version incompatibility errors when reading that JAR.

## 4. Release numbers and class-file versions

Common milestones:

| Java release | Property configuration | Class-file major version |
| --- | --- | --- |
| Java 8 | `<maven.compiler.release>8</maven.compiler.release>` | **52** |
| Java 11 | `<maven.compiler.release>11</maven.compiler.release>` | **55** |
| Java 17 | `<maven.compiler.release>17</maven.compiler.release>` | **61** |
| Java 21 | `<maven.compiler.release>21</maven.compiler.release>` | **65** |

The **release number** is `8`, `11`, `17`, `21` — **never** write `1.17`. Version formats like `1.8` seen in older Java configurations must not be carried over to `--release 17` as `1.17`.

**Not every `javac` build supports every historical release.** A newer JDK compiler only supports a defined set of targets and may drop overly old releases. A JDK 11 compiler cannot target 17; JDK 17 cannot target 21. To check which targets are supported, consult `javac --help` for the JDK actually in use:

```bash
javac --help
```

The `--release` line lists the versions available in that JDK. If you are using Maven Toolchains, `javac` on your shell may **not** be the compiler chosen by the plugin; check your toolchain/configuration.

## 5. Complete, runnable Maven + Java 17 example

Practice objectives:

- Create a `release-configuration-demo` project using Java 17.
- Specify `maven.compiler.release=17` in the POM and pin Compiler Plugin `3.14.1`.
- Use a **Java record** (standard language feature since Java 16) and `String.isBlank()` (Java 11+) in source code. Both features are valid for target Java 17.
- Build with Maven, run the class directly (no third-party JARs needed), and verify bytecode major version **61**.
- Intentionally test target 11 to observe the compile error when source code uses a record.

### 5.1. Directory structure

```text
release-configuration-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── Main.java
```

Requires JDK 17+ with an appropriate compiler, Maven 3.x, and remote repository access if Maven plugins are not yet cached locally. No test dependencies are needed.

### 5.2. Complete POM

Create `release-configuration-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>release-configuration-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why is this sufficient?**

- `<modelVersion>4.0.0</modelVersion>` identifies the standard Maven POM model.
- `<packaging>jar</packaging>` selects the default JAR lifecycle.
- `<maven.compiler.release>17</maven.compiler.release>` instructs the compiler to target Java 17.
- `<project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>` ensures consistent source text decoding; it does not replace `--release`.
- Compiler Plugin version `3.14.1` supports the `maven.compiler.release` property.
- There is no need to specify `<maven.compiler.source>` or `<maven.compiler.target>` in this sample; `release` already supplies the three required constraints.

### 5.3. Complete Java class

Create `release-configuration-demo/src/main/java/org/example/Main.java`:

```java
package org.example;

public final class Main {
    private Main() {
    }

    private record BuildInfo(String tool, int javaRelease) {
    }

    public static void main(String[] args) {
        BuildInfo info = new BuildInfo("Maven", 17);
        String spaces = "   ";

        System.out.println(info.tool()
                + " targets Java " + info.javaRelease());
        System.out.println("blank=" + spaces.isBlank());
    }
}
```

This is **valid Java 17 code**, using the nested record `BuildInfo` and `String.isBlank`. A nested record is implicitly a static nested member, so it can be instantiated directly inside static `main`.

**Class explanation:**

- Class name `Main` matches filename `Main.java`.
- Package `org.example` matches directory `org/example`.
- `BuildInfo` is a record providing accessors `tool()` and `javaRelease()`.
- `String.isBlank()` returns `true` for a string containing only whitespace.
- There is no `Math.random`, current time, locale dependency, or external file I/O, so the output is deterministic and can be compared exactly.

### 5.4. Compile and run

Inside the `release-configuration-demo` directory:

```bash
java -version
javac -version
mvn -version
mvn clean compile
java -cp target/classes org.example.Main
```

**Exact stdout of the final Java command**:

```text
Maven targets Java 17
blank=true
```

The `mvn clean compile` command outputs extensive Maven logs, not just those two lines. The two lines are the output written by the Java program, excluding Maven logs.

**Why does `java -cp target/classes` work here?** `Main` only depends on JDK classes and the nested record class generated by the compiler in `target/classes`; there are no third-party JARs. If a real project has external dependencies, you must include the runtime classpath or use the Maven Exec Plugin / appropriate packaging.

### 5.5. Verify the class-file major version

After compiling:

```bash
javap -verbose -classpath target/classes org.example.Main
```

Look for the line:

```text
major version: 61
```

This is the bytecode signature of **Java 17**. `javap` is a tool bundled with the JDK, not a Maven plugin. It reads the generated class file; this verification is far more reliable than guessing from the POM, especially when a project has complex parents, profiles, or plugin configurations.

You can also inspect the nested record:

```bash
javap -verbose -classpath target/classes 'org.example.Main$BuildInfo'
```

Quoting with `'...'` above works in many Unix shells, whereas quoting a class name containing `$` **differs in Windows PowerShell/cmd**; use the class file path inside `target/classes` when needed or quote according to your shell. To avoid shell differences, inspecting `org.example.Main` in the first command is sufficient to verify the compiler target in this example.

**Important note:** the bytecode major version **only confirms the file format**. It does not by itself prove that newer Java SE APIs were not called; `--release` is what enforces API checks during the build. Additionally, the major version does not certify that runtime dependencies have compatible bytecode.

### 5.6. Packaging the JAR

```bash
mvn clean package
jar tf target/release-configuration-demo-1.0.0.jar
```

The JAR will contain `org/example/Main.class`, the `BuildInfo` class file, and manifest metadata. However, the sample POM **does not configure `Main-Class`**, so there is **no** guarantee that:

```bash
java -jar target/release-configuration-demo-1.0.0.jar
```

will run the program: `java -jar` requires a proper manifest entry. Running `java -cp target/classes org.example.Main` is the simple, accurate approach for this lesson.

## 6. Experiment: changing release and observing errors

Using the sample project with the Java record from Section 5, try **temporarily overriding the property** without editing the POM:

```bash
mvn clean compile -Dmaven.compiler.release=11
```

With the Compiler Plugin reading this user property, the compiler must **reject source code containing `record`**, because records are a language feature newer than Java 11. The error may look like:

```text
records are not supported in -source 11
(use -source 16 or higher to enable records)
```

This block only illustrates the **core message**; error line numbers, positions, and formatting depend on the JDK and plugin. The build fails **intentionally**. Afterward, restore by running:

```bash
mvn clean compile
```

so the target returns to Java 17 per the POM.

### 6.1. Using a release higher than the JDK compiler

If **javac 17** is in use, running:

```bash
mvn clean compile -Dmaven.compiler.release=21
```

cannot target Java 21 using a JDK 17 compiler. A typical error is:

```text
error: release version 21 not supported
```

This is an error about **compiler capability**, not a bug in `Main`. To build Java 21, you need a **JDK 21+ compiler supporting target 21**, and must configure Maven or a JDK toolchain accordingly. Simply changing `release=21` in the POM does not install a newer compiler.

### 6.2. Running Java 17 bytecode on an older JVM

If `Main.class` has major version 61 and is run on a Java 11 JVM (which supports at most major 55), class loading fails with an error such as:

```text
java.lang.UnsupportedClassVersionError:
... has been compiled by a more recent version of the Java Runtime
```

This is a **typical error pattern**; do not match the stacktrace word for word. The fix is not superficially changing the `java -version` displayed in an IDE. Instead:

1. Identify the **JDK/JRE actually running the application**.
2. Decide the minimum runtime version the project commits to support.
3. Use a compiler with `maven.compiler.release` no higher than the target runtime.
4. If the code uses newer APIs/syntax, rewrite the code or upgrade the runtime; do not force the compiler to emit lower bytecode via conflicting flags.

### 6.3. Does release 17 work on JDK 21?

Yes, **if JDK 21's `javac` supports `--release 17`**, it can compile Java source against Java 17 platform APIs and produce major 61. `mvn -version` may print JVM 21 while the output still targets Java 17.

This is an example of **cross-compilation** (*compiling for a release different from the running JDK*), not Maven changing the process's JVM to 17.

### 6.4. Caution when testing overrides on real projects

In the demo, the property is at the POM level and the plugin has no other explicit `<release>`. Thus, passing `-Dmaven.compiler.release=11` or `=21` effectively demonstrates the user property.

In real-world projects with parent inheritance, profiles, plugin executions, system properties, or `<configuration><release>...</release></configuration>`, never assume a CLI flag always overrides every setting. Inspect the effective POM and verify the actual class file after `clean compile`.

## 7. `maven.compiler.release` neither installs a JDK nor changes the runtime

A common mistake is setting:

```xml
<maven.compiler.release>17</maven.compiler.release>
```

and concluding "every developer is now using JDK 17." That is **false**. The property only selects the target Java release **when the Maven Compiler Plugin is invoked**.

Four distinct entities:

| Entity | Determined by | How to check |
| --- | --- | --- |
| Java runtime running Maven | Typically `JAVA_HOME`, PATH, Maven launcher | `mvn -version` |
| Java compiler used by the project | JDK running Maven, Toolchains, `fork`/`executable`, plugin config | Compiler/plugin log, toolchain selection |
| Java release of bytecode/APIs | `maven.compiler.release` / Compiler Plugin `<release>` | `javap -verbose`, check compiler flags |
| Java runtime running app/tests | `java` command, container, CI runner, Surefire/Failsafe JDK config | `java -version`, test runtime logs |

### 7.1. `JAVA_HOME` and `PATH`

On Linux/macOS, when Maven needs Java from a specific location, `JAVA_HOME` is usually set to the **JDK root directory**, not `.../bin/java`. On Windows, the Maven script or IDE may pick a JDK from environment variables or toolchain configuration.

To inspect, run:

```bash
mvn -version
java -version
javac -version
```

If the three commands report different versions, review how Maven/IDE is launched along with `JAVA_HOME` and `PATH`. Even when the versions match, **Maven Toolchains** or plugin compiler `executable` settings can still select a different compiler.

### 7.2. Maven Wrapper does not replace JDK setup

Maven Wrapper (`mvnw`) helps teams standardize the **Maven distribution/version** used. It **does not automatically install JDK 17** or guarantee that the OS/CI already provides a suitable target `javac`.

A reliable pipeline must explicitly specify:

- The JDK distribution/version in the CI runner, or Maven Toolchains.
- The Maven version (Wrapper or standardized image).
- The Maven Compiler Plugin version.
- `maven.compiler.release` as the target contract.
- The runtime version for the application and tests.

### 7.3. IDEs may compile differently from Maven

IDEs typically maintain separate settings for **Project SDK**, **language level**, **bytecode target**, and **Maven runner JDK**. If the IDE runs fine while `mvn clean compile` fails, or vice versa, check the Maven importer/runner JDK, `JAVA_HOME`, effective POM, and compiler logs.

**Use the Maven CLI in CI as the final source of truth** for Maven artifacts, rather than relying solely on the Run button in an IDE.

## 8. When you need an exact JDK: Maven Toolchains

`maven.compiler.release` specifies the **target**; Maven Toolchains can select a **specific compiler JDK** independent of the JDK running Maven. This is a solid solution for projects enforcing a "compile with JDK 17" policy even when Maven runs on another JDK.

### 8.1. The Toolchains concept

Maven Toolchains combines:

1. A **`toolchains.xml`** file on the build machine describing installed JDKs.
2. The Maven Toolchains Plugin or compiler plugin configuration requesting a JDK with matching properties.
3. **Toolchain-aware** plugins such as the Maven Compiler Plugin using the selected JDK.

An **illustrative** `toolchains.xml` (the JDK path must actually exist on the machine):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/jdk-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Typically this file is at `~/.m2/toolchains.xml`. On Windows, `jdkHome` is a valid native path to the JDK, not `/opt/jdk-17`. The `/opt/jdk-17` path in the example is only valid **if that is an actual JDK 17 installation** on Linux/macOS; do not copy it verbatim to another environment.

### 8.2. Selecting a toolchain directly in the Compiler Plugin

Plugin **fragment** to use with a POM having `maven.compiler.release=17`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <jdkToolchain>
            <version>17</version>
        </jdkToolchain>
    </configuration>
</plugin>
```

Maven Compiler Plugin supports `jdkToolchain` and looks up a matching JDK from toolchains. **Do not use this snippet if you have not defined an appropriate JDK on the machine** — it will not automatically download or install a JDK.

**Version matching note:** Toolchains may identify versions as `17`, `17.0.x`, or other formats; requesting exact version `17` may **not** match an entry recorded as `17.0.12`. Maven documentation recommends using a suitable version range when patch releases should be accepted, such as `[17,18)` in the requirement configuration.

### 8.3. Toolchains Plugin shared across multiple plugins

When you want the compiler, Javadoc, and compatible goals to see the same selected JDK, you can use `maven-toolchains-plugin` and project profile/toolchain configuration. Below is a **conceptual fragment** using a single toolchain:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <goals>
                <goal>toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>[17,18)</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

In Maven Toolchains Plugin, the `toolchain` goal has a default lifecycle binding to `validate` for the described plugin version; Maven then makes the selected toolchain available in the session for toolchain-aware plugins. When using it, check the Maven Toolchains Plugin/version and the actual `toolchains.xml` file.

**Important:** Toolchains only affects **plugins that support Toolchains**. Not every plugin or Java shell command automatically switches to JDK 17 just because a toolchain was selected. Running unit tests/runtime in CI on the desired Java version is a separate concern.

## 9. Java 8 and Maven Compiler Plugin 3.13.0+ have an important exception

`javac --release` only appeared in **JDK 9**. JDK 8 **does not recognize** the `--release` option. However, starting in **3.13.0**, Apache Maven Compiler Plugin includes special handling:

- When running the `javac` compiler on **JDK 9+**, `maven.compiler.release=8` translates to `--release 8` (assuming target 8 is still supported).
- When running `javac` on **JDK 8** with plugin version **3.13.0+**, the plugin can **translate `release=8` into `source=8`/`target=8`** for compatibility because JDK 8 lacks `--release`.
- This translation **does not** mean `javac 8` suddenly supports `--release`. It does not enable a JDK 8 compiler to compile Java 17 or access Java 17 APIs.
- For plugins **older than 3.13.0** or a `compilerId` other than `javac`, handle according to that plugin version's documentation, potentially using JDK-conditional profiles.

This explains why a POM using:

```xml
<properties>
    <maven.compiler.release>8</maven.compiler.release>
</properties>
```

can compile under **either JDK 8 or JDK 17** (with Maven Compiler Plugin 3.14.1). On JDK 8, the compiler uses native JDK 8 APIs and matching `source`/`target`; on JDK 17, `--release 8` restricts Java SE APIs. **Always verify the real compiler version**, not just the property name.

### 9.1. FAQ: setting release 17 while Maven runs on JDK 8?

Invalid with a JDK 8 compiler. Despite the newer plugin's compatibility fallback, `javac 8` **cannot compile Java 17 syntax, APIs, or target**. You need a **JDK 17+ compiler**. A plugin cannot invent compiler capabilities.

### 9.2. Target release too old on a very new JDK

If a newer compiler no longer supports a legacy Java release, `--release N` may report that target N is unsupported. Use an appropriate compiler/toolchain for the legacy version, or raise the runtime target after evaluating compatibility. Do not hack bootclasspaths or classfile bytecode with uncontrolled scripts to "force" compatibility.

## 10. Parent POM and multi-module: one shared release, varying needs

In a multi-module reactor, the parent POM can specify a shared Java target:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

This is a **fragment** placed in an appropriate parent POM, not a complete POM file. When a child has a valid `<parent>` relationship, properties and plugin management are inherited per the Maven model, and the Compiler Plugin applies via effective lifecycle/plugin declarations.

**Do not confuse aggregation with inheritance:** a root POM listing `<modules>` is not enough for every module to inherit `maven.compiler.release=17`; each module needs a parent/management relationship or its own configuration.

If one module truly must target Java 11 while others target 17, you can override:

```xml
<properties>
    <maven.compiler.release>11</maven.compiler.release>
</properties>
```

in the child POM **whose Java sources/APIs are Java 11-compatible**. Do not copy a module containing Java 17 records into a module targeting 11 and expect Maven to downlevel the language automatically.

### 10.1. A shared release does not imply compatibility across every module

Suppose `api` targets Java 17, `service` targets Java 11, and `service` depends on `api`. When a compiler reads Java 17 API bytecode (major 61), a JDK 11 compiler cannot read that class; even if a JDK 17 compiler targets 11, a Java 11 runtime cannot load a Java 17 JAR. You must design a **dependency graph consistent with the minimum runtime**.

If a Java 11 module needs to use an internal API, the library providing that API should be compiled for Java 11 or lower, unless the API is separated or packaged under a different compatibility scheme. `maven.compiler.release` only controls the output **of the module currently being compiled**; it does not rewrite classes in dependencies.

### 10.2. Different profiles can change the release

For example, a CI profile might set a different `maven.compiler.release` than local builds. However, for large teams, implicitly changing the compiler target based on OS, JDK, or file activation can cause the same commit to yield incompatible artifacts. Standardize the target release as an explicit configuration versioned with the code, and inspect the effective POM in pipelines.

Only use profiles with different releases if you are genuinely building/testing a **compatibility matrix** and the code supports all selected releases.

### 10.3. Differences between main and test in Compiler Plugin

Maven Compiler Plugin has a `testRelease` parameter mapped to the property:

```xml
<maven.compiler.testRelease>17</maven.compiler.testRelease>
```

This property is for **`compiler:testCompile`**. Usually keeping main and test Java targets consistent avoids surprises, though some projects want test sources to use a newer JDK than the main artifact. In that case, ensure both the **test compiler and test runtime** support the newer level and verify that compiler/plugin settings do not conflict. Do not assume `testRelease` automatically upgrades the JDK running Surefire/Failsafe.

## 11. `release` and other parts of the build system

### 11.1. `maven.compiler.release` does not manage the Maven version

Maven core has its own version (e.g., Maven 3.9.x). Compiler Plugin has its own version (e.g., 3.14.1). The Java compiler/JDK also has its own version. A project can use Maven 3.9.x + Compiler Plugin 3.14.1 + JDK 21 to target Java 17. Do not refer to all three as the "Maven Java version."

### 11.2. `release` does not set dependency versions

This property does not select Java compatibility for third-party artifacts. A JAR published with class file major 65 (Java 21) **cannot** be used directly by a Java 17 runtime simply because your project has `<maven.compiler.release>17</maven.compiler.release>`.

For dependencies, check their documented minimum supported Java version, the versions in use, and run tests on the target runtime. When necessary, use Maven Enforcer or build-time bytecode checks according to organizational policy.

### 11.3. `release` does not decide the Java runtime for tests

`maven-surefire-plugin`, `maven-failsafe-plugin`, and `exec-maven-plugin` have their own mechanisms for selecting a JVM/classpath. If you compile Java 17 classes while the test runner executes on JDK 11, tests can fail before reaching any assertions. Check the actual `java.version` in the test JVM or configure the JDK/toolchain on the test plugin.

### 11.4. `release` does not guarantee strictly reproducible builds

Two different compilers supporting the same `--release 17` can differ in classfile details, diagnostics, or annotation processing; dependency versions, plugin versions, OS, locale, and timestamps can also alter artifacts. This property is **one part of the compatibility contract**, not the entire reproducible builds mechanism.

### 11.5. Module system, internal JDK APIs, and `--release`

When using `--release`, the compiler restricts access to **documented platform APIs** for the target release. It forbids arbitrary usage of internal JDK APIs or opening modules with flags that break encapsulation in violation of `--release` constraints. If a project needs an internal API, replace it with a standard API or redesign; disabling release checks is discouraged.

## 12. Diagnosing misconfigurations

### 12.1. `error: release version 17 not supported`

**Likely cause:** The actual compiler is JDK 11 or older, or another compiler that does not support target 17.

**Resolution:**

1. Run `mvn -version` to check the Maven JVM.
2. Check whether Compiler Plugin is forking or using `jdkToolchain`.
3. Check `javac -version` of the **exact** compiler JDK.
4. Select a JDK 17+ compiler, or lower `release` if code/APIs genuinely support an older release.
5. Run `mvn clean compile` again.

Do not change `maven.compiler.release=11` just to get a green build when both code and runtime requirements are 17.

### 12.2. `invalid target release: 17`

Usually indicates a compiler/target version mismatch. Possible causes include using `-target` instead of `--release`, an outdated plugin, a wrong toolchain, or an older actual JDK. Investigation follows the section above, inspecting **actual compiler flags** rather than guessing from the error name.

### 12.3. `invalid flag: --release` on JDK 8

`javac 8` does not recognize `--release`. With Compiler Plugin **3.13.0+** and the default `javac` `compilerId`, `maven.compiler.release=8` is translated compatibly to `source`/`target` on JDK 8; older plugins or other `compilerId` implementations may lack this fallback.

If the project targets 17, **no configuration can make a JDK 8 compiler understand Java 17**. JDK 17+ is required.

### 12.4. `records are not supported in -source 11`

The code uses syntax from a Java version newer than the target. Records were standardized in Java 16, so they do not exist in source level 11. Options: keep target 17 if the runtime allows it, or rewrite the code with standard classes and Java 11-compatible APIs if Java 11 must be supported.

### 12.5. `package ... does not exist` or `cannot find symbol` on a lower target

The code may use a newer Java SE API not present in the target release (such as `List.of` when `release=8`). Do not confuse this with a missing Maven Central dependency error. Check whether the package/class belongs to the **JDK API or a third-party JAR** and why the compiler cannot find it.

### 12.6. `UnsupportedClassVersionError` at runtime

A class was compiled for a newer Java version than the runtime. Use `javap -verbose` to inspect the **major version** of the failing class and compare it against the running JVM. The error may come from a **dependency JAR**, not your module's classes.

### 12.7. `NoSuchMethodError` on an older Java runtime

If only older `-source`/`-target` were set while compiling against newer JDK APIs, class bytecode can carry the older format while still invoking a method absent in the older runtime. The `List.of` experiment in Section 3 illustrates this. Use `--release` properly and test on the target runtime.

### 12.8. Invalid combination of `--release` and `-source`/`-target`

`javac` restricts combining `--release` with `-source`/`-target` or certain module/system options. If a POM defines both `release` and lower-level options, do not assume the compiler resolves the conflict as desired. It is best to **use a single explicit release strategy**, remove redundant legacy configuration, and verify the output.

### 12.9. Maven CLI differs from IntelliJ/Eclipse/VS Code

An IDE may use its own JDK to run Maven or an internal compiler. Check the Maven runner JDK, project SDK, annotation processing, `JAVA_HOME`, PATH, and effective POM. Run `mvn clean compile` outside the IDE to isolate the cause.

### 12.10. Test compile succeeds, but running tests fails

Test sources may have a lower target while Surefire runs on an incompatible JDK, or a third-party test engine requires a newer Java version. Inspect the runtime of the test process, not just `maven.compiler.testRelease`.

## 13. Repeatable debugging workflow

Run in the project directory:

```bash
mvn -version
java -version
javac -version
mvn help:effective-pom -Doutput=effective-pom.xml
mvn clean compile
javap -verbose -classpath target/classes org.example.Main
```

If compilation fails and more detail is needed:

```bash
mvn -e clean compile
mvn -X clean compile
```

- `-e` prints deeper cause/stacktrace information.
- `-X` enables Maven debug logging, revealing compiler/plugin execution and toolchain details. The log is verbose and may contain internal details; **do not share it publicly without redacting sensitive data**.
- `effective-pom.xml` helps inspect `<properties>`, compiler plugin version, `<configuration>`, and inheritance after profile activation.
- `javap` verifies bytecode results **after successful compilation**. Do not read files from an old build: use `clean compile` to avoid misleading cached artifacts.

### 13.1. Evaluating configuration in CI

A minimal CI job should fix the JDK and build phase:

```bash
mvn -B -V clean verify
```

`-B` enables batch mode; `-V` prints the Maven version in the log. Beforehand, CI must provision the proper JDK; no flag in this command installs Java 17.

Document clearly in pipeline config or README:

- Maven version (or Maven Wrapper).
- Compiler Plugin version.
- `maven.compiler.release` runtime contract.
- JDK distribution/version on CI.
- Maven Toolchain if used.
- Target runtime and which Java versions run which test suites.

### 13.2. JDK matrix testing

If the product must support the Java 17 runtime, you can build and test on both JDK 17 and JDK 21 **with the same `release=17`**, combined with a test step on JDK 17. When compiling with JDK 21 targeting 17, Java 17 APIs are checked at compile time; however, running tests only on JDK 21 does not replace running on JVM 17.

If the product must support Java 11, all code and dependencies must genuinely meet that requirement. Do not just lower `target=11` and assume third-party JAR bytecode and APIs automatically downgrade as well.

## 14. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `maven.compiler.release=17` installs JDK 17 automatically | No, it only configures the compiler target |
| `mvn -version` shows Java 21 so it cannot produce Java 17 classes | It can use `--release 17` if the compiler supports it |
| `java -version` in the terminal is definitely the compiler Maven uses | Toolchains, fork, or IDE may select a different compiler |
| `source=8,target=8` always guarantees running on Java 8 | No, code can still call JDK 9+ APIs |
| `--release 8` is just a renamed `-target 8` | No, it also enforces source level and Java SE APIs |
| `release=17` allows using Java 21 APIs | No, on a compiler supporting `--release`, public APIs stop at Java 17 |
| `release=17` makes a Java 21 dependency run on Java 17 | No, third-party classfiles keep their own version |
| Plugin version and Java version are the same thing | No, Maven, Compiler Plugin, and JDK have separate versions |
| Pinning the plugin version is enough to pick the compiler JDK | No, you must control `JAVA_HOME`/Toolchains |
| `maven.compiler.release=17` always requires JDK 17 itself | You can compile with a newer JDK that supports `--release 17` |
| JDK 11 can compile release 17 if you edit the POM | No, the compiler must be capable of targeting 17 |
| JDK 8 understands the `--release 8` flag directly | No; newer plugins can fall back to source/target |
| `maven.compiler.testRelease` selects the JVM that runs tests | No, it is a test compiler parameter |
| A JAR with major 61 bytecode guarantees all runtime dependencies support 17 | No, verify dependencies and runtime |
| Mixing source, target, and release is always safe | Can conflict or be rejected by `javac` |
| A root POM with `<modules>` is enough for children to inherit release | Children need proper inheritance or configuration |
| IDE Build SUCCESS proves Maven CI uses the same JDK | No, runner JDK and compiler paths can differ |
| A Java 11 runtime will run Java 17 classes if code uses no new features | No, classfile major 61 is already too new for JVM 11 |
| Maven Wrapper pins both Maven and Java | Wrapper primarily pins the Maven distribution |
| `--release` makes artifacts completely reproducible | Insufficient: compiler, plugins, dependencies, timestamps, etc. also affect output |

## 15. Knowledge self-check

**Question 1.** Which Maven Compiler Plugin property sets the Java release?  
**Answer:** `maven.compiler.release`, e.g., `<maven.compiler.release>17</maven.compiler.release>`.

**Question 2.** What three things does `--release 17` enforce when supported by the compiler?  
**Answer:** Java 17 language level, Java 17 target class files, and restricting usage to documented Java SE platform APIs of release 17.

**Question 3.** Using JDK 21 with release 17, what is the classfile major version?  
**Answer:** **61**, provided the build succeeds and the compiler honors the target.

**Question 4.** Why can `-source 8 -target 8` on JDK 17 compile `List.of`?  
**Answer:** `source`/`target` do not restrict JDK APIs; `List.of` exists in the JDK 17 used for compiling even though it does not exist in a Java 8 runtime.

**Question 5.** If you run `javac --release 8 ApiProbe.java` containing `List.of`, what do you expect?  
**Answer:** A compiler error because `List.of` does not belong to the Java 8 API.

**Question 6.** Why does changing `maven.compiler.release` to 21 fail on a JDK 17 compiler?  
**Answer:** JDK 17 does not support compiling for future target release 21.

**Question 7.** Does JDK 8 use `--release`?  
**Answer:** `javac 8` does not support it. Compiler Plugin 3.13+ can translate `release=8` to source/target when using the default JDK 8 compiler.

**Question 8.** If `mvn -version` shows Java 21, is the executing `javac` guaranteed to be JDK 21?  
**Answer:** No, if Toolchains/fork/`executable` selects a different compiler.

**Question 9.** How do you verify that the example's bytecode is compiled for Java 17?  
**Answer:** `javap -verbose -classpath target/classes org.example.Main`, reading `major version: 61`.

**Question 10.** A root POM defines `<modules>` without a parent relationship on the child. Does the child inherit `maven.compiler.release`?  
**Answer:** Not from `<modules>` alone; actual inheritance or explicit configuration is required.

**Question 11.** Main code targets Java 11; can test code be compiled at level 17?  
**Answer:** Yes, `maven.compiler.testRelease` can be configured when appropriate, but the test compiler and runtime must support 17; this must not be mistaken for upgrading the production runtime.

**Question 12.** Does `release=17` make a dependency JAR compiled for Java 21 run on JVM 17?  
**Answer:** No. Dependencies retain their own classfile/API requirements; pick a compatible dependency version.

**Question 13.** Why can `UnsupportedClassVersionError` come from an external library even when your module uses `release=17`?  
**Answer:** The runtime also loads dependency classes; an external JAR may have a major version higher than the JVM.

**Question 14.** If Maven Compiler Plugin defines its own `<release>11</release>` while the parent property is 17, should you deduce the final release just by reading the property?  
**Answer:** No. Inspect the effective POM and compiler arguments; avoid conflicting configuration in design.

## 16. Checklist for applying to real projects

- [ ] Know the minimum Java runtime version the project must support.
- [ ] Pin a compatible Maven Compiler Plugin version.
- [ ] Choose `<maven.compiler.release>N</maven.compiler.release>` when using a supporting JDK/compiler.
- [ ] Do not keep `source`/`target` configurations that conflict with `release`.
- [ ] Distinguish the JDK running Maven, the JDK running the compiler, and the JVM running the app/tests.
- [ ] Use `mvn -version`, `javac -version`, and toolchain/plugin logs to identify the actual JDK.
- [ ] Ensure the compiler is not older than the target release and supports the chosen target.
- [ ] Run `mvn clean compile`, then check the major version with `javap`.
- [ ] Test on the target runtime, not only on the latest installed runtime.
- [ ] Understand that `--release` prevents calling newer Java SE APIs, but does not police every third-party JAR.
- [ ] For multi-module builds, verify property inheritance from the right parent.
- [ ] If an exact JDK is required, configure Maven Toolchains and JDK installations on each machine/CI.
- [ ] Evaluate main vs. test compiler differences before setting `maven.compiler.testRelease`.
- [ ] Do not treat Maven Wrapper as a JDK installer.
- [ ] Configure CI to run `clean verify` and tests on supported Java runtimes.
- [ ] When encountering version errors, inspect the offending classfile, error message, and compiler JDK instead of blindly changing POM numbers.
- [ ] Do not claim artifacts are fully reproducible solely because `release` is set.

## 17. Official sources

1. [Apache Maven Compiler Plugin — Setting the `--release` of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
2. [Apache Maven Compiler Plugin — Setting `-source` and `-target`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-source-and-target.html)
3. [Apache Maven Compiler Plugin — `compiler:compile` parameters (`release` / `maven.compiler.release`)](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
4. [Apache Maven Compiler Plugin — `compiler:testCompile` parameters (`testRelease`)](https://maven.apache.org/plugins/maven-compiler-plugin/testCompile-mojo.html)
5. [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
6. [Apache Maven — Guide to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
7. [Oracle Java SE 17 — `javac` command documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html)
8. [Oracle Java SE 17 — `javap` command documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html)
9. [JEP 247 — Compile for Older Platform Versions (`--release`)](https://openjdk.org/jeps/247)
10. [Apache Maven — Introduction to the POM: Parent Inheritance](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)

**Closing takeaway:** `maven.compiler.release` is the **output Java version contract** of the Maven Compiler Plugin, not an instruction to install or switch JDKs. With JDK 9+ where supported, `--release` is stronger than `source`/`target` alone because it controls **syntax, bytecode, and Java SE platform APIs** together. Verify with `mvn -version`, clean compilation, and `javap`, then run tests on the actual target runtime.
