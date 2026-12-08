# Centralizing Project and Library Versions Using Properties in Maven

## 1. The Problem: A Single Version Repeated in Multiple Places

A Maven project can use many libraries, plugins, and modules. If every `pom.xml` hardcodes version numbers independently, upgrading quickly becomes an unsafe find-and-replace chore:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
~~~

If the same library is declared in five other modules, it is easy for module A to end up using `3.17.0` while module B uses `3.16.0`. When releasing a multi-module suite, a project might also have a new parent version while a child still points to an old artifact. Inconsistent plugin versions also cause CI/build discrepancies across different machines.

**Maven properties** let you define a value in one place and reference it with `${...}` in POM locations that support interpolation. However, merely grouping strings into `<properties>` **does not automatically** solve all version management. You must clearly distinguish:

- **Project version:** the GAV version of the artifact being built.
- **Library/dependency version:** the version of a library the application depends on.
- **Plugin version:** the version of a Maven tool used to build.
- **Parent/BOM version:** the version of a POM managing inheritance or a dependency catalog.
- **Resolved runtime dependency version:** the final version after mediation/dependency management.
- **Published POM version:** the coordinates consumers see upon install/deploy.

Goal of this lesson: design a **sensible single source of truth** for versions that need to stay synchronized; use `<properties>`, `<dependencyManagement>`, `<pluginManagement>`, `${project.version}`, and Maven CI-friendly `${revision}` in their proper roles; and verify effective versions with the Maven CLI, built JARs, and Java 17 tests.

## 2. Properties Are Interpolated Values, Not Dependencies

Example:

~~~xml
<properties>
    <commons.lang3.version>3.17.0</commons.lang3.version>
    <junit.jupiter.version>5.11.4</junit.jupiter.version>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Properties are **name/value pairs**. Maven allows referencing them:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>${commons.lang3.version}</version>
</dependency>
~~~

In the dependency's version element, `${commons.lang3.version}` is interpolated to `3.17.0`. However, **merely declaring a property does not make Maven download the library**. The artifact must actually appear in `<dependencies>`, or another plugin must validly reference it.

Quick distinction:

~~~text
<properties>
    <commons.lang3.version>3.17.0</commons.lang3.version>
</properties>
         |
         | interpolation
         v
<dependency><version>${commons.lang3.version}</version></dependency>
         |
         | Maven resolve
         v
org.apache.commons:commons-lang3:3.17.0
~~~

A property is **not a Maven profile**, not an OS environment variable, and not an in-application Java system property. The `${...}` syntax is POM/interpolation syntax; a Java application will not automatically read this variable via `System.getenv()` unless you explicitly pass or filter it into a resource/JVM.

## 3. Three Kinds of Versions That Must Be Managed Separately

| Category | Example | Appropriate Management Mechanism |
| --- | --- | --- |
| Main artifact version | `com.example:version-properties-demo:1.0.0-SNAPSHOT` | `<version>`; may use CI-friendly `${revision}` |
| Library version | `commons-lang3:3.17.0`, `junit-jupiter:5.11.4` | `<properties>` and `<dependencyManagement>` |
| Maven plugin versions | compiler 3.13.0, surefire 3.5.2 | `<pluginManagement>` and version properties when needed |
| Parent POM version | internal parent `1.0.0` | `<parent><version>...` or CI-friendly when appropriate |
| Imported BOM version | e.g., BOM `x.y.z` | `<dependencyManagement>` with `type=pom`, `scope=import` |
| Java target release | Java 17 | `<maven.compiler.release>17</maven.compiler.release>` |
| Tool/runtime version | JDK, Maven executable | Maven Wrapper/CI image/toolchains, **not installed by a POM property** |

**Do not merge unrelated versions into the same value** just because their names contain the word `version`. For example, `junit.jupiter.version` and `commons.lang3.version` are two independent products; do not use a single `<libraries.version>` property for both.

Property names should clearly state their target using a consistent convention:

~~~xml
<properties>
    <commons.lang3.version>3.17.0</commons.lang3.version>
    <junit.jupiter.version>5.11.4</junit.jupiter.version>
    <maven.compiler.plugin.version>3.13.0</maven.compiler.plugin.version>
    <maven.surefire.plugin.version>3.5.2</maven.surefire.plugin.version>
</properties>
~~~

Avoid overly generic names like `version`, `lib.version`, `latest`, or `foo` if the project has many dependencies. Meaningful names help PR reviewers spot the impact of an upgrade.

## 4. Property Interpolation in Dependency Versions

For a direct dependency:

~~~xml
<properties>
    <commons.lang3.version>3.17.0</commons.lang3.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>${commons.lang3.version}</version>
    </dependency>
</dependencies>
~~~

This is **valid**. The Maven model builder interpolates `${commons.lang3.version}` when constructing the effective model.

If a library appears in multiple child modules, repeating `<version>${commons.lang3.version}</version>` is better than hardcoding the number, yet still duplicates **the version declaration itself**. `<dependencyManagement>` can eliminate that repetition.

### 4.1. What Values Can a Property Hold?

Normally, a version property holds a **fixed version** such as `3.17.0`. Maven supports version requirement/range syntax in appropriate places, but using a range instead of a pinned version can make resolution results fluctuate with repository state and time.

Because the goal here is **reproducible version management**, prefer exact, tested/approved versions instead of letting CI pick “whatever is latest”. Do not treat `LATEST` or `RELEASE` as a safe upgrade policy.

### 4.2. `-D` Can Override a Property When Invoking Maven

~~~bash
mvn -B -Dcommons.lang3.version=3.16.0 clean verify
~~~

A Maven user property from the CLI can override a same-named POM property for that invocation. **It does not edit `pom.xml` on disk**: the next run without `-D` reverts to the default POM value.

Therefore, you must log non-sensitive overrides in CI logs/metadata if you want to reproduce an artifact. Builds from the same Git commit with different `-Dcommons.lang3.version` values can resolve different libraries and produce different artifacts.

## 5. Centralizing Dependency Versions with dependencyManagement

Placed in the parent POM or a POM managing versions:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons.lang3.version}</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Then a module that actually needs Commons Lang adds:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

No need to repeat `<version>`; Maven uses the managed version. For JUnit:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
</dependency>
~~~

In the management example above, scope `test` is also declared in `dependencyManagement` and is applied if the direct dependency does not override the scope.

**Common pitfall:** `<dependencyManagement>` only **manages how a dependency is resolved when it is actually used**; it does not add a dependency to the classpath by itself. If you only have dependencyManagement without `<dependencies>`, Java source still cannot import Commons Lang.

### 5.1. Why Still Use a Property If You Already Have dependencyManagement?

You can write:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is also a **single source of truth for that dependency** in the parent. A property adds value when:

- The same version is shared across multiple artifacts of the same family.
- The version must be referenced in plugin config, reports, or filtered resources.
- CI needs to intentionally override a dependency set via `-D`.
- A tool like Versions Maven Plugin needs to update the property directly.
- The organization has a convention for managing version names for auditing.

Do not turn every dependency into an extra property if doing so only hurts POM readability. You can manage versions directly inside dependencyManagement when each version is used in only one place and needs no CLI override.

## 6. Plugin Versions: pluginManagement Differs from dependencyManagement

Maven Compiler, Surefire, Resources, JAR, Shade, and other plugins **are not application dependencies**. They execute in the Maven build environment.

