# Passing System Properties, Environment Variables, and Test JVM Arguments in Maven

## 1. Why distinguish these three configuration channels?

In Java unit testing, tests may need to know the run mode, a mock service address, an environment name, an encoding setting, or a heap limit. These values do not flow through a single channel. The three questions below have three different solutions:

- Test calls `System.getProperty("lab.mode")`: pass a **Java system property**.
- Test calls `System.getenv("LAB_STAGE")`: pass an **OS environment variable**.
- Test needs `-Xmx256m`, `--add-opens`, or `-javaagent`: pass **JVM startup arguments**.

With **Maven Surefire Plugin**, the three corresponding parameters are `systemPropertyVariables`, `environmentVariables`, and `argLine`. **Maven Failsafe Plugin** has similar parameters for integration tests, though configuration placed only on Surefire does not automatically apply to Failsafe.

The most common misconception: Maven runs in **one JVM**, while Surefire can **fork a new JVM to run tests**. A value given to the Maven process does not necessarily become an environment variable or startup argument of the JVM running JUnit.

This lesson covers:

1. Distinguishing Maven properties, system properties, environment variables, and VM options.
2. Understanding Maven CLI `-D` when Surefire promotes user properties to the test process.
3. Using `systemPropertyVariables` and `systemPropertiesFile`, and understanding precedence order.
4. Passing environment variables from terminal/CI or declaring `environmentVariables` for the fork.
5. Using `argLine` for heap size, module flags, agents, and startup properties.
6. Understanding `forkCount`, `reuseForks`, `MAVEN_OPTS`, and JaCoCo late evaluation.
7. Running a **Java 17 + JUnit 5** project with a complete POM, test assertions, and stdout verification.
8. Diagnosing CI/IDE environment mismatches, test fork crashes, duplicate keys, or secrets leaked into logs.

## 2. Configuration flow diagram

~~~text
Shell / CI environment
   |
   +-- LAB_STAGE=from-shell                       [OS env]
   |
   v
Maven process (JVM A)
   +-- pom.xml properties                        [Maven model]
   +-- CLI: mvn -Dlab.mode=ci test                [Maven user property]
   +-- MAVEN_OPTS                                 [Maven JVM options]
   |
   +-- Maven Surefire Plugin
          +-- systemPropertyVariables            [Java system props]
          +-- systemPropertiesFile                 [Java system props]
          +-- environmentVariables                [Fork OS env]
          +-- argLine                             [Startup args]
          |
          v
      Forked test JVM (JVM B), forkCount > 0
          +-- System.getProperty("lab.mode")
          +-- System.getenv("LAB_STAGE")
          +-- -Xmx, --add-opens, -javaagent
          +-- JUnit tests
~~~

Build/test configuration can span multiple layers:

| Source | Example | Where does it arrive? |
| --- | --- | --- |
| Maven project property | `<properties><lab.mode>local</lab.mode>` | Maven model and interpolation; does not automatically become a Java property |
| Maven session user property | `mvn -Dlab.mode=ci test` | Maven, and can be promoted by Surefire to the test provider/JVM |
| Surefire `systemPropertyVariables` | `<lab.mode>local</lab.mode>` | `System.getProperty("lab.mode")` |
| OS environment | `LAB_STAGE=ci` | `System.getenv("LAB_STAGE")` if inherited by the process |
| Surefire `environmentVariables` | `<LAB_STAGE>injected</LAB_STAGE>` | Forked test process environment |
| Surefire `argLine` | `-Xmx256m -Dlab.jvm.marker=fork` | Fork's JVM command line |

**There is no automatic conversion from system property to environment variable.** These two calls can return completely different values:

~~~java
String p = System.getProperty("LAB_STAGE");
String e = System.getenv("LAB_STAGE");
~~~

Calling `System.setProperty("LAB_STAGE", "x")` does not modify `System.getenv("LAB_STAGE")` either. Tests must call the API matching the channel used.

## 3. Where does Surefire run in the Maven lifecycle?

For a standard `jar` project:

~~~text
validate
  |
process-resources
  |
compile                  compiler:compile
  |
process-test-resources
  |
test-compile             compiler:testCompile
  |
test                     surefire:test
  |                       |
  |                       +-- discover JUnit classes
  |                       +-- build test classpath
  |                       +-- start forked JVM if configured
  |                       +-- run tests and generate reports
package
  |
verify
~~~

`mvn test` runs the default lifecycle up to the `test` phase, which usually executes `surefire:test`. `mvn clean verify` also packages and runs through `verify`. By contrast, invoking the goal directly:

~~~bash
mvn org.apache.maven.plugins:maven-surefire-plugin:3.5.4:test
~~~

does not force Maven to run all earlier compile/resource phases from scratch. When a project has not been compiled yet, prefer `mvn test` or `mvn clean verify`.

Classes named `TestConfig.java`, `ConfigTest.java`, or `ConfigTests.java` are normally discovered by Surefire by convention; `PaymentIT.java` is typically for Failsafe if configured. This lab uses `ConfigPrinterTest.java` to avoid confusion with integration tests.

## 4. Java system properties via systemPropertyVariables

Here is a POM fragment:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
            <configuration>
                <systemPropertyVariables>
                    <lab.mode>local</lab.mode>
                    <feature.demo.enabled>true</feature.demo.enabled>
                    <service.mock.url>http://127.0.0.1:18080</service.mock.url>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

