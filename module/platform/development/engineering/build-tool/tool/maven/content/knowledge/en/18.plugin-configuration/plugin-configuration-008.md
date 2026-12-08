# Passing Values via User Properties When Supported by a Maven Plugin

## 1. Objective: Changing a Parameter for a Single Build Without Editing the POM

Maven allows passing a **user property** (a property supplied by the caller) via the command-line option `-Dname=value`. Some Maven plugins publish that a **parameter** (a goal parameter) can be configured from a specific user property. Users can then change the value for the **current Maven run** without modifying `pom.xml`.

Example:

```bash
mvn -B -Dmaven.compiler.release=17 clean compile
mvn -B -Dtest=GreetingTest test
mvn -B -DskipTests=true package
```

These three commands illustrate three different purposes:

- `maven.compiler.release`: Maven Compiler Plugin supports this property for the `release` parameter, i.e., the Java API/language/bytecode level targeted by the compiler.
- `test`: Maven Surefire Plugin supports this property to select a test class or test method.
- `skipTests`: Surefire supports this property to skip **execution** of unit tests. It should not be enabled by default in quality-verifying CI.

**The decisive point of this lesson:** passing `-Dmy.option=value` **does not make every plugin understand `my.option` automatically**. A value only takes effect if Maven/the plugin **actually uses it**, such as a goal having a parameter bound to that user property or the POM mapping that property into a supported parameter.

### What can you do after finishing this lesson?

1. Distinguish **user property**, **POM property**, **plugin parameter**, and **Java system property**.
2. Consult goal documentation to find the exact **User Property** line instead of guessing key names.
3. Pass `-D...` from the terminal, Maven Wrapper, or CI and verify the actual impact.
4. Write `<configuration>` controllable via a property name chosen by the project.
5. Distinguish changing a **Maven command** from changing the **JVM running Maven/tests/the application**.
6. Diagnose the case "passed `-D`, yet plugin behavior did not change."

## 2. Four Concepts to Keep Separate

| Concept | Example | Where It Appears | Meaning |
| --- | --- | --- | --- |
| **Maven user property** | `-Dmaven.compiler.release=17` | Maven CLI or appropriate argument source | Property provided by caller to the Maven session |
| **POM property** | `<demo.mode>dev</demo.mode>` inside `<properties>` | POM/parent/profile | Configuration value defined by the project model |
| **Plugin parameter** | `release` of goal `compiler:compile` | Plugin descriptor/Mojo, `<configuration>` | A specific input of a goal |
| **JVM system property** | `java -Ddemo.mode=prod ...` | Java launcher | Property of the JVM running the program |

In a Maven context, both POM properties and user properties can be referenced via `${name}` expressions, yet **source, scope, and precedence** must be understood properly. For properties with matching names, a user property passed on the CLI is normally used to override the POM property in the Maven session; however, when a plugin parameter also has explicit `<configuration>`, defaults, execution-level config, or custom internal logic, do not deduce an absolute precedence order across all plugins and Maven versions.

**A Java system property is not automatically a Maven user property.** Running `java -Ddemo.mode=prod ...` after a build only sets a property on that application JVM. Putting `-Ddemo.mode=prod` in `.mvn/jvm.config` makes the Java launcher set a JVM system property for the Maven process; that is a different input path from the Maven CLI argument `-Ddemo.mode=prod`. Some plugins may read both, but there is no universal "completely identical" rule for every case.

## 3. Mechanism for a Plugin Receiving Values from `-D`

A Maven goal is implemented by a Mojo with parameters. The plugin descriptor describes names, types, default values, and in many cases the **User Property** that Maven/the plugin allows from the CLI.

Abbreviated example of what a plugin author might write:

```java
@Parameter(property = "demo.limit", defaultValue = "10")
private int limit;
```

**This is only an illustrative Java snippet of a plugin written by someone else, not a complete standalone compilable Maven Plugin program.** Meaning: the plugin author declares that parameter `limit` accepts a value from user property `demo.limit`, with a default value of `10` as designed by the plugin.

Callers can run:

```bash
mvn -Ddemo.limit=25 some-plugin:some-goal
```

