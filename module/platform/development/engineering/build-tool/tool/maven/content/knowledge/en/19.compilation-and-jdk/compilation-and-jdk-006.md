# Selecting Tools for Compilation, Testing, and Related Utilities with Maven Toolchains

## 1. Problem: a single build may require multiple JDKs

When a machine has multiple Java Development Kit (JDK) installations, `mvn -version` shows **the JDK running the Maven process itself**, which is not enough to conclude that the `javac` compiler, test runner process, or Javadoc generator uses that same JDK.

For instance, a real-world system might require:
- Maven to launch on **JDK 21** because the machine/CI build tooling runs on that JDK;
- application sources compiled with **JDK 17** using `--release 17`;
- unit tests executed on **JDK 17** to validate compatibility with the intended runtime;
- another compatibility pass running tests on **JDK 21** while sources still compile targeting Java 17;
- Maven Javadoc Plugin or Maven Jarsigner Plugin invoking `javadoc`/`jarsigner` from the selected JDK.

Simply changing `JAVA_HOME` globally alters Maven's own runtime environment and can affect unrelated tools. **Maven Toolchains** lets a project declare **requirements for its build tools**, while the build environment supplies the paths to JDKs satisfying them. Toolchain-aware plugins retrieve the selected toolchain from the build context, decoupling the compiler/test JVM from the JDK that starts Maven.

**Lesson goal:** understand JDK toolchains, configure `toolchains.xml` and the Maven Toolchains Plugin, share one toolchain across Compiler Plugin, Surefire, and Javadoc, and override the JDK per plugin when needed. This topic sits under **Compilation and JDK**, focusing on consistent tool selection rather than replacing comprehensive lifecycle or dependency knowledge.

## 2. Distinguishing four JDK/Java layers

| Layer | Typical tools/configuration | Meaning |
| --- | --- | --- |
| **JDK running Maven** | `JAVA_HOME`, `mvn -version`, Maven Wrapper | JVM starting Maven and executing in-process plugins |
| **Compilation JDK** | Maven Compiler Plugin, `javac`, JDK toolchain | JDK compiling `src/main/java` and `src/test/java` |
| **Target Java release** | `maven.compiler.release` or `<release>` | Language, API, and class-file level required for compiled code |
| **Test JVM** | Maven Surefire Plugin or Failsafe Plugin, forked JVM, toolchain | JVM executing unit/integration tests |
| **Other JDK tools** | Maven Javadoc/Jarsigner Plugin and toolchain-aware plugins | `javadoc`, `jarsigner`, or other tools requested by plugins |

**Three critical misconceptions:**

1. `mvn -version` printing `Java version: 21` **does not rule out** Compiler Plugin using JDK 17's `javac` via a toolchain.
2. `<maven.compiler.release>17</maven.compiler.release>` **does not automatically select JDK 17**. If Maven runs on JDK 21 with no toolchain configured, the compiler can use JDK 21's compiler while emitting Java 17 bytecode/APIs. That differs from executing JDK 17's own compiler.
3. Compiling with JDK 17 **does not prove tests run on JDK 17**. Surefire can fork a different JVM depending on session toolchain, `<jdkToolchain>`, `<jvm>`, and fork settings.

Maven Toolchains is a **coordination mechanism between Maven and supporting plugins**. It does not alter the already-launched Maven process's JDK, does not modify the system-wide `JAVA_HOME`, and cannot force every third-party plugin to support toolchains.

## 3. Working model of Maven Toolchains

For the `jdk` toolchain type, there are two sides:

- **Build machine side:** declares installed JDKs in `${user.home}/.m2/toolchains.xml`. The file lists `<toolchain>` entries with `<type>jdk</type>`, capability properties inside `<provides>`, and `<configuration><jdkHome>`.
- **Project side:** the POM uses `maven-toolchains-plugin` to request a JDK matching a version/vendor; the plugin selects a toolchain and stores it in the **Maven build context**. Compiler, Surefire, Javadoc, and other supporting plugins can then consume that toolchain.

Conceptual diagram:

```text
Maven process (may run on JDK 21)
            |
            | reads project POM and toolchains.xml
            v
maven-toolchains-plugin:toolchain
            |
            | selects jdk toolchain matching requirements
            v
Build context: JDK 17
      |              |                 |
      v              v                 v
compiler          surefire          javadoc
(javac 17)        (test JVM 17)     (javadoc 17)
```

This is a conceptual diagram. Individual plugins may offer their own **`jdkToolchain` parameter** to pick a version differing from the shared toolchain; plugins lacking toolchain support continue using Maven's JDK or an explicitly configured executable.

