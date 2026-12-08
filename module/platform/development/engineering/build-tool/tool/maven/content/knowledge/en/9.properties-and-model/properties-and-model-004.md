# Command-Line Properties and Configuration Overriding in Maven

## 1. Problem: Same POM, Many Different Builds

A Maven project usually has a default configuration in `pom.xml`, yet a developer's machine, a CI pipeline, and a staging environment do not always use the same values. Sometimes you want to change the Java version used for compilation, pick a test suite, set a display string in resources, enable a profile, or use a different local repository **for a single run**, without editing and committing `pom.xml`.

Maven provides **user properties** via a command-line option:

```bash
mvn -Dproperty.name=value clean verify
```

Examples:

```bash
mvn -Dmaven.compiler.release=17 clean package
mvn -DskipTests=true package
mvn -Dtest=AppTest test
```

The right interpretation: `-D` supplies a **name = value** pair to the Maven invocation. Only components of Maven or plugins that **read that exact property name** are affected. It is not a magic button to "override any POM field" and does not alter fixed XML structure on its own.

Learning outcomes for this lesson: you will declare default properties in the POM, override them with `-D`, observe the effect with a Java 17 program and resource filtering, inspect the effective model, distinguish `-D` from `-P` and `-s`, and recognize the limits of configuration overriding.

## 2. Map of Configuration Sources

When Maven builds a project, values can come from many places:

| Source | Example | Role |
| --- | --- | --- |
| Project properties in POM | `<properties><app.greeting>Xin chào</app.greeting></properties>` | Default values managed in source control |
| Parent POM and active profiles | `<profiles>...<properties>...` | Values or configuration applied per project/environment |
| User properties | `-Dapp.greeting=Chào` | Values supplied by the Maven caller for the run |
| System properties of the JVM running Maven | `java.version`, `user.home` | Java/Maven environment info |
| Environment variables | `${env.JAVA_HOME}` | Values retrieved from the Maven process environment |
| Maven settings configuration | `~/.m2/settings.xml`, `-s settings-ci.xml` | Mirrors, proxies, servers, settings profiles, local repository |
| Plugin configuration | `<configuration><release>17</release></configuration>` | Specific values of plugin/goal parameters |

There is no single **universal precedence table** that applies to every field and every plugin. For **supported expressions/properties**, user properties from `-D` generally take precedence over same-named values in `<properties>` when Maven or a plugin resolves expressions. For **Maven Resources Plugin filtering** in the example below, the official documentation confirms that `-D` arguments replace default properties from the POM.

However, two cases must be separated:

1. **Values referenced via a property**: e.g., a resource containing `@app.greeting@`, or a plugin using the `maven.compiler.release` property. These are appropriate override points.
2. **Hardcoded values or XML structure**: e.g., the POM specifies `<artifactId>my-library</artifactId>`, a plugin has a hardcoded configuration that does not read a property, or `<modules>`. Inventing `-DartifactId=other` does not make Maven change the project's identity.

Thus you must answer three questions: **what is the exact property name, which component reads it, and when is it evaluated?**

## 3. CLI Syntax and Argument-Passing Rules

Common forms:

```bash
mvn -Dkey=value clean verify
mvn clean verify -Dkey=value
mvn -Dkey1=one -Dkey2=two test
```

Maven normally accepts options before or after phases/goals. Distinguish:

- `-Dkey=value`: passes a value named `key` to Maven.
- `-Dkey`: shorthand commonly used to enable a boolean flag supported by a plugin. When clarity is needed, use `-Dkey=true` or `-Dkey=false`.
- `-Pprofile-id`: requests activating a Maven profile, not declaring a property named `profile-id`.
- `-s /path/settings.xml`: selects user settings, not overriding a POM property.
- `-f /path/pom.xml`: selects the POM to run.
- `-o`: runs offline, not a user property.
- `-Dtest=AppTest`: passes the `test` property used by the Maven Surefire Plugin to filter tests; not selecting a POM file.

### 3.1. Paths or Values with Spaces

On Bash/zsh, quote the entire argument:

```bash
mvn "-Dapp.greeting=Chào buổi sáng" clean package
```