*Only when* the actual plugin has that corresponding parameter/goal does `demo.limit` take effect as expected. `some-plugin` and `some-goal` here are hypothetical names **to explain the mechanism**, not practice commands for the sample project.

In real plugins, a parameter can be configured via:

- An official **user property** listed by the goal documentation.
- **`<configuration>` in the POM**, assigning the parameter name directly.
- **An expression inside configuration**, e.g., `<parameter>${demo.parameter}</parameter>`. This lets the project establish its own property convention even when the plugin does not directly expose that same name as a user property.
- **Default values and plugin logic**, if no effective configuration supplies another value.

Not all parameters have a user property. Some can only be configured via the POM or are computed from project/runtime context. Do not guess `-D` names by inserting dots into parameter names; **check the metadata of the exact plugin version and goal**.

## 4. How to Find the Exact User Property of a Goal

### 4.1. From the official goal documentation page

Official Apache Maven goal pages typically have an **Optional Parameters** table and detailed sections. Example:

| Plugin / Goal | Parameter | Published User Property | Purpose |
| --- | --- | --- | --- |
| Compiler Plugin `compiler:compile` | `release` | `maven.compiler.release` | `javac --release` / matching Java target |
| Compiler Plugin `compiler:compile` | `showWarnings` | `maven.compiler.showWarnings` | Show or hide compilation warnings within plugin scope |
| Surefire Plugin `surefire:test` | `test` | `test` | Select test class/method |
| Surefire Plugin `surefire:test` | `skipTests` | `skipTests` | Skip unit test execution |
| Surefire Plugin `surefire:test` | `skip` | `maven.test.skip` | Skip tests; combined with supporting plugins to also skip test compilation |
| Surefire Plugin `surefire:test` | `failIfNoTests` | `failIfNoTests` (verify for your version) | Controls behavior when no matching tests are found |

**A key can differ from the parameter name.** For instance, parameter `release` does not use `-Drelease` as a general rule; Compiler Plugin docs confirm the key `maven.compiler.release`. Conversely, Surefire uses key `test` for parameter `test`. Read the exact **User Property** line instead of extrapolating from another example.

For `failIfNoTests`, the goal page of your specific plugin version is authoritative; projects can also set it explicitly in the POM. If the parameter in use **publishes no user property**, map its value from a POM property as shown in Section 8 instead of assuming the CLI will bind it automatically.

### 4.2. Using Maven Help Plugin to inspect the descriptor

Maven Help Plugin supports the `help:describe` goal. You can use Help Plugin's full coordinates to inspect a specific Maven Compiler Plugin version:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.4.0:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0 -Dgoal=compile -Ddetail
```

With Maven Surefire Plugin 3.2.5:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.4.0:describe -Dplugin=org.apache.maven.plugins:maven-surefire-plugin:3.2.5 -Dgoal=test -Ddetail
```

In the output, locate parameter `release`/`test`/`skipTests` and **User property** details. Display format depends on plugin and Help Plugin versions, so do not copy a single line assuming stable output format.

If using short syntax:

```bash
mvn help:describe -Dplugin=compiler -Dgoal=compile -Ddetail
```

Maven must resolve the plugin prefix/version; in projects requiring consistent verification, **specifying full coordinates with version** is clearer. Your Java and Maven runtime must still meet that plugin version's requirements.

### 4.3. Do not substitute `help:evaluate` for evidence that a plugin used a property

