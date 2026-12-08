# Declaring Properties and Reusing Values with `${...}` Expressions in Maven

## 1. What Are Properties Used For in the Maven Model?

In Maven, a **property** is a named value used for reuse in build configuration. Instead of repeating a dependency version, Java level, or application display name multiple times, you declare the value in one place and reference it using the **`${property.name}`** expression.

Example excerpt in `pom.xml`:

~~~xml
<properties>
    <java.release>17</java.release>
    <junit.version>5.11.4</junit.version>
</properties>
~~~

Elsewhere in the same POM, you can write:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
~~~

Maven uses `5.11.4` when processing the dependency because `junit.version` has been defined. Similarly, `${java.release}` can be used in a parameter of the Maven Compiler Plugin.

**Three points to remember right away:**

1. `<properties>` belongs to the **Project Object Model (POM)** and typically holds build values that can be shared.
2. `${...}` is interpolation syntax evaluated when **Maven processes the model/configuration**; Java itself does not understand it as Java syntax.
3. Replacing `${...}` inside a **resource file** such as `app.properties` is a different step, called *resource filtering*; it only happens when the directory/file is configured to allow filtering.

Do not confuse `<properties>` in a POM with Java's `java.util.Properties`: both are ways of working with key-value pairs, but one belongs to the Maven build process, while the other is an API for the program to read data at runtime.

## 2. Common Property Sources

Maven can retrieve values from multiple sources. The reference form helps distinguish them:

| Source | Example Expression | Meaning |
| --- | --- | --- |
| Custom declaration in `<properties>` | `${app.title}`, `${junit.version}` | Values named by the project/parent/profile |
| Project model fields | `${project.groupId}`, `${project.artifactId}`, `${project.version}` | Current coordinates and metadata of the project |
| Project directory | `${project.basedir}` | Root directory of the current project |
| Environment variables | `${env.JAVA_HOME}`, `${env.PATH}` | Values from the Maven process's environment |
| Maven settings | `${settings.offline}` | Corresponding information in `settings.xml`, when supported by the model |
| Java system properties | `${java.home}`, `${user.home}` | Properties of the JVM running Maven |
| CLI arguments | `mvn -Dapp.title=DemoCLI package` | Value provided by the user for that specific run |

Some names are **paths in the model** (`project.version`), not arbitrary keys that must be declared in `<properties>`. For example, if a POM has `<version>1.0.0</version>`, then `${project.version}` represents `1.0.0` for the current project. With inherited modules, model values correspond to the module currently being processed, not automatically to the version of every other module.

The dot in a custom property like `junit.version` is **part of the key name** and does not require creating nested XML tags. Case matters: `${app.title}` and `${app.Title}` should not be treated as the same key. For environment variables, differences in naming and how the operating system normalizes variables can also affect the result; check the actual environment running Maven.

**Do not treat `${java.version}` and `${maven.compiler.release}` as the same:** `java.version` can be a Java system property describing the JVM running Maven or a project-defined key (depending on context); whereas `maven.compiler.release` is supported by the Compiler Plugin to configure the target Java level. Declaring `<maven.compiler.release>17</maven.compiler.release>` does not automatically install JDK 17.

## 3. Java 17 Hands-On Project: Declare Once, Use in Many Places

Let's create the `properties-lab` project. It demonstrates simultaneously:

- Declaring properties to control the Java level and JUnit version.
- Using `${junit.version}` in a dependency declaration.
- Using `${app.title}` and `${project.version}` in a configuration file **filtered at build time**.
- Running Java to read the resulting file with `java.util.Properties` to see the actual values.
- Trying to change `app.title` via a `-D` argument without editing the POM.

Directory structure:

~~~text
properties-lab/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/example/App.java
    │   └── filtered-resources/app.properties
    └── test/
        └── java/example/AppTest.java
~~~

The `filtered-resources` directory is placed separately on purpose so that only the text file needing replacement is filtered. Images, fonts, binary files, or resources with a framework's own `${...}` syntax should not be filtered accidentally.

### 3.1. Full `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example</groupId>
    <artifactId>properties-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
        <app.title>Ứng dụng Maven</app.title>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
            </resource>
            <resource>
                <directory>src/main/filtered-resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>app.properties</include>
                </includes>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation of key parts:

