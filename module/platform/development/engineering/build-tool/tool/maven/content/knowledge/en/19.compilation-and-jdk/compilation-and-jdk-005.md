# Maven Toolchains Plugin and toolchains.xml

A Java system may have to support Java 17 even while developer machines or CI run Maven on JDK 21. Changing `JAVA_HOME` per project or hardcoding `javac` paths inside `pom.xml` easily causes builds to diverge across Windows, Linux, and CI.

**Maven Toolchains** decouples the **JDK running Maven itself** from the **JDK used by toolchain-aware plugins**, such as Compiler, Surefire, Failsafe, Javadoc, and several others. The project requests a JDK in the POM; each machine provides JDK locations via `~/.m2/toolchains.xml`, or uses the JDK discovery mechanism introduced in Maven Toolchains Plugin 3.2.0. The plugin selects and shares a toolchain with supporting plugins. It **does not install a new JDK**, **does not alter the shell's `JAVA_HOME`**, **does not restart Maven inside another JVM**, and **does not force every Java plugin to use the selected JDK**.

This lesson progresses from the conceptual model, XML file, POM, CLI commands, and two selection approaches to a **runnable Java 17 example**, real test JDK verification, CI setup, and troubleshooting.

## 1. Distinguishing Maven runtime JDK, toolchain JDK, and Java target

Three concepts must be verified **independently**:

| Concept | Role | How to observe |
| --- | --- | --- |
| JDK running Maven | JVM executing Maven Core and the Java code of Maven plugins | `mvn --version`; `JAVA_HOME`/launcher |
| Selected toolchain JDK | Provides `javac`, `java`, `javadoc`, etc. to **toolchain-aware** plugins | Toolchains Plugin logs, plugin configuration, test runtime |
| Java target/release | Language version, Java API, and class-file level of the artifact | Compiler Plugin `release`, `javap -verbose` |

Example build:

```text
Maven Core       → runs on JDK 21
Toolchains       → selects JDK 17
Compiler Plugin  → uses JDK 17 javac and --release 17
Surefire Plugin  → forks a JDK 17 test JVM
JAR output       → class-file major version 61
Production       → runs on JDK 17 (or a compatible newer version)
```

Therefore, **`mvn --version` showing Java 21 does not prove compilation also ran on JDK 21**. Conversely, `<release>17</release>` only ensures the compilation target aligns with Java 17 when supported by the compiler; it **does not guarantee the executing tool is JDK 17**. JDK 21 can still emit Java 17 bytecode/APIs via `--release 17`.

### 1.1. Toolchains vs. Maven Wrapper

Maven Wrapper (`./mvnw`, `mvnw.cmd`) manages the Maven distribution version. Toolchains manages the **JDK/tools used during the build**; it neither downloads Maven distributions nor provisions JDKs. Both can be combined: Maven Wrapper pins Maven 3.9.x, CI provides JDK 21 to run Maven, and Toolchains selects JDK 17 for compilation and tests.

### 1.2. Toolchains vs. settings.xml

| File | Purpose |
| --- | --- |
| `pom.xml` | Toolchain requirements, plugin versions/executions, source/target/release |
| `toolchains.xml` | JDKs present on the machine and their corresponding `jdkHome` |
| `settings.xml` | Repositories, mirrors, proxies, credentials, local repository, profiles |
| `maven-wrapper.properties` | Maven distribution URL/version for the Wrapper |

Do not put `<toolchain>` inside `settings.xml`. Personal JDK paths should likewise never be hardcoded in a shared POM.

## 2. How does Toolchains work in the lifecycle?

A standard configuration follows this flow:

```text
POM requests JDK [17,18)
    |
    v
maven-toolchains-plugin:toolchain (validate phase)
    |
    v
Reads user/global toolchains.xml
    |
    +-- no matching JDK --> FAILS in validate
    |
    +-- matching JDK found --> stores Toolchain in MavenSession
                             |
                             +-- compiler:compile/testCompile
                             +-- surefire:test, failsafe:integration-test
                             +-- javadoc:javadoc
                             +-- other toolchain-aware goals
```

**Maven Core continues running inside its initial JVM.** Toolchains Plugin supplies toolchain-aware plugins with an object capable of resolving executables such as `jdkHome/bin/javac`. For plugins that **do not** support toolchains, there is no guarantee they will use the selected JDK.