Maven Help Plugin also supports:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.4.0:evaluate -Dexpression=maven.compiler.release -q -DforceStdout
```

This command lets you inspect the value of an expression/property in the Maven context. When passing `-Dmaven.compiler.release=17`, you can use it to see the value present. However, **Maven knowing a property** does not prove **a plugin used it**; that must be verified via descriptor, goal logs, effective configuration, or behavioral outcomes.

A property read by no goal can still exist in the Maven session and be printed by helper tools. This is why learners should distinguish "passed a value" from "affected a parameter."

## 5. Syntax for Passing User Properties from the Command Line

General pattern:

```text
mvn [options] -Dname=value <phase-or-plugin-goal>
```

Example:

```bash
mvn -B -Dmaven.compiler.release=17 clean compile
mvn -B -Dtest=GreetingTest test
mvn -B "-Dtest=GreetingTest#formatsName" test
mvn -B -DskipTests=true package
```

Notes:

- `-Dname=value` is **a Maven CLI argument**. It is not a goal, phase, or Maven profile.
- Placing `-D` before or after the phase is usually supported by Maven's parser, though placing it near the start of the command improves readability in scripts.
- If the value contains spaces, special shell characters, or `#` for method selection, **quote the entire argument** per your shell. For example, `"-Dtest=GreetingTest#formatsName"`.
- Boolean values normally use strings `true`/`false`, integers use digits like `5`, yet **the plugin parameter determines valid types and values**.
- `-DskipTests` should not be used as a default in quality-verifying CI; if tests must be skipped in one stage, another stage must actually run them.
- Do not pass passwords, access tokens, or private keys on the CLI unless organization security policy explicitly permits it: arguments can appear in logs, process listings, or shell history.

A command containing `-Dmaven.compiler.release=17` does not install JDK 17. A JDK capable of compiling that target must be present; check `mvn -version` and Toolchains if the project uses them.

## 6. Complete Java 17 + JUnit 5 Example: Three User Properties Controlling a Build

This example includes a complete runnable POM, Java code using **Java 17 `record` syntax**, and two JUnit tests. It demonstrates three observable behaviors:

1. With POM defaults, `mvn clean verify` compiles Java 17 and runs **2 unit tests**.
2. `-Dtest=GreetingTest#formatsName` selects **one test method** in Surefire (3.2.5).
3. `-Dmaven.compiler.release=11` causes compilation to **fail intentionally** because `record` requires Java 16+; thereby proving the property affects the compiler.
4. `-DskipTests=true` skips unit test **execution** handled by Surefire, which should not be treated as a successful test verification.

### 6.1. Directory tree

```text
plugin-user-property-demo/
├── pom.xml
└── src/
    ├── main/java/demo/userprop/Greeting.java
    └── test/java/demo/userprop/GreetingTest.java
```

Prerequisites:

- JDK **17+** (to compile `record` source targeting Java 17).
- A Maven version compatible with the pinned plugins.
- Approved repository access or a cache containing JUnit and Maven plugins.
- Run commands from the `plugin-user-property-demo/` root directory.

### 6.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>plugin-user-property-demo</artifactId>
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
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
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
```

Here `<maven.compiler.release>17</maven.compiler.release>` in the POM sets the **project default**. Compiler Plugin `3.13.0` has parameter `release` supporting user property `maven.compiler.release`. We **do not** hardcode `<release>17</release>` inside plugin `<configuration>`, keeping the property override path straightforward.

JUnit Jupiter has `scope=test`, and Surefire `3.2.5` supports JUnit Platform. Pinning plugin versions keeps goal documentation and lesson commands consistent.

### 6.3. Production Java 17 code

File `src/main/java/demo/userprop/Greeting.java`:

```java
package demo.userprop;

public record Greeting(String name) {

    public Greeting {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
    }

    public String message() {
        return "Hello, " + name.strip() + "!";
    }