On Windows PowerShell:

```powershell
mvn '-Dapp.greeting=Chào buổi sáng' clean package
```

Both approaches aim to pass **a single argument** of the form `-Dapp.greeting=Chào buổi sáng`. Without quotes, if the shell splits it into words, Maven may misinterpret the remaining words as phases or goals. Do not rely on Bash quoting examples to work verbatim in Windows CMD, PowerShell, or CI systems using a different shell.

### 3.2. Dollar Signs and Expressions in the Shell

In a POM, syntax like `${app.greeting}` is interpreted by **Maven** where interpolation is supported. However, in a Bash shell, a string containing `$` can be expanded by the shell before Maven sees it. If you need to pass a **literal** `${...}` expression in a Bash argument, use single quotes or appropriate escaping.

PowerShell also has string expansion rules, and CMD uses a different environment variable syntax. In the hands-on exercise, we pass real values through `-D` rather than sending `${...}` strings from the CLI to avoid confusion.

## 4. Declaring Default Properties in `pom.xml`

Place shared values in `<properties>`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <app.greeting>Xin chào</app.greeting>
</properties>
```

The snippet above is **part of a POM**, not a complete POM.

- `maven.compiler.release` is a property name supported by the Maven Compiler Plugin when the plugin's configuration permits.
- `project.build.sourceEncoding` is commonly used by relevant plugins as the default encoding.
- `app.greeting` is a **project-defined property**. Maven does not automatically recognize it as a greeting: you must reference that property in a resource, POM, or plugin for it to take effect.

When writing a property for team-wide use, pick a meaningful name and a safe default value. Important choices such as Java version, dependency/plugin versions, and release parameters should still be reviewed in source-controlled configuration rather than silently relying on arguments that exist only on one person's machine.

## 5. Standalone Example: `-D` Changes the Value Filtered into a Resource

In this lesson we use the **Maven Resources Plugin** to filter a text resource. A concrete example lets you observe the difference between the POM property and the per-run value, rather than merely guessing that Maven overrode it.

Project structure:

```text
property-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/dev/example/App.java
    │   └── resources/application.properties
    └── test/
        └── java/dev/example/AppTest.java