- `<junit.version>5.11.4</junit.version>` is a custom-declared key, used at `<dependency><version>${junit.version}</version>`.
- `<maven.compiler.release>17</maven.compiler.release>` is a property **directly recognized by the Compiler Plugin**; there is no need to add `<release>${maven.compiler.release}</release>` in this example.
- `<project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>` sets the encoding when the compiler/resources plugins use this property.
- `<app.title>Ứng dụng Maven</app.title>` is a **project-named** property; Maven does not automatically use that name to rename the artifact or print it to the console.
- With `<filtering>true</filtering>` specifically on `src/main/filtered-resources`, the Maven Resources Plugin replaces recognized placeholders when copying the file into `target/classes`. The `src/main/resources` directory, if present, is copied without filtering.
- The three plugins have specific versions so the example is easy to reproduce; the versions here are for illustration rather than claiming they are the latest.

### 3.2. Resource Source File with `${...}` Expressions

Create `src/main/filtered-resources/app.properties` with this **exact** content:

~~~properties
display.name=${app.title}
build.version=${project.version}
artifact.id=${project.artifactId}
~~~

These expressions are **not yet** the final values. When running `mvn process-resources` or a later phase such as `package`, the Maven Resources Plugin processes and creates `target/classes/app.properties` equivalent to:

~~~properties
display.name=Ứng dụng Maven
build.version=1.0.0
artifact.id=properties-lab
~~~

The example content above is the **expected result of the filtering process**. The project property `app.title` produces the display name, while `project.version` and `project.artifactId` come from the current POM. Maven does not edit the source file in `src/main/filtered-resources`; it creates a processed copy in the output directory.

If filtering is not enabled, the file is simply copied and will usually still contain the literal string `${app.title}`. Therefore, seeing a placeholder appear in `target/classes/app.properties` is a sign to check the filtering configuration or property name.

### 3.3. Java Program Reading the Filtered Result

Create `src/main/java/example/App.java`:

~~~java
package example;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static Properties loadConfig() throws IOException {
        Properties properties = new Properties();
        try (InputStream input = App.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing app.properties");
            }
            try (InputStreamReader reader =
                    new InputStreamReader(input, StandardCharsets.UTF_8)) {
                properties.load(reader);
            }
        }
        return properties;
    }

    public static void main(String[] args) throws IOException {
        Properties config = loadConfig();
        System.out.println(config.getProperty("display.name"));
        System.out.println("version=" + config.getProperty("build.version"));
    }
}
~~~

The code uses `Properties.load(Reader)` with `StandardCharsets.UTF_8` to accurately read the Vietnamese string in the example. The traditional `Properties.load(InputStream)` interprets bytes as ISO-8859-1, so it would not be equivalent if the resource contains UTF-8 Unicode such as `Ứng dụng Maven`.

Java only sees **the copy of `app.properties` copied onto the classpath**. The `App` class does not call Maven and does not parse `${...}` at runtime; all interpolation was performed earlier by Maven at build time.

### 3.4. Unit Test Verifying the Generated Properties

Create `src/test/java/example/AppTest.java`:

~~~java
package example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.io.IOException;
import java.util.Properties;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void readsFilteredProperties() throws IOException {
        Properties config = App.loadConfig();

        assertNotNull(config.getProperty("display.name"));
        assertFalse(config.getProperty("display.name").isBlank());
        assertEquals("1.0.0", config.getProperty("build.version"));
        assertEquals("properties-lab", config.getProperty("artifact.id"));
    }
}
~~~

The test does not lock the display name to a fixed string, because the next section will replace it using `-Dapp.title=DemoCLI`. The test still verifies that the data has a value and that the version/artifact match the model. JUnit uses a test-scoped dependency; when running `java -cp target/classes example.App`, JUnit does not need to be loaded.

### 3.5. Build and Observe Output

In the directory containing the POM:

~~~bash
mvn -B -ntp clean package
java -cp target/classes example.App
~~~

Requires JDK 17+ and a working Maven installation. With the files as above, Maven runs the resources, compile, test, and jar goals; a valid build ends with `BUILD SUCCESS`.