Use:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${maven.compiler.plugin.version}</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>${maven.surefire.plugin.version}</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

**`pluginManagement` manages plugin versions/configurations**, analogous to—but **not identical to**—dependencyManagement. It does not mean every plugin listed there is automatically activated at will.

A plugin invoked by the default lifecycle binding for the given packaging (such as Compiler/Surefire/JAR in `jar` packaging) can pick up its version from pluginManagement. For plugins without a default binding, you still must declare a goal/execution or invoke the goal directly.

For instance, a module wishing to run Exec Plugin must configure it in `<build><plugins>` or invoke its goal via CLI; a `<pluginManagement>` entry for Exec Plugin will not execute an external program by itself.

### 6.1. Why Not Use `<properties>` Alone?

A property such as:

~~~xml
<properties>
    <maven.surefire.plugin.version>3.5.2</maven.surefire.plugin.version>
</properties>
~~~

does not force Maven to use Surefire 3.5.2 unless **a plugin version configuration references that property**. A property only holds a value; `<pluginManagement>` or `<plugins>` applies it to the plugin.

### 6.2. Distinguishing Libraries/Runtime from Build Tools

| Declaration | Target | Effect |
| --- | --- | --- |
| `<dependencies><dependency>` | Project dependencies | Affects compile/test/runtime graphs |
| `<dependencyManagement>` | Manage dependency metadata | Selects version/scope for declared dependencies |
| `<build><plugins>` | Plugins actually used | Runs goals via lifecycle or explicit invocations |
| `<pluginManagement>` | Manage plugin versions/config | Applies when the plugin is used |
| `<properties>` | Shared values | Interpolated into the above configs when referenced |

**Do not put Maven Compiler Plugin in `<dependencies>` to “lock the compiler version”.** Nor put Commons Lang only in `<pluginManagement>` expecting Java code to compile.

## 7. Project Version: Do Not Use Arbitrary Property Names in Maven 3 `<project><version>`

This is the most important exception in this lesson.

You might think:

~~~xml
<properties>
    <application.version>1.0.0-SNAPSHOT</application.version>
</properties>
<version>${application.version}</version>
~~~

would behave identically to a dependency version. **Do not use this as a project version management pattern in Maven 3**: the Maven POM model imposes constraints on expressions in the project version field. Maven specifically supports the **CI-friendly versions** mechanism for three names:

- `${revision}`
- `${sha1}`
- `${changelist}`

Documented Maven example:

~~~xml
<version>${revision}</version>

<properties>
    <revision>1.0.0-SNAPSHOT</revision>
</properties>
~~~

CI-friendly support has existed since Maven 3.5.0-beta-1, and this lesson's demo uses **Maven 3.9.x** to avoid relying on overly old releases.

### 7.1. Using revision to Centralize Project Version

~~~xml
<project>
    ...
    <groupId>com.example</groupId>
    <artifactId>sample-app</artifactId>
    <version>${revision}</version>
    <properties>
        <revision>1.0.0-SNAPSHOT</revision>
    </properties>
</project>
~~~

This is a fragment, not a standalone XML POM. Via CLI:

~~~bash
mvn -Drevision=2.1.0-SNAPSHOT clean package
~~~

The artifact gets effective project version `2.1.0-SNAPSHOT` for that build run, assuming other configurations remain unchanged.

### 7.2. When changelist Is Needed (SNAPSHOT/release)

One possible pattern:

~~~xml
<version>${revision}${changelist}</version>

<properties>
    <revision>2.1.0</revision>
    <changelist>-SNAPSHOT</changelist>
</properties>
~~~

Default build produces: `2.1.0-SNAPSHOT`. Clearing changelist via CLI:

~~~bash
mvn -Dchangelist= clean package
~~~

can produce effective version `2.1.0`. This operation alone **is not a complete release process**: you must verify there are no snapshot dependencies, publish to the right repository, and handle tags/provenance/changelog and security gates.

`${sha1}` is the third supported placeholder in CI-friendly version strings; it **does not automatically compute the Git commit SHA**. If a value from CI is needed, the build pipeline must supply it to the property.

### 7.3. Do Not Arbitrarily Nest Other Properties Inside revision

Pattern:

~~~xml
<revision>1.0.0-${build.number}-SNAPSHOT</revision>
~~~

with `<version>${revision}</version>` **is not how Maven CI-friendly guarantees arbitrary one-level property expansion**. Maven documentation warns against using custom nested forms and expecting them to interpolate as intended. Provide the complete revision from CI, or use `${revision}${sha1}${changelist}` as supported by Maven.

**Do not treat `${revision}` as a Maven plugin.** It is a special version-handling mechanism in Maven Core.

## 8. Complete Hands-On Example: Managing All Versions in One POM

Let's build a Java 17 project featuring:

- `project.version` using `${revision}`.
- Commons Lang version using `${commons.lang3.version}`.
- JUnit Jupiter version using `${junit.jupiter.version}`.
- Compiler/Surefire/Resources/JAR plugins pinned via version properties.
- Dependency versions centralized in `<dependencyManagement>`.
- Plugin versions centralized in `<pluginManagement>`.
- A `.properties` resource filtered by Maven so the application displays **effective project and library versions**.
- Flatten Maven Plugin generating a safe publishable POM when using CI-friendly versions.
- Exec Maven Plugin to run Java `main` with Maven-resolved runtime dependencies.
- JUnit tests that run without hardcoding the project version so CLI overrides can be tested.

### 8.1. Project Structure

~~~text
version-properties-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/versioning/App.java
    │   └── filtered-resources/
    │       └── version-info.properties
    └── test/
        └── java/com/example/versioning/AppTest.java
~~~

`src/main/filtered-resources` is an **intentionally chosen folder** for filtering a single text file. We do not enable filtering for all binary assets in `src/main/resources`, avoiding corrupting images, fonts, zip files, certificates, or non-text files.

### 8.2. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>version-properties-demo</artifactId>
    <version>${revision}</version>
    <packaging>jar</packaging>

    <properties>
        <revision>1.0.0-SNAPSHOT</revision>

        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>

        <commons.lang3.version>3.17.0</commons.lang3.version>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>

        <maven.resources.plugin.version>3.3.1</maven.resources.plugin.version>
        <maven.compiler.plugin.version>3.13.0</maven.compiler.plugin.version>
        <maven.surefire.plugin.version>3.5.2</maven.surefire.plugin.version>
        <maven.jar.plugin.version>3.4.2</maven.jar.plugin.version>
        <exec.maven.plugin.version>3.7.0</exec.maven.plugin.version>
        <flatten.maven.plugin.version>1.8.0</flatten.maven.plugin.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>${commons.lang3.version}</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.jupiter.version}</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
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
            </resource>
        </resources>

        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>${maven.resources.plugin.version}</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>${maven.compiler.plugin.version}</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>${maven.surefire.plugin.version}</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>${maven.jar.plugin.version}</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>${exec.maven.plugin.version}</version>
                <configuration>
                    <mainClass>com.example.versioning.App</mainClass>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>flatten-maven-plugin</artifactId>
                <version>${flatten.maven.plugin.version}</version>
                <configuration>
                    <updatePomFile>true</updatePomFile>
                    <flattenMode>resolveCiFriendliesOnly</flattenMode>
                </configuration>
                <executions>
                    <execution>
                        <id>flatten</id>
                        <phase>process-resources</phase>
                        <goals>
                            <goal>flatten</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>flatten.clean</id>
                        <phase>clean</phase>
                        <goals>
                            <goal>clean</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is a **complete POM** for Maven 3.9.x. Several plugins have default phase bindings for `packaging=jar`; `pluginManagement` pins their versions. `exec-maven-plugin` does not bind any goal to the default lifecycle, so it **only runs when invoking `mvn exec:java`**. `flatten-maven-plugin` has executions at `process-resources` and `clean` as shown.

