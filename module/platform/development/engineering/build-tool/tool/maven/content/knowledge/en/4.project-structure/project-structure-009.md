# Overriding Maven's Default Structure When Integrating Existing Source Code

## 1. The Problem to Solve

When bringing a working Java application into a Maven build workflow, existing source code may not sit in Maven's default directories. For example, a legacy project places Java code in `legacy-src/`, tests in `legacy-tests/`, and configuration files in `config/`. If you merely add `pom.xml` and run `mvn package`, Maven may fail to locate the sources or omit required resources from the artifact.

There are two valid approaches:

1. **Migrate sources to Maven's standard layout**, if you control the repository and have no path-compatibility constraints.
2. **Keep the existing structure and redeclare build inputs in the POM** so Maven reads from the right places. This is often a useful transitional step when integrating legacy systems, migrating from Ant, preserving code-generation workflows, or when files cannot be moved immediately.

The goal is to preserve the project's semantics: main runtime code must compile as production code; tests must compile and run as tests; resources must sit on the right classpath; and build outputs must stay separate from sources. Path configuration must solve those relationships, not merely silence "no sources found" errors.

## 2. Understanding Maven's Expected Default Layout

For a standard Java project with `jar` packaging, the key directories are:

| Role | Default directory | Typical output |
| --- | --- | --- |
| Production Java code | `src/main/java` | Compiled into `target/classes` |
| Production resources | `src/main/resources` | Copied to `target/classes` and potentially included in the JAR |
| Test Java code | `src/test/java` | Compiled into `target/test-classes` |
| Test resources | `src/test/resources` | Copied to `target/test-classes` |
| Build outputs | `target` | Holds compiled classes, test reports, and artifacts |
| POM | `pom.xml` at module root | Describes project, dependencies, plugins, and build |

In Java, paths beneath a **source root** must match `package` names by convention. For example, `package demo.legacy;` maps to `src/main/java/demo/legacy/App.java`. When changing the source root to `legacy-src`, the corresponding path becomes `legacy-src/demo/legacy/App.java`, not adding `src/main/java` underneath it.

Maven distinguishes a "source root" (containing `.java` files), a "resource root" (containing files copied onto the classpath), and an "output directory" (containing generated files). Do not use `<sourceDirectory>` as a substitute for resource configuration, and do not change `<directory>` just to fix Maven failing to find source code.

These conventions are enforced jointly by the project model and Maven plugins. Consequently, you can override declared paths while still using standard phases such as `compile`, `test`, `package`, and `verify`.

## 3. Auditing the Legacy Structure Before Editing the POM

Suppose a repository has the following layout:

```text
legacy-layout/
├── pom.xml
├── legacy-src/
│   └── demo/legacy/App.java
├── legacy-tests/
│   └── demo/legacy/AppTest.java
├── config/
│   └── app.properties
└── fixtures/
    └── expected.properties
```

Before configuring anything, determine:

- **Where do Java files truly belong?** Does `legacy-src` hold only production code, or does it mix in ad-hoc test programs, generated code, and unit tests? Do not mix those categories into one source root and accidentally package tests or demo code into the JAR.
- **Where are tests located, and how are they run?** Maven Surefire runs unit tests in the `test` phase; changing test locations alone is not enough without dependencies and plugins matching JUnit/TestNG.
- **How does the program access resources?** If code loads resources via `ClassLoader.getResourceAsStream()`, preserve the logical classpath path. If code reads absolute file paths or working-directory-relative paths, that is a separate issue.
- **Are there multiple source roots or auto-generated code?** The Maven POM has a single primary `sourceDirectory`; additional directories normally require a plugin to attach extra source roots in the proper phase.
- **Are there legacy build output directories?** `bin/`, `out/`, `dist/`, prebuilt `.class` files, IDE caches, and generated folders must not be treated as sources.
- **Does the application package as a JAR, WAR, or something else?** `src/main/webapp` and Maven WAR Plugin configurations apply to web apps; do not mechanically apply JAR settings to every application type.

You can migrate to Maven incrementally: first get builds and tests running reliably on the legacy layout, then move directory groups once pipelines and IDEs are ready.

## 4. Full Example: Keeping Legacy Structure While Running Standard Maven Builds

This example uses **Java 17**, a compatible Maven 3 installation, and a JAR project. Plugin and dependency versions are explicitly specified so the example is reproducible; they are not claims about the latest versions at reading time.