### Plugins that support JDK toolchains

Apache Maven documentation lists, among plugins supporting the `jdk` toolchain type:
- Maven Compiler Plugin: compiler for Java sources;
- Maven Surefire Plugin: JVM running unit tests;
- Maven Javadoc Plugin: tool generating Java API documentation;
- Maven Jarsigner Plugin: tool signing JARs;
- Maven PMD Plugin in versions providing corresponding support.

Support **depends on the plugin version**. Do not assume every older Surefire or Javadoc release shares the exact same parameters or behavior as current releases. For other plugins (especially third-party ones), consult the documentation for the **exact plugin version declared in the POM**.

## 4. First step: explicitly declaring JDKs in toolchains.xml

Create `${user.home}/.m2/toolchains.xml` on the **machine running Maven**, not inside the project's `src/` or `target/` directories.

Example on Linux/macOS, assuming JDK 17 is genuinely installed at `/opt/jdks/temurin-17` and JDK 21 at `/opt/jdks/temurin-21`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-17</jdkHome>
        </configuration>
    </toolchain>

    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

This is a **complete `toolchains.xml` file** for the example. `/opt/jdks/temurin-17` and `/opt/jdks/temurin-21` are **illustrative paths only**: replace them with JDK paths **actually installed** on the machine. Running the primary example only needs the JDK 17 entry; the JDK 21 entry supports the cross-version test section later.

### Meaning of each element

- `<type>jdk</type>`: toolchain type name requested by Compiler, Surefire, or Javadoc.
- `<provides><version>17</version>`: advertised metadata for **matching**; the Toolchains Plugin compares POM requirements against this value.
- `<configuration><jdkHome>...</jdkHome>`: path to the **JDK root directory**. This directory contains `bin/java`, `bin/javac`, `bin/javadoc`, etc. — **never** point it directly to a `java` or `javac` binary.
- You may add `<vendor>...</vendor>` inside `<provides>` to select a specific distributor, provided you declare authentic values and follow matching rules. This lesson omits `vendor` to improve portability across JDK distributions.

**Crucial detail on version matching:** per Maven documentation, `<version>17</version>` in `toolchains.xml` **does not automatically equal** `17.0.12` when a POM requests an exact string `17`. Use a version range like **`[17,18)`** to match both `17` and `17.0.x` appropriately. We use this range in the POM rather than assuming every tool generating `toolchains.xml` formats versions identically.

### Windows

An example `toolchains.xml` entry on Windows can be written as:

```xml
<toolchain>
    <type>jdk</type>
    <provides>
        <version>17</version>
    </provides>
    <configuration>
        <jdkHome>C:/Java/jdk-17</jdkHome>
    </configuration>
</toolchain>
```

This XML snippet replaces **one entry** inside a complete `toolchains.xml` file, not the entire file. `C:/Java/jdk-17` is an example; use an actual JDK directory. Forward slashes `/` in XML avoid confusion with backslashes.

**Do not commit individual developers' JDK paths into the shared POM.** The POM only declares **requirements** like Java 17; each machine maps that requirement to an installed JDK via `toolchains.xml` or discovery.

## 5. Second step: configuring Maven Toolchains Plugin in the POM

With `toolchains.xml` in place, declare the Maven Toolchains Plugin. The standard, explicit approach supporting both JDK and other toolchain types is the **`toolchains:toolchain`** goal.

Snippet inside `<build><plugins>`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <id>select-build-jdk</id>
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

**This is a plugin configuration to insert into a POM, not a complete POM.**

Why does it work?

1. `<executions>` tells Maven to execute the `toolchain` goal.
2. `toolchains:toolchain` defaults to the **`validate`** phase, so the execution above can omit `<phase>validate</phase>`. Adding the phase explicitly is fine for readability.
3. `<configuration><toolchains><jdk>` requests a JDK toolchain with version **from 17 up to (excluding) 18**.
4. The plugin locates a matching entry in `toolchains.xml` and places the selected JDK toolchain into the build context.
5. Subsequent **toolchain-aware** plugins in the lifecycle retrieve the toolchain from that context.

Example with two constraints:

```xml
<toolchains>
    <jdk>
        <version>[17,18)</version>
        <vendor>temurin</vendor>
    </jdk>
</toolchains>
```

This snippet is **only valid when** `toolchains.xml` includes a matching `<vendor>temurin</vendor>` inside `<provides>`. All attributes must match. If the file lists version without vendor, adding a vendor requirement in the POM will cause toolchain lookup to fail.