```

### 5.1. Complete `pom.xml`

Uses Java 17+, Maven 3.9.x, and explicitly declared plugin versions:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>property-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <app.greeting>Xin chào</app.greeting>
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
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This file has three essential components for the lesson:

1. Default property `<app.greeting>Xin chào</app.greeting>`.
2. `<filtering>true</filtering>` so the Maven Resources Plugin processes placeholders in `src/main/resources`. Without it enabled, resources are copied verbatim.
3. Compiler Plugin and Surefire Plugin to build Java 17 and run JUnit Jupiter.

Note: do not place binary resources such as PNGs, images, or PDFs into an uncontrolled text filtering scope; filtering them can corrupt their contents. In real projects, only filter text files that require variable substitution.

### 5.2. Resource File Replaced by Maven

Create `src/main/resources/application.properties`:

```properties
greeting=@app.greeting@
```

The `@...@` syntax is a placeholder supported by the Maven Resources Plugin. When processing resources, the plugin replaces it with the value of the `app.greeting` property. Here we intentionally use `@...@` to clearly distinguish placeholders filtered by Maven at build time from how Java reads the file at runtime.

After `mvn process-resources` (and with no `-D` override), Maven generates:

```text
target/classes/application.properties
```

The file's content will be:

```properties
greeting=Xin chào
```

**The file in `src/main/resources` keeps its placeholder intact.** The filtered copy resides in `target/classes` and is normally packaged into the project's JAR. This is data produced **at build time**, not a value that changes dynamically while the application is running.

### 5.3. Java Code Reading the Resource with Proper Encoding

Create `src/main/java/dev/example/App.java`:

```java
package dev.example;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static String messageFor(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên phải có nội dung");
        }

        Properties properties = new Properties();
        try (InputStream stream =
                     App.class.getResourceAsStream("/application.properties")) {
            if (stream == null) {
                throw new IllegalStateException("Thiếu application.properties");
            }
            properties.load(new InputStreamReader(
                    stream, StandardCharsets.UTF_8));
        } catch (IOException exception) {
            throw new IllegalStateException(
                    "Không đọc được application.properties", exception);
        }

        String greeting = properties.getProperty("greeting");
        if (greeting == null) {
            throw new IllegalStateException("Thiếu thuộc tính greeting");
        }
        return greeting + ", " + name.strip() + "!";
    }

    public static void main(String[] args) {
        System.out.println(messageFor("Lan"));
    }
}
```

Important technical detail: `Properties.load(InputStream)` by legacy convention reads bytes as ISO-8859-1; this example uses `Properties.load(Reader)` with `StandardCharsets.UTF_8` to preserve Vietnamese characters in the filtered resource. This is also why encoding must be declared for the Resources Plugin and source files must be saved as UTF-8.

Create `src/test/java/dev/example/AppTest.java`:

```java
package dev.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AppTest {
    @Test
    void createsGreetingForName() {
        assertTrue(App.messageFor(" Lan ").endsWith(", Lan!"));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> App.messageFor("   "));
    }
}
```

The first test does not hardcode the greeting prefix because the goal of the exercise is to allow changing it via `-D`. The second test ensures whitespace-only names are rejected. Both tests remain valid whether the prefix is `Xin chào` or `Chào buổi sáng`.

### 5.4. Run with Defaults and Verify Stdout

In the `property-demo` directory containing `pom.xml`, run:

```bash
mvn clean package
java -cp target/classes dev.example.App
```

**Exact output of the Java program** (excluding Maven logs):

```text
Xin chào, Lan!
```

At this point, you can open `target/classes/application.properties` and confirm:

```properties
greeting=Xin chào
```

### 5.5. Override in a Single Build with `-D`

On Linux/macOS:

```bash
mvn "-Dapp.greeting=Chào buổi sáng" clean package
java -cp target/classes dev.example.App
```

On Windows PowerShell:

```powershell
mvn '-Dapp.greeting=Chào buổi sáng' clean package
java -cp target/classes dev.example.App
```

Result of the `java` command in both cases:

```text
Chào buổi sáng, Lan!
```

The line inside `target/classes/application.properties` is now:

```properties
greeting=Chào buổi sáng
```

Only that single build's value changed. `pom.xml` still has the default `Xin chào` and `src/main/resources/application.properties` still contains `@app.greeting@`. When you re-run `mvn clean package` **without passing `-D`**, the result reverts to the default.

Running `clean` before `package` prevents confusing an old resource copy with the newly processed one. In CI, built files inside `target/` should not be treated as source configuration to commit.

## 6. Three Layers to Distinguish: Build Time, Runtime, and JVM Properties

The example above **does not pass a property from Maven to a running Java process**. It performs two separate steps:

1. Maven receives `-Dapp.greeting=...`, and the Maven Resources Plugin uses that value to generate the resource in `target/classes` at build time.
2. Java runs afterward and reads the generated resource, thereby seeing the new value.

This differs from:

```bash
java -Dapp.greeting=Hello -cp target/classes dev.example.App
```

The `java -D...` command sets a JVM system property for the application process, but **the `App` code in the example does not call `System.getProperty("app.greeting")`**, so it does not change the contents of `application.properties` already generated by Maven. Only when application code explicitly reads a system property does that JVM option matter to runtime logic.

Similarly, `mvn -Dapp.greeting=Hello package` does not automatically guarantee that a Java program run later will see `System.getProperty("app.greeting")` equal to `Hello`. The effect of `-D` depends on how Maven/plugins use the property.

Do not use resource filtering to inject tokens or passwords into a JAR: that turns secrets into data extractable from the artifact, even if you never commit secrets to Git.

## 7. Overriding a Plugin Parameter: You Must Know the Property Name the Plugin Supports

Many Maven plugins publish properties for their configuration parameters:

| CLI Property | Commonly Used Plugin/Component | Typical Meaning |
| --- | --- | --- |
| `-Dmaven.compiler.release=17` | Maven Compiler Plugin | Sets Java `--release` target when the plugin takes its value from the property |
| `-DskipTests=true` | Maven Surefire Plugin | Skips test execution, normally still compiles test code |
| `-Dmaven.test.skip=true` | Compiler Plugin and related test plugins | Skips both test compilation and test execution in standard configuration |
| `-Dtest=AppTest` | Maven Surefire Plugin | Selects only unit tests matching the pattern |
| `-Dmaven.repo.local=/abs/path` | Maven Core | Uses the specified local Maven repository |
| `-Dapp.greeting=Hello` | Project-declared | Takes effect when used by POM/plugin/resource |

**Properties are not arbitrary names.** To determine which plugin parameters can be changed via `-D`, check the plugin goal documentation and the **User Property** field of that parameter.

Example reading Surefire plugin info:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-surefire-plugin -Dgoal=test -Ddetail
```