The `toolchains:toolchain` goal is bound by default to the `validate` phase, yet **requires an execution declaration or direct goal invocation** to run. Simply placing `~/.m2/toolchains.xml` on a machine does not automatically switch builds to another JDK.

Several Apache Maven plugins support JDK toolchains starting from specific versions: Compiler, Surefire, Failsafe, Javadoc, Jarsigner, and plugins for Jdeps, Jlink, or generating JAR metadata. For each goal or feature, consult the documentation for the **exact plugin version**. For instance, the JAR Plugin has support related to the `Build-Jdk-Spec` manifest attribute, rather than being a separate compiler.

## 3. `toolchains.xml` syntax and storage locations

Common user toolchains file paths:

```text
Linux/macOS:  ~/.m2/toolchains.xml
Windows:      C:\Users\<username>\.m2\toolchains.xml
```

This file describes **installed tools**; it is not a dependency list or a POM. Complete example:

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

The `/opt/jdks/jdk-17` path is **illustrative only**. Replace it with a **real** JDK 17 root on the machine; that root must contain `bin/java` and `bin/javac`. On macOS, a JDK path typically ends with `Contents/Home`; on Windows, it might be `C:\Java\jdk-17`.

| Element | Meaning |
| --- | --- |
| `<toolchains>` | Root containing toolchain entries |
| `<toolchain>` | A single selectable toolchain |
| `<type>jdk</type>` | JDK toolchain type |
| `<provides>` | Capability labels matched against POM requirements |
| `<version>17</version>` | Declared version label |
| `<vendor>temurin</vendor>` | Vendor label if restricting by vendor |
| `<configuration><jdkHome>` | Existing JDK root directory |

One `toolchains.xml` can declare **multiple JDKs**, such as 17 and 21, allowing different projects to share it without constantly altering `JAVA_HOME`.

### 3.1. Two entries: JDK 17 and 21

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-17</jdkHome>
        </configuration>
    </toolchain>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Both `jdkHome` values above are **example paths** and must be replaced for your real machine. The `vendor` element is optional: it is a matching label, not a signature proving the JDK originated from that vendor. If the POM requires `vendor=temurin` while user toolchains declare `vendor=azul`, no match occurs even though both are Java 17.

### 3.2. Windows configuration

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
        </provides>
        <configuration>
            <jdkHome>C:\Java\jdk-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Backslashes `\` in XML text are not escaped like Java strings. If the real root contains spaces like `C:\Program Files\Java\...`, write the full path inside `<jdkHome>`. When passing the XML file path on the CLI, PowerShell requires quoting paths with spaces.

**Warning:** With manual toolchains, Maven matches the labels in `<provides>` without deeply verifying that `<version>17</version>` truly matches the JDK at `jdkHome`. Users must still check:

```bash
# Linux/macOS - replace path with actual JDK 17
/opt/jdks/jdk-17/bin/java -version
/opt/jdks/jdk-17/bin/javac -version
```

Both `java -version` and `javac -version` must report 17. Do not write `version=17` while pointing `jdkHome` to JDK 21 and expect Maven to convert the tool into Java 17.

## 4. Matching version and vendor: exact vs. range

In a POM, requesting JDK 17 should use:

```xml
<configuration>
    <toolchains>
        <jdk>
            <version>[17,18)</version>
        </jdk>
    </toolchains>
</configuration>
```

This is a **Maven Toolchains Plugin XML snippet** for the traditional goal.

| Version requirement | Meaning |
| --- | --- |
| `17` | Matches the declared **version label**, not automatically equivalent to every JDK 17.x |
| `17.0.20` | Matches a version label declared identically |
| `[17,18)` | Any version in the Java 17 line, including labels `17` or `17.0.20` |
| `[17,)` | Java 17 **or newer**, which could pick JDK 21/25... |
| `[21,22)` | The Java 21 line |

In a `toolchains.xml` generated by tool discovery or another program, `<version>` might be a patch version like `17.0.20`, while a hand-written file states `17`. **`[17,18)`** is more flexible than `17` when accepting any Java 17 patch release.

You can also require a vendor:

```xml
<configuration>
    <toolchains>
        <jdk>
            <version>[17,18)</version>
            <vendor>temurin</vendor>
        </jdk>
    </toolchains>
</configuration>
```

Both version and vendor **must match**. Aside from `version`, tokens inside `<provides>` act as matching labels rather than carrying deep technical semantics. Only restrict by vendor when mandated by policy; for teams using various tested JDK 17 distributions, arbitrary vendor constraints reduce portability.

## 5. Declaring Maven Toolchains Plugin in the POM

A manual selection configuration inside `<build><plugins>`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <id>require-jdk17</id>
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
```