**Do not confuse** `<jdk>` in the POM with a JDK directory: `<jdk>` holds **requirements**, whereas `<jdkHome>` in `toolchains.xml` holds the **path**.

## 6. Complete Java 17 hands-on lab: sharing one toolchain for build and tests

We will build a Java 17 project with JUnit 5. The goal is to demonstrate that:
- Maven can run on a different JDK (such as JDK 21);
- Compiler Plugin compiles Java 17 classes;
- Surefire runs tests on the Java 17 JVM from the toolchain;
- The Java program prints deterministic output after building.

### 6.1. File structure

```text
toolchain-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/toolchain/App.java
    └── test/
        └── java/
            └── com/example/toolchain/AppTest.java
```

Prerequisites:
- JDK 17 genuinely installed on the machine with `bin/javac` and `bin/java`;
- `toolchains.xml` configured with the real JDK 17 path as in Section 4;
- Maven 3.9.x compatible with the plugin versions pinned in the POM;
- Repository/network access to resolve Maven plugins and JUnit on the first run.

### 6.2. Complete pom.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>toolchain-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-toolchains-plugin</artifactId>
                <version>3.3.0</version>
                <executions>
                    <execution>
                        <id>select-jdk-17</id>
                        <phase>validate</phase>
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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a **complete standalone POM**.

Explanation:
- Toolchains Plugin selects a JDK toolchain matching `[17,18)` in `validate`. If none is found, Maven **halts the build early** instead of silently compiling with another JDK.
- `maven.compiler.release=17` tells the compiler to emit Java 17 bytecode/APIs. **Toolchain selection** and **release selection** are two distinct mechanisms used **together** here.
- Compiler Plugin 3.14.1 is triggered by the default lifecycle for `jar` packaging and supports JDK toolchains.
- Surefire Plugin 3.5.4 runs unit tests in `test`. `forkCount=1` ensures a forked test JVM is spawned; Surefire uses the selected toolchain instead of always running inside Maven's JDK.
- The JUnit 5 dependency has `test` scope and is excluded from the application's runtime dependencies.

### 6.3. File src/main/java/com/example/toolchain/App.java

```java
package com.example.toolchain;

public final class App {
    private App() {
    }

    public static String message() {
        return "JDK toolchain demo";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

This is valid Java 17 with no external library dependencies. Maven compiles it to `target/classes/com/example/toolchain/App.class`.

### 6.4. File src/test/java/com/example/toolchain/AppTest.java

```java
package com.example.toolchain;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void messageIsStable() {
        assertEquals("JDK toolchain demo", App.message());
    }

    @Test
    void testsActuallyRunOnJava17() {
        assertEquals(17, Runtime.version().feature());
    }
}
```

The first test verifies application logic. The second test **intentionally asserts the feature version of the JVM executing the tests**, not the JDK launching Maven. When Surefire actually runs on JDK 17, `Runtime.version().feature()` returns `17` and the test passes.

Notes:
- `Runtime.version()` was introduced in Java 9; it works cleanly on Java 17.
- The second test serves as **runtime proof**, rather than relying solely on `mvn -version`.
- If you later configure JDK 21 specifically for tests in the next section, this test must be updated to match the new expectation; otherwise it **will intentionally fail** because it demands JVM 17.
- When `forkCount=0`, Surefire runs tests in-process inside Maven's JVM and cannot guarantee using a forked JVM from a toolchain. This lab sets `forkCount=1` to avoid that situation.

### 6.5. Run the build and verify

From the `toolchain-lab` directory:

```bash
mvn -version
mvn -B -ntp clean verify
```

Assuming `mvn -version` prints Java 21 while `toolchains.xml` contains a valid JDK 17, the build will:
- select JDK 17 in the `validate` phase;
- compile code with the toolchain compiler;
- execute both tests inside a forked JDK 17 JVM;
- build the main JAR in `package`;
- complete `verify` if no other errors occur.

In Maven Toolchains Plugin logs, you will normally see lines like:

```text
Required toolchain: jdk [ version='[17,18)' ]
Found matching toolchain for type jdk: JDK[/opt/jdks/temurin-17]
```

This is an **illustrative log**, not a verbatim guarantee across every plugin version. Exact paths and formatting depend on the machine.

Inspect the generated Java class file:

```bash
javap -verbose target/classes/com/example/toolchain/App.class
```

In the header, `--release 17` yields `major version: 61`. `javap` itself can be invoked from any JDK capable of reading that class file; **major version 61 proves the class file targets Java 17**, not that the binary was compiled by `javac` at a specific path. The compiler path must be confirmed via Toolchains Plugin and compiler logs.

To run the application from the directory containing the POM:

```bash
java -cp target/classes com.example.toolchain.App
```

**Exact stdout** of the Java command:

```text
JDK toolchain demo
```

Running `java` outside Maven uses the `java` binary on the shell's `PATH`. A Maven session toolchain **does not modify `PATH`**, so `java -version` in the terminal may still print Java 21 even though Surefire ran on JDK 17 inside Maven.

### 6.6. Inspecting Surefire reports

After a successful build, open:

```text
target/surefire-reports/
```

The JUnit report for `AppTest` should report **2 tests** with zero failures or errors. That proves Maven actually executed the tests. If no reports appear, check Surefire test naming conventions, the JUnit provider, plugin version, and exit codes.

**Do not treat `BUILD SUCCESS` from `mvn validate` as proof that tests ran**: `validate` has not reached `test`. Use `mvn test`, `mvn verify`, or an appropriate phase to execute Surefire.

## 7. Selecting separate JDKs for compiler and test JVM

Sometimes a project wants to **compile with JDK 17 yet run tests on JDK 21** to catch compatibility issues on a newer runtime. Certain plugins support a plugin-level **`jdkToolchain`**, overriding the shared build-context toolchain within that plugin's scope.

### 7.1. Compiler Plugin with its own jdkToolchain

Maven Compiler Plugin supports:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <release>17</release>
        <jdkToolchain>
            <version>[17,18)</version>
        </jdkToolchain>
    </configuration>
</plugin>
```