When Surefire runs tests with this configuration, Java can read:

~~~java
String mode = System.getProperty("lab.mode");
boolean enabled = Boolean.parseBoolean(
        System.getProperty("feature.demo.enabled", "false"));
String url = System.getProperty("service.mock.url");
~~~

Keys and values in `systemPropertyVariables` form a map Surefire passes to the test provider/JVM. Do not confuse it with:

~~~xml
<properties>
    <lab.mode>local</lab.mode>
</properties>
~~~

The `<properties>` section above defines a **Maven model property** for plugin interpolation. It **does not guarantee** that `System.getProperty("lab.mode")` in an arbitrary Java process equals `local`.

If you want to source the value from a Maven property, wire it explicitly:

~~~xml
<properties>
    <lab.default.mode>local</lab.default.mode>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
            <configuration>
                <systemPropertyVariables>
                    <lab.mode>${lab.default.mode}</lab.mode>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

In this example, Maven interpolates `${lab.default.mode}` into the value for the plugin. Surefire documentation also notes that expressions resolving to non-`String` objects (such as certain `File` expressions) may be passed literally rather than converted into string paths as expected. For important paths, verify the actual value inside a test.

### 4.1. systemPropertiesFile

When many keys need to be loaded from a file, Surefire supports `systemPropertiesFile`:

~~~xml
<configuration>
    <systemPropertiesFile>
        ${project.basedir}/src/test/config/test-system.properties
    </systemPropertiesFile>
</configuration>
~~~

The referenced file must exist, for example:

~~~properties
lab.mode=from-file
feature.demo.enabled=true
service.mock.url=http://127.0.0.1:18080
~~~

This is an **optional fragment**, not part of the main lab POM below. This file provides Java system properties; it **does not create environment variables**. Do not store real secrets in properties files committed to Git or bundled into build artifacts.

### 4.2. Legacy systemProperties is deprecated

The older approach:

~~~xml
<systemProperties>
    <property>
        <name>lab.mode</name>
        <value>local</value>
    </property>
</systemProperties>
~~~

is marked **deprecated** by Surefire. For new POMs, use `systemPropertyVariables` or `systemPropertiesFile` when appropriate.

## 5. Maven CLI -D and precedence order

The command:

~~~bash
mvn -B -ntp test -Dlab.mode=ci
~~~

sets the **Maven session user property** `lab.mode=ci`. In Surefire **3.5.4**, `promoteUserPropertiesToSystemProperties` defaults to **true**; it converts user properties — commonly supplied via Maven CLI `-D` — into effective system properties for the test provider. If the same key also exists in `systemPropertyVariables`, the CLI value takes higher precedence.

Example in Surefire 3.5.4 with multiple sources defining `lab.mode`:

| Source | Value |
| --- | --- |
| `argLine` containing `-Dlab.mode=from-argline` | `from-argline` |
| `systemPropertiesFile` | `from-file` |
| `systemPropertyVariables` | `local` |
| Maven CLI `-Dlab.mode=ci` | `ci` |

With promotion enabled, the **typical effective value is `ci`**.

The merging order for effective system properties documented by Surefire 3.5.4 from lowest to highest precedence is:

1. `-D` in the forked JVM's `argLine`.
2. Legacy `systemProperties`.
3. `systemPropertiesFile`.
4. `systemPropertyVariables`.
5. Maven session user properties when `promoteUserPropertiesToSystemProperties=true`.

Later sources can override identical keys from earlier sources. However, **properties locked by the JVM at startup** (such as `file.encoding`, `java.library.path`, and certain internal flags) require separate care; changing them later in the provider may not alter corresponding runtime behavior.

### 5.1. Disabling promotion

You can configure:

~~~xml
<promoteUserPropertiesToSystemProperties>false</promoteUserPropertiesToSystemProperties>
~~~

This setting has been available since Surefire 3.4.0. When disabled, Maven CLI `-Dlab.mode=ci` is not automatically promoted via that mechanism; `lab.mode` defined in `systemPropertyVariables` remains `local`. However, this **does not mean all user properties vanish from every Maven mechanism**: plugin parameters, interpolation, and other settings can still read CLI properties.

**Do not generalize Surefire 3.5.4 behavior to older plugin versions.** Pin the version, check the matching plugin goal documentation, and test at runtime.

### 5.2. Maven -D vs. Java -D

Compare:

~~~bash
mvn -Dlab.mode=ci test
java -Dlab.mode=ci -cp target/classes dev.example.config.ConfigPrinter
~~~

The first command supplies a Maven user property, which Surefire may promote to the test JVM. The second supplies a **Java system property directly at startup of the Java application**. Both use `-Dname=value` syntax, yet **the receiving processes differ**.

Do not use Maven `-Dfile.encoding=UTF-8` expecting identical behavior to `java -Dfile.encoding=UTF-8` inside a test fork. Certain startup properties must be placed on the JVM command line via `argLine`.

## 6. Environment variables from shell and CI

An OS environment variable is inherited by child processes from the parent environment unless removed or overridden. Java reads it with:

~~~java
String stage = System.getenv("LAB_STAGE");
~~~

On Linux/macOS:

~~~bash
LAB_STAGE=from-shell mvn -B -ntp test
~~~

Or set in the environment for the whole shell session:

~~~bash
export LAB_STAGE=from-shell
mvn -B -ntp test
~~~