Key takeaways:

- `<goal>toolchain</goal>` causes the plugin to **execute**, rather than merely being declared.
- `<phase>validate</phase>` selects the toolchain early before compilation or testing.
- `<toolchains><jdk><version>` describes a **requirement**, containing no local JDK path.
- `toolchains.xml` lives separately on each machine and supplies `jdkHome`.
- If no matching toolchain is found, the build **fails during toolchain selection** instead of silently compiling with another JDK.

**Do not place the block above solely inside `<pluginManagement>` and expect it to execute.** `pluginManagement` manages plugin version and configuration when used; an actual plugin declaration or lifecycle binding is what triggers execution.

### 5.1. Selecting an alternate toolchains file with -t

Since Maven 3.3.1, you can pass `-t`/`--toolchains`:

```bash
# Linux/macOS, replace with an actual file
mvn -t /path/to/toolchains.xml -B clean verify
```

```powershell
# Windows PowerShell
mvn.cmd -t "C:\CI\toolchains.xml" -B clean verify
```

Per Maven documentation, the default user file is `${user.home}/.m2/toolchains.xml`. The `-gt`/`--global-toolchains` option specifies the global toolchains file. In Maven 4, the modern flag is `-it`/`--install-toolchains` for installation toolchains; `-gt` may still appear but is deprecated.

Comparison:

| Command | Selects file |
| --- | --- |
| `mvn -f path/to/pom.xml` | POM / project |
| `mvn -s path/to/settings.xml` | Maven settings |
| `mvn -t path/to/toolchains.xml` | Maven toolchains |
| `mvn --version` | Only prints Maven runtime / host JDK |

Do not use `-s` to select toolchains, and do not use `-t` to select a POM.

## 6. Complete Java 17 example: building and unit testing with a JDK 17 toolchain

This lab runs on Maven 3.9.x with JDK 17+ installed. **Maven itself may run on JDK 21**, while toolchain-aware plugins receive **JDK 17** from `toolchains.xml`. We will:

1. Select a toolchain using version range `[17,18)`.
2. Compile code with Compiler Plugin 3.13.0 and `release=17`.
3. Run JUnit Jupiter tests with Surefire Plugin 3.5.2, verifying the JVM **actually uses Java 17**.
4. Package the JAR and run the Java main class, checking exact stdout.

### 6.1. Directory structure

```text
jdk-toolchain-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/toolchain/App.java
    └── test/java/vn/example/toolchain/AppTest.java

# File outside project sources:
~/.m2/toolchains.xml
```

Use `toolchains.xml` from Section 3, setting `jdkHome` to a real JDK 17 root. On Windows, place the user toolchains file at `C:\Users\<username>\.m2\toolchains.xml`.

### 6.2. Complete POM

File `jdk-toolchain-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>jdk-toolchain-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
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
                        <id>select-java17</id>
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
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation:

- The Toolchains Plugin goal is bound to `validate`.
- Compiler has two separate constraints: **selected JDK** and **`release=17`**. Even when compiling with JDK 17, pinning `release` explicitly remains good practice.
- Surefire is pinned to a version supporting JDK toolchains. Per Surefire documentation, once a main toolchain is configured, Surefire uses it by default to launch the test JVM.
- JUnit Jupiter is in `test` scope only; the application JAR does not require JUnit at runtime.
- Plugin versions are pinned to avoid unexpected variations between builds.

### 6.3. Application Java code

File `src/main/java/vn/example/toolchain/App.java`:

```java
package vn.example.toolchain;

public final class App {
    private App() {
    }