This **replaces the Maven Compiler Plugin block** in the POM, rather than adding a second plugin entry. `<jdkToolchain>` selects the compiler JDK independently; plugin documentation confirms it takes precedence over the shared toolchain from Maven Toolchains Plugin.

**Distinguish `<release>17</release>` from `<jdkToolchain><version>...`**:
- `release` = target Java API/bytecode level;
- `jdkToolchain` = actual JDK supplying the compiler.

For instance, compiling with JDK 21 and `release=17` also works if the compiler toolchain requests `[21,22)`. However, using JDK 17 for compilation keeps compiler behavior closer to the release environment when required by project policy.

### 7.2. Surefire Plugin using a different test JVM

Assume both JDK 17 and JDK 21 are properly declared in `toolchains.xml`. To keep compilation on JDK 17 while running tests on JDK 21, replace the Surefire Plugin block in the POM with:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <jdkToolchain>
            <version>[21,22)</version>
        </jdkToolchain>
    </configuration>
</plugin>
```

This is an **alternative variant** replacing the Surefire block in Section 6; do not add duplicate plugin blocks to the same POM. When Surefire locates the JDK 21 toolchain:
- main and test sources still compile with JDK 17 targeting `release=17`;
- Surefire forks a Java 21 JVM to execute JUnit tests;
- `testsActuallyRunOnJava17` in Section 6.4 **will fail**, because the JVM is genuinely 21.

To test this setup, update **only the runtime test expectation** to:

```java
@Test
void testsActuallyRunOnJava21() {
    assertEquals(21, Runtime.version().feature());
}
```

This is a **replacement method snippet**, not a standalone Java file. In `AppTest.java`, replace the old test with this method or write a parameterized test per CI policy; do not keep both assertions demanding Java 17 and Java 21 simultaneously.

**Surefire's `<jvm>` parameter takes precedence over `jdkToolchain`** if both are configured. Therefore, when selecting via toolchain, do not simultaneously hardcode `<jvm>/some/jdk/bin/java</jvm>` unless you genuinely intend to override it. With `forkCount=0`, external JVM selection semantics change because no fork occurs.

### 7.3. When should you test a JDK matrix?

An application targeting Java 17 can test:
- compiling on JDK 17 and running tests on JDK 17 (baseline compatibility);
- compiling on JDK 17 and running tests on JDK 21 (forward compatibility on a newer runtime);
- or running separate CI matrix jobs each built with a different JDK.

**A single build using two toolchains does not replace a full test matrix.** Plugins, reflection, native libraries, annotation processors, and runtime-dependent APIs can behave differently. If multi-JDK support is a product commitment, run independent jobs with pinned configurations/versions and inspect separate test reports.

## 8. Other tools: Javadoc, Jarsigner, and toolchain-aware plugins

### 8.1. Maven Javadoc Plugin

Javadoc Plugin requires the `javadoc` executable. Once an appropriate JDK toolchain is selected in the Maven build context, toolchain-aware Javadoc Plugin versions use the tool from that JDK.

Example plugin declaration to generate Javadoc in a bound phase or via goal invocation after toolchain selection:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.10.1</version>
</plugin>
```