### 4.1. Production Java Code

Create `legacy-src/demo/legacy/App.java`:

```java
package demo.legacy;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static String message() {
        Properties properties = new Properties();

        try (InputStream input =
                     App.class.getClassLoader()
                         .getResourceAsStream("app.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing app.properties");
            }
            properties.load(input);
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }

        return properties.getProperty("message");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Resource file `config/app.properties`:

```properties
message=Hello from legacy layout
```

The program reads `app.properties` from the **classpath**, independent of the working directory where `java` is invoked. After resource processing, Maven needs to produce `target/classes/app.properties` so the program can find this file.

### 4.2. Test Code and Test-Only Resources

Create `legacy-tests/demo/legacy/AppTest.java`:

```java
package demo.legacy;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class AppTest {
    @Test
    void readsResourceFromConfiguredLocations() throws IOException {
        Properties expected = new Properties();

        try (InputStream input =
                     getClass().getClassLoader()
                         .getResourceAsStream("expected.properties")) {
            assertNotNull(input);
            expected.load(input);
        }

        assertEquals(expected.getProperty("expected"), App.message());
    }
}
```

File `fixtures/expected.properties`:

```properties
expected=Hello from legacy layout
```

Maven will place the test resource at `target/test-classes/expected.properties`. It is used during testing and **must not appear in the production JAR**. The test name `AppTest` also matches Maven Surefire's common default discovery convention.

### 4.3. POM Overriding Only the Necessary Inputs

Create `pom.xml` at the `legacy-layout/` root:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>legacy-layout</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
        <sourceDirectory>legacy-src</sourceDirectory>
        <testSourceDirectory>legacy-tests</testSourceDirectory>

        <resources>
            <resource>
                <directory>config</directory>
                <filtering>false</filtering>
            </resource>
        </resources>

        <testResources>
            <testResource>
                <directory>fixtures</directory>
                <filtering>false</filtering>
            </resource>
        </testResources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Functional explanation:

- `sourceDirectory` changes the production Java directory to `legacy-src`; the Maven Compiler Plugin compiles these classes in the appropriate phase.
- `testSourceDirectory` changes the test Java directory to `legacy-tests`; tests still compile separately and use `scope=test` dependencies.
- `resources` brings the contents of `config` onto the production classpath. `config/app.properties` appears as `app.properties` in `target/classes` and in the JAR.
- `testResources` brings `fixtures/expected.properties` onto the test classpath, typically under `target/test-classes`; tests can read it via the class loader.
- `maven-compiler-plugin` uses `release=17` to compile for Java 17 when a suitable JDK is available. `maven-surefire-plugin` executes JUnit Jupiter tests in the `test` phase.
- `<filtering>false</filtering>` avoids substituting variable-like expressions in this example's resources. Keep filtering off when simply copying resources verbatim.

Configuration inside `<build>` overrides input paths, **not the Maven lifecycle**. `mvn package` still walks through all phases up to packaging; `mvn verify` continues to the verification phase according to bound plugins.

### 4.4. Running and Verifying Outputs

From the directory containing `pom.xml`:

```bash
mvn clean verify
java -cp target/classes demo.legacy.App
```

Stdout of the **second `java` command**, when resources match the example:

```text
Hello from legacy layout
```

The first Maven command outputs multiple log lines and runs one unit test; do not treat full Maven output as fixed stdout, since logs vary by version and environment. Once `verify` succeeds, check:

```text
target/
├── classes/
│   ├── app.properties
│   └── demo/legacy/App.class
├── test-classes/
│   ├── expected.properties
│   └── demo/legacy/AppTest.class
├── surefire-reports/
│   └── ...
└── legacy-layout-1.0.0.jar
```

The diagram shows only relevant outputs; Maven/plugins may create other directories as well. You can inspect JAR contents with:

```bash
jar tf target/legacy-layout-1.0.0.jar
```

The JAR should contain `demo/legacy/App.class` and `app.properties`, whereas `AppTest.class` and `expected.properties` must not be in the main artifact. You can run the class directly from the JAR via `java -cp target/legacy-layout-1.0.0.jar demo.legacy.App`; the example declares no `Main-Class` in its manifest, so do not assume `java -jar ...` works.

What truly matters is verifying that **sources compile, resources sit on the right classpath, tests actually run, and the artifact contains exactly what is meant to be delivered**. A bare `BUILD SUCCESS` message is not enough if Maven silently discovered zero tests or produced an empty JAR.

## 5. Multiple Java Directories: Using `build-helper-maven-plugin`

`<build><sourceDirectory>...` only represents **one main source directory**. If a project has both `legacy-src` and `extra-src`, keep the main source root and attach secondary source roots with the Build Helper Maven Plugin. For multiple test directories, use `add-test-source` correspondingly.

The snippet below goes **inside `<build><plugins>` of an existing POM** (not as a standalone POM):

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>build-helper-maven-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>add-extra-java</id>
            <phase>generate-sources</phase>
            <goals>
                <goal>add-source</goal>
            </goals>
            <configuration>
                <sources>
                    <source>extra-src</source>
                </sources>
            </configuration>
        </execution>
        <execution>
            <id>add-extra-tests</id>
            <phase>generate-test-sources</phase>
            <goals>
                <goal>add-test-source</goal>
            </goals>
            <configuration>
                <sources>
                    <source>extra-tests</source>
                </sources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

`generate-sources` occurs before `compile`; `generate-test-sources` occurs before `test-compile`. Binding extra roots to the right phases ensures the compiler sees all directories. If roots overlap (for example, `sourceDirectory=src` while also adding `src/main/java`), redesign the layout to avoid double-processing sources or mixing tests into production.

In projects with auto-generated Java code, use a code-generation plugin bound to a phase like `generate-sources`, output into `target/generated-sources/...`, and register the generated root right before `compile`. Do not arbitrarily compile or commit generated files as if they were original sources; the aim is for a single `mvn clean verify` to reproduce the build.

**Note:** `build-helper-maven-plugin` adds roots for **source code**; the POM's `resources` and `testResources` blocks are usually enough to declare one or multiple resource directories. Use build-helper's resource-adding goals only when there is a clearly identified need.

## 6. Resources Are Not Java Sources

A common mistake when integrating legacy projects is placing everything in a single folder and changing only `sourceDirectory`. The Maven Compiler Plugin does not automatically package arbitrary non-`.java` files into the JAR the way an application expects. Resources must be declared under `resources`.

If the project keeps **both** standard resources and legacy resources, you can declare two resource roots:

```xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
    </resource>
    <resource>
        <directory>config</directory>
        <filtering>false</filtering>
        <includes>
            <include>**/*.properties</include>
            <include>**/*.xml</include>
        </includes>
    </resource>