### 8.3. Reading the POM Layer by Layer

**Layer one — project version:**

~~~xml
<version>${revision}</version>
...
<revision>1.0.0-SNAPSHOT</revision>
~~~

Maven resolves the project's effective GAV to `com.example:version-properties-demo:1.0.0-SNAPSHOT` when there is no CLI override.

**Layer two — dependency versions:**

~~~xml
<commons.lang3.version>3.17.0</commons.lang3.version>
<junit.jupiter.version>5.11.4</junit.jupiter.version>
~~~

These values are used in dependencyManagement. The POM's `<dependencies>` entries do not need to repeat the versions.

**Layer three — plugin versions:** the `maven.*.plugin.version` properties are referenced from pluginManagement; Exec/Flatten are referenced from `<plugins>`. No property is automatically applied to a plugin unless `<version>${...}</version>` is declared.

**Layer four — resource filtering:** the source file `version-info.properties` contains placeholders and is interpolated by Resources Plugin at build time.

**Layer five — publication POM:** Flatten Plugin at `process-resources` creates `.flattened-pom.xml`, with `resolveCiFriendliesOnly` to resolve `${revision}`, `${sha1}`, `${changelist}` while preserving the rest of the POM, so install/deploy does not publish an unresolved project version.

### 8.4. File src/main/filtered-resources/version-info.properties

Create exactly:

~~~properties
project.version=${project.version}
commons.lang3.version=${commons.lang3.version}
~~~

This is the **source template**, not the final content in `target/classes`. With the default POM, after Resources Plugin filters it:

~~~properties
project.version=1.0.0-SNAPSHOT
commons.lang3.version=3.17.0
~~~

All values in the demo are ASCII, so reading the file via Java `Properties.load(InputStream)` is deterministic. If using version text with special characters, you must understand `.properties` syntax/escaping and not assume arbitrary Unicode strings are safe when concatenated directly.

### 8.5. File src/main/java/com/example/versioning/App.java