**Exact stdout of the second Java command:**

~~~text
Ứng dụng Maven
version=1.0.0
~~~

Note that `mvn clean package` **does not automatically invoke** `App`'s `main` method. Those two lines only appear when the separate `java` command is run. You can inspect the filtered file using a file-reading tool on `target/classes/app.properties` and compare it with the source version to clearly see the substitution.

## 4. Overriding a Property Per Run with `-D`

You do not need to edit the POM to change the display name in a test build:

~~~bash
mvn -B -ntp -Dapp.title=DemoCLI clean package
java -cp target/classes example.App
~~~

In this example, the Maven Resources Plugin receives a **user property** from the command line; for resource filtering, the `-Dapp.title=DemoCLI` value takes precedence over the POM's default `<app.title>Ứng dụng Maven</app.title>`. The output file therefore contains `display.name=DemoCLI`.

Stdout of the program after the new build command:

~~~text
DemoCLI
version=1.0.0
~~~

`-Dkey=value` must be passed intact as a single argument. For values containing spaces, quoting depends on the shell—for instance, on Bash use `'-Dapp.title=Demo CLI'`. In Windows PowerShell, wrap the entire argument in double quotes: `"-Dapp.title=Demo CLI"`. If using Maven Wrapper, options are still received by Maven in the same way.

**Scope of change:** `-D` only supplies a value for that Maven execution; it does not modify the source `pom.xml`. Even so, the new value **can be packaged into the artifact** when resource filtering occurs. If building in CI, record the set of non-sensitive properties used to ensure the artifact has the right configuration for the environment.

Do not generalize the precedence rules of resource filtering to every Maven model case: special expressions like `${project.*}`, parent/child resolution, and certain elements processed early by Maven have their own rules. In particular, do not expect `-Dproject.version=...` or `-DartifactId=...` to be a standard way to change project coordinates.

## 5. Distinguishing POM References from Resource File Filtering

There are two very different scenarios for using `${...}`:

| Scenario | Where the Expression Lives | Who Processes It? | When? |
| --- | --- | --- | --- |
| Property interpolation in POM | E.g., `<version>${junit.version}</version>` of a dependency | Maven model builder/configuration | While reading, building the model, and configuring goals |
| Resource filtering | E.g., `display.name=${app.title}` | Maven Resources Plugin/Maven Filtering | When copying text sources marked `filtering=true` |
| Value in Java code | E.g., `String text = "${app.title}";` | Nobody replaces it automatically just because Maven is used | Java receives a literal string unless another mechanism is configured |
| Value in framework runtime config | E.g., Spring placeholder `${PORT:8080}` | The framework may process it at startup | Runtime, **not automatically** Maven |

If you write `${app.title}` in a Java file and compile normally, Maven **does not replace string literal contents** in Java code. Similarly, an `application.properties` file containing placeholders processed by Spring at runtime should not necessarily have Maven filtering enabled. Two layers can share the same syntax and cause unintended substitutions.

**Recommendation:** only filter text files that truly need build-time values, or use a separate delimiter such as `@app.title@` for Maven in an explicitly configured directory. Do not enable filtering wholesale across the entire resources tree just to replace a single value.

## 6. Using Values from Project, System, Environment, and Settings

Some common examples inside a POM or plugin configuration:

~~~xml
<properties>
    <build.label>${project.artifactId}-${project.version}</build.label>
    <source.root>${project.basedir}</source.root>
</properties>
~~~

`${project.basedir}` commonly helps express paths relative to the current project. In a multi-module reactor, the project/module currently executing has its own `project.basedir` and `project.artifactId`. Avoid hardcoding absolute paths from a developer's machine into the POM.

Examples of `env` and Java system properties:

- `${env.JAVA_HOME}`: the environment variable value seen by the Maven process, if set.
- `${env.CI}`: an environment variable depending on the CI system; it may not exist at all on a local machine.
- `${java.home}`: the Java home path of the JVM running Maven; it does not necessarily match the `JAVA_HOME` variable character for character.
- `${settings.offline}`: the offline setting value in the effective Maven settings.

**Do not rely on the existence of optional environment variables.** If no value is present or the reference name is misspelled, a placeholder may not be replaced the way you expect. Use an explicitly declared default in the POM/profile or fail the build with an appropriate validation rule if the input is required.