On Windows PowerShell:

~~~powershell
$env:LAB_STAGE = 'from-shell'
mvn -B -ntp test
Remove-Item Env:LAB_STAGE
~~~

On Windows Command Prompt:

~~~bat
set LAB_STAGE=from-shell
mvn -B -ntp test
~~~

This acts on the **OS environment**; it does not create a Java system property. `System.getProperty("LAB_STAGE")` may still return `null`.

### 6.1. Surefire's environmentVariables

Surefire can add or override variables on the **forked test JVM**:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <environmentVariables>
            <LAB_STAGE>injected-stage</LAB_STAGE>
            <LAB_FEATURE_FLAG>enabled</LAB_FEATURE_FLAG>
        </environmentVariables>
    </configuration>
</plugin>
~~~

If the Maven process inherits `LAB_STAGE=from-shell` while this POM defines `LAB_STAGE=injected-stage`, the forked test JVM typically sees **`injected-stage`** via `System.getenv` because the plugin entry overrides the matching key.

This **does not alter** environment variables in the terminal, the Maven parent process, or any other Java application process. It is purely the environment supplied to the child fork when Surefire launches it.

### 6.2. excludedEnvironmentVariables

You can selectively strip certain variables from the fork:

~~~xml
<configuration>
    <excludedEnvironmentVariables>
        UNWANTED_VARIABLE,UNSAFE_SAMPLE_FLAG
    </excludedEnvironmentVariables>
</configuration>
~~~

Or via Maven user property:

~~~bash
mvn -B -ntp test -Dsurefire.excludedEnvironmentVariables=UNWANTED_VARIABLE,UNSAFE_SAMPLE_FLAG
~~~

Key names are matched literally by Surefire, with **case sensitivity**. Do not strip essential variables like `PATH` or `JAVA_HOME` without understanding the impact on tests and child processes.

`excludedEnvironmentVariables` only restricts the test process environment; it **does not remove secrets from CI logs, the Maven process, or servers**.

### 6.3. env.* in Maven POM

Maven supports interpolation from the environment, such as `${env.HOME}` or `${env.CI}`, wherever the POM supports interpolation. For example:

~~~xml
<systemPropertyVariables>
    <lab.ci.flag>${env.CI}</lab.ci.flag>
</systemPropertyVariables>
~~~

If `CI` is defined, its value can be pulled from the OS environment and passed as the Java system property `lab.ci.flag` to tests. **Interpolation is not an environment mutation.** For undefined variables, verify actual values rather than assuming a desired default.

## 7. argLine: JVM startup arguments for the fork

`argLine` passes flags **when Surefire starts a new test JVM**:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <argLine>-Xms64m -Xmx256m -Dlab.jvm.marker=fork-start</argLine>
    </configuration>
</plugin>
~~~

Common options:

| Flag | Meaning |
| --- | --- |
| `-Xms64m` | Initial heap size |
| `-Xmx256m` | Maximum heap size |
| `-Dlab.jvm.marker=fork-start` | System property set when the test JVM starts |
| `-Dfile.encoding=UTF-8` | Startup property affecting encoding per JDK/platform |
| `--add-opens java.base/java.lang=ALL-UNNAMED` | Opens a package for reflection when genuinely required |
| `-javaagent:/path/to/agent.jar` | Loads an instrumentation/coverage agent |
| `-XX:+HeapDumpOnOutOfMemoryError` | Captures heap data on JVM OOM |

`argLine` is **not** `program arguments` passed to an application's `main(String[] args)`. JUnit is launched by the test provider and does not receive `String[] args` like a standard Java `main`.

### 7.1. forkCount=0 changes everything

Surefire has:

~~~xml
<forkCount>1</forkCount>
<reuseForks>true</reuseForks>
~~~

`forkCount=1` allows one forked test JVM process at a time; `reuseForks=true` reuses that fork across multiple test classes. With `forkCount=0`, tests execute inside Maven's own JVM (no new forked JVM per that mode). In that case, `argLine` **cannot alter startup flags of the already-running Maven JVM**, and `environmentVariables` has no new child process environment to configure.

Therefore, if a lab requires the test JVM to receive `-Xmx256m` or Surefire-injected `LAB_STAGE`, **use `forkCount > 0`**.

### 7.2. reuseForks and state leaks

If test A calls:

~~~java
System.setProperty("lab.mode", "changed-by-test");
~~~

without restoring it, test B in the same fork when `reuseForks=true` can read that modified value, introducing order dependence. Avoid global mutable state, or restore values via `try/finally` or a test extension. `System.setProperty` **does not modify** `System.getenv`.

When multiple forks run concurrently, `${surefire.forkNumber}` can be substituted by Surefire in parameters like `argLine`, `environmentVariables`, or system properties, in supported versions. The fork number **is not a unique ID per test method**, because many tests can share the same fork.

## 8. MAVEN_OPTS is not Surefire argLine

If a terminal sets:

~~~bash
export MAVEN_OPTS="-Xmx1g"
mvn -B -ntp test
~~~

`MAVEN_OPTS` typically configures the **JVM running Maven**, without guaranteeing `-Xmx1g` for the test fork. To control the test fork's heap, configure `-Xmx...` in Surefire `argLine` and verify the test JVM's input arguments.