If the POM only writes:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
</plugin>
```

and declares `maven.compiler.release` in `<properties>` as in the sample project, that property is typically the right way to change the target. However, if the POM has:

```xml
<configuration>
    <release>17</release>
</configuration>
```

then this is **a direct configuration**, which the plugin may treat as an explicitly specified value. Do not assert that `-Dmaven.compiler.release=11` can always replace a hardcoded `17`. If you intentionally want to allow overriding, pass the property into the configuration:

```xml
<configuration>
    <release>${maven.compiler.release}</release>
</configuration>
```

The configuration snippets shown above are **sub-elements** of the Compiler Plugin, not a complete POM. Also, requesting `--release` does not mean Maven automatically switches to a different JDK: the JDK running Maven must still support the requested target.

## 8. Precedence: Understand Where Expressions Resolve Rather Than Memorizing a Global Formula

Consider the `app.greeting` property declared in the POM as `Xin chào`.

| Scenario | Value Used by Resource Filtering in Example |
| --- | --- |
| Default POM only | `Xin chào` |
| Run with `-Dapp.greeting=Hello` | `Hello` |
| Run with `-Dapp.greeting="Chào bạn"` | `Chào bạn` |
| Profile sets `app.greeting=Chào từ profile` and is active, no CLI override | Value from the active profile, per the effective model/profile |
| Profile active and CLI passes `-Dapp.greeting=Hello` | `Hello` for resource filtering in the example |

Verify in practice when multiple profiles declare the same key. Maven merges the model, inherits from the parent POM, and computes active profiles; the final result also depends on where the property is used. For **resource filtering**, user properties generally take precedence over project properties. However, a fixed XML field, information computed by Maven Core, a plugin that does not support the property, or a step that does not reference that value cannot be changed simply by naming `-D` after the field.

A counterexample:

```xml
<groupId>dev.example</groupId>
<artifactId>property-demo</artifactId>
<version>1.0.0-SNAPSHOT</version>
```

Running:

```bash
mvn -Dproject.version=9.9.9 help:evaluate -Dexpression=project.version -q -DforceStdout
```

Do not treat `-Dproject.version=9.9.9` as a command to edit artifact coordinates in the POM: `project.version` is a **model access expression**. Setting a user property with that same string name does not rewrite the declared `<version>1.0.0-SNAPSHOT</version>`. To vary versions across a pipeline, use a Maven-supported mechanism such as **CI-friendly versions** with a properly configured `${revision}` placeholder, or a reviewed version-update workflow (e.g., Maven Versions Plugin).

Moreover, a misspelled CLI property can be accepted by Maven without error yet change nothing because no component reads it. Always verify via plugin results, processed resources, or the effective model.

## 9. Profiles (`-P`) vs. User Properties (`-D`)

A profile is a named set of configuration. It can be enabled via `-P<id>` or activation conditions (JDK, OS, property, file, etc.). A profile can contribute dependencies, plugins, repositories, and properties.

Add an example **sub-snippet at the `<project>` level in the POM**:

```xml
<profiles>
    <profile>
        <id>demo</id>
        <properties>
            <app.greeting>Chào từ profile</app.greeting>
        </properties>
    </profile>