    public static void main(String[] args) {
        System.out.println(new Greeting(" Maven ").message());
    }
}
```

`record` is Java syntax officially supported since Java 16; Java 17 is appropriate. The compact canonical constructor validates input, and Java assigns the parameter value to the record component after the constructor body, so `message()` can read `name`.

The code uses only the Java Standard Library at runtime, so after compiling no external library JARs need to be added to the classpath to call `main`.

### 6.4. JUnit Jupiter code

File `src/test/java/demo/userprop/GreetingTest.java`:

```java
package demo.userprop;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {

    @Test
    void formatsName() {
        assertEquals("Hello, Maven!",
                     new Greeting(" Maven ").message());
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                     () -> new Greeting("   "));
    }
}
```

Class `GreetingTest` has exactly two `@Test` methods. Its class name ending in `Test` matches Surefire's common test discovery convention. With this POM, Surefire discovers and executes the tests via JUnit Platform when the Maven command reaches the `test` phase.

### 6.5. Baseline run: no property overridden on CLI

```bash
mvn -version
mvn -B clean verify
java -cp target/classes demo.userprop.Greeting
```

In a valid environment, Maven builds successfully and Surefire runs **2 tests, 0 failures, 0 errors**. Maven log details may vary by runtime/mirror; read reports at:

```text
target/surefire-reports/
```

The **stdout of the third `java` command alone** is:

```text
Hello, Maven!
```

`mvn -version` shows the Maven runtime and Java runtime in use. If Maven runs on a JDK that does not support `--release 17`, you must fix the JDK environment—it cannot be solved by properties alone.

### 6.6. Passing `-Dtest` for Surefire test selection

Run the **entire class** `GreetingTest`:

```bash
mvn -B "-Dtest=GreetingTest" test
```

Surefire accepts user property `test` for parameter `test`. In this example, **both test methods in the class** are selected. Note that double quotes may be unnecessary if the class name has no special characters; quoting keeps scripts clean.

Run **one method**:

```bash
mvn -B "-Dtest=GreetingTest#formatsName" test
```

With Surefire 3.2.5 and JUnit Jupiter as shown, only test method `formatsName` is targeted. Test `rejectsBlankName` is excluded from the requested tests in this run. Check Surefire reports after running to confirm the actual test count; do not judge solely by exit code.

**Important:** selecting a single test class/method is only for quick diagnostics. Before merging or releasing, run the full test suite per team policy.

### 6.7. Passing `-Dmaven.compiler.release` to change the compilation target

The POM sets default 17. Use the exact user property published by Compiler Plugin:

```bash
mvn -B -Dmaven.compiler.release=17 clean compile
```

This sets target Java 17, matching the `record` source and expected to succeed.

Now **intentionally test an invalid configuration**:

```bash
mvn -B -Dmaven.compiler.release=11 clean compile
```

On a JDK supporting `--release 11`, Maven Compiler Plugin requests compilation targeting Java 11 and the **build is expected to fail** because Java 11 does not support `record` declarations. The exact error message wording varies across JDK/Compiler Plugin versions, but typically indicates `record`/syntax is unsupported at release 11.

This is a safe experiment in a sample project and should not be used arbitrarily to break production pipelines. After the experiment, **restore the build with a full command**:

```bash
mvn -B clean verify
```

The new command omits `-Dmaven.compiler.release=11`, so the POM supplies the default `17` again. This proves a CLI user property applies per **Maven invocation** without editing `pom.xml` on disk.

### 6.8. Passing `-DskipTests` to observe its effect without treating it as QA pass

```bash
mvn -B -DskipTests=true clean package
```

Surefire `3.2.5` has parameter `skipTests` corresponding to user property `skipTests`. It skips **running** tests; test compilation can still happen normally in the lifecycle. If Maven builds the JAR successfully, that **does not** prove the two tests just ran.

Distinguish:

| Property | Common Effect in Projects with Compatible Compiler/Surefire Plugins | Note |
| --- | --- | --- |
| `-DskipTests=true` | Skips running Surefire unit tests; test sources are still normally compiled | Do not use as proof tests passed |
| `-Dmaven.test.skip=true` | Can skip both test compilation and test execution because both Compiler and Surefire support this property | Not equivalent to `skipTests` |
| `-Dtest=GreetingTest` | Selects test class to run; not a request to skip tests | Verify test count and exit code |
| `-Dmaven.compiler.release=17` | Targets Java release 17 for Compiler Plugin when parameter is bound properly | Does not install JDK 17 |

With Failsafe/integration tests and other plugin versions, **do not assume a single skip flag controls every test suite**. Check each plugin/version's documentation and the actual POM.

To verify the final state properly, run again:

```bash
mvn -B clean verify
```

Then inspect `target/surefire-reports` and confirm **both tests ran**, not skipped. Do not substitute `mvn package -DskipTests` for this step.

## 7. User Properties Act at the Project/Maven Session Level, Not Automatically Changing Java Programs

This is a common point of confusion when learning Maven:

```bash
mvn -B -Ddemo.message=Hello test
java -cp target/classes demo.userprop.Greeting
```

`-Ddemo.message=Hello` creates a user property in the Maven session. However, in the sample POM and code, no plugin or expression uses `demo.message`. The Java program continues printing:

```text
Hello, Maven!
```

If changed to:

```bash
java -Ddemo.message=Hello -cp target/classes demo.userprop.Greeting
```

we are setting a **JVM system property for the newly launched Java application**. Still, `Greeting.java` never calls `System.getProperty("demo.message")`, so the printed output is **still** `Hello, Maven!`.

In short, **a property existing does not force every component to use it**. A plugin must declare support or the POM must map the property; the Java runtime also needs its own code/configuration to read it.

## 8. Passing a Project-Named Property via `<configuration>`

Not every plugin parameter has a built-in user property. A project can still make a parameter configurable **if the plugin has a matching parameter in the POM**.

Suppose you want to set Surefire's `failIfNoTests` rule from a project-managed property name, `demo.tests.required`. Place in `<properties>`:

```xml
<properties>
    <demo.tests.required>true</demo.tests.required>