Global variables like `JAVA_TOOL_OPTIONS` or `JDK_JAVA_OPTIONS` may be read by the Java launcher/JVM across **multiple Java processes** in the environment — including both Maven and forks — depending on Java version and launch method. They are poorly suited when you only want to tune options for **one** test suite. Cross-process effects are hard to debug, especially if an agent or debugger is enabled unintentionally.

If Maven uses Toolchains or Surefire configures a separate Java executable, the test fork's actual JDK may also differ from `java` in your terminal. Check `mvn -version` and fork/toolchain settings before concluding whether an `--add-opens`, `-XX`, or module option is compatible.

## 9. Complete Java 17 + JUnit 5 hands-on lab

The lab has three **distinct value sources** inside the same test:

- Java system property `lab.mode=local` from `systemPropertyVariables`.
- OS environment variable `LAB_STAGE=injected-stage` from `environmentVariables`.
- JVM marker `lab.jvm.marker=fork-start` and `-Xmx256m` from `argLine`.

Afterward, we run Maven CLI `-Dlab.mode=ci` to demonstrate promotion/precedence, and run Java `main` directly to show Surefire settings do not apply to processes outside Maven.

### 9.1. Prerequisites and structure

Requirements: **JDK 17+**, **Maven 3.9.x**, and access to Maven Central or an appropriate mirror for the first plugin/dependency download. No database, Docker, Spring Boot, or external services needed.

~~~text
test-jvm-config-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/example/config/ConfigPrinter.java
    └── test/
        └── java/dev/example/config/ConfigPrinterTest.java
~~~

### 9.2. Complete POM