The snippet above only **declares the plugin and pins its version**; it does not add a Javadoc execution to every `mvn package`. To generate API docs, invoke the goal or configure a lifecycle execution. Do not assume `mvn package` always creates a Javadoc JAR by default.

**Caution with direct goal invocations:** if you run `mvn javadoc:javadoc` alone **without** an earlier phase triggering Toolchains Plugin in the same Maven session, the session toolchain may not be selected yet. Check the logs or include an appropriate lifecycle phase, such as:

```bash
mvn -B -ntp validate org.apache.maven.plugins:maven-javadoc-plugin:3.10.1:javadoc
```

In this command, `validate` runs Toolchains Plugin first, and the Javadoc goal follows. For complex projects, Javadoc may need compiled classes or generated sources produced earlier; choose an appropriate lifecycle phase beyond `validate` in those cases.

### 8.2. Maven Jarsigner Plugin

Jarsigner Plugin invokes the `jarsigner` JAR-signing tool and has versions supporting JDK toolchains. However, signing JARs is a security/operations step requiring **keystores, certificates, and access control**. Selecting a JDK toolchain does not provide signing keys or permission to sign artifacts.

Never commit keystore passwords into `pom.xml` or `toolchains.xml`; use a secret manager/CI credentials and secure plugin configuration. If your goal is simply learning compiler/test toolchain selection, there is no need to enable Jarsigner in the sample project.

### 8.3. Plugins without Toolchain support

Not every Maven goal supports the `jdk` toolchain. A plugin might:
- execute entirely inside Maven's JVM without forking an external Java tool;
- read `JAVA_HOME` directly;
- expose its own `executable` or `javaHome` parameter;
- ignore the session toolchain because it has not implemented toolchain support.

Accordingly, **you cannot assume every build tool switched to JDK 17** merely because Toolchains Plugin printed `"Found matching toolchain"`. Check whether each plugin is toolchain-aware and inspect the logs/behavior of the **invoked goal**.

## 9. Auto-discovering JDKs with select-jdk-toolchain (3.2.0+)

Starting with **Maven Toolchains Plugin 3.2.0**, Apache Maven added the **`toolchains:select-jdk-toolchain`** goal featuring **JDK discovery**. In version 3.3.0, this goal scans common installation paths and environment variables to pick a JDK matching your requirements.

Example replacing the manual file approach with a plugin execution:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <id>discover-jdk-17</id>
            <goals>
                <goal>select-jdk-toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <version>[17,18)</version>
    </configuration>
</plugin>
```

**This configuration replaces the Toolchains Plugin block in the main POM**, rather than adding a second execution alongside `toolchain`. The `select-jdk-toolchain` goal also binds to `validate` by default and supplies a matching JDK toolchain to supporting plugins.

Supporting discovery/inspection goals:

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:generate-jdk-toolchains-xml
```

`display-discovered-jdk-toolchains` prints information about detected JDKs. `generate-jdk-toolchains-xml` outputs XML that you can review and adopt. **Discovery is heuristic**, depending on standard paths and environment variables; if a JDK lives in a non-standard directory or container path, discovery may miss it.

### useJdk: why doesn't discovery always select a new toolchain?

Per the `select-jdk-toolchain` 3.3.0 documentation, the `useJdk` parameter supports:
- `IfMatch` (default): if the JDK **currently running Maven** already satisfies the constraints, it may skip selecting a separate toolchain, avoiding unnecessary JVM forks/switches;
- `IfSame`: skips selecting a toolchain only if the chosen toolchain is the exact same JDK currently running Maven;
- `Never`: always selects a matching toolchain from discovered candidates.

Example forcing the goal to select a discovered JDK even when the current JDK matches:

```xml
<configuration>
    <version>[17,18)</version>
    <useJdk>Never</useJdk>
</configuration>
```

This snippet is **only the `<configuration>` section** to swap into Toolchains Plugin. It will not create a new JDK if the machine lacks a matching installation.

**Do not confuse** `select-jdk-toolchain` and `toolchain`:
- `toolchain` is the traditional mechanism relying on entries declared in `toolchains.xml`.
- `select-jdk-toolchain` prefers automatic JDK discovery without needing a manual file for JDK toolchains.
- Both aim to supply a JDK toolchain to toolchain-aware plugins, though their parameters and selection rules differ.