Built-in project expressions like `${project.version}` do not require adding `<project.version>` inside `<properties>`; they reflect the Maven model. If you want to expose the version to Java at runtime, filter it through a resource as in the example rather than expecting Java to query the POM itself.

## 7. Properties in Parent POMs and Multi-Module Projects

With multi-module projects, `<properties>` in the **parent POM** is where some shared configurations are managed, and child modules can inherit values when declaring `<parent>`. Example snippet in parent:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <junit.version>5.11.4</junit.version>
</properties>
~~~

A child module that does not redeclare it can still use:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>${junit.version}</version>
    <scope>test</scope>
</dependency>
~~~

If a child module **does redeclare** `<junit.version>...</junit.version>`, the child model's value can replace the inherited value. Use this override capability intentionally, because if modules use incompatible dependency versions, the build can become hard to diagnose.

Distinguish between:

- **Inheritance**: the child module declares `<parent>`; used to inherit configuration and properties according to Maven rules.
- **Aggregation**: the root project lists `<modules>`; the Maven Reactor uses this list to build the modules. Having a module in `<modules>` **does not automatically** make that module inherit properties from the aggregator.

For many dependency versions, `<dependencyManagement>` and BOMs can be more suitable than declaring the same property in every module. Properties are useful for naming versions, but dependency management is the Maven mechanism that determines default dependency versions in child POMs when used properly.

## 8. Profiles and Environment-Specific Values

A Maven profile can contribute **properties** when activated. Example snippet added inside `<project>`:

~~~xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <app.title>Ứng dụng Maven DEV</app.title>
        </properties>
    </profile>
    <profile>
        <id>staging</id>
        <properties>
            <app.title>Ứng dụng Maven STAGING</app.title>
        </properties>
    </profile>
</profiles>
~~~

After adding this section to the demo POM and running:

~~~bash
mvn -B -ntp -Pdev clean package
java -cp target/classes example.App
~~~

Resource filtering will use the `app.title` value from the `dev` profile, because that profile is active. Expected output of the program:

~~~text
Ứng dụng Maven DEV
version=1.0.0
~~~

Depending on concurrently active profiles, inheritance, and user properties, determining the final value can be complex; **you should not activate multiple profiles that set the same key and guess the result**. To see which profiles are actually enabled, run `mvn help:active-profiles`; to see the combined POM configuration, use `mvn help:effective-pom`.

Profiles should describe manageable build differences; environment secrets and credentials should not be committed into POM properties. Release/CI environments should clearly define allowed profiles and verify the corresponding artifacts.

## 9. Checking What Value a Property Interpolates To

When Maven produces unexpected results, do not randomly edit multiple keys. Identify the **final value**, **where it is used**, and the **transformation step**.

### Using the Maven Help Plugin

Examples:

~~~bash
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
mvn help:evaluate -Dexpression=app.title -q -DforceStdout
~~~

The first command inspects the `project.version` model value; the second inspects the `app.title` property. Expected output of each command, when run from the example project directory with no profile or `-D` override enabled:

~~~text
1.0.0
~~~

and:

~~~text
Ứng dụng Maven
~~~

Note: `help:evaluate` is a goal of the Maven Help Plugin, not a Java command; on the first run Maven may need to download the plugin. Display formatting depends on the plugin version and `-q`/`-DforceStdout` flags, but the evaluated result is what needs checking.

To view the effective model:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

The `effective-pom.xml` file helps inspect inheritance, plugin configuration, and participating profiles; it is a **file generated by a diagnostic command**, not a source POM file, so it does not need to be committed. The output file may contain internal metadata or paths; review it before sharing.

### Inspecting the Actual Filtered File

With the example in section 3:

1. Read `src/main/filtered-resources/app.properties` and confirm the `${...}` placeholders are still there.
2. Run `mvn -B -ntp clean process-resources`.
3. Read `target/classes/app.properties`; you should see the substituted values.
4. Run `mvn -B -ntp test` or `package`; the unit test verifies the file exists and key contents are not wrong.
5. Run Java from `target/classes` if you want to know what values the program receives.