</properties>
```

Then declare the Surefire plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.2.5</version>
    <configuration>
        <failIfNoTests>${demo.tests.required}</failIfNoTests>
    </configuration>
</plugin>
```

Both are **XML snippets to insert at the proper places in a valid POM**, not a second complete `pom.xml`. Meaning:

1. Parameter `failIfNoTests` is a Surefire parameter.
2. The POM sets that parameter's value using expression `${demo.tests.required}`.
3. The project declares a default of `true`.
4. Callers can pass:

```bash
mvn -B -Ddemo.tests.required=false test
```

When the expression is resolved by Maven/the plugin appropriately, the user property overrides the project default and changes `failIfNoTests` for that run. **In the sample project that already has tests, toggling this flag will not cause tests to fail or be skipped**: it only controls behavior when Surefire **finds no tests**.

Points to distinguish:

- `-DfailIfNoTests=false` is the name **the parameter/plugin itself may expose** depending on version.
- `-Ddemo.tests.required=false` is the name **defined by the team and wired into the POM**.
- If `<failIfNoTests>${demo.tests.required}</failIfNoTests>` is removed from configuration, a custom-named property like `demo.tests.required` will **no longer control Surefire automatically** merely by being present.

In code reviews, explicit mapping helps readers see which "knobs" the project exposes without having to memorize every plugin's internal property names.

### 8.1. When the plugin has no matching parameter

If a plugin has no `fooBar` parameter, adding:

```xml
<configuration>
    <fooBar>${demo.foo}</fooBar>
</configuration>
```

does not mean the plugin will magically implement new behavior. The plugin may ignore unsupported configuration or throw an error depending on implementation/validation. **POM interpolation does not invent features for a plugin.** Verify real parameters on the official goal page.

## 9. Avoiding Explicit Overrides Without Knowing Precedence

An easily confusing scenario:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
```

Followed by running:

```bash
mvn -Dmaven.compiler.release=11 compile
```

The author might expect version 11 to "automatically win" because of CLI `-D`. However, here the POM assigned `<release>17</release>` **explicitly**. Plugins also have their own configuration/precedence rules, so you cannot apply a rule "every user property always overrides every XML plugin config" across all plugins.

If CLI control is desired, design **one clear source of truth**. Example:

```xml
<properties>
    <demo.java.release>17</demo.java.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>${demo.java.release}</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a **POM sub-snippet**, not meant to sit alongside the existing `<build>` in the complete example without merging the XML. Callers use `-Ddemo.java.release=17` or `-Ddemo.java.release=11` per policy. Do not use multiple similar properties simultaneously without knowing which takes effect. For an app written with Java 17 `record`, choosing release 11 still causes compilation to fail as explained.

**Practical rule:** when `-D...` appears ignored, inspect the **effective plugin configuration at the exact execution** and parameter docs, not just the property value in the Maven session.

## 10. Project Properties, User Properties, and Multi-Module Scope

In a multi-module Maven Reactor:

```text
root/
├── pom.xml              parent/aggregator
├── api/pom.xml
├── service/pom.xml
└── app/pom.xml
```

When running from the root:

```bash
mvn -B -Dmaven.compiler.release=17 clean verify
```