~~~java
package com.example.versioning;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Locale;
import java.util.Properties;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    private static Properties readVersionInfo() {
        try (InputStream in =
                App.class.getResourceAsStream("/version-info.properties")) {
            if (in == null) {
                throw new IllegalStateException(
                        "Missing /version-info.properties");
            }

            Properties values = new Properties();
            values.load(in);
            return values;
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    public static String normalize(String input) {
        return StringUtils.upperCase(
                StringUtils.trimToEmpty(input), Locale.ROOT);
    }

    public static String summary() {
        Properties values = readVersionInfo();
        return "Project: " + values.getProperty("project.version")
                + "\nLibrary: "
                + values.getProperty("commons.lang3.version")
                + "\nNormalized: " + normalize("maven");
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
~~~

Key points to understand:

1. `StringUtils` is a real class from Commons Lang; Maven retrieves it using the resolved dependency version.
2. `StringUtils.upperCase(..., Locale.ROOT)` ensures the uppercase output does not depend on the machine's default locale.
3. `App` cannot access the POM directly at runtime; the resource was **filtered at build time** to carry the version values.
4. `getResourceAsStream` reads the resource from the classpath, so running via Exec Maven Plugin works once compiled.
5. If the resource is missing, the code throws an exception instead of silently printing `null`.
6. `summary()` prints only **non-sensitive** versions; do not apply this printing pattern to passwords/tokens.
7. Because `\n` is used inside the Java string, the resulting string has three lines before `println` adds the trailing newline.

### 8.6. File src/test/java/com/example/versioning/AppTest.java

~~~java
package com.example.versioning;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AppTest {

    @Test
    void normalizesUsingLibrary() {
        assertEquals("MAVEN", App.normalize(" maven "));
    }

    @Test
    void filteredVersionsAreAvailable() {
        String result = App.summary();

        assertTrue(result.contains("Project: "));
        assertTrue(result.contains("Library: "));
        assertTrue(result.contains("Normalized: MAVEN"));
        assertFalse(result.contains("${"));
    }
}
~~~

Test 1 confirms Commons Lang actually participates in string processing. Test 2 confirms filtering produced content with no uninterpolated `${...}` left and that the app can read the resource on the classpath.

The tests **do not hardcode** versions `1.0.0-SNAPSHOT` or `3.17.0`, so they still pass when running Maven with valid CLI overrides. In a product requiring strict release control, you can add a dedicated version policy check against release metadata.

### 8.7. Build and Run

From the `version-properties-demo` directory:

~~~bash
mvn -version
java -version
mvn -B clean verify
~~~

With Maven 3.9+, Java 17+, and the required repositories, expected results:

- Maven resolves project version `1.0.0-SNAPSHOT`.
- Resources Plugin creates `target/classes/version-info.properties`.
- Compiler Plugin compiles `App.java` targeting release 17.
- Surefire runs **2 JUnit 5 test methods** and passes.
- Maven JAR Plugin produces `target/version-properties-demo-1.0.0-SNAPSHOT.jar`.
- Flatten Plugin creates `.flattened-pom.xml` for POM publication; source `pom.xml` remains the POM edited by developers.
- The command finishes with `BUILD SUCCESS` if tests and plugins succeed.

To run the program without manually assembling `java -cp` and locating each JAR in the local Maven repository:

~~~bash
mvn -q exec:java
~~~

**Three lines of stdout printed by `App`**, when using default properties:

~~~text
Project: 1.0.0-SNAPSHOT
Library: 3.17.0
Normalized: MAVEN
~~~

If the plugin/Maven prints additional logs, those are not part of the three lines of application stdout. The Exec Plugin goal `exec:java` runs the Java main class inside the Maven JVM with project dependencies on the classpath; the demo contains no `System.exit` or background tasks. Because no `Main-Class` manifest is added and Commons Lang is not bundled into the JAR, **do not claim `java -jar target/version-properties-demo-1.0.0-SNAPSHOT.jar` runs standalone**.

### 8.8. Inspect Versions via Maven CLI

~~~bash
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn -q help:evaluate -Dexpression=commons.lang3.version -DforceStdout
mvn -q help:evaluate -Dexpression=junit.jupiter.version -DforceStdout
~~~

Expected values respectively:

~~~text
1.0.0-SNAPSHOT
3.17.0
5.11.4
~~~

These are **three independent commands**, so the three lines above are the individual expected values, not the stdout of a single command. On some versions of Maven Help Plugin, the console may include extra formatting/logs; use `-DforceStdout` when extracting expression results.

`help:evaluate` shows the interpolated property; it **does not prove** the dependency resolver ultimately selected the exact same version if there is dependencyManagement, conflicts, classifiers, or other active profiles. To see the resolved version, check `dependency:tree` as well.

### 8.9. Testing Project and Library Version Overrides Together

~~~bash
mvn -B -Drevision=2.1.0-SNAPSHOT -Dcommons.lang3.version=3.16.0 clean verify
mvn -q -Drevision=2.1.0-SNAPSHOT -Dcommons.lang3.version=3.16.0 exec:java
~~~

**Stdout from App** after that build/exec run:

~~~text
Project: 2.1.0-SNAPSHOT
Library: 3.16.0
Normalized: MAVEN
~~~

Maven used:
- `revision=2.1.0-SNAPSHOT` for the project version.
- `commons.lang3.version=3.16.0` to resolve Commons Lang and filter the resource.
- `junit.jupiter.version=5.11.4` from the POM because it was not overridden.

**The `-D` flags here apply only to their respective invocations.** They do not overwrite `pom.xml`. Afterward, if you run `mvn clean verify` without `-D`, the effective versions revert to the defaults in the POM. Always use `clean` when you want to avoid stale resources/JARs producing misleading evidence.

## 9. How Are Properties Inherited Through a Parent POM?

In a multi-module build, place shared properties in the parent POM so child modules **inherit** them. Example parent:

~~~xml
<project>
    ...
    <groupId>com.example.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>${revision}</version>
    <packaging>pom</packaging>

    <properties>
        <revision>1.2.0-SNAPSHOT</revision>
        <commons.lang3.version>3.17.0</commons.lang3.version>
    </properties>
    ...
</project>
~~~

Child declares:

~~~xml
<parent>
    <groupId>com.example.platform</groupId>
    <artifactId>platform-parent</artifactId>
    <version>${revision}</version>
    <relativePath>../pom.xml</relativePath>
</parent>
<artifactId>application</artifactId>
~~~

These are **two POM fragments** illustrating the parent/child relationship, not two complete standalone POMs. Maven CI-friendly support for `${revision}` is also documented for the child's parent version.

**Points to remember:**

- The parent holds the property; the child inherits it per effective model rules.
- The parent can simultaneously be an aggregator via `<modules>`, but that is **a separate role**.
- The parent does not automatically add dependencies to children if it only has dependencyManagement.
- When a child uses `${commons.lang3.version}` in a valid config, it receives the resolved value in the effective model.
- A child can redefine a property of the same name; overrides must be intentional.
- CLI `-Dcommons.lang3.version=...` can affect multiple modules in the same reactor, so CI must evaluate system-wide impact.

### 9.1. Parent Does Not Equal Aggregator

A shared parent POM can be published and inherited by many repositories even if it has no `<modules>`. Conversely, an aggregator has `<modules>` to collect modules into a reactor, while the children might inherit from a different parent.

Therefore:

- **Inheritance** passes properties/dependencyManagement/pluginManagement down to children.
- **Aggregation** specifies the set of modules to build together.
- **Dependency** creates classpath/build graph relationships between modules.

These concepts cannot be replaced by a single property.

## 10. Managing Versions for Sibling Dependencies: Using `${project.version}`

A multi-module release often wants modules built under the same project version.

Suppose:

~~~text
parent version: 1.2.0-SNAPSHOT
shared-api:     1.2.0-SNAPSHOT
backend:        1.2.0-SNAPSHOT
~~~

`backend` depends on `shared-api`. In the `backend` child POM, the Maven CI-friendly guide recommends:

~~~xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>shared-api</artifactId>
    <version>${project.version}</version>
</dependency>
~~~

Here `${project.version}` is the **effective version of the current Maven project**. If backend and shared-api share the same version, it selects the matching sibling artifact.

**Do not use `${revision}` instead of `${project.version}` in a sibling dependency version per the Maven CI-friendly multi-module guide**, because interpolation/model-assembly limitations cause that pattern to fail. The Maven guide explicitly states the correct approach is `${project.version}`.

If siblings do not share the same version, do not use `${project.version}`; declare/manage the library's actual version, e.g., `${shared.api.version}` in dependencyManagement.

### 10.1. Diagram Pattern

~~~text
parent pom.xml
  <revision>1.2.0-SNAPSHOT</revision>
  <version>${revision}</version>
  <dependencyManagement>
      commons-lang3 -> ${commons.lang3.version}
  </dependencyManagement>
         |
         +--- shared-api/pom.xml (parent = ${revision})
         |
         +--- backend/pom.xml (parent = ${revision})
                |
                +--- dependency shared-api:${project.version}
                +--- dependency commons-lang3
~~~

The reactor knows to build `shared-api` before `backend` because of the **actual dependency**. Storing a version in a property without declaring a dependency does not create a reactor sorting edge.

## 11. Should `${project.version}` Be Used for Every Dependency?

**No.** `${project.version}` is only appropriate when the dependency genuinely shares the exact same release version as the current project—typically sibling modules in the same release train.

Semantically wrong example:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>${project.version}</version>
</dependency>
~~~

If the project is `1.2.0-SNAPSHOT`, Maven will attempt to find Commons Lang `1.2.0-SNAPSHOT` instead of `3.17.0`. This is the difference between **project version** and **external library version**.

Use:

~~~xml
<version>${commons.lang3.version}</version>
~~~

or manage it via dependencyManagement. Do not mechanically synchronize versions across independent products.

### 11.1. Project Version and Java Runtime Version Are Distinct

`<revision>1.2.0-SNAPSHOT</revision>` is the artifact version. `<maven.compiler.release>17</maven.compiler.release>` is the Java compiler target; the two values are unrelated.

A POM containing `<java.version>17</java.version>` **does not automatically install JDK 17**. Maven still needs to run with a suitable JDK/toolchain. Use `mvn -version` to inspect the Maven JVM, check compiler toolchains if any, and test running compiled Java classes on the target runtime.

## 12. Using a BOM to Manage a Group of Libraries Sharing a Compatibility Matrix

Some ecosystems provide a **Bill of Materials (BOM)** to manage versions of a suite of artifacts. Instead of defining dozens of version properties for libraries in the same platform, you can import the BOM published by that project.

Illustrative POM fragment:

~~~xml
<properties>
    <junit.bom.version>5.11.4</junit.bom.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>${junit.bom.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

A test dependency managed by the BOM:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
~~~

**A BOM import does not automatically add JUnit to the test classpath**; it only supplies dependencyManagement. A module needing tests must still declare the actual dependency.

### 12.1. A BOM Is Not a Parent

- **Parent POM:** inheritance mechanism for POM model/config/plugins/properties.
- **BOM import:** brings the BOM's dependencyManagement into the current POM's dependency management without pulling in all of the BOM's pluginManagement/config.
- **Property:** a value like `${junit.bom.version}` to select the BOM release.

If a project already uses Spring Boot starter parent or a platform BOM, inspect the already-managed versions before adding separate properties. Overriding a single library can **break the platform's compatibility matrix**. Upgrade the BOM as a unit unless you have a tested reason.

### 12.2. Choosing a BOM vs. Individual Properties

| Need | Typically Appropriate Choice |
| --- | --- |
| One independent library | A dependencyManagement entry, optionally with a property |
| Multiple artifacts of the same family needing lockstep | Vendor's BOM if available |
| Spring Boot/Spring Cloud/Quarkus ecosystem | Recommended platform BOM/parent |
| Plugin versions | pluginManagement, **not** BOM dependencies |
| Project release version | `${revision}`/project.version, **not** a BOM |
| Libraries with incompatible APIs across versions | Follow compatibility matrix and integration tests |

## 13. When Are Same-Named Properties Overridden?

In POM inheritance, the parent may define:

~~~xml
<properties>
    <commons.lang3.version>3.17.0</commons.lang3.version>
</properties>
~~~

A child may redefine:

~~~xml
<properties>
    <commons.lang3.version>3.16.0</commons.lang3.version>
</properties>
~~~

Depending on the inherited/interpolated configuration, the child uses the overridden property value. This is useful for exception modules, but can break consistency if unreviewed.

Sources that can affect the effective value:

1. Properties in the parent POM.
2. Properties in the child POM.
3. Activated Maven profiles.
4. Maven CLI user properties via `-D`.
5. Environment/system/settings properties when referenced by their corresponding names.

**Do not rely on memorizing a gut-feeling precedence rule for “every property type”.** When multiple sources or profiles are involved, verify the **final value** with `mvn help:evaluate` and the effective POM with `mvn help:effective-pom`.

With CLI `-Dcommons.lang3.version=3.16.0`, a Maven user property generally has very high precedence when interpolating project configuration. This is convenient for CI, yet can make a build differ from the committed POM.

### 13.1. Do Not Confuse Property Names

The following names are **all different**:

~~~text
commons.lang3.version
commons-lang3.version
commons.lang.version
commonsLang3Version
~~~

If the POM defines one name but references another, Maven may leave `${...}` unresolved or report an invalid version. Do not “fix” it by arbitrarily swapping labels in dependency XML; standardize on a naming convention and check `help:evaluate`.

### 13.2. Child Overrides Can Alter Parent Config Behavior

Maven processes properties in the effective model according to inheritance/interpolation rules. A plugin configuration inherited from the parent that contains `${commons.lang3.version}` can receive the child's overridden value.

For this reason, a broad property name like `version` is very dangerous: a child module can unintentionally change plugin or dependency configurations in hard-to-spot places. Use owner-specific names and review the effective POM of modified modules.

## 14. PluginManagement Can Be Inherited from a Parent

A parent has:

~~~xml
<properties>
    <maven.compiler.plugin.version>3.13.0</maven.compiler.plugin.version>
    <maven.surefire.plugin.version>3.5.2</maven.surefire.plugin.version>
</properties>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>${maven.compiler.plugin.version}</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>${maven.surefire.plugin.version}</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Children inherit the applicable management. However, if a module needs a plugin outside the default lifecycle, it still must activate it:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>exec-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

In the fragment above, **merely declaring Exec Plugin does not run a goal automatically**; an execution or CLI invocation is required. The fragment also needs its version managed in the parent if you do not want a missing plugin version. The distinction between **version management** and **goal execution** is critical.

### 14.1. Plugins Are Not Application Dependencies

Do not lump plugin versions into `${commons.lang3.version}` just because your plugin happens to depend on the same library. Maven plugins run in the **Maven plugin classpath**, whereas application dependencies run in the **project classpath**. The two classpaths and upgrade processes are separate.

Do not use dependencyManagement to lock plugin versions: Maven has `<pluginManagement>` specifically for that.

## 15. CI-Friendly Versions on install/deploy: Why Flatten Maven Plugin Is Needed

When only running:

~~~bash
mvn -B clean verify
~~~

project version `${revision}` can be interpolated by Maven to produce artifact `target/...-1.0.0-SNAPSHOT.jar`. However, the **published POM** is metadata that other Maven consumers will read.

If an installed/deployed POM still contains an unresolved or unconsumable CI-friendly `${revision}`, another project downloading the artifact may encounter errors resolving the parent/artifact version. The Maven CI-friendly documentation recommends **Flatten Maven Plugin** to publish POMs with placeholders resolved.

In the demo, configuration:

~~~xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>flatten-maven-plugin</artifactId>
    <version>1.8.0</version>
    <configuration>
        <updatePomFile>true</updatePomFile>
        <flattenMode>resolveCiFriendliesOnly</flattenMode>
    </configuration>
    <executions>
        <execution>
            <id>flatten</id>
            <phase>process-resources</phase>
            <goals>
                <goal>flatten</goal>
            </goals>
        </execution>
        <execution>
            <id>flatten.clean</id>
            <phase>clean</phase>
            <goals>
                <goal>clean</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

### 15.1. What Does `resolveCiFriendliesOnly` Mean?

Per Flatten Plugin, this mode primarily resolves the **CI-friendly variables** `${revision}`, `${sha1}`, `${changelist}` and preserves the rest of the POM. Do not confuse it with the default flatten mode, which can strip many developer/build elements.

`<updatePomFile>true</updatePomFile>` makes MavenProject point to the flattened POM for install/deploy; this is especially important when the project has `packaging=pom` (parent/BOM), because the plugin does not always swap the POM file for `pom` packaging by default unless this parameter is enabled.

### 15.2. `.flattened-pom.xml` Is Output, Not Primary Source

A build run may produce:

~~~text
version-properties-demo/
├── pom.xml                 # POM edited by developers
├── .flattened-pom.xml      # Processed POM for publishing
└── target/
    └── version-properties-demo-1.0.0-SNAPSHOT.jar
~~~

Do not manually edit `.flattened-pom.xml` to manage versions. Edit `pom.xml` and rebuild. You can add the generated flattened POM to `.gitignore` by convention; `flatten:clean` is configured to delete the file during the clean phase.

### 15.3. Install and Verify

From the demo:

~~~bash
mvn -B clean install
~~~

If dependencies/plugins/repositories are available, Maven builds the artifact, runs tests, invokes Flatten Plugin, and installs the artifact into the local repository. Default artifact coordinates:

~~~text
com.example:version-properties-demo:1.0.0-SNAPSHOT
~~~

This is a **local installation**, not a deployment to an application environment, and it does not push artifacts to a remote repository.

For a real release, verify that the installed/deployed POM has no unresolved CI-friendly placeholders in fields needing concrete versions, and that a minimal consumer can resolve the artifact successfully.

### 15.4. Why Not Just Edit the revision Property After Building?

If `mvn verify` produces a `1.0.0-SNAPSHOT` JAR, and you then change `<revision>` to `1.1.0-SNAPSHOT` and run `mvn install` without a matching clean/verify, metadata, artifacts, and test results risk coming from mismatched inputs.

A release pipeline should **build, verify, and publish with the exact same revision and dependency properties** in a controlled workflow, recording the commit and checksums.

## 16. Parent POMs and Publication in Multi-Module CI-Friendly Builds

With a parent:

~~~xml
<groupId>com.example.platform</groupId>
<artifactId>platform-parent</artifactId>
<version>${revision}</version>
<packaging>pom</packaging>
~~~

and children having parent version `${revision}`, both parent and children must be published with **consumable** POMs. Because the parent POM is its own artifact, it also needs proper publication handling.

**Do not flatten only child JARs and forget the parent** if consumer POMs still reference a parent POM that is unpublished or published with the wrong version. In multi-module builds, review:

1. Which version was the parent POM built/installed/deployed at?
2. Which version does child `<parent>` resolve to in the published POM?
3. Do sibling dependencies properly use `${project.version}`?
4. Is Flatten Plugin configured/inherited by the right modules?
5. Does `updatePomFile=true` take effect for `packaging=pom` when needed?
6. Are `dependencyManagement`/BOM/versions in the published POM still resolvable?
7. Does a consumer build succeed from a clean local repo?

**A passing reactor build does not automatically prove published POMs are valid.** The reactor can resolve parents/siblings from source within the same build, whereas consumers in another repository see only the published POMs.

## 17. `project.version`, `pom.version`, `revision`, and Version Resources

In Maven:

- `${project.version}` is a model reference to the effective project version.
- `${revision}` is a CI-friendly placeholder/property whose value you supply.
- `${pom.version}` is a historical reference/alias in certain contexts; for new source POMs, prefer `${project.version}` for clarity.
- `${commons.lang3.version}` is a custom dependency property.
- `System.getProperty("project.version")` inside a Java process does **not automatically** hold the Maven project version.

This is why the demo uses Maven Resources Plugin to generate `version-info.properties` from `${project.version}`. If an application needs to read its version at runtime, you must **explicitly package metadata** or use manifest entries/plugins/resource filtering rather than assuming the Maven POM is on the runtime classpath.

### 17.1. Filtering Should Be Scoped

Do not enable `<filtering>true</filtering>` for all of `src/main/resources` if it contains images, certificate files, `.zip` archives, binary protobufs, or other assets. Maven filtering substitutes placeholders in **text files**; running it on binaries can corrupt bytes.

In the demo POM, `src/main/filtered-resources` is separated for text filtering while `src/main/resources` stays unfiltered. If a framework also uses `${...}` inside runtime resources (such as config templates), Maven filtering might accidentally replace strings the framework expects to keep. Pick a custom delimiter or dedicated directory per project policy.

## 18. Verifying Results via Effective POM and Dependency Tree

After every version property change, three pieces of evidence are very useful:

~~~bash
mvn help:effective-pom
mvn dependency:tree
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
~~~

### 18.1. Effective POM

`help:effective-pom` shows the model after inheritance, active profiles, and Maven interpolation/management. Use it to check:

- Project/parent versions.
- Values of `commons.lang3.version`, `junit.jupiter.version`.
- DependencyManagement entries.
- Plugin versions in pluginManagement and build/plugins.
- Whether active profiles altered versions/configs.

In multi-module projects, check the output for the **specific module**, not just a root snippet.

### 18.2. Dependency Tree

`dependency:tree` shows the **resolved graph** including scopes, transitives, mediation, and conflicts. In the demo, one branch may look like:

~~~text
com.example:version-properties-demo:jar:1.0.0-SNAPSHOT
  org.apache.commons:commons-lang3:jar:3.17.0:compile
  org.junit.jupiter:junit-jupiter:jar:5.11.4:test
  ...
~~~

This is an **abbreviated diagram of key artifacts**, not verbatim full Maven stdout. JUnit pulls in additional transitive dependencies.

If two libraries pull in different versions of `commons-lang3`, checking the property alone is insufficient: Maven dependency mediation/dependencyManagement decides the resolved version. Changing `${commons.lang3.version}` in the POM does not align all transitives to the same version unless graph management is properly configured.

### 18.3. DependencyManagement Also Affects Transitive Versions

A dependencyManagement entry can control the version used for a dependency even when it arrives via transitive paths per Maven rules. However, it **does not add any classes by itself**.

When facing multiple version conflicts, inspect the dependency tree and select a version compatible with all direct/transitive consumers. When needed, intentionally add dependencyManagement/exclusions; do not try to fix the dependency tree by copying a single property everywhere without testing.

## 19. Maven Versions Plugin: Controlled Property Updates

MojoHaus **Versions Maven Plugin** provides goals to inspect/propose/bump versions. Do not confuse it with Maven Core. Representative goals:

| Goal | Purpose |
| --- | --- |
| `versions:display-dependency-updates` | View dependency versions with available updates |
| `versions:display-plugin-updates` | View plugin versions that can be updated |
| `versions:display-property-updates` | Report version-linked properties that can be bumped |
| `versions:update-properties` | Update properties to newer versions per config/rules |
| `versions:set-property` | Set a property value to `newVersion`; **does not auto sanity-check compatibility** |
| `versions:set` | Update project version per plugin mechanism |
| `versions:update-child-modules` | Help synchronize child module parent references in some workflows |

Example **command to try on a separate branch** (not run automatically as you read):

~~~bash
mvn -N org.codehaus.mojo:versions-maven-plugin:2.22.0:set-property -Dproperty=commons.lang3.version -DnewVersion=3.16.0
~~~

This command tells Versions Plugin to edit the property in the POM. `set-property` **does not prove** dependencies will compile/test after the change; per MojoHaus docs, this goal sets the version without compatibility sanity checks unlike range-filtered update goals.

Afterward:

~~~bash
mvn -B clean verify
mvn dependency:tree
~~~

And inspect `git diff` to see which POMs changed and whether backup files were created. **This is an intentional downgrade example to easily observe a property change**, not a recommendation to use older versions in production. For real upgrades, choose a version that is approved and meets security policy.

### 19.1. Difference Between `-Dproperty=...` and `-Dcommons.lang3.version=...`

- `mvn -Dcommons.lang3.version=3.16.0 verify`: **overrides the value for one Maven invocation**, without editing the source POM.
- `mvn versions:set-property -Dproperty=commons.lang3.version -DnewVersion=3.16.0`: **edits the POM**, producing a change that can be committed/reviewed.

Do not confuse the two tasks. A release pipeline using `-D` without recording metadata can be harder to reproduce than a PR updating a reviewed/tested property version.

### 19.2. Do Not Update Everything to Latest in One Step

Upgrading libraries, compiler, Surefire, JDK target, and parent/BOM all at once makes pinpointing regressions difficult. A sound workflow:

1. Generate update availability reports.
2. Check release notes, CVEs, API compatibility, and JDK requirements.
3. Pick a small related group of changes.
4. Update the property or BOM/version management.
5. Run unit/integration tests and packaging checks.
6. Inspect `dependency:tree`, effective POM, and test reports.
7. Review Git diff before merging/publishing.

Do not treat Versions Plugin as a “guarantee that the latest library is always safe”. It manipulates versions; it does not replace testing/QA.

## 20. Properties and Version Ranges Do Not Automatically Provide Reproducibility

A concise-looking property:

~~~xml
<properties>
    <commons.lang3.version>[3.16.0,4.0.0)</commons.lang3.version>
</properties>
~~~

is actually **a version range**, not an exact version. The Maven resolver can select a different release when repository metadata changes. From the same Git commit, two build runs can pick different dependencies.

For reproducible releases:

- Pin exact versions for dependencies/plugins.
- Avoid dynamic ranges unless justified, audited, and backed by a lock/resolve policy.
- Restrict SNAPSHOTs in official release artifacts.
- Pin Maven/JDK versions in CI.
- Record effective version overrides (`-D`) in non-sensitive build metadata.
- Run `mvn clean verify` and inspect the resolved graph.
- Publish artifacts alongside POMs with `${revision}` resolved.
- Store artifact checksums/SBOM/provenance per policy.

**Moving a version from a literal number into a property does not make a dependency less risky.** The resolved value still requires governance under release and vulnerability policies.

## 21. Secrets Do Not Belong in Versions—Do Not Store Them in Properties for Convenience

`<properties>` is meant for **non-secret build configuration**, such as dependency versions, Java release, or non-sensitive feature flags. It is **not** a place to store usernames/passwords/tokens just for syntactic convenience.

Do not write:

~~~xml
<properties>
    <repository.password>real-secret-here</repository.password>
</properties>
~~~

into a committed POM. Maven repository credentials belong in properly secured Maven settings/secret management; runtime application secrets belong in runtime secret-injection mechanisms. A `-Dpassword=...` flag can also appear in process lists/logs, so never assume the CLI is a safe place to pass credentials.

When demonstrating version filtering into resources, filter only public/non-secret information. Never filter tokens/API keys into a JAR and “delete the file after the build”: the bytes may already be inside the final artifact.

## 22. Conflicting Parent POM, BOM, and Version Properties

Example:
- Corporate parent manages `commons-lang3:3.16.0`.
- Child module defines `<commons.lang3.version>3.17.0</commons.lang3.version>`.
- An imported BOM may also manage another version of Commons Lang.
- CI CLI passes `-Dcommons.lang3.version=3.18.0`.

In this situation, it is not enough to say “a property name is the single source of truth”. You must determine:

1. Which `dependencyManagement` entry takes effect in the module?
2. Which BOM is imported, at which version, and in what precedence order per the Maven model?
3. Did CLI/active profiles override any properties?
4. Does the direct dependency declare an explicit version that differs from the managed version?
5. Which artifact did the resolver choose for compile/runtime/test?
6. Do other modules use different parent versions or property overrides?

To verify:

~~~bash
mvn help:effective-pom
mvn dependency:tree
mvn -q help:evaluate -Dexpression=commons.lang3.version -DforceStdout
~~~

Especially in ecosystems with a BOM compatibility matrix, do not override an individual dependency within a group without understanding its impact on sibling dependencies.

## 23. Bumping Project Versions for Release: Choosing the Right Mechanism

Two typical strategies:

### 23.1. Literal Version Written in the POM

~~~xml
<version>1.0.0-SNAPSHOT</version>
~~~

Project version changes are executed via plugins/tools like Versions Plugin, then the POM changes are committed. This is the traditional, straightforward model and does not require Flatten Plugin just for having a literal project version.

### 23.2. Version Represented by CI-Friendly `${revision}`

~~~xml
<version>${revision}</version>
<properties>
    <revision>1.0.0-SNAPSHOT</revision>
</properties>
~~~

Release CI can supply:

~~~bash
mvn -B -Drevision=1.0.0 clean verify
~~~

and proceed to install/deploy with **the exact same revision** in the pipeline with Flatten Plugin properly configured. Changing revision in one command while running publish with another revision causes artifact/version metadata mismatch.

**Do not mistake a version property for a tool that auto-tags Git, auto-increments versions, or auto-releases.** You still need release policies, repository permissions, changelogs, tests, and provenance.

### 23.3. When to Use Literal vs. revision?

| Requirement | Sensible Choice |
| --- | --- |
| Simple library, infrequent version changes | Literal version or Versions Plugin workflow |
| CI needs to build the same source as different release/snapshot versions | `${revision}` |
| Multi-module release train wanting one revision across the reactor | `${revision}` + child parent references and `${project.version}` |
| Publishing a consumable POM with CI-friendly placeholders | Flatten Maven Plugin |
| Modules with independent versions | Per-module versions/management; do not force all onto `${revision}` |
| Only needing to update a dependency version | `<properties>` + dependencyManagement, without changing project version |

## 24. Common Errors and Diagnostics

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `${commons.lang3.version}` stays literal | Misspelled/undefined property, wrong interpolation context | Check property spelling, `help:evaluate` |
| `Dependency version is missing` | Dependency lacks version and fails to match dependencyManagement | Add managed entry with matching GAV/type/classifier or explicit version |
| `Could not find artifact` with unexpected version | Property overridden wrongly or different range/SNAPSHOT | Check effective POM, dependency tree |
| Parent version fails to resolve | Custom `${application.version}` used in project version | Use CI-friendly `${revision}` or literal per Maven version |
| Sibling dependency fails despite valid parent revision | `${revision}` used in sibling dependency or GAV mismatch | Use `${project.version}` for modules sharing the same version |
| Library changed unexpectedly | CLI `-D`/child override/different profile | Check active profiles and effective property |
| POM has property but library is missing | Only defined property/dependencyManagement without adding dependency | Add actual `<dependencies>` entry |
| Compiler plugin version drifted | Version property not wired into pluginManagement/plugins | Pin compiler version in plugin config |
| JUnit does not run | Old Surefire/mismatch with JUnit platform or skipped tests | Pin Surefire, inspect reports and naming |
| Java source uses newer APIs on older runtime | `maven.compiler.release` out of sync with environment | Check JDK/toolchain/runtime matrix |
| Published artifact using `${revision}` fails for consumers | Published POM not flattened properly | Configure flatten mode/goal and inspect published POM |
| Root `packaging=pom` does not publish flattened POM | `updatePomFile` not enabled/effective | Explicitly configure when publishing parent/BOM |
| `mvn -Drevision=...` does not edit POM on disk | CLI override is transient | Use a source-updating workflow if commits are needed |
| `versions:set-property` breaks the build | New version is incompatible | Review release notes, test, revert diff if needed |
| Runtime `System.getProperty("revision")` is null | Maven property is not automatically forwarded to Java process | Use resource filtering/manifest/systemPropertyVariables |
| Binary files corrupted after resources phase | Filtering enabled across all assets | Filter text only, isolate filtered-resources |
| Build uses two JUnit versions | BOM/management/direct version conflict | Inspect dependency tree, align compatibility matrix |
| Artifact filename still has old version | Stale target or invocation omitted `-Drevision` | Run `mvn clean ...` and check effective version |
| CI changed property but cache returns old artifact | Repository/cache/SNAPSHOT policy | Pin versions, key cache accurately |
| One module uses newer dependency than another | Parent management not inherited or child override | Inspect effective POM per module |
| Maven `exec:java` cannot find App | Not compiled, wrong mainClass or plugin config | Run `mvn clean verify`, check class/package |
| `java -jar` reports no main manifest | Demo does not configure an executable manifest | Use `mvn exec:java` or configure dedicated packaging/manifest |
| Version range picks a different release | Dynamic version requirements | Pin concrete version, check dependency tree |
| Only `dependencyManagement` exists yet Maven downloads dependency | Transitive/direct usage exists elsewhere | Check actual dependencies and scopes |

**Do not “fix version errors” by copying a literal version into every POM.** First find the source of the wrong value, second find where it is referenced, and third verify the final resolved artifact.

## 25. QA Workflow When Changing Versions in a Maven Project

### Step 1 — State the Scope of Change Explicitly

For example, “upgrade Commons Lang from 3.16.0 to 3.17.0” is distinct from “bump Maven project release from 1.0.0-SNAPSHOT to 1.1.0-SNAPSHOT”. Do not edit both just because both contain the word `version`.

### Step 2 — Check the Property Source

~~~bash
mvn -q help:evaluate -Dexpression=commons.lang3.version -DforceStdout
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
~~~

### Step 3 — Check the Effective POM

~~~bash
mvn help:effective-pom
~~~

In multi-module projects, check the affected modules; parent/source POMs do not always reflect active profiles or CLI overrides.

### Step 4 — Check the Resolved Dependency Graph

~~~bash
mvn dependency:tree
~~~

Inspect actual artifact/group/version/scope, not just property names.

### Step 5 — Clean Build and Test

~~~bash
mvn -B clean verify
~~~

Do not skip unit/integration tests just to get a passing build. Use compatibility tests for public APIs or transitive dependency updates.

### Step 6 — Run the Real Artifact

For the demo:

~~~bash
mvn -q exec:java
~~~

For real applications, run the actual distribution (JAR/WAR/container) on the target runtime. Unit tests running on the Maven classpath do not prove deployment packaging is valid.

### Step 7 — Check the Published POM

When using `${revision}` and install/deploy, check that the flattened/published POM has resolved CI-friendly placeholders and valid dependency metadata. You can create a minimal consumer project to resolve the artifact in a clean local repository/cache.

### Step 8 — Release/Security Review

- Check dependency CVEs and license changes.
- Check JDK/Maven plugin compatibility.
- Document release notes/PR and effective overrides.
- Store checksums/SBOMs when needed.
- Never place secrets in version resources.
- Ensure project, child, and published POM versions are synchronized.

## 26. Self-Check Exercises

**Q1.** Does declaring `<commons.lang3.version>3.17.0</commons.lang3.version>` automatically add Commons Lang to the classpath?

**A:** No. An actual dependency in `<dependencies>` is required; a property is only a value.

**Q2.** How does `<dependencyManagement>` differ from `<dependencies>`?

**A:** Management governs version/scope when a dependency is used; actual dependencies put the artifact into the graph/classpath.

**Q3.** Is putting the compiler version in `<dependencyManagement>` the right way to pin Maven Compiler Plugin?

**A:** No. Use `<pluginManagement>` or `<build><plugins>`.

**Q4.** Is `<project><version>${application.version}</version>` a Maven 3 best practice for project versions?

**A:** No. Maven CI-friendly supports three names—`${revision}`, `${sha1}`, `${changelist}`; use revision/literals or supported workflows.

**Q5.** Why not write `<version>${revision}</version>` for a sibling dependency per the Maven CI-friendly guide?

**A:** The guide requires using `${project.version}` for dependencies between modules sharing the same version; `revision` has limitations in this context.

**Q6.** With `-Drevision=2.1.0-SNAPSHOT`, is `pom.xml` modified?

**A:** No. That is an override for the Maven invocation only.

**Q7.** If the project version is `2.1.0-SNAPSHOT`, should the Commons Lang version be `${project.version}`?

**A:** No. Commons Lang has an independent version and should use its own property/BOM/management.

**Q8.** Does a passing `mvn clean verify` prove the installed/deployed POM is consumable?

**A:** No. With CI-friendly `${revision}`, you must check Flatten Plugin and the actual published POM.

**Q9.** Why does the demo use `<flattenMode>resolveCiFriendliesOnly</flattenMode>`?

**A:** To resolve CI-friendly version placeholders while preserving other POM configurations when publishing under this mechanism.

**Q10.** Does `pluginManagement` automatically run every listed plugin?

**A:** No. A plugin must be lifecycle-bound, declared, or explicitly invoked per Maven mechanics.

**Q11.** Does a BOM import automatically add all libraries in the BOM to the classpath?

**A:** No. A BOM supplies dependency management; modules still declare the dependencies they actually need.

**Q12.** Does Java `System.getenv("revision")` automatically read `<revision>` from the POM?

**A:** No. Maven properties do not automatically become environment variables of the Java app.

**Q13.** Why must you still inspect the dependency tree after changing a dependency property?

**A:** Because transitive dependencies, management, scopes, and mediation can make the resolved graph differ from what you expect from the property alone.

**Q14.** When a Spring Boot BOM manages a group of library versions, should you override every version with separate properties?

**A:** Not by default. Follow the BOM/parent compatibility matrix and override only after testing.

**Q15.** Does `versions:set-property` guarantee the new version compiles and passes tests?

**A:** No. It edits the property; it is not a compatibility verification tool.

**Q16.** Is it safe to enable resource filtering for PNG/ZIP files?

**A:** No. Filter text files separately and keep binary assets untouched.

**Q17.** If CI uses a different library version than the committed POM, what should be recorded?

**A:** CLI/active profile overrides, resolved graph, artifact version, commit, and build environment for reproducibility.

**Q18.** Does `maven.compiler.release=17` automatically install JDK 17?

**A:** No. The build environment/toolchain needs a compatible JDK.

**Q19.** If the parent POM manages the JUnit version but a child does not declare JUnit, can test code automatically use JUnit?

**A:** No. The child needs the dependency or valid inherited actual dependencies.

**Q20.** When parent and children share a release version, how should sibling dependencies be referenced?

**A:** Use `${project.version}` in the dependency version (or equivalent management), ensuring the sibling's GAV matches the actual project version.

## 27. Checklist for Real Projects

1. Clearly separate **project version**, dependency versions, plugin versions, and Java release.
2. Name properties after their target; avoid abusing a generic `version` name.
3. For dependencies shared across modules, consider `<dependencyManagement>`.
4. For plugins, manage them in `<pluginManagement>`/`<plugins>`; do not use dependencyManagement.
5. Use dependencyManagement only for management; modules needing the artifact must declare the actual dependency.
6. Never force external libraries to use `${project.version}`.
7. For Maven 3 project version properties, use `${revision}`/`${sha1}`/`${changelist}` per the CI-friendly guide.
8. Use `${project.version}` for sibling dependencies sharing the same release version.
9. When publishing CI-friendly POMs, configure Flatten Plugin and verify the consumer POM.
10. For `packaging=pom`, carefully verify `updatePomFile` and parent/BOM publication.
11. Never put arbitrary nested expressions inside revision without verified support.
12. Pin exact dependency/plugin versions rather than using unpolicied dynamic ranges.
13. Do not casually override a BOM's compatibility matrix across multiple artifacts.
14. Keep parent properties consistent; explicitly document child overrides.
15. Keep active profiles and CI `-D` overrides clearly scoped and logged.
16. Check `help:evaluate` to see the final property value.
17. Check `help:effective-pom` to see the final Maven configuration.
18. Check `dependency:tree` to inspect resolved artifact versions and scopes.
19. Run clean verify, tests, and runtime/distribution checks after version changes.
20. Filter text resources only; never embed secrets into artifacts.
21. When using Versions Plugin, review diffs and compatibility before merging.
22. Never treat local `install` as remote deploy or production deployment.
23. Keep JDK/Maven/toolchain versions fixed in CI.
24. Verify the published POM, dependency metadata, and consumer resolution from a clean state.
25. Maintain release notes, SBOM/checksum/provenance per policy.
26. Do not skip tests or mask Maven failures to work around a failed upgrade.
27. In multi-module builds, ensure parent/child/sibling GAVs stay synchronized.
28. With SNAPSHOTs, enforce repository/cache and build reproducibility policies.
29. Separate build-time version config from runtime secrets/environment.
30. Declare a **version upgrade successful** only when effective model, resolved dependencies, tests, and actual artifacts are all verified.

## Official References

- [Apache Maven — Introduction to the POM: Interpolation and Variables](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference: Properties](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html)
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [MojoHaus Flatten Maven Plugin — Usage](https://www.mojohaus.org/flatten-maven-plugin/usage.html)
- [MojoHaus Flatten Maven Plugin — flatten:flatten Parameters](https://www.mojohaus.org/flatten-maven-plugin/flatten-mojo.html)
- [MojoHaus Versions Maven Plugin — Introduction](https://www.mojohaus.org/versions/versions-maven-plugin/)
- [MojoHaus Versions Maven Plugin — versions:set-property](https://www.mojohaus.org/versions/versions-maven-plugin/set-property-mojo.html)
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)
- [Apache Commons Lang 3.17.0 — StringUtils API](https://javadoc.io/static/org.apache.commons/commons-lang3/3.17.0/org/apache/commons/lang3/StringUtils.html)