If the source is right but the output is still `${app.title}`, check `<filtering>true</filtering>`, resource paths, includes/excludes, which plugin ran, key spelling, and the profile/`-D` in use. If the output is right but Java reads the wrong value, check the classpath and `getResourceAsStream` path before rushing to edit the POM.

## 10. Interpolation Limits: Not Every Location Allows `${...}`

Use properties where Maven permits them, most commonly:

- Dependency versions and plugin parameters.
- Java release, source encoding, report names, or build options.
- Value names used in filtered text files.
- Configuration values shared by a parent/profile.

**Do not assume every XML element can be replaced with an arbitrary property.** Maven needs to know certain parts of the project model **before** it can fully resolve properties, especially parent coordinates, `artifactId`, and Reactor participation info. Writing `<artifactId>${my.artifact}</artifactId>` or `<parent><version>${my.version}</version></parent>` is not a safe general strategy. Maven has a dedicated **CI-friendly versions** mechanism with special placeholders `${revision}`, `${sha1}`, `${changelist}`; to use it, you must understand its specific rules and use appropriate POM flattening/publishing when releasing.

Do not create self-referencing property chains like `<a>${a}</a>` or cycles `a→b→a`: they produce no useful value and can cause errors or unresolved placeholders. Do not cram business logic into property expressions; Maven property interpolation is not a programming language with conditionals or loops.

A `${...}` expression left intact in logs or artifacts is usually a sign to check the property source, whether Maven supports interpolation there, and when the plugin executes.

## 11. Protecting Resources and Sensitive Data

Resource filtering is an operation that **writes values into an artifact**. If you filter a token or password into `app.properties`, the secret can be packaged directly into the JAR/WAR and subsequently stored across repositories, container images, or user machines. Therefore:

- **Do not put tokens/passwords in `<properties>` of a committed POM**, and do not pass raw secrets via `-Dsecret=...` if they can leak into shell history, process lists, or CI logs.
- For information that must remain secret at runtime (DB credentials, API keys), use the runtime environment's secret store/secret injection rather than baking it into a shared artifact.
- Do not enable filtering for binary files such as images, fonts, or JARs: byte transformations can corrupt them.
- If a framework uses `${...}` syntax at runtime (e.g., Spring configuration), separate runtime files from Maven-filtered files or use a distinct Maven delimiter such as `@app.title@` and configure the delimiter explicitly.
- When opening `effective-pom.xml`, `mvn -X`, or output resources, check for internal URLs, paths, accounts, and sensitive parameters before sharing.

If you need a separate `@...@` delimiter for resources, you can configure the Maven Resources Plugin (the illustrative snippet **goes inside** `<plugin><configuration>`, not a complete POM):

~~~xml
<delimiters>
    <delimiter>@</delimiter>
</delimiters>
<useDefaultDelimiters>false</useDefaultDelimiters>
~~~

Then filtered files can use `display.name=@app.title@` instead of `${app.title}`; meanwhile, framework placeholders like `${PORT:8080}` will not be processed by Maven Filtering via the default `${...}` delimiter. This is a way to reduce conflicts when two tools share the same placeholder syntax. Apply it consistently only to the resources that need filtering.

## 12. Common Errors and How to Handle Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Dependency reports invalid version or `${lib.version}` fails to resolve | Misspelled property, missing, or not in the effective model | Check `<properties>`, parent/profile; try `help:evaluate` |
| Artifact contains literal `${app.title}` | Resource is not filtered, path does not match, or key does not exist | Check `<resources>` configuration and `target/classes` |
| Java prints old display name | Not rebuilt, reading old classpath, missing `-D`, or different profile | Run `clean package`, compare with the filtered output file |
| CLI `-Dapp.title=...` has no effect | Different key, shell split the argument, reference site does not use that key | Check full command, `help:evaluate`, filtered file |
| `platform encoding` warning or corrupted Vietnamese text | Source/resource encoding differs from Java reader | Set UTF-8 and use `Properties.load(Reader)` |
| `maven.compiler.release=17` but compiler does not support it | JDK used by Maven is too old or plugin is incompatible | Check `mvn -version`, plugin, toolchain |
| Child module does not receive root POM property | Only `<modules>` is configured, no matching `<parent>` | Distinguish aggregation from inheritance |
| Value changes unexpectedly in CI | `-D` passed, active profile, different system/env | Record non-sensitive config, inspect effective POM/profiles |
| Framework runtime placeholder replaced unintentionally | Maven filtering and framework both use `${...}` | Separate resources or change delimiter exclusively for Maven |
| Image file or binary data corrupted | Binary file accidentally filtered | Filter text only; keep binaries in unfiltered resources |