</resources>
```

This snippet replaces the corresponding `<resources>` block from the earlier POM example. Once `<resources>` is explicitly declared, **do not assume files in `src/main/resources` are still added automatically**: if that directory is still used, list it explicitly as shown above. The same applies to `<testResources>` and `src/test/resources`.

With `<targetPath>`, you can adjust the relative location of resources under the output directory. For instance, `<targetPath>config</targetPath>` places `app.properties` at `target/classes/config/app.properties`; classpath-loading code must then request `config/app.properties` rather than `app.properties`. Any resource path change should be verified against actual program behavior and the JAR's file listing.

`filtering=true` is a separate feature: Maven substitutes expressions inside resources with configuration values during the build. Do not indiscriminately enable filtering for binary files, secret keys, or files whose bytes must remain intact. Sensitive production environment configs must not be pulled into the artifact automatically simply because an entire legacy directory was declared as a resource root.

## 7. When Should You Migrate Directories to Standard Layout?

**Keeping the legacy layout via POM overrides** makes sense when stabilizing the build first, when external tools depend on old paths, or when moving directory trees carries high risk. However, accumulating overrides gradually makes the POM harder to read, especially when other plugins still assume standard conventions.

**Migrating to the standard Maven layout** makes sense when the team can update paths across IDEs, CI, packaging scripts, and documentation. Example migration:

```text
legacy-src/demo/legacy/App.java
    -> src/main/java/demo/legacy/App.java

legacy-tests/demo/legacy/AppTest.java
    -> src/test/java/demo/legacy/AppTest.java

config/app.properties
    -> src/main/resources/app.properties

fixtures/expected.properties
    -> src/test/resources/expected.properties