</profiles>
```

Now run:

```bash
mvn -Pdemo clean process-resources
```

When the `demo` profile is active, the example resource will contain:

```properties
greeting=Chào từ profile
```

If you also add the CLI property:

```bash
mvn -Pdemo "-Dapp.greeting=Chào từ CLI" clean process-resources
```

In resource filtering, the output will be:

```properties
greeting=Chào từ CLI
```

**Key difference:** `-Pdemo` activates an entire profile (which can alter structure and plugins), while `-Dapp.greeting=...` only sets a property. Passing `-Ddemo=true` does not mean activating a profile whose ID is `demo`.

That said, a profile **can be activated by a property if the POM explicitly declares an activation condition**:

```xml
<activation>
    <property>
        <name>env.demo</name>
        <value>true</value>
    </property>
</activation>
```

If placed inside a profile, Maven can activate the profile when called with `mvn -Denv.demo=true ...`. This is an explicit profile mechanism; it is not an automatic feature linking `-D` to profile names. Check active profiles with:

```bash
mvn help:active-profiles
mvn -Pdemo help:active-profiles
```

**Note:** profile characteristics are resolved while building the model. Do not assume a property produced by profile A can always activate profile B the same way across all Maven versions. When explicit control is needed, prefer direct `-P` activation or documented conditions.

## 10. Settings, Environment Variables, and Model: Where `-D` Is Not a Substitute

Do not confuse `-D` with changing other Maven inputs:

- **Settings:** `mvn -s settings-ci.xml verify` selects user settings, such as mirror, proxy, or credentials configuration. An ordinary user property cannot replace an entire settings file.
- **Local repository:** `mvn "-Dmaven.repo.local=/abs/maven-cache" test` is a **special property understood by Maven Core**; it is not a project-defined custom name. On Windows, use a valid local machine path.
- **POM:** `mvn -f subproject/pom.xml verify` selects the build model file. `-Dpom.xml=...` is not equivalent.
- **Environment/JDK:** `JAVA_HOME` and toolchain/JDK setup determine which Java tools can be used. `-Djava.version=21` is not a way to install or switch the actual JDK.
- **Dependency/plugin versions:** when a version is hardcoded in the POM, `-Dsome.version=...` only works if the configuration actually references `${some.version}` in a Maven-supported position.
- **Repository access:** tokens, permissions, and repository URLs belong to settings/CI/remote server; an arbitrary `-D` name does not grant Maven permissions.
- **Plugin configuration:** values without a User Property may need to be configured directly in the POM or via a profile.

For sensitive values, avoid passing tokens as `-Dpassword=...` on the CLI because they can leak in shell history, process listings, or logs. Use secret vaults and secure injection methods provided by the CI platform.

## 11. How to Inspect What Value Maven Actually Uses

### 11.1. Inspecting One Expression with the Help Plugin

From the directory containing `pom.xml`:

```bash
mvn help:evaluate -Dexpression=app.greeting -q -DforceStdout
```

Using the example POM with no overriding profile, the output is:

```text
Xin chào
```

When adding a user property:

```bash
mvn "-Dapp.greeting=Hello" help:evaluate -Dexpression=app.greeting -q -DforceStdout
```

Expected result:

```text
Hello
```

Help Plugin commands may need to download plugins/dependencies on first run. Actual console output may include launcher messages, especially if an IDE or wrapper adds logs; what matters is the expression value returned by the Help Plugin.

### 11.2. Viewing Effective POM and Active Profiles

```bash
mvn help:effective-pom
mvn -Pdemo help:effective-pom
mvn -Pdemo help:active-profiles
```

`help:effective-pom` shows the model after processing inheritance and active profiles. However, **do not treat a line of XML appearing in the effective POM as the sole proof of a plugin's runtime effect**: some user properties are read directly by a plugin during goal execution; they may not alter every displayed XML field.

Use `help:describe` to find User Properties published by a plugin, and run the actual goal to observe the generated result:

```bash
mvn "-Dapp.greeting=Chào thử" clean process-resources
```

Then open `target/classes/application.properties` to verify the line `greeting=Chào thử`. That is direct evidence of the value processed by the Resources Plugin.

If deep debugging is needed:

```bash
mvn -X "-Dapp.greeting=Hello" test
```

`-X` prints extensive logs that may include internal URLs or environment details; do not share raw logs publicly.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `-Dapp.greeting=...` has no effect | Resource filtering not enabled or wrong property name | Check `<filtering>true</filtering>`, placeholder, and property name |
| String with spaces causes "Unknown lifecycle phase" error | Shell split the value into multiple arguments | Quote the entire `"-Dapp.greeting=..."` |
| Vietnamese text has broken accents when Java reads resource | Used `Properties.load(InputStream)`, incompatible with UTF-8 | Read with `InputStreamReader(..., UTF_8)` |
| Thought `-Dfoo=bar` changed `<artifactId>` | `foo` is not used by model/plugin to set `artifactId` | Use model configuration or a supported versioning mechanism |
| `-Dmaven.compiler.release` is ignored | Plugin has direct configuration, wrong property name, or older plugin | Check actual config, plugin docs, debug logs |
| `-DskipTests` passed but tests still fail compilation | `skipTests` normally skips running tests, not `test-compile` | Fix tests or understand `maven.test.skip`; do not disable tests to bypass QA |
| `-Pdemo` does not activate | Wrong profile ID or profile not declared within Maven's active scope | Check `help:active-profiles` |
| `-Ddemo=true` does not enable profile `demo` | Profile does not declare property activation | Use `-Pdemo` or add the proper activation |
| Value changes only in JAR, not in running application | Resource filtering happens at build time, not runtime | Rebuild and run the new artifact |
| Argument works on Bash but fails in PowerShell | Quoting and variable expansion rules differ | Use syntax appropriate for the shell |
| Tried to change local repo with a custom-named property | Maven only recognizes special key `maven.repo.local` | Use `-Dmaven.repo.local=...` or settings |
| Different CI machines yield different results | Different user properties passed, or different JDK/plugin/profiles | Record CI command, effective config, and tool versions |

Do not conclude "Maven ignored `-D`" simply because `pom.xml` was not edited. **User properties take effect during the build session**, while the source POM stays untouched. Check the right outputs: filtered resources, plugin parameters, or test reports.

## 13. Self-Check Exercises

1. Run `mvn clean package` and confirm Java prints `Xin chào, Lan!`. Check `src/main/resources/application.properties` and `target/classes/application.properties`; which file contains the placeholder?
2. Run `mvn "-Dapp.greeting=Chúc mừng" clean package` and then run `App`. Predict the string `Chúc mừng, Lan!` and explain each step of how the value traveled.
3. Re-run `mvn clean package` without `-D`; prove that the value reverts to the default even though the POM was never modified.
4. Add the `demo` profile from section 9, test `-Pdemo`, and test `-Pdemo -Dapp.greeting=Hello` together; compare the filtering results.
5. Change `@app.greeting@` to `@app.greetng@` (typo) in the test resource. Why does `-Dapp.greeting=...` no longer substitute in the right place? Restore the correct name after testing.
6. Set `-Dmaven.compiler.release=11` while using JDK 17 and Java sources that only use APIs supported since Java 11; observe whether it compiles. Explain why this does not mean switching the JVM running Maven.
7. Run `mvn help:evaluate -Dexpression=app.greeting -q -DforceStdout` and the command with `-Dapp.greeting=Hello` added. Compare the two values.
8. Find a parameter of the Surefire Plugin in the documentation, note its exact **User Property**, and state which goal(s) it affects.
9. A colleague says "adding `-Dproject.version=2.0` is enough to release version 2.0" while the POM hardcodes `<version>1.0.0-SNAPSHOT</version>`. Explain why that claim is unfounded and how to verify artifact coordinates.

## 14. Summary and References

Remember three rules: **(1)** use `-Dkey=value` to provide a user property **for that Maven invocation**; **(2)** a property only takes effect when Maven/model/plugin/resource actually consumes it; **(3)** for structural settings, profiles, settings, and hardcoded plugin values, check how overrides are supported instead of assuming `-D` changes everything.

Official documentation sources:
- [Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [Maven Compiler Plugin — Setting release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Maven Help Plugin — Goals and Usage](https://maven.apache.org/plugins/maven-help-plugin/plugin-info.html)
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