A helpful practice: change **one factor at a time**, checking `help:evaluate` and `target/classes` before running the entire application. Once resource filtering is in place, compare the **source file** and **output file**, because reading `pom.xml` alone is not enough to prove the artifact contains the right value.

## 13. Self-Check Exercises

**Question 1.** A POM has `<junit.version>5.11.4</junit.version>`. Write the expression to reuse it in a dependency.  
**Answer:** `<version>${junit.version}</version>`.

**Question 2.** A project declares `<version>1.0.0</version>`. To write the current version into a filtered file, what should you use?  
**Answer:** `${project.version}`, with no need to add a custom key to duplicate the version.

**Question 3.** `src/main/resources/app.properties` has `title=${app.title}` but Maven only performs a normal copy. Does the file in `target/classes` have the display name yet?  
**Answer:** Not yet. Without `filtering=true`, placeholders are normally copied verbatim.

**Question 4.** Why does Java in the example use `Properties.load(Reader)` instead of `Properties.load(InputStream)`?  
**Answer:** To explicitly read a UTF-8 file containing Vietnamese characters; the traditional `InputStream` overload uses ISO-8859-1.

**Question 5.** To test the display name `DemoCLI` without editing the POM, what do you run?  
**Answer:** `mvn -Dapp.title=DemoCLI clean package` and then inspect the resource/output. The `-D` flag does not modify the POM.

**Question 6.** Does a module listed in an aggregator's `<modules>` without declaring the corresponding parent automatically inherit the aggregator's properties?  
**Answer:** No. Aggregation and inheritance are different.

**Question 7.** Should you put a database password into a POM property and filter it into a JAR?  
**Answer:** No. The value can be packaged into the artifact and leaked via repos/logs; use a secret store/runtime injection.

**Question 8.** A framework has `${PORT:8080}` to process at runtime. How do you avoid Maven replacing it accidentally?  
**Answer:** Do not filter that runtime file, or configure the Maven Resources Plugin to use a separate delimiter like `@...@` on files that need filtering.

## 14. Checklist When Using Properties in a Project

- [ ] Use clear, consistent key names, such as `junit.version`, `app.title`.
- [ ] For project metadata, prefer `${project.version}`, `${project.artifactId}` instead of duplicating values.
- [ ] Declare dependency versions in `<properties>` or manage via `<dependencyManagement>` when appropriate.
- [ ] Pin important plugin versions and verify the Java release matches the JDK.
- [ ] Distinguish property interpolation in the POM from resource filtering in `src/main/*`.
- [ ] Filter only necessary text files, avoiding binaries and runtime placeholders.
- [ ] Check values using `help:evaluate`, `help:effective-pom`, and files in `target/classes`.
- [ ] Verify the impact of CLI `-D`, profiles, and parent before releasing.
- [ ] Do not include secrets in the POM, `-D` commands, or distributed artifacts.
- [ ] Re-run `mvn clean test`/`package` and verify program output.

## Official Documentation

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): declaring `<properties>`, dependency references, inheritance, and project model.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): accessing `project.*`, `env.*`, `settings.*`, Java system properties.
- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html): enabling filtering, delimiters, encoding, and escaping.
- [Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html): `${...}` expressions, `@...@`, `-D`, resource directory configuration.
- [Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): evaluating a property expression in Maven.
- [Apache Maven — CI Friendly Versions](https://maven.apache.org/maven-ci-friendly.html): special case for revision/changelist placeholders in version.

**Summary:** `<properties>` centralizes configuration, and `${...}` lets Maven reuse values where interpolation is supported. When you want to pass values into application configuration files, select the right resources to **filter at build time**; when dynamic/secret data is needed at runtime, let the framework or runtime environment handle it rather than hardcoding it into the artifact.