the CLI user property belongs to the **Maven session running the Reactor**. It can be observed by Compiler Plugin goals across multiple modules **if each module uses the corresponding parameter/property** and has no overriding configuration under the active rules.

However:

- Module `api` might use a separate compiler configuration or a different toolchain.
- Module `app` might have a different profile/execution, yielding a different effective parameter.
- If a plugin does not run in a module, that plugin's property has no chance to act in that module.
- `<modules>` is an aggregation mechanism; `<parent>` is what lets modules inherit POM properties/`pluginManagement`. **Merely belonging to the same Reactor does not prove every module inherited the same configuration.**
- If `-Dtest=GreetingTest` applies across a Reactor containing modules with no matching test, Surefire can fail on modules lacking that specified test. When selecting a test in one module, consider `-pl` and `-am` properly along with Surefire config.

Example testing only module `app` (when that module already has required internal artifacts or is built properly in the Reactor):

```bash
mvn -B -pl :app -am "-Dtest=GreetingTest" test
```

**Warning:** `-am` can pull additional modules into the run, and `-Dtest=GreetingTest` can apply to Surefire in those modules too. Thus, when the test class exists only in `app`, the command may need specific settings to avoid failing upstream modules; do not blindly copy this command into CI. With the single-POM demo in Section 6, `mvn -Dtest=GreetingTest test` is simple and clear.

## 11. Configuring the Maven Session with `.mvn/maven.config` and Environment Variables

Some repositories want to set **shared Maven CLI arguments**. `.mvn/maven.config` can contain:

```text
-B
-Dmaven.compiler.release=17
```

With Maven **3.9+**, each Maven argument in `maven.config` should be on its own line. These arguments participate in Maven invocation per project configuration; property names still must be supported by plugins/POM to take effect.

However, for properties that **alter test outcomes, Java level, or test skipping**, consider carefully whether they truly belong as shared defaults for every contributor and CI. Do not commit `-DskipTests=true` as a default just for faster builds if the workflow requires tests to execute.

Distinguishing input channels:

| Source | Example | Primary Effect |
| --- | --- | --- |
| Maven CLI | `mvn -Dtest=GreetingTest test` | Maven session user property |
| `.mvn/maven.config` | `-Dmaven.compiler.release=17` | Project-shared Maven CLI argument |
| `MAVEN_ARGS` (supported Maven versions) | `-B -Ddemo.mode=ci` | Maven arguments via environment variable |
| `MAVEN_OPTS` | `-Xmx1g` | JVM options of the Maven process |
| `.mvn/jvm.config` | `-Xmx512m` | JVM options of the Maven process |
| `java -D...` | `java -Ddemo.mode=ci ...` | System property of the **application JVM** |

**Do not confuse:** `maven.config` serves Maven CLI, while `jvm.config` and `MAVEN_OPTS` serve Maven's Java launcher. A `-D` in JVM options starts as a **system property**, which follows a different path from a `-D` user property on Maven CLI.

In particular, passing `-Dfoo=value` to **Maven** does not automatically guarantee that Surefire's forked JVM or the post-build application receives that same Java system property. For Surefire, system properties forwarded to the test JVM depend on the parameters and mechanisms of your **exact Surefire version**, such as `systemPropertyVariables`, user-property promotion, and fork settings. For post-build applications, use appropriate launcher/runtime configuration.

## 12. Checking Actual Values Instead of Guessing Precedence

A diagnostic workflow should proceed from **input → configuration → goal execution → output**.

### 12.1. Checking input

```bash
mvn -version
mvn org.apache.maven.plugins:maven-help-plugin:3.4.0:evaluate -Dexpression=maven.compiler.release -q -DforceStdout
```

Check Maven/JDK runtime and the property value in the Maven context. With an explicit user property:

```bash
mvn -Dmaven.compiler.release=17 org.apache.maven.plugins:maven-help-plugin:3.4.0:evaluate -Dexpression=maven.compiler.release -q -DforceStdout
```

Help Plugin stdout can vary by version, project, and quiet mode, yet the verification target is the **value of expression** `maven.compiler.release`.

