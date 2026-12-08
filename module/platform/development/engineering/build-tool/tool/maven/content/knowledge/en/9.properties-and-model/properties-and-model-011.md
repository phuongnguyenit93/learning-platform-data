# Distinguishing `MAVEN_OPTS`, Maven Options, and Test JVM Options

## 1. Three Configuration Layers Commonly Confused

When a Java project runs `mvn test` or `./mvnw verify`, **multiple components can process options**:

1. **JVM running Maven itself**: the Java process that launches Maven Core and Maven plugins. It receives JVM startup options via **MAVEN_OPTS** and, depending on version/invocation, **.mvn/jvm.config**.
2. **Maven CLI / Maven session**: the Maven program parses options such as **-B**, **-X**, **-q**, **-T**, **-P**, **-pl**, and **-Dkey=value**; these control Maven, the reactor, profiles, user properties, and plugins.
3. **JVM running tests**: Maven Surefire or Failsafe can **fork** one or more new Java processes. That new JVM has its own startup options such as **-Xmx**, **-ea**, **--add-opens**, and **-Dtest.key=value**, usually configured via the plugin's **argLine**. System properties for tests can also be supplied via **systemPropertyVariables**.

Diagram:

~~~text
Shell / CI environment
    |
    | MAVEN_OPTS, .mvn/jvm.config
    v
[JVM 1: Maven launcher + Maven Core + plugins]
    |
    | Maven CLI: -B, -X, -P, -T, -pl, -D...
    | POM: properties, profiles, Surefire/Failsafe configuration
    |
    +------ surefire:test / failsafe goals ------+
                                               |
                                               | forkCount > 0
                                               | argLine, systemPropertyVariables
                                               v
                                  [JVM 2...: runs JUnit/tests]
                                               |
                                               v
                                    Test reports, build result
~~~

**Do not infer that increasing memory for Maven via `MAVEN_OPTS` increases memory for the test JVM.** When tests are forked, that is a separate Java process requiring its own configuration. Conversely, when not forking (`forkCount=0`), tests run inside the Maven process, changing this boundary; see the exception section.

This topic also requires distinguishing **Maven properties** from **Java system properties**: both can be written with **-D** syntax, yet **where they are read and when they take effect** are not necessarily the same.

## 2. Quick Reference Table: Where You Write It Determines What It Affects

| Syntax/Mechanism | Who Receives It? | Example | Primary Effect |
| --- | --- | --- | --- |
| **MAVEN_OPTS** | JVM running Maven when supported by the Maven launcher | `-Xmx1g` | Heap or JVM startup settings of Maven |
| **.mvn/jvm.config** | JVM running Maven | `-Xmx768m` | Project-level JVM options for Maven |
| **.mvn/maven.config** | Maven CLI | `-B`, `-ntp` | Repeated Maven options shared across the project |
| **MAVEN_ARGS** (Maven 3.9+) | Maven CLI | `-B -V` | Extra Maven arguments from the environment |
| **mvn -X** | Maven CLI | `mvn -X test` | Debug-level Maven logging; **does not** set max heap |
| **mvn -DskipTests** | Maven user property, read by plugins | `mvn -DskipTests package` | Can skip test execution per Surefire/Failsafe |
| **mvn -Pci** | Maven CLI | `mvn -Pci verify` | Activates the Maven profile named `ci` |
| **mvn -T 2C** | Maven CLI | `mvn -T 2C verify` | Parallelizes the reactor based on CPU core count |
| **Surefire argLine** | *Forked* test JVM | `-Xmx512m -Ddemo.flag=on` | Startup options of the test JVM |
| **Surefire systemPropertyVariables** | Test execution / system properties | `<demo.mode>local</demo.mode>` | Java `System.getProperty("demo.mode")` in tests |
| **forkCount / reuseForks** | Surefire/Failsafe plugin | `forkCount=1` | Whether separate JVMs are spawned, how many, and reuse |
| **JAVA_TOOL_OPTIONS / JDK_JAVA_OPTIONS** | Compatible Java launcher/JVM, not Maven-specific | `-Dfile.encoding=UTF-8` | Can affect **multiple** Java processes; verify carefully |

These variables and config files **do not replace each other**: changing a value on the Maven CLI does not automatically turn it into a JVM startup option for the test process. Some Maven user properties can be promoted by Surefire into test system properties; that is explained separately and should not be treated as an implicit rule for every option.