## 10. Version ranges, vendors, and avoiding matching errors

### 10.1. Exact versions vs. ranges

A `toolchains.xml` entry has:

```xml
<provides>
    <version>17.0.12</version>
</provides>
```

If the POM requests:

```xml
<jdk>
    <version>17</version>
</jdk>
```

Maven may **fail to match**, because a single version is compared against the provided string per toolchain rules rather than automatically treating `17` as equal to `17.0.12`. Use an appropriate range:

```xml
<jdk>
    <version>[17,18)</version>
</jdk>
```

Range syntax:
- `[17,18)`: Java 17.x, excluding Java 18;
- `[17,)`: Java 17 or higher;
- `[21,22)`: Java 21.x.

Choose tight or broad ranges based on compatibility policy. For tests that must run strictly on Java 17, `[17,18)` is the clear choice.

### 10.2. Vendor strings do not always share the same format

`vendor` is metadata in `toolchains.xml`; Maven evaluates it as a matching condition rather than verifying certificates or real provenance of the JDK bundle. A tool generating `toolchains.xml` might write a distribution name (e.g., `temurin`), whereas discovery reports a different Java vendor property.

If the POM requires `<vendor>temurin</vendor>` while `toolchains.xml` records `Eclipse Adoptium`, matching may not work as expected. Before adding a vendor constraint, inspect discovery/`toolchains.xml` output and verify whether you truly need a specific vendor.

### 10.3. `jdkHome` must be valid

An entry could state version metadata `17` while `jdkHome` actually points to JDK 21 due to a misedit. Toolchains Plugin matches against metadata and file configuration; **do not treat self-declared metadata as cryptographic proof that the JDK is truly that version**.

Verify the actual binaries:
- Linux/macOS: `/opt/jdks/temurin-17/bin/java -version` and `/opt/jdks/temurin-17/bin/javac -version`;
- Windows PowerShell: `& 'C:\Java\jdk-17\bin\java.exe' -version` and `& 'C:\Java\jdk-17\bin\javac.exe' -version`.

These commands only work if the machine **genuinely has a JDK installed there**. Confirm the toolchain via logs and test runtime, not merely because the folder name contains "17".

## 11. Toolchains vs. JAVA_HOME, Maven Wrapper, and --release

| Mechanism | Primary control | Determines compiler / test JVM? |
| --- | --- | --- |
| `JAVA_HOME` / `PATH` | Selects the JDK launching Maven and shell `java` commands | Can apply by default when **no** toolchain/override is present |
| Maven Wrapper `./mvnw` | Selects/installs the **Maven runtime/distribution** version for the project | Does not separately choose the compiler/test JDK |
| `maven.compiler.release` | Target Java language/API/classfile level | **Does not** select a JDK path |
| Toolchains Plugin `toolchain` | Places a JDK toolchain into the Maven build context from a machine-local file | Yes, for toolchain-aware plugins |
| Toolchains Plugin `select-jdk-toolchain` | Selects a discovered JDK matching requirements | Yes, for toolchain-aware plugins when selection occurs |
| Compiler `jdkToolchain` | Dedicated compiler JDK for Compiler Plugin | Yes, overrides session toolchain for the compiler |
| Surefire `jdkToolchain` | JDK JVM used by Surefire to fork tests | Yes, when forking and matching a toolchain |
| Surefire `jvm` | Explicit Java executable path for forks | Yes, and takes precedence over `jdkToolchain` |
| `toolchains.xml` | External catalog of JDKs/tools | Insufficient alone; the project must select it and plugins must support it |

**Scenario to watch out for:** Maven Wrapper can download the right Maven version while the OS-provided JDK is incompatible with that Maven version. Toolchains **cannot help Maven start on an incompatible JVM**, because toolchain selection happens **after Maven has already started**.

For example, a plugin requiring JDK 17 to execute its plugin code inside Maven's JVM still requires a compatible Maven runtime, even if the compiler toolchain is JDK 17. Do not interpret "toolchain 17" as a promise that every plugin executes bytecode in JVM 17.

## 12. Where is toolchains.xml stored and should it be committed?

Recommended location for user toolchains in Maven 3:

```text
${user.home}/.m2/toolchains.xml
```

Maven 3.3.1+ supports specifying an alternate file via:
- `-t` / `--toolchains`: user toolchains file;
- `-gt` / `--global-toolchains`: global toolchains file (in Maven 3).

Example:

```bash
mvn -t /opt/ci/maven-toolchains.xml clean verify
```