    public static String message() {
        return "Toolchains: JDK 17 build OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

The printed string here is a literal in code for deterministic verification output. **It does not detect the runtime JDK itself**; to confirm which JDK was actually selected, inspect the logs, toolchain, and test below.

### 6.4. JUnit test checking the test JVM

File `src/test/java/vn/example/toolchain/AppTest.java`:

```java
package vn.example.toolchain;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void messageIsStable() {
        assertEquals("Toolchains: JDK 17 build OK", App.message());
    }

    @Test
    void testsRunOnSelectedJdk() {
        assertEquals("17", System.getProperty("java.specification.version"));
    }
}
```

`testsRunOnSelectedJdk` executes inside **Surefire's JVM**, which can differ from the JVM running Maven. This test fails if tests actually run on JDK 21 (without altering the assertion), helping expose builds that fail to apply the designated test JDK.

If a project configures Surefire-specific `<jdkToolchain>` or `<jvm>`, verify whether that overrides the session toolchain before drawing conclusions.

### 6.5. Verify JDK installation and run the build

From `jdk-toolchain-demo`:

```bash
java -version
mvn --version
mvn -B clean verify
java -cp target/jdk-toolchain-demo-1.0.0.jar vn.example.toolchain.App
```

Prerequisites: user toolchains file in place, `jdkHome` pointing to an **actual JDK 17**, dependencies/plugins downloadable, and Maven runtime using a JVM compatible with the plugins. The Maven build progresses through `validate`, `resources`, `compile`, `test`, `package`, and `verify`; Surefire executes the two tests and the JAR is built.

**Exact stdout of the final `java -cp` command** on a sufficiently new JVM (Java 17+):

```text
Toolchains: JDK 17 build OK
```

This is **not the full Maven log**. Maven logs also include toolchain selection, plugin execution, test reports, and repository activity.

Important note: running `java -cp` **outside Maven** uses the shell's `java` binary (usually from `PATH`). Toolchains Plugin does not change the terminal's `JAVA_HOME` after the build. If the shell defaults to JDK 11, running Java 17 classes will throw `UnsupportedClassVersionError`; that does not mean Toolchains Plugin failed.

### 6.6. Verify Java 17 bytecode

After building:

```bash
javap -verbose -classpath target/classes vn.example.toolchain.App
```

Look for the line:

```text
major version: 61
```

Major version 61 corresponds to Java 17 class files. `javap` itself can be invoked from JDK 21 to inspect Java 17 classes; do not use `javap`'s own version as proof that the compiler used JDK 17.

For comprehensive verification, cross-check:

- Maven logs showing which JDK/path `toolchains:toolchain` selected.
- Whether Compiler Plugin compiled using the toolchain or `javac` path.
- Surefire test checking `java.specification.version` equals `17`.
- Main class bytecode showing major version 61.
- Deployment Java runtime supporting Java 17 class files.

## 7. Newer mechanism since 3.2.0: JDK discovery and select-jdk-toolchain

Maven Toolchains Plugin **3.2.0+** provides automatic installed-JDK discovery using standard installation paths and environment variables. The aim is to reduce manual `toolchains.xml` authoring on each machine.

In Plugin 3.3.0:

| Goal | Role |
| --- | --- |
| `toolchains:toolchain` | Matches POM requirements against toolchains declared in `toolchains.xml` |
| `toolchains:select-jdk-toolchain` | Selects a JDK from **discovered JDKs and registered toolchains** matching constraints |
| `toolchains:display-discovered-jdk-toolchains` | Displays the list of JDKs discovered by the plugin |
| `toolchains:generate-jdk-toolchains-xml` | Generates XML content from discovered JDKs for review/copying |

This does not mean the plugin installs JDKs. If JDK 17 is absent from the machine, **neither discovery nor a manual file will materialize JDK 17**.

### 7.1. Inspecting which JDKs are discovered

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
```

Output typically lists `version`, `runtime.name`/`runtime.version`, `vendor`, `current` (the JDK Maven is running on), `lts`, and `env` (environment variables pointing to the JDK). Discovery is **heuristic**: it is not guaranteed to find JDKs in unusual locations; if missing, manual XML configuration remains the reliable option.

### 7.2. Configuring the discovery goal instead of the toolchain goal

To use discovery in the lab, **replace** the `maven-toolchains-plugin` block in Section 6.2's POM with the following (do not bind both mechanisms with conflicting requirements):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <id>discover-jdk17</id>
            <phase>validate</phase>
            <goals>
                <goal>select-jdk-toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <version>[17,18)</version>
        <useJdk>Never</useJdk>
    </configuration>
</plugin>
```

**Syntax difference:** the traditional goal places the version inside `<toolchains><jdk><version>`, whereas `select-jdk-toolchain` takes `<version>` constraint **directly inside `<configuration>`**. The two XML shapes are not interchangeable.

`<useJdk>Never</useJdk>` forces the plugin to perform toolchain selection even when the host JDK already satisfies the constraints, which is helpful when you want the selected toolchain path clearly logged. If JDK 17 is missing from discovered JDKs and user toolchains, no match will be found.

### 7.3. Three values for useJdk

| Value | Meaning |
| --- | --- |
| `IfMatch` (default) | If the JDK running Maven already satisfies the requirement, may **skip selecting** a separate toolchain to save overhead |
| `IfSame` | Skips selecting a toolchain only if the chosen toolchain is the exact same JDK as the current runtime JDK |
| `Never` | Always selects a toolchain from matching JDKs |

If Maven runs on JDK 17 and requests `[17,18)`, `IfMatch` may not record a separate selection. **That does not mean the goal failed**; the host JDK already matched. If Maven runs on JDK 21 while requesting `[17,18)`, JDK 21 does not match, so the goal must locate a separate JDK 17.

### 7.4. Constraints and user properties

The discovery goal provides parameters configurable via XML or user properties:

- `toolchain.jdk.version`: version or range, e.g., `[17,18)`.
- `toolchain.jdk.vendor`: recognized vendor name during discovery.
- `toolchain.jdk.env`: requires matching a specific environment variable such as `JAVA17_HOME`.
- `toolchain.jdk.runtime.name` and `toolchain.jdk.runtime.version`: runtime metadata constraints.
- `toolchain.jdk.mode`: `IfMatch`, `IfSame`, or `Never`.
- `toolchain.jdk.comparator`: preference order when multiple JDKs match.
- `toolchain.jdk.discover`: enables/disables JDK discovery.

Example combining the goal and a build phase in one Maven invocation:

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:select-jdk-toolchain -Dtoolchain.jdk.version="[17,18)" compile
```

Quoting the range prevents shells from interpreting special brackets. To pick a JDK referenced by `JAVA17_HOME`, you can pass `-Dtoolchain.jdk.env=JAVA17_HOME` when that variable and JDK exist.

### 7.5. comparator and multiple matching JDKs

When a constraint allows multiple JDKs such as `[17,)`, discovery orders candidates using `comparator`. The default is:

```text
lts,current,env,version,vendor
```

Criteria prioritize LTS releases, the JDK currently running Maven, JDKs referenced by environment variables, higher versions, and finally vendor for deterministic ordering. Consequently, if you **must** run strictly on Java 17, do not specify `[17,)` and assume `comparator` always picks 17; request `[17,18)`.

### 7.6. Generating toolchains.xml from discovered JDKs

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:generate-jdk-toolchains-xml
```

This goal emits XML content for discovered JDKs to inspect/copy. **Do not assume it safely overwrites** an existing `~/.m2/toolchains.xml`. Inspect the output before updating your file. The plugin may cache discovery results in a separate file `~/.m2/discovered-jdk-toolchains-cache.xml` for speed; that file is **distinct from** user `toolchains.xml`.

If you want discovery to **only** consider organization-registered toolchains instead of heuristic scanning, set `<discoverToolchains>false</discoverToolchains>` and ensure `toolchains.xml` contains the appropriate entries.

## 8. Compiler Plugin's `jdkToolchain`: plugin-scoped, not session-wide

Alongside the global toolchain selected by Maven Toolchains Plugin, Compiler Plugin 3.6+ supports its own **`jdkToolchain`**. Example in Compiler Plugin 3.13.0:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
        <jdkToolchain>
            <version>[17,18)</version>
        </jdkToolchain>
    </configuration>
</plugin>
```

This can **override the global session toolchain for compilation**, when a project intentionally compiles with a different JDK than other plugins. Comparison:

- `maven-toolchains-plugin`: establishes a **shared** toolchain for toolchain-aware plugins.
- `maven-compiler-plugin/jdkToolchain`: selects **for the compiler alone**.
- `maven-compiler-plugin/release`: API/bytecode target level.
- `JAVA_HOME`: typically chooses the JDK **launching Maven**, not a compiler toolchain declaration.

**Setting only Compiler-specific `jdkToolchain` does not guarantee Surefire or Javadoc will use that same JDK.** To test on JDK 17, you still need a session toolchain or separate Surefire configuration.

### 8.1. Scenario: compile on Java 17, test on Java 21

You can compile Java 17 classes with a JDK 17 Compiler Toolchain and run tests on JDK 21 to verify forward compatibility. Surefire also supports its own `jdkToolchain`, e.g.:

```xml
<configuration>
    <jdkToolchain>
        <version>[21,22)</version>
    </jdkToolchain>
</configuration>
```

This is a **Surefire configuration snippet**, not a full POM. If running tests on Java 21, adjust the `assertEquals("17", ...)` check in Section 6.4 or build a separate test matrix.

**Key takeaway:** passing tests on Java 21 **does not prove** the artifact runs on Java 17. If production runs Java 17, you need at least one test/integration run on Java 17, not merely compiling with `--release 17`.

## 9. Comparing Toolchains, --release, source/target, and Enforcer

| Mechanism | Controls | Does not guarantee by itself |
| --- | --- | --- |
| `<release>17</release>` | Java 17 APIs and class-file target when supported by compiler | Does not switch compiler executable to JDK 17 |
| `<source>17</source>` + `<target>17</target>` | Syntax and class-file version | Does not restrict newer JDK APIs as completely as `--release` |
| Toolchains Plugin | Advertises available JDK to toolchain-aware plugins | Does not restart Maven's JVM or affect non-aware plugins |
| Compiler Plugin `jdkToolchain` | Dedicated compiler JDK matching requirement | Does not force Surefire to use that JDK |
| Surefire `jdkToolchain` | Test JVM matching JDK requirement | Does not change the JDK running Maven |
| Enforcer `requireJavaVersion` | JDK version of the JVM running Maven | Does not directly check toolchain-selected JDK |
| Maven Wrapper | Maven distribution version | Does not download JDK 17 |
| CI JDK setup | Installs real JDKs on the runner | Does not configure toolchain goals if missing from POM |

If a team wants Maven running on JDK 21 while compiling and testing on Java 17, apply **two controls**:

1. CI/launcher/Enforcer verifies Maven runtime JDK 21 if policy requires it.
2. Toolchains selects JDK 17, Compiler sets `release=17`, and Surefire tests on JDK 17 with a runtime assertion.

Do not use Enforcer `requireJavaVersion` as a substitute for `toolchains.xml`; that rule primarily inspects the JDK running **Maven**, not the toolchain JDK.

## 10. Parent POM, pluginManagement, and multi-module reactor

Teams with multiple services can place Toolchains Plugin in a **parent POM** so modules share a JDK policy. If the parent declares an execution inside `<build><plugins>` and children inherit normally, the goal runs in child modules.

Example where the parent only **manages** Toolchains Plugin:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-toolchains-plugin</artifactId>
                <version>3.3.0</version>
                <executions>
                    <execution>
                        <id>select-jdk17</id>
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
        </plugins>
    </pluginManagement>
</build>
```

**This snippet belongs solely in `pluginManagement`**, so it does not activate Toolchains Plugin automatically. Children must declare the actual plugin, or the parent must declare the execution inside `<build><plugins>`.

**Aggregation differs from inheritance**: a root with `<modules>` makes the Maven reactor build multiple modules, whereas a child inherits via `<parent>`. A module does not inherit Toolchains Plugin merely by appearing in an aggregator's `<modules>`.

If one module requires JDK 17 and another requires JDK 21, do not assume a single session toolchain handles all modules cleanly. Options include:

- Running two separate Maven/CI invocations with distinct constraints.
- Configuring verified per-module/per-goal toolchains.
- Using per-plugin `jdkToolchain` where different compiler/test JDKs are needed.
- Inspecting effective POMs and `MavenSession` state across the reactor.

**Parallel build note:** per documentation, `select-jdk-toolchain` 3.3.0 **is not marked thread-safe**; when using `mvn -T`, verify thread safety for the exact goal version and project.

## 11. CI setup: real JDKs and explicit toolchains file

A sound pipeline should:

1. Pin the Maven version (e.g., via Maven Wrapper).
2. Install both the Maven runtime JDK and required toolchain JDKs before building.
3. Generate `toolchains.xml` using the runner's actual paths, or use controlled discovery.
4. Run `mvn --version` and `<jdkHome>/bin/javac -version` prior to the build.
5. Run `mvn -B clean verify` and verify output/tests on the target JDK.
6. Retain toolchain selection logs, Java/Javac versions, Maven version, and dependency/plugin versions for auditing.

### 11.1. Linux CI example

**Illustrative shell snippet**; the actual runner must have JDKs installed at those paths beforehand:

```bash
# Assume CI has installed JDK 21 and 17
export JAVA_HOME=/opt/jdks/jdk-21
export PATH="$JAVA_HOME/bin:$PATH"

mkdir -p "$HOME/.m2"
cat > "$HOME/.m2/toolchains.xml" <<'XML'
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
XML

mvn --version
/opt/jdks/jdk-17/bin/javac -version
mvn -B clean verify
```

`/opt/jdks/...` paths **are not standard defaults across all Linux distros**. Use the real output path from your CI JDK setup step, or generate the file inside the workspace and pass `mvn -t ...`.

### 11.2. Windows PowerShell CI

If actual JDK 17 is at `C:\Java\jdk-17` and `toolchains.xml` is in the user folder:

```powershell
& "C:\Java\jdk-17\bin\javac.exe" -version
mvn.cmd --version
mvn.cmd -t "$env:USERPROFILE\.m2\toolchains.xml" -B clean verify
```

Adjust the path if the JDK resides under `Program Files` or a CI-managed directory. PowerShell uses `&` to invoke a quoted executable path.

### 11.3. Discovery considerations in CI

With plugin 3.3.0, you may avoid generating `toolchains.xml` if discovery locates the right JDK. Even then, use **tight** constraints like `[17,18)`, log the selected JDK, and run real runtime tests. When an organization mandates an approved vendor, add vendor/env constraints and ensure the runner installs the matching distribution.

Toolchains Plugin discovers installed JDKs, yet **does not guarantee the provenance, checksums, or security patches** of those JDKs. Those belong to CI image and JDK installation governance.

## 12. Common error troubleshooting table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `No toolchain matched from ... found for type jdk` | No entry matches version/vendor | Check `provides`, POM, and `-t` file |
| `Cannot find matching toolchain definitions` | File unreadable, wrong type, or mismatched labels | Check path, `type=jdk`, `provides` |
| `mvn --version` still shows Java 21 | Maven Core runs on JDK 21 by design | Inspect compiler/Surefire logs separately |
| `javac: invalid target release: 21` | Toolchain compiler is JDK 17 while `release=21` | Select a JDK 21 compiler or lower `release` |
| `UnsupportedClassVersionError` when running JAR | Runtime is older than class-file version | Use JDK 17+ for major 61 bytecode |
| Test JVM is not Java 17 | Surefire has `jdkToolchain`/`jvm` override, or session toolchain missing | Check Surefire config and test reports |
| `toolchains.xml` says version 17 yet `javac 21` runs | Wrong `jdkHome` or inaccurate `provides` label | Verify `bin/javac -version` |
| Discovery cannot find JDK 17 | JDK installed outside heuristic locations or missing | Set environment variable or write manual XML |
| Javadoc uses a different JDK than Compiler | Javadoc Plugin version/goal ignores or overrides toolchain | Inspect that specific plugin |
| Module A passes, B fails | Different inheritance, `pluginManagement`, or execution | Check effective POM of each module |
| Toolchains declared only in `pluginManagement` | Plugin goal never executed | Declare an actual plugin execution |
| Passing `-s` thinking it selects toolchains | `-s` is for Maven settings | Use `-t toolchains.xml` |
| Vendor does not match | Vendor in toolchains and POM differ | Align labels or omit vendor if unnecessary |
| Toolchains Plugin fails to download | Maven repository/mirror/credentials error | Fix `settings.xml`/repositories, not JDK path |
| Newer goal behaves differently from older goal | `select-jdk-toolchain` uses discovery and a different XML structure | Check goal docs for the exact version |

### 12.1. Verification procedure

**Step 1:** Inspect the Maven runtime:

```bash
mvn --version
```

**Step 2:** Verify the actual JDK at `jdkHome`:

```bash
/opt/jdks/jdk-17/bin/java -version
/opt/jdks/jdk-17/bin/javac -version
```

**Step 3:** Check whether the Toolchains goal executes in `validate`:

```bash
mvn -B validate
mvn help:effective-pom -Doutput=target/effective-pom.xml
```

`help:effective-pom` invokes the Help Plugin, which may need to download it. Effective POM shows merged configuration across parents and profiles, but does not replace actual JDK selection logs.

**Step 4:** Verify on the artifact:

```bash
mvn -B clean verify
javap -verbose -classpath target/classes vn.example.toolchain.App
```

Look for `major version: 61`; inspect Surefire results and the JDK 17 assertion. For other errors, run debug logging in an authorized environment:

```bash
mvn -B -X verify
```

**Security warning:** `-X` may expose URLs, local paths, and infrastructure metadata. Redact secrets and sensitive logs before sharing.

## 13. Misconceptions to avoid

| False claim | Accurate understanding |
| --- | --- |
| "Toolchains Plugin automatically installs JDK 17." | It only **selects an already-installed JDK**; it never installs or downloads one |
| "Maven will restart itself using the JDK in toolchains." | Maven Core keeps running in the launcher's JVM |
| "`--release 17` means the compiler is JDK 17." | A JDK 21 compiler can still target Java 17 |
| "Having `toolchains.xml` makes every plugin use it." | Only toolchain-aware plugins use it when configured and executed |
| "`provides.version=17` proves `jdkHome` is JDK 17." | Verify the actual JDK binaries |
| "`version=17` definitely matches `17.0.20`." | Use the range `[17,18)` for the 17.x line |
| "`[17,)` always picks JDK 17." | JDK 21+ also satisfies that range |
| "The discovery goal requires `toolchains.xml`." | It can use automatically discovered JDKs |
| "`toolchain` and `select-jdk-toolchain` use identical XML." | Each goal has a distinct parameter structure |
| "Surefire definitely uses the Compiler override's JDK." | A compiler-specific toolchain does not automatically apply to Surefire |
| "Maven Wrapper replaces Toolchains." | Wrapper chooses Maven; Toolchains chooses JDK/tools for plugins |
| "Enforcer `requireJavaVersion` checks the toolchain JDK." | It primarily checks Maven's runtime JDK |
| "`java -cp` after building always uses the toolchain." | Java run outside Maven comes from shell/`PATH` |
| "Emitting major 61 proves tests ran on Java 17." | Requires a dedicated test JVM assertion or log check |

## 14. Knowledge check exercises and answers

**Question 1.** Maven runs on JDK 21, the POM sets `maven.compiler.release=17`, and no Toolchains are configured. Are unit tests guaranteed to run on Java 17?

**Answer:** No. `release` governs the compiler target. Without a toolchain or separate test JVM configuration, Surefire can run on Maven's runtime JDK.

**Question 2.** `toolchains.xml` declares `version=17.0.20` while the POM asks for `<version>17</version>`. Why does it fail to match?

**Answer:** The traditional goal performs exact matching against the version label when no range is used. `17` differs from `17.0.20`; use `[17,18)`.

**Question 3.** In `toolchains.xml`, `version=17` is listed while `jdkHome` points to JDK 21. Does Maven automatically detect the content mismatch?

**Answer:** Manual metadata is not verified against the actual binary version. Run `java`/`javac -version` at the JDK root and fix the file.

**Question 4.** A parent only configures the plugin and execution inside `pluginManagement`. A child declares no actual plugin. Will the Toolchains goal run automatically?

**Answer:** No. `pluginManagement` only provides managed configuration; an actual plugin declaration or lifecycle execution is required to run the goal.

**Question 5.** How do you inspect which JDKs Toolchains Plugin 3.3.0 discovers before writing `toolchains.xml`?

**Answer:** Run `toolchains:display-discovered-jdk-toolchains`, then use `select-jdk-toolchain` with appropriate constraints.

**Question 6.** Why should you avoid `[17,)` when tests must run strictly on Java 17?

**Answer:** It accepts any JDK 17 or newer, which may pick JDK 21. Use `[17,18)` and assert the test JVM.

**Question 7.** Does running `java -cp ...` after building with a JDK 17 toolchain automatically use JDK 17?

**Answer:** No. A `java` command invoked from a shell or IDE uses its own runtime unless you specify the JDK 17 executable path.

**Question 8.** Compiler Plugin sets `jdkToolchain` to Java 17 while Surefire has no JDK configuration. Can you conclude tests run on Java 17?

**Answer:** No. A compiler-specific toolchain does not propagate to Surefire; use a session toolchain or Surefire-specific configuration and verify with a test.

## Official Documentation

- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains)
- [Maven Toolchains Plugin — Introduction & Goals](https://maven.apache.org/plugins/maven-toolchains-plugin/)
- [Maven Toolchains Plugin — Usage](https://maven.apache.org/plugins/maven-toolchains-plugin/usage.html)
- [Maven Toolchains Plugin — toolchain goal](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchain-mojo.html)
- [Maven Toolchains Plugin — select-jdk-toolchain goal](https://maven.apache.org/plugins/maven-toolchains-plugin/select-jdk-toolchain-mojo.html)
- [Maven Toolchains Plugin — JDK discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html)
- [Maven Toolchains Plugin — JDK toolchain descriptor](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk.html)
- [Maven Compiler Plugin — Using a Different JDK](https://maven.apache.org/plugins/maven-compiler-plugin/examples/compile-using-different-jdk.html)
- [Maven Compiler Plugin — Setting release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Maven Surefire Plugin — Using Maven Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains)