## 3. `MAVEN_OPTS`: JVM Startup Options for the Maven Process

**MAVEN_OPTS** is an environment variable containing arguments for the **JVM launching Maven**. Common examples:

- `-Xms256m`: initial heap.
- `-Xmx1024m`: configured maximum heap limit.
- `-XX:MaxMetaspaceSize=256m`: metaspace limit when applicable to the runtime/JDK.
- `-Duser.timezone=UTC`: Java system property inside Maven's JVM.
- `-Dhttps.protocols=TLSv1.2`: example Java system property (evaluate security requirements, do not apply blindly).

On Linux/macOS:

~~~bash
export MAVEN_OPTS="-Xms256m -Xmx1024m"
mvn clean verify
~~~

In Windows PowerShell:

~~~powershell
$env:MAVEN_OPTS = '-Xms256m -Xmx1024m'
mvn clean verify
~~~

In Windows Command Prompt:

~~~bat
set "MAVEN_OPTS=-Xms256m -Xmx1024m"
mvn clean verify
~~~

These three variable-setting commands are **OS-specific alternatives**, not meant to be run sequentially.

**What `MAVEN_OPTS` can do:**

- Give the JVM running Maven more heap if Maven Core or in-process plugins need extra memory.
- Supply startup system properties to the Maven runtime.
- Apply to Maven invocations launched from that shell environment, provided the launcher reads the variable.

**What `MAVEN_OPTS` does not guarantee:**

- Does not automatically increase heap for JVMs forked by Surefire/Failsafe.
- Does not configure Maven reactor parallelism (use Maven CLI `-T`).
- Does not select Maven profiles or plugin goals (`-P`, `-pl`, goals/phases belong to Maven).
- Does not replace JUnit, Surefire, or Failsafe configuration.
- Does not mean every legacy Java flag works on every JDK version; e.g., an obsolete flag removed in JDK 17 can prevent the Maven JVM from starting.

If an **OutOfMemoryError** occurs while Maven builds the model or runs in-process plugins, increasing the Maven JVM heap may be appropriate. If the OOM happens inside a **forked test JVM**, inspect **Surefire/Failsafe `argLine`** or fork counts; changing `MAVEN_OPTS` alone usually misses the target process.

### Distinguishing `-X` and `-Xmx`

~~~bash
mvn -X test
~~~

**-X** here is a **Maven option** enabling debug logging.

~~~bash
export MAVEN_OPTS="-Xmx1024m"
mvn test
~~~

**-Xmx1024m** is a **Java JVM option** limiting Maven's heap. You cannot shorten `-Xmx` to `-X` and expect the same meaning.

## 4. `.mvn/jvm.config`: Project-Scoped JVM Options for Maven

Instead of requiring every team member to configure environment variables manually, a project can commit a file:

~~~text
project-root/
└── .mvn/
    ├── jvm.config
    └── maven.config
~~~

Example contents of **.mvn/jvm.config**:

~~~text
-Xms256m
-Xmx768m
-Duser.timezone=UTC
~~~

This file supplies JVM arguments for the **Maven launcher** where supported by the launcher/version. It is **not** a list of Maven goals, nor is it automatically the `argLine` of test JVMs.

**Interaction with `MAVEN_OPTS`** to note:

- Apache Maven configuration docs note that if the same option is set in both **MAVEN_OPTS** and **.mvn/jvm.config**, **Maven 3** gives precedence to **MAVEN_OPTS**, while **Maven 4** gives precedence to **jvm.config**. Different parsing and launchers can affect edge cases.
- Instead of relying on precedence between two duplicate `-Xmx` settings, keep one canonical source per JVM option and check which Maven version is actually running.
- In Maven 3, **do not place `#` comment lines in `jvm.config`**; Maven documentation notes comment syntax is supported in Maven 4. Putting `#` in Maven 3 can cause the launcher to treat it as an invalid JVM argument.
- This file applies to the **JVM running Maven**, even when tests are forked afterward. The test JVM has its own configuration.

When designing CI, decide consistently whether to use **MAVEN_OPTS** from the runner image or **.mvn/jvm.config** from the repository, avoiding accidentally declaring the same option with conflicting values.

## 5. Maven CLI Options: Controlling Builds, Goals, Profiles, and Properties