### 12.2. Checking effective configuration

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.4.0:effective-pom
```

Locate `<build><plugins>`, `<pluginManagement>`, the goal's execution, and expressions inside `<configuration>`. When Maven has profiles, parents, or multiple modules, check the exact POM/module where the goal will run.

**Note:** the effective POM describes the **effective Maven model**, which does not always reflect all parameter values computed dynamically by the plugin at runtime. Thus it is important evidence, not a substitute for observing the goal and its output.

### 12.3. Checking official parameters

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.4.0:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.13.0 -Dgoal=compile -Ddetail
```

Find the entry for `release` and **User Property: maven.compiler.release**. If the parameter you want to change has no matching property, do not invent another `-D` name.

### 12.4. Checking impact at the goal

Run the goal/lifecycle in a safe scope:

```bash
mvn -B -Dmaven.compiler.release=17 clean compile
```

Inspect the Compiler Plugin version in the log, applied compiler settings, and compile outcome. When needing to prove a difference, use the Java 17 `record` test from Section 6: force release 11 to trigger an intentional failure, then restore 17 and rebuild.

For Surefire:

```bash
mvn -B "-Dtest=GreetingTest#formatsName" test
```

Check `target/surefire-reports` to confirm the exact method ran. Do not simply assume Maven accepting `-Dtest` means the right method was selected.

## 13. Warnings on Data Types, Default Values, and Property Names

### 13.1. Boolean parameters

```bash
mvn -DskipTests=true test
mvn -DskipTests=false test
```

On plugins supporting `skipTests`, the two values have distinct meanings. However, if the POM/execution configures things explicitly or there are multiple plugins/test runners, check what **actually runs**. Do not assume `skipTests=false` always overrides other skip mechanisms like `maven.test.skip=true` or dedicated profiles.

### 13.2. Numeric, list, or path parameters

A plugin can define parameters of numeric, path, or collection types. Converting from `-D...` strings depends on the parameter type and the syntax supported by the plugin. Example **with no real plugin attached**:

```text
-Ddemo.timeout=30
-Ddemo.reports=alpha,beta
-Ddemo.output=target/reports
```

These keys are **illustrative only**. Do not conclude a plugin parses comma-separated lists or creates directories automatically just because a property looks reasonable; check the specific goal's documentation.

### 13.3. Watch out for name collisions

Names like `test`, `skipTests`, or `maven.compiler.release` may be read by another plugin or used directly by the POM. When naming custom properties, choose a **meaningful namespace**, such as `demo.tests.required` or `company.build.channel`, and document default, data type, scope, and usage location in the README.

Avoid overly generic property names like `mode`, `version`, or `output` for conflicting purposes. If a CLI `-D` is passed to an entire Reactor, the risk of affecting multiple modules grows even larger.

## 14. When Should CLI Properties Not Be Used?

User properties are handy for **tweaking a single run**, yet they are not the right choice for every setting.

| Need | More Suitable Config Source | Why |
| --- | --- | --- |
| Dependency/library versions | `dependencies`/`dependencyManagement` | Must be reviewed and managed via POM/BOM |
| Plugin versions | `plugins`/`pluginManagement` | Prevents builds from shifting via plugin metadata |
| Plugin/goal/phase logic | `<configuration>` and `<executions>` in POM | Documents build process structure rather than hiding it in CLI |
| Multi-parameter build variants | Clearly defined Maven profiles | Easy to review groups of options |
| Tokens, passwords, secret keys | Secret manager / CI credentials / properly secured settings | CLI/logs can leak them |
| JDK running Maven | `JAVA_HOME`/Toolchains/CI image | `-Dmaven.compiler.release` does not install a JDK |
| Maven JVM options | `MAVEN_OPTS`/`.mvn/jvm.config` | Processed before Maven starts |
| Application JVM options | App launcher/container config | Does not automatically inherit Maven user properties |
| One temporary test class/method | `-Dtest=...` when Surefire supports it | Convenient for debugging, not a replacement for the full test suite |
| Simple value varying per job | `-Dname=value` if plugin/POM supports it | No POM edits needed per build |

In particular, never use `-DskipTests=true` or `-Dmaven.test.skip=true` as a "fix" when tests fail. They alter test execution rather than fixing business logic defects.