Create `test-jvm-config-lab/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>test-jvm-config-lab</artifactId>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <promoteUserPropertiesToSystemProperties>true</promoteUserPropertiesToSystemProperties>

                    <systemPropertyVariables>
                        <lab.mode>local</lab.mode>
                    </systemPropertyVariables>

                    <environmentVariables>
                        <LAB_STAGE>injected-stage</LAB_STAGE>
                    </environmentVariables>

                    <argLine>-Xmx256m -Dlab.jvm.marker=fork-start</argLine>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Why this configuration is reliable:

- `forkCount=1` ensures a fresh test JVM fork is created.
- `promoteUserPropertiesToSystemProperties=true` is stated explicitly for Surefire 3.5.4 rather than relying on defaults from other projects.
- `lab.mode` lives under `systemPropertyVariables`, while `lab.jvm.marker` lives in `argLine`; they intentionally originate from different sources.
- `LAB_STAGE` in `environmentVariables` controls only the fork's environment and **does not alter the terminal environment**.
- The POM has no JaCoCo or `systemPropertiesFile` causing unexpected overrides.
- Surefire 3.5.4 and JUnit Jupiter 5.11.4 match the lab's JDK 17 target.
- Compiler and JAR plugin versions are pinned to reduce differences between developer machines and CI.

### 9.3. Java main class

Create `src/main/java/dev/example/config/ConfigPrinter.java`:

~~~java
package dev.example.config;

public final class ConfigPrinter {
    private ConfigPrinter() {
    }

    public static String snapshot() {
        String mode = System.getProperty("lab.mode", "<unset>");
        String stage = System.getenv()
                .getOrDefault("LAB_STAGE", "<unset>");
        String marker = System.getProperty(
                "lab.jvm.marker", "<unset>");

        return "mode=" + mode
                + "|env=" + stage
                + "|jvm=" + marker;
    }

    public static void main(String[] args) {
        System.out.println("CONFIG: " + snapshot());
    }
}
~~~

This Java 17 class has no dependencies outside the JDK. `System.getProperty` reads Java system properties, and `System.getenv` reads the OS environment; neither reads `pom.xml` directly.

### 9.4. Unit test using JUnit 5

Create `src/test/java/dev/example/config/ConfigPrinterTest.java`:

~~~java
package dev.example.config;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.lang.management.ManagementFactory;
import org.junit.jupiter.api.Test;

class ConfigPrinterTest {

    @Test
    void receivesAllThreeConfigurationChannels() {
        String expectedMode = System.getProperty(
                "lab.expected.mode", "local");
        String expectedStage = System.getProperty(
                "lab.expected.stage", "injected-stage");

        assertEquals(expectedMode,
                System.getProperty("lab.mode"));
        assertEquals(expectedStage,
                System.getenv("LAB_STAGE"));
        assertEquals("fork-start",
                System.getProperty("lab.jvm.marker"));

        assertTrue(
                ManagementFactory.getRuntimeMXBean()
                        .getInputArguments()
                        .contains("-Xmx256m"),
                "Forked JVM should have -Xmx256m");

        System.out.println(
                "TEST CONFIG OK: " + ConfigPrinter.snapshot());
    }
}
~~~

This test verifies all three APIs/sources and uses `ManagementFactory` to confirm the **JVM running the test** actually received `-Xmx256m`. The properties `lab.expected.mode` and `lab.expected.stage` exist solely to adjust expected values during experiments, not as default POM sources.

### 9.5. Default run and results

From `test-jvm-config-lab`:

~~~bash
java -version
mvn -version
mvn -B -ntp clean test
~~~

If successful, Maven/Surefire reports the equivalent of:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

These are key markers in the log, not the complete stdout. The **string printed by the JUnit test itself** is:

~~~text
TEST CONFIG OK: mode=local|env=injected-stage|jvm=fork-start
~~~

Surefire may show test output lines in the console with log prefixes or capture them under `target/surefire-reports` depending on redirect/capture settings. The test assertions themselves are the critical proof that system properties, environment variables, and JVM args reached the fork.

### 9.6. Overriding with CLI -D

Run:

~~~bash
mvn -B -ntp test -Dlab.mode=ci -Dlab.expected.mode=ci
~~~

`lab.mode=ci` from Maven CLI is promoted into the test's effective system properties because Surefire has `promoteUserPropertiesToSystemProperties` enabled. This property takes precedence over `lab.mode=local` from `systemPropertyVariables`. The test still passes because the expected mode is also updated to `ci`.

**String printed by the test:**

~~~text
TEST CONFIG OK: mode=ci|env=injected-stage|jvm=fork-start
~~~

If you pass only `-Dlab.mode=ci` without `-Dlab.expected.mode=ci`, the JUnit assertion expecting `local` intentionally fails. That demonstrates the value was overridden, **not a Surefire misconfiguration**.

### 9.7. Disabling promotion for comparison

Try changing the POM to:

~~~xml
<promoteUserPropertiesToSystemProperties>false</promoteUserPropertiesToSystemProperties>
~~~

Then run `mvn test -Dlab.mode=ci`. Because that key is no longer auto-promoted, the `lab.mode` seen by the test reverts to `local` from `systemPropertyVariables`, assuming no other override source. Changing `lab.mode` alone does not disable all Maven properties, as Maven still uses other interpolation/plugin config mechanisms. Restore `true` when finished.

### 9.8. Running Java main standalone for comparison

Once Maven compiles the project, run the Java CLI directly. Linux/macOS:

~~~bash
LAB_STAGE=manual-stage java -Dlab.mode=manual \
  -Dlab.jvm.marker=manual-jvm \
  -cp target/classes dev.example.config.ConfigPrinter
~~~

PowerShell:

~~~powershell
$env:LAB_STAGE = 'manual-stage'
java -Dlab.mode=manual -Dlab.jvm.marker=manual-jvm -cp target/classes dev.example.config.ConfigPrinter
Remove-Item Env:LAB_STAGE
~~~

**Exact stdout from Main.java:**

~~~text
CONFIG: mode=manual|env=manual-stage|jvm=manual-jvm
~~~

These values come from the Java CLI and shell, **not from Surefire POM config applied to an external Java process**. If you run `main` without setting env/JVM properties, stdout depends on the host machine's actual environment, so there is no universal default output string.

### 9.9. Verifying environment inheritance

In the lab, the Surefire POM always sets `LAB_STAGE=injected-stage` for the test fork. If you want to test **inheriting a value from the shell**, temporarily remove `<LAB_STAGE>injected-stage</LAB_STAGE>` from Surefire `environmentVariables`, then run:

Bash:

~~~bash
LAB_STAGE=from-shell mvn -B -ntp test \
  -Dlab.expected.stage=from-shell
~~~

PowerShell:

~~~powershell
$env:LAB_STAGE = 'from-shell'
mvn -B -ntp test -Dlab.expected.stage=from-shell
Remove-Item Env:LAB_STAGE
~~~

`lab.expected.stage` supplies the expected value for the test. When the fork inherits the shell variable normally, the test passes; revert the POM afterward. Never perform this experiment with a variable containing real credentials.

## 10. JaCoCo: do not drop the Java agent when editing argLine

A project running coverage typically uses `jacoco:prepare-agent` to prepare `-javaagent:...` in a Maven property, usually named `argLine` for standard Java projects. If Surefire declares:

~~~xml
<argLine>-Xmx256m</argLine>
~~~

without preserving the agent option, tests still pass yet JaCoCo may collect no coverage. Surefire supports **late property evaluation**:

~~~text
@{argLine}
~~~

Example POM fragment for projects **using JaCoCo**:

~~~xml
<properties>
    <argLine></argLine>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <version>0.8.13</version>
            <executions>
                <execution>
                    <goals>
                        <goal>prepare-agent</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.4</version>
            <configuration>
                <argLine>
                    @{argLine} -Xmx256m -Dlab.jvm.marker=fork-start
                </argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`@{argLine}` is evaluated by Surefire **when the goal executes**, allowing it to receive the `argLine` value updated earlier by plugins like JaCoCo. By contrast, `${argLine}` is standard Maven model interpolation, which can be resolved before JaCoCo updates the property. That is a critical distinction between the two syntaxes.

An empty `<argLine></argLine>` property prevents an unresolved literal placeholder in some situations/versions. However, it **does not enable JaCoCo by itself**. To generate coverage reports, verify that the agent loads and configure `jacoco:report` and `jacoco:check` as needed. Avoid duplicating agents or overwriting `argLine` from a parent/config without testing.

This fragment illustrates JaCoCo integration; **do not add it to the basic lab if coverage is not part of the goal**.

## 11. Failsafe for integration tests: similar yet an independent plugin

Surefire typically runs unit tests in `test`. Failsafe is typically configured with `failsafe:integration-test` and `failsafe:verify` in their respective phases. Failsafe provides the same family of parameters:

- `systemPropertyVariables`, `systemPropertiesFile`
- `environmentVariables`, `excludedEnvironmentVariables`
- `argLine`
- `forkCount` and `reuseForks`
- `promoteUserPropertiesToSystemProperties` in supported versions

**Do not assume** Surefire's `<configuration>` automatically carries over to Failsafe. If integration tests have their own needs, configure the Failsafe plugin:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <systemPropertyVariables>
            <lab.mode>integration</lab.mode>
        </systemPropertyVariables>
        <environmentVariables>
            <LAB_STAGE>integration-stage</LAB_STAGE>
        </environmentVariables>
        <argLine>-Xmx256m -Dlab.jvm.marker=integration-fork</argLine>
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

This is an **additional POM fragment**, not part of the single-unit-test example in Section 9. With an integration test class matching `*IT.java`, proper lifecycle bindings, and suitable test resources, run:

~~~bash
mvn -B -ntp verify
~~~

Do not run `mvn integration-test` alone and conclude the build performed full verification and cleanup. `verify` is the essential phase where Failsafe evaluates results and completes post-integration-test steps.

With JaCoCo and Failsafe, verify that the integration test fork JVM also retains agent options. A working JaCoCo/Surefire setup does not automatically cover Failsafe.

## 12. CI/CD: passing variables in the right place and protecting sensitive information

A CI job can provide config through the job environment, secret managers, CLI arguments, or POM. Example GitHub Actions steps fragment:

~~~yaml
steps:
  - uses: actions/checkout@v4

  - uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: '17'

  - name: Run unit tests
    run: ./mvnw -B -ntp test -Dlab.mode=ci -Dlab.expected.mode=ci
~~~

This is a **steps fragment**, not a complete workflow. It assumes the repository includes Maven Wrapper. Standalone use requires `on`, `jobs`, `runs-on`, and appropriate permissions; without a wrapper, use a standardized `mvn` binary on the runner.

A job may declare:

~~~yaml
env:
  LAB_STAGE: ci-stage
~~~

Yet in the **lab POM**, Surefire defines `<LAB_STAGE>injected-stage</LAB_STAGE>`, so the test fork sees `injected-stage` even when the job environment is `ci-stage`. To pass the job's value, remove the overriding key or configure explicit forwarding.

### 12.1. Secrets: do not print all properties or environment variables

Passing a password via CLI:

~~~bash
mvn test -Dservice.password=EXAMPLE_ONLY
~~~

can expose the value via shell history, process command lines, Maven `-X` logs, test reports, caches, or CI artifacts. This line only **illustrates the risk**; never supply real secrets casually this way.

For tests that genuinely need credentials:

- Use the CI secret manager with least-privilege scope, exposing variables only to the step/job that needs them.
- Avoid committing real secrets into POMs, `systemPropertiesFile`, or source fixtures.
- Never log all of `System.getProperties()` or `System.getenv()`.
- Never capture and publish unredacted Maven debug output.
- Never include sensitive values in JUnit assertion failure messages.
- If a credential leaks into logs/artifacts, treat it as a secrets incident per procedure and rotate it when needed.

### 12.2. Keeping tests reproducible

If a test relies on a shell environment on a laptop while CI lacks that variable, builds may fail only in CI. Design principles:

- **A safe, non-sensitive default** for unit tests.
- **Fail fast with a clear message** when a required value is missing, never falling back to production.
- Place integration tests using real services under Failsafe with dedicated profiles and credentials.
- Record Maven/JDK/plugin versions, active profiles, fork options, and non-sensitive keys needed to reproduce runs.

## 13. Troubleshooting: investigate at the right layer

### 13.1. System.getProperty returns null

Check:
1. Is the key declared in `systemPropertyVariables` of the plugin **actually running the test**?
2. Did you confuse Maven `<properties>` with a Java system property?
3. Is the test running via Maven Surefire or the IDE?
4. Does the key casing match exactly?
5. Is another property from CLI, file, or parent overriding it?
6. Is `promoteUserPropertiesToSystemProperties` enabled for your Surefire version?
7. Did Maven interpolate the POM expression into the expected String?

Run:

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
mvn -B -ntp test
~~~

Locate `maven-surefire-plugin` and its effective execution/config in the effective POM. **The effective POM shows the model**, not final proof of what the forked JVM received; confirm with test assertions.

### 13.2. System.getenv returns null

Check:

- Was the variable set **before the Maven process started**?
- Is it in the right shell/CI step/container environment?
- Did Surefire `environmentVariables` override it or `excludedEnvironmentVariables` strip it?
- Is `forkCount=0` causing a misunderstanding of the process context?
- Is the IDE using a different process environment?
- Do key names or casing differ between Windows and Linux?

Bash check for a non-sensitive sample variable:

~~~bash
printf 'LAB_STAGE=%s\n' "$LAB_STAGE"
~~~

PowerShell:

~~~powershell
Write-Output "LAB_STAGE=$env:LAB_STAGE"
~~~

Do not run `env` to dump all variables into CI logs when secrets are present.

### 13.3. JVM option has no effect

Possibilities:

- Tests ran via Failsafe while `argLine` only configured Surefire.
- `forkCount=0`, so no new fork was created.
- JaCoCo or a parent config replaced `argLine`.
- The forked JDK differs from the JDK you checked.
- An older option is no longer valid on Java 17.
- Spaces or quotes in values broke the command line.
- Container memory is insufficient for the requested `-Xmx`.

Inspect `argLine`/fork command logs at an appropriate level; for safe keys, check `ManagementFactory.getRuntimeMXBean().getInputArguments()` in a test. Maven `-X` aids debugging, but redact sensitive details before sharing.

### 13.4. IDE fails while mvn test passes

IDEs can use their own JUnit runner **without going through Surefire**. An IDE Run Configuration typically has separate fields for **VM options**, **Environment variables**, and **Program arguments**. Thus, Surefire POM config is not automatically transferred to the IDE test process.

Confirm `mvn test` passes, then mirror the configuration in the IDE or configure the IDE to delegate test execution to Maven. Do not alter the production POM solely to work around an IDE launch setup when the Maven pipeline is already right.

### 13.5. Fork dies before JUnit runs

Messages like `The forked VM terminated without properly saying goodbye` can stem from an invalid JVM option, out-of-memory error, `System.exit`, missing fork permissions, an incompatible agent, or a native process error. It **does not prove** `systemPropertyVariables` is wrong.

Check the Java version, `argLine`, fork process exit code, report directory, and debug logs. Do not add `--add-opens` or change `-Xmx` blindly before knowing the error.

### 13.6. Tests become flaky when running multiple classes together

If tests mutate `System.setProperty` or static mutable state inside a single fork, execution order can change outcomes. `reuseForks=true` does not reset JVM state between classes. Use cleanup, isolated processes, or refactor code to accept configuration via dependency injection. Do not rely on default test order.

## 14. Common scenarios and the right choice

| Need | Which mechanism to choose? |
| --- | --- |
| Unit test needs string `lab.mode` | `systemPropertyVariables` or Maven `-D` with controlled promotion |
| Test needs `LAB_STAGE` | Shell/CI environment or `environmentVariables` |
| Test needs `-Xmx512m` | `argLine` on Surefire/Failsafe fork |
| Test needs `-Dfile.encoding=UTF-8` from JVM start | `argLine`, verified on the actual JDK |
| Test needs many properties from a file | `systemPropertiesFile` |
| Prevent fork from reading an env key | `excludedEnvironmentVariables` |
| Keep JaCoCo agent when using custom argLine | `@{argLine}`, proper `prepare-agent`, verify output |
| Change Maven process heap | `MAVEN_OPTS` (does not change test fork heap) |
| Running tests directly from IDE | IDE Run Configuration or Maven test runner |
| Integration tests need a distinct environment | Failsafe config and `mvn verify` |

### 14.1. Values with spaces

Shell quoting differs. Examples passing a single argument:

Bash:

~~~bash
mvn -B -ntp test '-Dlab.label=hello world'
~~~

PowerShell:

~~~powershell
mvn -B -ntp test '-Dlab.label=hello world'
~~~

For values containing `$`, double quotes, `!`, newlines, or Windows paths, verify shell-specific escaping. Complex values should be passed via files/properties/CI mechanisms rather than crammed into a long `-D` flag.

### 14.2. JUnit Platform configuration differs from system properties

JUnit 5 has its own configuration parameters, e.g., for test parallelism. Surefire also supports:

~~~xml
<configuration>
    <properties>
        <configurationParameters>
            junit.jupiter.execution.parallel.enabled = false
        </configurationParameters>
    </properties>
</configuration>
~~~

This configures the **JUnit provider**; not every `<properties>` element inside Surefire automatically becomes a `System.getProperty` value. Pick the mechanism documented for your JUnit Platform and Surefire versions.

## 15. Eight-step debugging workflow

1. Identify whether tests actually run via **Surefire**, **Failsafe**, or the **IDE**.
2. Confirm Maven/JDK/plugin versions using `mvn -version` and goal logs.
3. Inspect the effective POM of the **right module**, checking `systemPropertyVariables`, `environmentVariables`, `argLine`, `forkCount`, and parent/`pluginManagement`.
4. Verify active profiles and Maven CLI `-D` flags with proper shell quoting.
5. Classify the key: Java system property, OS environment variable, or JVM startup option.
6. Write a simple assertion inside a **forked test** checking `System.getProperty`, `System.getenv`, or `ManagementFactory`.
7. Inspect `target/surefire-reports` and fork logs; enable `-X` only when needed and ensure no secrets leak.
8. Change one configuration source at a time, run `mvn clean test` or `mvn clean verify`, and compare before/after output.

Do not declare `CONTENT_QA=FAIL` or assume a plugin is broken merely because a test lacked an environment variable in the IDE; identify the actual configuration channel first.

## 16. Exercises with answers

**Exercise 1:** `System.getenv("LAB_STAGE")` returns `null` while `System.getProperty("LAB_STAGE")` returns `"integration"`. Why?

**Answer:** You set a Java system property, not an OS environment variable. The two namespaces are separate.

**Exercise 2:** Surefire 3.5.4 has `<systemPropertyVariables><lab.mode>local</lab.mode>` and is invoked with `mvn test -Dlab.mode=ci`. With promotion enabled, what does the test see?

**Answer:** `ci`, because the Maven session user property is promoted and takes precedence over the value in `systemPropertyVariables`.

**Exercise 3:** CI sets `LAB_STAGE=ci-stage`, yet the test sees `injected-stage`. The POM contains `<environmentVariables><LAB_STAGE>injected-stage</LAB_STAGE>`. Is this a bug?

**Answer:** No. Surefire overrides that key inside the forked environment.

**Exercise 4:** Setting `MAVEN_OPTS=-Xmx1g` alone guarantees the test JVM has a 1 GiB heap?

**Answer:** No. `MAVEN_OPTS` applies to the Maven JVM; the test fork needs its own `argLine`.

**Exercise 5:** `forkCount=0` with `argLine=-Xmx512m`. Does this flag launch a new test JVM with a 512 MiB heap?

**Answer:** No new forked JVM is created in that mode, so `argLine` cannot change startup flags of the already-running Maven JVM.

**Exercise 6:** A key appears in `systemPropertiesFile`, `systemPropertyVariables`, and CLI `-D`. In default Surefire 3.5.4, which source takes precedence?

**Answer:** CLI user property when promotion is enabled; then `systemPropertyVariables`; then the file, per effective system properties documentation.

**Exercise 7:** Does `System.setProperty("X", "a")` modify `System.getenv("X")`?

**Answer:** No. The first call only updates the process's Java system properties.

**Exercise 8:** You need `file.encoding` set at JVM startup. Place it in `systemPropertyVariables` or `argLine`?

**Answer:** `argLine` of the forked JVM, verified on the target Java version, because the JVM may cache certain properties early at startup.

**Exercise 9:** You added JaCoCo and tests pass, yet coverage is missing. What should you check?

**Answer:** Check whether the agent argument generated by `jacoco:prepare-agent` made it into Surefire `argLine`; you may need `@{argLine}` late replacement.

**Exercise 10:** If you only declare `systemPropertyVariables` on Surefire, does Failsafe `PaymentIT` automatically receive those keys?

**Answer:** Not guaranteed. Failsafe is an independent plugin requiring its own configuration or explicit property sharing.

**Exercise 11:** `mvn test` passes while IntelliJ Run Test fails due to a missing env var. Likely cause?

**Answer:** The IDE runner does not automatically apply Surefire POM config; configure IDE environment/VM options or delegate tests to Maven.

**Exercise 12:** If test A modifies a global system property without restoring it, can test B in a reused fork be affected?

**Answer:** Yes. Avoid state leaks or restore values after the test.

**Exercise 13:** Should you log all of `System.getProperties()` and `System.getenv()` in CI for troubleshooting?

**Answer:** No. Doing so can expose secrets or metadata. Inspect only non-sensitive keys with redaction.

**Exercise 14:** Why can `mvn test -Dlab.mode=ci` causing a hardcoded assertion expecting `local` to fail actually show the plugin working properly?

**Answer:** Because the CLI user property overrode `lab.mode` to `ci`. Align the expected value with the chosen test mode or disable overrides as intended.

## 17. Pre-CI checklist

- [ ] Classify each key as a system property, environment variable, or JVM startup flag.
- [ ] Pin Surefire/Failsafe versions and verify Maven/JDK compatibility.
- [ ] Use `systemPropertyVariables` for new Java system properties; avoid deprecated `systemProperties`.
- [ ] If using `systemPropertiesFile`, ensure the file exists and understand precedence.
- [ ] Check `promoteUserPropertiesToSystemProperties` when relying on CLI `-D` overrides.
- [ ] Ensure environment variables are set in the right shell/job before Maven starts.
- [ ] Ensure `environmentVariables` does not unintentionally override CI environment values.
- [ ] Ensure `excludedEnvironmentVariables` does not drop essential variables.
- [ ] Ensure `argLine` targets the right JVM fork and `forkCount` is appropriate.
- [ ] Do not confuse `MAVEN_OPTS` with `argLine`.
- [ ] When using JaCoCo, preserve the agent argument in Surefire/Failsafe.
- [ ] Never place real secrets into POMs, CLI commands, reports, or logs.
- [ ] Unit tests do not leak state via uncleaned `System.setProperty` calls.
- [ ] Run `mvn clean test` or `mvn clean verify` and inspect test reports.
- [ ] When CI differs from local, compare Maven Wrapper, profiles, plugin versions, and shell quoting.
- [ ] With Failsafe, run `verify` after `integration-test` per lifecycle.
- [ ] Include assertions verifying configuration channels inside the actual JVM running the test.

## 18. Official documentation and technical references

1. [Maven Surefire Plugin 3.5.4 — surefire:test](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/test-mojo.html): parameter definitions, effective system property precedence, forking, and environment.
2. [Maven Surefire — Using System Properties](https://maven.apache.org/components/surefire-archives/surefire-3.5.4/maven-surefire-plugin/examples/system-properties.html): `systemPropertyVariables`, `systemPropertiesFile`, and deprecated `systemProperties`.
3. [Maven Surefire — Fork Options and Parallel Test Execution](https://maven.apache.org/surefire/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html): `argLine`, `forkCount`, `reuseForks`, `forkNumber`.
4. [Maven Surefire — FAQ](https://maven.apache.org/surefire/maven-surefire-plugin/faq.html): `@{argLine}`, forked JVM troubleshooting.
5. [Maven Failsafe Plugin — failsafe:integration-test](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html): corresponding parameters for integration testing.
6. [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `test`, `integration-test`, `verify`.
7. [Maven POM Reference](https://maven.apache.org/pom.html): `properties`, `build/plugins`, and `pluginManagement`.
8. [Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): inspecting configuration after inheritance/profiles.
9. [JaCoCo Maven Plugin — prepare-agent](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-mojo.html): agent configuration and late replacement.
10. [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): JUnit Jupiter assertions and test lifecycle.