These are arguments processed by the Maven program **after the Maven JVM has started**.

| Maven CLI | Example | Meaning |
| --- | --- | --- |
| **-B** | `mvn -B verify` | Batch mode, suited for CI |
| **-q** | `mvn -q test` | Reduces Maven logs |
| **-X** | `mvn -X test` | Enables Maven debug logging |
| **-e** | `mvn -e test` | Prints stack traces on errors |
| **-U** | `mvn -U verify` | Forces checking snapshot and metadata updates per Maven policy |
| **-o** | `mvn -o test` | Offline mode, uses only already-available artifacts/plugins |
| **-P** | `mvn -Pci verify` | Selects Maven profiles |
| **-T** | `mvn -T 2C verify` | Parallelizes multi-module reactor by core multiplier |
| **-pl** | `mvn -pl module-a test` | Selects specific reactor modules |
| **-am** | `mvn -pl module-a -am test` | Includes reactor modules that the selected module depends on |
| **-D** | `mvn -DskipTests package` | Sets a Maven user property consumed by Maven/plugins |
| **-f** | `mvn -f path/to/pom.xml test` | Selects a specific POM |
| **-ntp** | `mvn -ntp verify` | Suppresses transfer progress display (on supported Maven versions) |

**-T** and **forkCount** are two different levels of parallelism: `-T` affects how Maven processes reactor modules, whereas `forkCount` controls the number of test JVM processes managed by Surefire/Failsafe. Combining reactor parallelism with multiple test forks can sharply increase CPU/RAM usage.

**-D** on the Maven CLI does not simply mean every key is a JVM startup flag. Examples:

~~~bash
mvn -DskipTests package
mvn -Dmaven.test.skip=true package
mvn -Dtest=JvmScopeTest test
mvn -Dmaven.compiler.release=17 compile
~~~

- **-DskipTests** normally makes Surefire/Failsafe skip running tests while test sources may still be compiled.
- **-Dmaven.test.skip=true** is supported by relevant plugins to skip both test compilation and test execution; do not use this to claim tests passed.
- **-Dtest=JvmScopeTest** is a parameter understood by Surefire to select specific test classes.
- **-Dmaven.compiler.release=17** is a property for Maven Compiler Plugin configuration, not a `java -X...` option.

Because Maven user properties can be used by plugins to interpolate the POM or forwarded to tests, read **plugin goal parameters and effective configuration** to know the exact outcome.

## 6. `.mvn/maven.config` and `MAVEN_ARGS`: Defaults for Maven CLI

A project can use **.mvn/maven.config** to avoid repeating CLI options:

~~~text
-B
-ntp
--fail-at-end
~~~

**Starting in Maven 3.9.0**, each argument should sit on **its own line**. Maven docs also note: lines starting with **#** are treated as comments starting in Maven **3.9.3**; do not assume all Maven 3.x releases support comments in this file.

The options above are **Maven CLI** options, not JVM startup flags. **Do not put `-Xmx1024m` in `.mvn/maven.config`** expecting the Maven JVM to get more RAM.

Similarly, **MAVEN_ARGS** (introduced in Apache Maven 3.9.0) can hold Maven arguments prepended before CLI arguments. Shell example:

~~~bash
export MAVEN_ARGS="-B -V"
mvn test
~~~

This affects the **Maven session/CLI**; it does not turn `-B` or `-V` into JVM flags. When options conflict among environment, `maven.config`, and CLI, prefer clear configuration, check the behavior of the specific Maven version, and avoid unnecessary conflicting values.

With Maven Wrapper, `./mvnw` prepares the project-pinned Maven distribution. It does not turn **MAVEN_OPTS** into `argLine` or make options in **.mvn/maven.config** into Java launcher flags.

## 7. Surefire/Failsafe Test JVM Is a Separate Process When Forked

**Maven Surefire Plugin** typically runs unit tests in the **test** phase. **Maven Failsafe Plugin** typically supports integration tests in **integration-test/verify** when configured by the project.

When Surefire/Failsafe has **forkCount greater than 0**, the plugin launches a **separate test JVM**. That JVM has its own classpath, memory, startup flags, system properties, and lifecycle. In Surefire:

- **argLine**: string of **JVM startup arguments** used to launch the forked JVM. E.g., `-Xmx512m -Ddemo.fork=test`.
- **systemPropertyVariables**: map of Java system property names/values passed to test execution, normally read via `System.getProperty`.
- **forkCount**: number of forked JVMs the plugin is allowed to use per configuration (can use core multipliers).
- **reuseForks**: whether forked JVMs are reused across test classes.
- **jvm**: optional path to a JVM executable for forking, when tests must run on a different JDK.

Example Surefire config:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <argLine>-Xmx512m -Ddemo.fork=from-argline</argLine>
        <systemPropertyVariables>
            <demo.mode>from-surefire</demo.mode>
        </systemPropertyVariables>
    </configuration>
</plugin>
~~~

This is a **plugin configuration snippet** to place inside a valid **pom.xml**. Its settings:

- **-Xmx512m** sets the heap limit for the forked test JVM, **not** for Maven Core.
- **-Ddemo.fork=from-argline** passes a Java system property **before the forked JVM starts**.
- **demo.mode** is supplied by Surefire as a system property for tests to read, **without requiring** writing a direct Java startup flag.
- **forkCount=1** ensures the example uses forking, so **argLine** actually applies.
- **reuseForks=true** allows fork reuse to reduce startup overhead.

Do not assume every `@Test` method gets a brand-new JVM. With `forkCount=1` and `reuseForks=true`, test classes can share a fork as managed by the plugin.

## 8. `-D` on the Maven CLI Can Reach Tests: An Important Exception

An overly simplistic claim is "Maven `-D` never affects the test JVM". That is **inaccurate**.

Surefire has a mechanism to forward certain properties from the Maven session into test system properties. According to Surefire documentation, sources contributing effective system properties can include:

1. Java startup properties from **argLine** (for forked JVMs).
2. Legacy **systemProperties** (less recommended).
3. **systemPropertiesFile**.
4. **systemPropertyVariables**.
5. **Maven session user properties** (commonly set with `mvn -Dkey=value`) when **promoteUserPropertiesToSystemProperties** is enabled.

In this merge mechanism, later sources can override earlier ones for the same property name, depending on plugin configuration. Therefore:

~~~bash
mvn -Ddemo.mode=from-cli test
~~~

can cause a test to read **System.getProperty("demo.mode") = "from-cli"**, even though the POM sets **demo.mode=from-surefire**, when Surefire has promotion of Maven user properties to tests enabled (default behavior in current Surefire versions).

**However, forwarding a Maven user property does not mean everything becomes a JVM startup option.** Flags that must take effect when the Java VM is created—especially `-Xmx`, `--add-opens`, and certain VM system properties—must be placed in the right spot, typically **argLine** for forked JVMs.

**Two kinds of `-D` to distinguish by where they appear:**

- **`mvn -Ddemo.mode=ci test`**: Maven receives a **user property**; the plugin may consume or forward it.
- **`<argLine>-Ddemo.fork=on</argLine>`**: the Java launcher of the **forked test JVM** receives the system property when the JVM starts.

Same syntax, different paths; with plugins, properties can interact and override each other. To avoid surprising configurations, do not reuse the same key across multiple sources without a clear reason and verifying tests.

## 9. Complete Example: Java 17 + JUnit Jupiter

The following example is designed to demonstrate all three layers:

- The Maven JVM can receive memory settings from **MAVEN_OPTS** or **.mvn/jvm.config**.
- Maven CLI receives goals and options, such as `-B`, `-Dtest=...`.
- Surefire spawns a dedicated test JVM with **512m** heap, property `demo.fork` from **argLine**, and `demo.mode` from **systemPropertyVariables**.

### 9.1. Directory Structure

~~~text
maven-option-scope/
├── pom.xml
├── .mvn/
│   ├── jvm.config
│   └── maven.config
└── src/
    ├── main/java/com/example/scope/App.java
    └── test/java/com/example/scope/JvmScopeTest.java
~~~

**.mvn/jvm.config** (for the JVM running Maven):

~~~text
-Xms256m
-Xmx768m
~~~

**.mvn/maven.config** (for Maven CLI, e.g., Maven 3.9+):

~~~text
-B
-ntp
~~~

Do not put the test JVM's **-Xmx512m** into those two files; test fork configuration lives in the Surefire plugin.