## 15. Common Errors and How to Handle Them

| Symptom | Common Cause | How to Verify / Fix |
| --- | --- | --- |
| Passed `-Dfoo=bar` yet plugin does not change | Parameter does not support user property `foo`; POM does not reference it | Check **User Property** in goal docs, or add proper POM mapping |
| Passed `-Drelease=17` yet compiler uses another version | Confused key name `release` with `maven.compiler.release` | Use `-Dmaven.compiler.release=17` for Compiler Plugin when appropriate |
| `-Dmaven.compiler.release=17` yet compiler uses different config | Explicit `<configuration><release>...`, execution/profile, or different plugin version | Inspect module effective POM, docs, and goal execution log |
| Passed `-Dtest=...` yet Surefire finds no tests | Wrong class/method name, no matching tests, Reactor has other modules | Check reports, file/method names, `-pl`/`-am`, and Surefire version |
| `-DskipTests=true` yet CI is green | Tests were skipped; does not prove quality | Remove skip in QA stage and inspect test counts |
| `maven.test.skip` assumed identical to `skipTests` | Some plugins skip both test compilation and execution | Read Compiler/Surefire docs, test on a sample project |
| Property in `maven.config` has no effect | Launcher did not read right project root or version syntax mismatch | Check root, Maven version, and one option per line for Maven 3.9+ |
| Argument with spaces/special chars fails | Shell splits string or interprets characters | Quote the full `-Dkey=value` per shell |
| `-Dfoo=value` on Maven yet Java app doesn't see it | Passed to Maven session, not application JVM | Configure plugin to forward value or pass separately to Java runtime |
| Plugin receives string yet throws conversion error | Invalid value for boolean/number/enum/path parameter | Check type docs, defaults, and accepted values |
| Only one module sees the property | Goal/config only runs in that module, or config/profile overrides it | Read each module's effective POM and Reactor log |
| IDE behaves differently from terminal/CI | IDE selects different Maven/JDK/profile/arguments | Compare Maven Wrapper, JDK, effective POM, and command |
| Property containing token leaks into logs | Used CLI instead of secure mechanism | Move to secret manager/secured settings; never print values |
| Repeatedly changing `-D` has no effect | Plugin version and goal differ from docs being consulted | Pin plugin version, run `help:describe` for actual version |

## 16. Checklist for Applying User Properties Properly

Before adding a `-D` to a script or pipeline:

- [ ] Identified the exact **plugin GAV + goal + version** you actually want to control?
- [ ] Does the parameter to change have a **User Property** in the exact goal/version docs, or does the POM map a project property into it?
- [ ] Does the CLI value have the **right type and scope** (Boolean, Java release, test pattern, path, etc.)?
- [ ] Does the POM have explicit `<configuration>`, execution-level config, or parents/profiles that override expectations?
- [ ] Verified both that the property was passed **and** that the goal actually used it?
- [ ] With multiple modules, is there a risk the user property affects other modules in the Reactor?
- [ ] For tests, do reports prove tests ran at the right scope without being silently skipped?
- [ ] For Java release, checked the **JDK running Maven**, compiler release, and matching classfile/runtime?
- [ ] Does the value contain secrets or sensitive data? If so, choose a proper secure channel instead of CLI.
- [ ] Should the setting belong in POM/profile as long-term policy, or only CLI as a temporary override?
- [ ] Is there a plan to restore the standard command and run `mvn -B clean verify` to confirm final quality?

**Conclusion:** user properties are a flexible way to change **plugin input values** within a Maven session, but only when the plugin supports them or the POM maps them explicitly. Follow the chain: **look up parameter and User Property → pass exact `-D` name → verify actual POM/goal → confirm outputs and tests**. An unconsumed property creates no new behavior; an effective property can alter the entire build outcome, so it must be governed in CI.

### Official Documentation

- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven Compiler Plugin — compiler:compile parameters](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Maven Surefire Plugin — surefire:test parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven Surefire Plugin — Running a Single Test](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html)
- [Maven Help Plugin — help:describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html)
- [Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html)
- [Apache Maven — Configuring Apache Maven](https://maven.apache.org/configure.html)