```

After moving files, remove overrides that are no longer needed; let Maven rely on default conventions and avoid leaving stale configurations pointing at empty directories. Perform changes in small steps, comparing test results and artifact contents before and after. If moving files alters classpath resource locations, update resource lookup paths in Java and tests accordingly.

In multi-module projects, each module has its own `pom.xml` and source roots. Never use multi-level relative paths reaching into another module's directories just to "wire" sources into a module; that is usually a sign that module boundaries and dependencies need refactoring. Relative paths in build configuration should normally resolve relative to the **current module POM's** root.

## 8. Common Mistakes When Integrating Legacy Layouts

| Symptom | Cause to check | How to fix |
| --- | --- | --- |
| JAR is built but contains no application classes | Maven is reading an empty or wrong source root | Check `sourceDirectory`, package names, classes in `target/classes`, and JAR contents |
| Tests do not run, reporting 0 tests | Wrong test root, class name misses discovery pattern, missing provider/plugin, or tests unrecognized | Check `testSourceDirectory`, `*Test` naming, Surefire reports, and test dependencies |
| `ClassNotFoundException` at runtime | Wrong main class/classpath, wrong classes packaged, or missing runtime dependencies | Verify `.class` paths, JAR contents, and launch command |
| `Missing app.properties` | Resource root unconfigured, filtered out, or wrong classpath path | Check `resources`, `target/classes`, `jar tf`, and resource lookup code |
| Test resources appear in the production artifact | Test resources mistakenly included in `resources` | Separate into `testResources` and inspect the JAR |
| Build compiles tests as production code | `sourceDirectory` encompasses the test folder | Separate roots or move tests out |
| Build works locally but fails in CI | Relies on absolute paths, working directory, untracked files, or case sensitivity differences | Use module-relative paths, check case, ensure needed files are committed |
| `mvn clean` deletes important files | Important sources or resources were placed inside `target` | Move canonical sources out of the output directory; do not disable `clean` to hide the issue |
| Standard resources suddenly vanish from the JAR | POM explicitly declares `resources` and forgot the standard directory | List all still-used resource roots explicitly |

When a resource error happens, do not just tweak `java -cp` to "make it work" locally; trace the resource's full path from source tree → `target/classes`/`target/test-classes` → artifact or test runtime.

## 9. Verification Workflow After Changing Project Structure

Execute sequentially from the module root:

1. **Inspect the effective POM:** run `mvn help:effective-pom` to inspect the resolved configuration after parent POM inheritance, profiles, and plugin management. If saving output to a file, use it only for inspection; never edit the POM by guessing.
2. **Build from a clean state:** run `mvn clean verify`. For the example JAR, this compiles production code, processes resources, compiles/runs tests, and packages per configuration.
3. **Check test counts:** inspect `target/surefire-reports` or Surefire's summary. A successful build with `Tests run: 0` does not prove tests are configured properly.
4. **Inspect classes and resources:** check `target/classes` and `target/test-classes`; compare resource paths against what Java loads from the classpath.
5. **Inspect the artifact:** run `jar tf target/legacy-layout-1.0.0.jar`; verify production classes and required resources are present, while test sources and fixtures are not accidentally packaged.
6. **Run actual behavior:** use an appropriate classpath to execute the main class or run the exact startup mechanism used in deployment. Check output and watch for missing resource/dependency errors.
7. **Test in another environment:** re-run in clean CI and on the target OS. Avoid relying on temporary outputs, IDE-injected source roots, or untracked files.

In multi-module projects, run from the right reactor/module and verify builds of dependent modules; never assume the whole repository is healthy just because one module passed `compile`.

## 10. Decision Principles

When integrating existing Java codebases, identify the **true build inputs** first: production code, test code, production resources, test resources, auto-generated sources, and outputs. Then apply the minimal changes needed for Maven to recognize those inputs properly.

Use `sourceDirectory` and `testSourceDirectory` for a single Java source/test root each; `resources` and `testResources` for non-compiled files; `build-helper-maven-plugin` when multiple Java roots exist; and specialized plugins for WARs, generated code, integration tests, or custom packaging. Keep `target` for outputs and inspect classes, resources, tests, and artifacts after building. Once legacy constraints no longer apply, migrate directory trees to Maven conventions and remove unnecessary overrides.

### References

- [Apache Maven — Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout)
- [Apache Maven — POM Reference, Build and Resources](https://maven.apache.org/pom.html)
- [MojoHaus — Build Helper Maven Plugin: adding source/test source roots](https://www.mojohaus.org/build-helper-maven-plugin/usage.html)
- [Apache Maven — Resources Plugin](https://maven.apache.org/plugins/maven-resources-plugin/)
- [Apache Maven — Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