### 9.2. `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>maven-option-scope</artifactId>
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
            <version>5.11.4</version>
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
                <version>3.5.2</version>
                <configuration>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <argLine>-Xmx512m -Ddemo.fork=from-argline</argLine>
                    <systemPropertyVariables>
                        <demo.mode>from-surefire</demo.mode>
                    </systemPropertyVariables>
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
~~~

**Reading the POM at the right scope:**

- **maven.compiler.release=17** controls the Maven Compiler Plugin for Java 17; it does not set heap size for Maven or test forks.
- **junit-jupiter** has **test** scope, keeping JUnit APIs off the main runtime classpath.
- **Surefire `argLine`** applies only to the test JVM forked by Surefire in this configuration.
- **systemPropertyVariables** supplies test-specific values; it may follow merge rules with CLI Maven user properties if keys collide.
- **forkCount=1** avoids mistaking tests as running directly inside the Maven JVM.

Versions are pinned so the example is repeatable. When integrating into a project with a parent POM/BOM, check the shared version policy.

### 9.3. Production Java Class

Create **src/main/java/com/example/scope/App.java**:

~~~java
package com.example.scope;

public final class App {
    private App() {
    }

    public static String message() {
        return "Product runs";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

This class has zero dependency on Surefire/JUnit. When run as a production application, it does not receive **demo.mode** just because the POM has Surefire configuration; to pass a system property to the *production application*, pass it to the application's Java process or configure application runtime config via its own mechanism.

### 9.4. JUnit Test Checking the Forked JVM

Create **src/test/java/com/example/scope/JvmScopeTest.java**:

~~~java
package com.example.scope;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class JvmScopeTest {

    @Test
    void receivesStartupPropertyFromArgLine() {
        assertEquals(
                "from-argline",
                System.getProperty("demo.fork")
        );
    }

    @Test
    void receivesPropertyFromSurefireConfiguration() {
        assertEquals(
                "from-surefire",
                System.getProperty("demo.mode")
        );
        assertNotNull(System.getProperty("java.version"));
    }

    @Test
    void canCallProductionCode() {
        assertEquals("Product runs", App.message());
    }
}
~~~

With the illustrative POM, the test class has **3 `@Test` methods**. `MAVEN_OPTS` is not used to supply **demo.fork**: that system property comes from **argLine**. The **receivesPropertyFromSurefireConfiguration** test intentionally assumes **no user/CI set another Maven user property `demo.mode`**; if invoked with `mvn -Ddemo.mode=...` while Surefire promotes user properties, the value changes and the assertion fails as explained in section 8.

### 9.5. Running the Example and Verifying Output

Requirements: JDK 17+ and Maven 3.9+; if dependencies/plugins are not cached yet, access to configured repositories is required.

From the **maven-option-scope** directory:

~~~bash
mvn -version
mvn clean test
~~~

In an environment where no external `demo.mode` property overrides the POM, the test summary must show:

~~~text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
~~~

This is the **expected summary line** from Surefire; log prefixes and formatting may vary by version and config. If all goals succeed, Maven reports build success.

Run a single test class via Maven CLI:

~~~bash
mvn -Dtest=JvmScopeTest test
~~~

**-Dtest=JvmScopeTest** is a user property consumed by **Surefire** to select tests. It is not a Java VM flag instructing the JVM to locate and run a class named `JvmScopeTest` via `java`.

Run the standalone product after compiling:

~~~bash
java -cp target/classes com.example.scope.App
~~~

Exact stdout of the Java command is:

~~~text
Product runs
~~~

You can also run:

~~~bash
mvn clean package
java -cp target/maven-option-scope-1.0.0.jar com.example.scope.App
~~~

Running Java from the JAR also prints **Product runs**. The POM does not declare **Main-Class** in the manifest, so do not assume `java -jar` works.

### 9.6. Verifying That Changing Maven Heap and Test Heap Are Two Separate Things

In the example, **.mvn/jvm.config** declares **-Xmx768m** for the Maven JVM. Surefire's POM config declares **-Xmx512m** for the test fork. These are **two distinct limits**.

To temporarily test setting Maven heap via environment, you can run:

~~~bash
export MAVEN_OPTS="-Xmx1024m"
mvn test
~~~

Note that this **-Xmx** setting overlaps with **.mvn/jvm.config**. In Maven 3, configuration docs state **MAVEN_OPTS takes precedence**; test on an isolated runner and standardize on a single config source. Do not infer from this example that the test JVM increased from **512m** to **1024m**: **argLine** in the POM still caps the test fork heap at **512m**.

If tests hit OOM, inspect the stack trace, Surefire reports/dumps, **forkCount**, **argLine**, container memory limits, and actual JDK memory. Increasing Maven heap merely because `mvn test` failed is diagnosing the wrong layer.

## 10. `forkCount=0`: When Tests Do Not Run in a Separate JVM

Surefire/Failsafe supports non-forked execution:

~~~xml
<configuration>
    <forkCount>0</forkCount>
</configuration>
~~~

When **forkCount=0**, tests run inside the Maven process. Since no new forked JVM is created, **argLine** is not used to launch a dedicated test JVM; startup options like **-Xmx** of Maven's JVM can become the limits applying to tests running in-process.

This introduces an **important exception** to the simple boundary "MAVEN_OPTS is only for Maven, argLine is only for tests": when not forking, tests share **the same JVM as Maven**. However, disabling forking should not be treated as a routine substitute for configuring test memory:

- In-process tests can pollute system properties/static state, risking side effects on the Maven process and plugins.
- Certain test startup features depend on a fresh fork to behave as expected; **argLine** for forks will have no effect.
- Parallel reactor builds with `-T` combined with `forkCount=0` carry unsafe system-property concurrency risks warned against in Surefire documentation.
- For tests needing `--add-opens`, Java agents, or isolated memory, use a forked JVM whenever the environment allows.

**When debugging tests**, verify `forkCount` and the running plugin first. Do not assume test fork settings simply from seeing one Java process.

## 11. When Different JVM Arguments Are Needed for Failsafe Integration Tests

Surefire and Failsafe are **two distinct plugins**. A POM can use Surefire for unit tests and Failsafe for integration tests. If Failsafe spawns its own forked JVM, it likewise has its own **argLine** and **systemPropertyVariables** settings.

Example Failsafe configuration fragment (illustrative only when a project has integration tests and declared executions):

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>1</forkCount>
        <argLine>-Xmx1024m -Ddemo.integration=true</argLine>
        <systemPropertyVariables>
            <test.scope>integration</test.scope>
        </systemPropertyVariables>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This configuration **is not part of the standalone example in section 9**; it is simply an option when a project actually needs integration tests. Because the two plugins maintain separate configurations, adjusting **Surefire `argLine`** does not guarantee Failsafe gets the same heap limit.

Size RAM according to each test suite's needs, accounting for parallel test fork count and the runner's actual RAM limit.

## 12. When to Use `argLine` vs. `systemPropertyVariables`?

| Requirement | Where to Configure for Forked Tests | Reason |
| --- | --- | --- |
| Heap limit for the test JVM | **argLine: -Xmx...** | Java VM reads it at startup |
| Open a Java module for reflection when genuinely needed | **argLine: --add-opens ...** | JVM startup module-access option |
| Enable JVM assertions | **argLine: -ea** | Java launcher option |
| Attach a Java agent for tests | **argLine: -javaagent:...** / dedicated plugin config | JVM agent must be present at startup |
| Set business property `demo.mode` | **systemPropertyVariables** | Tests read via **System.getProperty** |
| Property that must apply from VM startup | **argLine: -D...** | Some properties are cached by the VM before tests start |
| Select test classes | **Maven CLI -Dtest=...** or Surefire config | This is Surefire's discovery feature |
| Select test reports/plugin parameters | **Surefire configuration or plugin-supported Maven user property** | No need to alter JVM startup |
| Increase Maven Core memory | **MAVEN_OPTS / .mvn/jvm.config** | Targets the Maven process |

According to Surefire documentation, certain properties like **file.encoding** and **java.library.path** may need to be supplied via **argLine** to take effect during test JVM initialization, rather than added via `systemPropertyVariables` after the JVM has already started.

### Avoiding Overwriting Coverage Tool `argLine`

Some plugins, such as **JaCoCo `prepare-agent`**, write Java agent options into the **argLine** property. If Surefire sets a static `<argLine>-Xmx512m</argLine>`, that config can **drop the Java agent** prepared by the coverage plugin.

Surefire supports late property evaluation via **@{argLine}** to pick up the property populated by an earlier goal:

~~~xml
<properties>
    <argLine></argLine>
</properties>
...
<configuration>
    <argLine>@{argLine} -Xmx512m</argLine>
</configuration>
~~~

The snippet above **illustrates supplemental POM sections**, not standalone XML. Declaring an empty property avoids leaving an unreplaced placeholder when no agent plugin is present. When using JaCoCo or other instrumentation plugins, verify the exact property name produced by the plugin, execution order, and run tests to ensure agent options are preserved.

## 13. Observing Which Configuration Actually Applied

Do not look solely at `MAVEN_OPTS` or the source POM; verify layer by layer.

**Layer 1 – Maven process/JVM:**

~~~bash
mvn -version
mvn -X validate
~~~

`mvn -version` confirms Maven/JDK in use; `-X` prints debug logs of Maven configuration, though they can be very long. On a test machine, JVM utilities like **jcmd** or a process inspector can help inspect the JVM arguments of the running Maven process while it is alive.

**Layer 2 – Maven CLI/model:**

~~~bash
mvn help:effective-pom
mvn help:active-profiles
mvn -Dtest=JvmScopeTest test
~~~

`help:effective-pom` shows effective POM configuration (with profiles and inheritance), yet **it is not a complete viewer of forked JVM environment variables**. `-Dtest` controls Surefire test selection in the example.

**Layer 3 – test fork:**

~~~bash
mvn -Dtest=JvmScopeTest test
~~~

Tests can inspect:

~~~java
System.getProperty("demo.fork");
System.getProperty("demo.mode");
Runtime.getRuntime().maxMemory();
~~~

Those three lines are **illustrative expressions inside a running JVM**, not a standalone Java program. The first two read Java system properties; the last observes estimated max runtime heap memory. Do not compare `maxMemory()` against `-Xmx` as an exact byte equality check across all JVMs, as runtime/heap alignment can cause observed values to differ slightly.

Surefire reports usually live in **target/surefire-reports/**. If a forked VM fails to start or is killed, useful dumps/logs may appear depending on plugin version and failure mode.

**Security:** `-X` debug logs, process command lines, and `-Dpassword=...` arguments can expose sensitive data. Never place real secrets into the POM, `.mvn/jvm.config`, `.mvn/maven.config`, or command lines when an appropriate secret manager or environment mechanism exists.

## 14. Common Troubleshooting: Fixing the Right Process

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Maven process OOMs before or during plugin goals, tests have not forked | **Maven JVM** heap | **MAVEN_OPTS**, `.mvn/jvm.config`, JDK/container memory |
| Surefire reports forked VM killed or OOM | **Forked test JVM** heap/flags | Surefire **argLine**, **forkCount**, **reuseForks**, runner RAM |
| `mvn -X test` generates huge logs | Maven debug option **-X** | Remove `-X`; enable only when diagnosing |
| Putting `-Xmx` after `mvn` causes an option error | Placed JVM startup option on **Maven CLI** | Move to `MAVEN_OPTS`/`jvm.config` or Surefire `argLine` as appropriate |
| Tests do not receive `demo.fork` | **argLine** not applied or tests not forked | Check `forkCount`, effective plugin config, and logs |
| Tests read a different property than POM `systemPropertyVariables` | Same-key CLI **-D** promoted by Surefire | Check user properties, promotion setting, and override order |
| Unit tests pass yet integration tests OOM | Failsafe has separate config | Check Failsafe fork/`argLine` |
| `.mvn/maven.config` reports argument error | Put JVM flag in Maven CLI file or syntax mismatched Maven version | Move JVM flag to `jvm.config`; one argument per line in Maven 3.9+ |
| Maven 3 fails to start at `#` in `jvm.config` | Comments not supported in Maven 3 | Remove comment lines or upgrade/configure per docs |
| Actual heap differs from expected value | Overlap between `MAVEN_OPTS` and `jvm.config`, or container limit | Check Maven version, launcher, effective JVM args |
| Added `-DskipTests` yet tests still compile | Skipping execution does not skip compilation by default | Check `maven.test.skip` when skipping compilation too (not a QA pass) |
| `-T` overloads CI | Reactor parallelism multiplied by test forks | Check `-T`, `forkCount`, and module count together |
| Coverage suddenly disappears | Static `argLine` overwrote agent options | Check JaCoCo late property evaluation |
| Local build passes, CI fails on different JDK | Maven Java, test JVM executable, or startup args differ | Compare `mvn -version`, CI image, Surefire `jvm`, and logs |

A useful question when hitting OOM is: **"Which Java process ran out of memory?"** Without knowing the failing process's PID/stack trace, blindly raising `MAVEN_OPTS` or `argLine` can mask symptoms without fixing the root cause.

## 15. Decision Flow for Placing Options

1. If the option controls **how Maven runs the build** (e.g., profiles, reactor, debug, offline), choose **Maven CLI**, `.mvn/maven.config`, or `MAVEN_ARGS` as appropriate.
2. If the option controls the **JVM running Maven** (especially heap), choose **MAVEN_OPTS** or `.mvn/jvm.config`.
3. If the option is a **JVM startup flag for forked tests**, choose **Surefire/Failsafe `argLine`**, do not rely on `MAVEN_OPTS`.
4. If the option is a **value tests read via `System.getProperty`**, choose **systemPropertyVariables** or an intentional user property mechanism, understanding precedence.
5. If tests do not fork (`forkCount=0`), recognize tests run inside the **Maven JVM** and `argLine` does not launch a new VM.
6. If coverage/debug/instrumentation plugins attach a Java agent, check how **argLine** merges with agent options.
7. When configuring across multiple sources, verify Maven/Surefire versions, effective POM, active profiles, environment, and **logs of the right JVM**.
8. Test building on a clean runner with CPU/RAM limits matching production CI; never treat "works on my laptop" as sufficient proof.
9. Never commit secrets or print full command lines containing passwords into logs.
10. Document in the project README **which option belongs to which layer** so teammates do not confuse `-X`, `-Xmx`, Maven `-D`, and Java `-D`.

## 16. Exercises Distinguishing the Three Option Types

**Scenario A:** A multi-module build OOMs while Maven builds the effective model, before any unit tests run.

Answer: focus on the **Maven process/JVM** (`MAVEN_OPTS`, `.mvn/jvm.config`), reactor size, plugin workload, and runner limits. Changing Surefire `argLine` may have zero effect.

**Scenario B:** `mvn test` completes compilation, then Surefire reports the forked JVM hit `OutOfMemoryError`.

Answer: inspect **forkCount**, **argLine -Xmx...**, and number of JVM forks; evaluate total RAM across the Maven process plus all forks.

**Scenario C:** You want to enable Maven debug logs to see which profiles are active.

Answer: **`mvn -X test`** or the appropriate Help Plugin goal. **-Xmx** is a heap limit and does not enable Maven debug logging.

**Scenario D:** You want a JUnit test to read `System.getProperty("demo.mode")` as `ci` without touching startup flags.

Answer: configure `<systemPropertyVariables><demo.mode>ci</demo.mode></systemPropertyVariables>` in Surefire/Failsafe, or intentionally pass a Maven user property if the plugin promotes it. Check key collisions and precedence.

**Scenario E:** CI sets `MAVEN_OPTS=-Xmx2g`, yet the test fork still has around `512m` heap.

Answer: completely expected when Surefire **argLine** sets **-Xmx512m** and **forkCount>0**. They are two separate JVMs.

**Scenario F:** A project puts `-B` inside `.mvn/jvm.config` and the Maven JVM refuses to start.

Answer: **-B** belongs to the **Maven CLI**; move it to `.mvn/maven.config` or run `mvn -B ...`.

**Scenario G:** A JaCoCo Java agent disappears from the test fork after adding `<argLine>-Xmx512m</argLine>`.

Answer: check how JaCoCo prepares `argLine` and use late evaluation `@{argLine}` or the plugin-supported mechanism instead of a static overwrite.

## References

- [Apache Maven — Configuring Apache Maven (MAVEN_OPTS, MAVEN_ARGS, jvm.config, maven.config)](https://maven.apache.org/configure)
- [Apache Maven — Command Line Options](https://maven.apache.org/ref/current/maven-embedder/cli.html)
- [Maven Surefire Plugin — Fork Options and Parallel Test Execution](https://maven.apache.org/surefire/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html)
- [Maven Surefire Plugin — Using System Properties](https://maven.apache.org/surefire/maven-surefire-plugin/examples/system-properties.html)
- [Maven Surefire Plugin — surefire:test goal parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Maven Surefire Plugin — Java agents and argLine](https://maven.apache.org/surefire/maven-surefire-plugin/faq.html)