**`-t` selects the toolchains configuration file, not a JDK path directly.** `/opt/ci/maven-toolchains.xml` must exist and contain valid entries.

In Maven 4, the global/installation toolchains flag changed (`-it` / `--install-toolchains`), while `-gt` may remain only for compatibility and is deprecated. If a pipeline supports both Maven 3 and Maven 4, consult the CLI reference for the running Maven version rather than assuming identical flags.

Standard practice:
- **Commit the POM** declaring JDK requirements and plugin versions;
- **Do not commit `toolchains.xml` with hardcoded personal machine paths** into shared source control;
- Have CI create/provision a runner-appropriate `toolchains.xml`, or use controlled JDK discovery;
- Protect the file with proper permissions; machine paths can reveal internal directory layouts, though `toolchains.xml` itself is not meant to store credentials.

## 13. CI/CD: pin and observe all three environments

A reliable CI pipeline should verify the **Maven JVM, compiler, and test JVM**.

Example shell script:

```bash
mvn -version
mvn -B -ntp clean verify
```

In a run using the sample POM's Toolchains Plugin configuration:
- `mvn -version` reports the JDK running Maven;
- Toolchains Plugin logs report the requested/selected JDK;
- Compiler Plugin uses `javac` from the selected toolchain;
- `testsActuallyRunOnJava17` verifies test JVM feature version 17;
- Maven `verify`/test reports confirm the full build passes.

When capturing evidence in CI:
1. Record `mvn -version` and toolchain selection logs.
2. Verify the selected JDK path contains `javac` and `java` of the expected version.
3. Verify Surefire tests actually ran and were not skipped via `-DskipTests` or `-Dmaven.test.skip=true`.
4. Verify classfile targets via `javap` or a Java binary compatibility tool if `release` is mandated.
5. When running a test matrix, report each JVM independently; do not conflate Java 21 test results with Java 17.
6. In containers, verify the JDK exists **inside the container**, not only on the host.
7. Do not rely solely on caching Maven's `.m2/repository`: `toolchains.xml` and JDK installations live **outside the dependency cache** and must be provisioned per runner.

**Do not expect `-Dmaven.repo.local=...` to help Maven locate new JDKs.** It only changes the local artifact repository, not `toolchains.xml` or JDK discovery.

## 14. Troubleshooting: typical errors

| Symptom | Likely causes to check | Resolution |
| --- | --- | --- |
| `No toolchain matched` | No entry providing matching version/vendor; wrong range | Read `toolchains.xml`, check `[17,18)` and vendor, check `-t` file |
| Plugin selects matching metadata, yet `javac` fails to run | Wrong `jdkHome` path, pointing to a JRE, or missing `bin` | Point to a real **JDK** directory; verify `bin/javac` |
| `mvn -version` still prints Java 21 | Toolchain does not change Maven's JVM | Expected behavior; inspect compiler/test logs separately |
| `invalid target release: 17` | Actual compiler is too old, toolchain unused, or different Maven runtime | Verify compiler JDK, plugin, and `maven.compiler.release` |
| `release version 21 not supported` | Using JDK 17 compiler while targeting 21 | Choose JDK 21 compiler or intentionally lower `release` |
| Java 17 runtime test assertion fails | Surefire runs another JVM or has `<jvm>` override | Check `forkCount`, `jdkToolchain`, build context, and actual `java.version` |
| Maven build succeeds, yet tests did not run | `-DskipTests`, no tests found, Surefire config/provider | Inspect reports and exact command; do not rely on BUILD SUCCESS |
| Compiler uses JDK 17 while Surefire uses JDK 21 | Plugin has its own `jdkToolchain` or `jvm` | Inspect Surefire config and adjust test goals |
| `toolchains.xml` has `version=17.0.12` while POM requests `17` | Exact value does not match as expected | Use version range `[17,18)` |
| JDK discovery misses installed JDKs | JDK in non-standard path or differing env vars | Use manual `toolchains.xml` or configure discovery options |
| Javadoc still uses Maven's JDK | Javadoc goal invoked before Toolchains Plugin selected, or plugin/version lacks support | Run selection lifecycle before goal and inspect Javadoc logs |
| Third-party plugin ignores toolchain | Plugin is not toolchain-aware | Look for plugin-specific `executable`/`javaHome` parameters or replace plugin |
| CI differs from local | Different JDK installations, vendor, settings/toolchains path | Pin plugin/versions, generate `toolchains.xml` per runner, compare logs |
| Maven process fails to start before `validate` | JVM running Maven fails minimum requirement for Maven/plugin itself | Change JDK running Maven; Toolchains Plugin cannot intervene yet |
| Tests run on JDK 17, yet class file has another major version | `maven.compiler.release` overridden or compiler ignores config | Check effective POM, compiler logs, and classfile |
| Passing `-t`, yet Maven does not pick the desired toolchain | Wrong `-t` file, missing XML entry, POM lacks selection execution | Read specified file and run `mvn help:effective-pom` |
| JDK 17 is not installed | Toolchains only **selects** existing JDKs; it cannot install JDKs out of thin air | Install the required JDK or configure the CI setup step |

### Recommended investigation workflow

1. **`mvn -version`:** Which Maven and Java runtime are executing?
2. **Read the exact `toolchains.xml`:** Does it provide JDK 17, is `jdkHome` real, and does `bin/javac` exist?
3. **`mvn help:effective-pom`:** Does Toolchains Plugin have a `toolchain`/`select-jdk-toolchain` execution in `validate`, and do Compiler/Surefire define individual overrides?
4. **`mvn -B -ntp validate`:** Can Toolchains Plugin select the requested JDK?
5. **`mvn -B -ntp clean verify`:** Did compilation and tests actually run, and are test reports generated?
6. **`javap -verbose ...`:** Does the classfile major version match the target Java version?
7. **Test runtime Java feature:** Is the JVM actually running Surefire the intended version?
8. **Related plugins:** Do Javadoc/Jarsigner/PMD support toolchains in the pinned versions?
9. **Environment:** If CI/container differs from local, compare `toolchains.xml`, JDK installations, and CLI flags—not only `pom.xml`.

## 15. Self-check exercises

1. A machine runs Maven on JDK 21 while compiling code with JDK 17 via a toolchain: which Java version will `mvn -version` print?
2. Does `maven.compiler.release=17` mean `javac` is guaranteed to be JDK 17's compiler? Why or why not?
3. Why should `toolchains.xml` remain outside the team's shared POM?
4. Should `<jdkHome>` point to the `javac` binary or the JDK root directory?
5. Why can requesting `version=17` fail to match metadata `17.0.12`, whereas `[17,18)` succeeds?
6. How can you prove Surefire actually ran tests on Java 17 rather than merely printing configuration?
7. If the compiler builds `release=17` while Surefire sets `jdkToolchain=[21,22)`, what will `Runtime.version().feature()` evaluate to?
8. How does Surefire's `<jvm>` parameter affect `jdkToolchain`?
9. Why might running `mvn javadoc:javadoc` alone fail to pick up the session toolchain selected during `validate`?
10. How do `toolchains:toolchain` and `toolchains:select-jdk-toolchain` differ?
11. Does a toolchain change the JDK of the already-started Maven process or install missing JDKs?
12. If a third-party plugin lacks toolchain support, can you conclude it uses JDK 17?
13. Why should you verify **bytecode target, actual compiler JDK, and test JVM** rather than relying on a single `java.version` readout?

**Summary:** Maven Toolchains lets a project declare requirements for its **compilation JDK and related tools**, independent of the JDK running Maven. The explicit approach uses `toolchains.xml` with `maven-toolchains-plugin:toolchain` in `validate`; the modern approach uses `select-jdk-toolchain` for discovery. Compiler Plugin, Surefire, Javadoc, and supporting plugins read the selected toolchain, and some support plugin-specific `jdkToolchain` overrides. `--release` still controls the Java API/classfile level and does not replace JDK selection. To trust the result, verify **Maven runtime, actual compiler, test JVM, classfile version, and test reports**.

## Official Documentation for Reference

- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Maven Toolchains Plugin — Introduction and Goals](https://maven.apache.org/plugins/maven-toolchains-plugin/)
- [Maven Toolchains Plugin — toolchains:toolchain](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchain-mojo.html)
- [Maven Toolchains Plugin — select-jdk-toolchain](https://maven.apache.org/plugins/maven-toolchains-plugin/select-jdk-toolchain-mojo.html)
- [Maven Toolchains Plugin — JDK discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html)
- [Maven Compiler Plugin — Compiling Sources Using a Different JDK](https://maven.apache.org/plugins/maven-compiler-plugin/examples/compile-using-different-jdk.html)
- [Maven Compiler Plugin — compiler:compile and jdkToolchain](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Maven Surefire Plugin — Using Maven Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains.html)
- [Maven Surefire Plugin — surefire:test and jdkToolchain](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven — Configuring the Java Release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
