# Creating a Mojo, Declaring Goals, and Receiving Configuration Parameters in Maven

## 1. Big Picture

Maven does not only run built-in plugins like Compiler, Surefire, or the JAR Plugin. A development team can write its own **Maven plugin in Java** to execute custom build logic: enforcing project conventions, generating metadata, validating configuration, assisting code generation, or packaging an internal task as a Maven command usable in CI.

In Maven terminology:
- **Plugin** is a Java artifact with `<packaging>maven-plugin</packaging>` containing one or more **goals**.
- **Mojo** is the Java class implementing a goal, usually `extends AbstractMojo` with an `execute()` method.
- **Goal** is the task name appearing in commands like `mvn plugin-prefix:goal` or `mvn groupId:artifactId:version:goal`.
- **Plugin descriptor** at `META-INF/maven/plugin.xml` is the metadata telling Maven which goals the plugin contains, their implementation classes, parameters, and execution requirements.
- **`@Mojo`** marks a Java class as a goal and declares goal attributes.
- **`@Parameter`** exposes a field/setter as an input accepted from `<configuration>`, system/user property `-D...`, or a Maven expression.
- **Lifecycle phases** such as `validate`, `compile`, and `verify` are build milestones; a goal only runs during the lifecycle if it has an appropriate binding.

A diagram:

```text
Maven project consuming a plugin
       |
       +-- POM <build><plugins><plugin>...
       |            |
       |            +-- <configuration> / <executions>
       |
       +-- mvn dev.learning.tools:greet-maven-plugin:1.0.0:greet
                    |
                    v
        Plugin artifact in Maven repository
                    |
          META-INF/maven/plugin.xml
                    |
          identifies goal "greet"
                    |
       GreetingMojo extends AbstractMojo
                    |
       @Parameter fields are configured
                    |
                 execute()
                    |
          Maven getLog() / errors
```

**Learning outcomes:** build a complete Java 17 plugin yourself, generate its descriptor, install the plugin into a local repository, invoke the goal via full coordinates, configure it with POM and `-D`, bind the goal to `validate`, interpret parameter errors, write tests, and understand constraints around security, version compatibility, and parallel builds.

> This lab uses Apache Maven **3.9.x** and Maven Plugin Tools / Maven Plugin Plugin **3.16.0**, which are released Apache versions. In the sample POM, Maven Plugin API uses `3.9.16` and the Java target is `17`. These are **pinned versions for the lab**, not a claim that they will always remain the latest. JDK 17+ and authorized Maven artifact sources are required.

Primary official docs: [Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development.html), [Using Plugin Tools Annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html), and [Maven Plugin Plugin](https://maven.apache.org/plugin-tools/maven-plugin-plugin/).

## 2. How a Maven Plugin Differs from a Regular Java Library

Both can be published as JARs, but their purpose and how Maven uses them differ.

| Topic | Java Library | Maven Plugin |
| --- | --- | --- |
| Typical `packaging` | `jar` | `maven-plugin` |
| Purpose | Classes/methods for an application | Goals acting on the build process |
| API | Library-dependent | `Mojo`/`AbstractMojo`, plugin APIs |
| Key metadata | POM, JAR | POM, JAR, **and plugin descriptor** |
| How invoked | Imported/used in Java source | `mvn group:artifact:version:goal` |
| Parameters | Java args/constructors/config | Maven `@Parameter` + POM + `-D` |
| Lifecycle | Built by Maven | Can run inside another project's lifecycle |
| Privilege scope | That of the JVM running the application | That of the JVM/CI running the Maven build |

**A Maven plugin is executable code in the build environment**. It can read the filesystem, environment variables, use the network, and (if configured) access CI credentials. A custom goal must be reviewed as build-time executable code, not treated as a harmless configuration file.

### 2.1. Naming Convention

Apache recommends for third-party plugins:

```text
my-feature-maven-plugin
```

The lesson example chooses:

```text
groupId    = dev.learning.tools
artifactId = greet-maven-plugin
version    = 1.0.0
goal       = greet
```

**Do not name an organization's plugin `maven-greet-plugin`**: the pattern starting with `maven-...-plugin` is reserved for official Apache Maven plugins under Maven trademark/naming guidance.

### 2.2. Plugin Prefix Is Only a Shorthand

A goal can always be invoked explicitly:

```bash
mvn dev.learning.tools:greet-maven-plugin:1.0.0:greet
```

The short name `greet:greet` depends on **plugin prefix mapping** and Maven's plugin group discovery: `artifactId` by convention, local/remote metadata, and `settings.xml` `pluginGroups`. For newly created internal plugins, **prefer the full form** in examples/CI to avoid `No plugin found for prefix` errors or accidentally invoking another plugin sharing the same prefix.

## 3. Internal Architecture: `@Mojo`, `execute()`, and Descriptor

### 3.1. Minimal Mojo Class

Short example:

```java
package dev.learning.tools;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.Mojo;

/** Writes a fixed message to the Maven log. */
@Mojo(name = "hello")
public class HelloMojo extends AbstractMojo {
    @Override
    public void execute() throws MojoExecutionException {
        getLog().info("Hello from a Maven Mojo");
    }
}
```

**This is only an illustrative class snippet**, not a complete project: for Maven to recognize it, you need a `maven-plugin` POM, plugin API, annotations, and a descriptor generator. The lab below uses the complete `GreetingMojo`; you do not need to create `HelloMojo`.

Parts:
- `@Mojo(name="hello")` registers the **goal name**, not the JAR name.
- `extends AbstractMojo` provides `getLog()` and Maven Mojo infrastructure.
- `execute()` is the goal entry point.
- `getLog().info(...)` uses the Maven logger instead of printing ad hoc with `System.out.println`.
- `MojoExecutionException` reports a technical failure when the goal cannot execute.

### 3.2. Annotations Are Inputs for Generating the Descriptor

Maven Plugin Tools scans classes and annotations while building the plugin. The Plugin Plugin generates metadata:

```text
greet-maven-plugin-1.0.0.jar
    |
    +-- dev/learning/tools/GreetingMojo.class
    +-- dev/learning/tools/GreetingFormatter.class
    +-- META-INF/maven/plugin.xml
```

The descriptor tells Maven:
- Which implementation class backs goal `greet`.
- Whether the goal has `requiresProject`, `threadSafe`, a default phase, or scopes.
- Parameters and data types.
- User property of each parameter.
- Defaults and required flags.
- Plugin dependency requirements.

**Do not write `plugin.xml` by hand for this annotation-based lab.** `maven-plugin-plugin:descriptor` is bound in the `maven-plugin` packaging lifecycle; running `package` generates the descriptor and packs it into the JAR. You do not need to invoke the descriptor generation goal manually after each build.

### 3.3. When Does Maven Read the Descriptor?

When a consumer invokes the plugin, Maven resolves the plugin artifact and reads `META-INF/maven/plugin.xml`. If this file does not exist or lacks the requested goal, Maven will not know which Mojo class to run, even if the JAR contains `GreetingMojo.class`.

Therefore:
- Having annotations in Java source **is not enough**.
- Maven Plugin Plugin must generate the descriptor during the build.
- The plugin JAR must contain the descriptor.
- The exact artifact/version must be installed or published so the consumer can fetch it.

## 4. `@Mojo`: Goal Identity and Metadata

A declaration can include multiple attributes:

```java
@Mojo(
    name = "greet",
    defaultPhase = LifecyclePhase.VALIDATE,
    requiresProject = true,
    threadSafe = true
)
public class GreetingMojo extends AbstractMojo {
    // execute() ...
}
```

This is a **class declaration template**, not a standalone Java file. Meaning:

| Attribute | Meaning | Note |
| --- | --- | --- |
| `name` | **Goal name** on the CLI | Required, unique within the same plugin |
| `defaultPhase` | Default phase used when bound appropriately | **Does not auto-run in all projects** |
| `requiresProject` | Whether a Maven project/POM is required | Default is typically true |
| `threadSafe` | Declares goal safe for parallel builds | Only set true when genuinely thread-safe |
| `aggregator` | Whether goal is aggregator/reactor-scoped | Do not enable blindly on per-module goals |
| `requiresDependencyResolution` | Requires resolving dependencies for a scope | May increase build time |
| `requiresDependencyCollection` | Requires collecting graph for a scope | Not the same as resolving all JARs |
| `requiresOnline` | Goal requires online access | Do not use for purely local goals |

### 4.1. Common Pitfall: `defaultPhase` Does Not Automatically Create a Lifecycle Binding

`@Mojo(defaultPhase = LifecyclePhase.VALIDATE)` acts as metadata for an appropriate phase, but **the annotation alone does not cause `mvn validate` in every project to discover and run the plugin**.

There are two distinct ways to run it:

**Invoke the goal directly:**

```bash
mvn dev.learning.tools:greet-maven-plugin:1.0.0:greet
```

**Bind the goal to the lifecycle in the consumer POM:**

```xml
<executions>
    <execution>
        <id>greet-on-validate</id>
        <phase>validate</phase>
        <goals>
            <goal>greet</goal>
        </goals>
    </execution>
</executions>
```

Once the consumer POM has `<execution>`, `mvn validate` runs the goal. Writing `<phase>validate</phase>` explicitly makes tutorials and pipelines easier to read; some goals have a default phase used by Maven when an execution omits `<phase>`, but **never assume every project automatically binds a goal just from its annotation**.

### 4.2. `threadSafe` Is Not a "Go Faster" Flag

With `mvn -T4`, Maven can execute independent modules across multiple threads. `threadSafe = true` is a **commitment by the plugin author**, not a mechanism that automatically locks shared state. If a goal writes to a shared file, a fixed port, or mutates static fields, marking `threadSafe = true` is wrong.

This lab only formats a message and logs via Maven without writing shared files, making it a simple example eligible to declare `threadSafe`. For complex goals, audit concurrency across plugin dependencies, caches, and external services before marking it.

### 4.3. Only Use `requiresDependencyResolution` When Needed

If a goal only reads text and the Maven project's `artifactId`, there is no need to resolve the dependency graph. Do not set `requiresDependencyResolution=ResolutionScope.TEST` arbitrarily: it can force Maven to download numerous test dependencies for a simple goal, slowing startup and introducing network failure points.

A goal that truly inspects the classpath might need:

```java
@Mojo(
    name = "inspect-classpath",
    requiresDependencyResolution = ResolutionScope.COMPILE
)
```

**This is a non-runnable metadata snippet** illustrating how to request compile dependencies. In real usage, import `ResolutionScope` and implement graph-inspection logic.

## 5. `@Parameter`: How Maven Supplies Input to a Mojo

Maven injects configuration into annotated fields or setters on the goal. Example:

```java
@Parameter(property = "greet.message", defaultValue = "Hello")
private String message;

@Parameter(property = "greet.name", required = true)
private String name;

@Parameter(property = "greet.times", defaultValue = "1")
private int times;

@Parameter(property = "greet.uppercase", defaultValue = "false")
private boolean uppercase;

@Parameter(defaultValue = "${project.artifactId}", readonly = true)
private String projectArtifactId;
```

**This is an illustrative set of fields; the lab has the full class with these exact fields and `execute()`.**

| `@Parameter` Element | Effect | Example |
| --- | --- | --- |
| `property` | Maven property name accepted from `-D...` or properties | `greet.name` |
| `defaultValue` | Default value, may contain Maven expressions | `Hello` or `${project.artifactId}` |
| `required` | Maven requires a value after configuration | `required = true` |
| `readonly` | Restricts user from directly configuring system info | Project `artifactId` |
| `name` | Parameter name differing from field name | `@Parameter(name="displayName")` |
| `alias` | Alternative parameter name | Supports compatible POM configs |
| Java field type | Converter target type injected into field | `String`, `boolean`, `int`, `File`, lists... |

### 5.1. `property` Differs from the POM Element Name

With field `private String name`:

```java
@Parameter(property = "greet.name", required = true)
private String name;
```

Supplying from the CLI:

```bash
mvn dev.learning.tools:greet-maven-plugin:1.0.0:greet -Dgreet.name=Lan
```

Supplying from POM plugin configuration:

```xml
<configuration>
    <name>Lan</name>
</configuration>
```

**Note:** the POM element is `<name>` (or the name declared via `name`), whereas `greet.name` is the **property name** for `-D`. Do not write `<greet.name>Lan</greet.name>` assuming Maven treats it as the same parameter.

### 5.2. `required` Does Not Replace Domain Validation

`@Parameter(required=true)` causes Maven to fail if a required parameter cannot be injected. However, you still need to **validate invalid values yourself**, such as:
- A string `"   "` containing only whitespace.
- Integer `0` or a negative number for repeat count.
- A file path outside the project output directory.
- An invalid package name.
- A token/configuration with an unexpected format.

The lab checks `name.isBlank()` and `1 <= times <= 5` inside `execute()`. `required=true` combined with `defaultValue` does not force the user to pass it manually: if the default yields a valid value, the parameter is no longer missing.

### 5.3. `defaultValue` and Maven Expressions

`@Parameter(defaultValue = "${project.artifactId}", readonly=true)` retrieves the consumer project's `artifactId` via Maven's expression evaluator. Common expressions:

```text
${project.groupId}
${project.artifactId}
${project.version}
${project.build.directory}
${session}
${settings}
```

Requires an **appropriate Maven execution context**, matching field type, and clear module context. Do not assume `${project.artifactId}` is the plugin's name: when the goal runs on a consumer project, it usually points to the **consumer's `artifactId`**.

If a plugin uses `MavenProject` or session objects instead of `String` expressions, add the proper API dependencies/scopes and consider Maven 3/Maven 4 compatibility. Using `String` in the first lesson keeps parameter injection clear.

### 5.4. `File`, `List`, `boolean`, and Numbers

Reference example (not part of the lab):

```java
@Parameter(
    defaultValue = "${project.build.directory}/generated-reports",
    property = "audit.outputDirectory"
)
private java.io.File outputDirectory;

@Parameter(defaultValue = "false", property = "audit.failOnWarning")
private boolean failOnWarning;

@Parameter(property = "audit.maxItems", defaultValue = "100")
private int maxItems;
```

If a user sets `maxItems=not-a-number`, the Maven converter can fail **before `execute()`**. For `File` fields, validate canonical destination and permissions; never write to paths outside the workspace without authorization. Parameters are untrusted inputs, not guaranteed safe.

**Setter injection** is also supported by Maven Plugin Tools in appropriate versions. For simple fields, annotated private fields are clear enough; no need to write getters/setters solely for Maven injection. If using setters, check the exact syntax and Plugin Tools version in the official documentation before changing code.

### 5.5. Precedence Between POM and CLI

Maven combines:
- XML `<configuration>` on the plugin/execution in the POM.
- User/system properties like `-Dgreet.name=Lan`.
- `defaultValue` in the annotation.
- Maven model expressions.

**Do not unconditionally claim that `-D` always overrides every XML configuration element.** Explicit XML configuration and expression/property resolution follow Maven/plugin configurator rules depending on how the field is declared. The clearest way to learn and verify is:
1. Omit `<name>` in the consumer POM and pass `-Dgreet.name=Lan`.
2. Set `<times>2</times>` in the consumer POM and omit `-Dgreet.times` in that command.
3. Test one source per parameter in the lab.
4. When mandatory CLI overrides must be supported, design/document configuration using well-defined Maven expressions and test behavior on the pinned version.

## 6. Complete Lab: The "greet" Plugin in Java 17

Create **two independent Maven projects**:
- `plugin/`: Maven plugin code, packaged as `maven-plugin`.
- `consumer/`: project invoking the plugin; no Java source needed for this demo.

Inside a dedicated workspace, directory tree:

```text
maven-mojo-lab/
├── plugin/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/learning/tools/
│       │   ├── GreetingFormatter.java
│       │   ├── GreetingPreview.java
│       │   └── GreetingMojo.java
│       └── test/java/dev/learning/tools/
│           └── GreetingFormatterTest.java
└── consumer/
    └── pom.xml
```

There is no parent aggregator at `maven-mojo-lab/`; use `mvn -f plugin/pom.xml` and `mvn -f consumer/pom.xml` from **the `maven-mojo-lab` directory**. This is the cleanest way to avoid circular dependencies between a plugin and the project using it.

### 6.1. Preparing Directories

Linux/macOS:

```bash
mkdir -p maven-mojo-lab/plugin/src/main/java/dev/learning/tools
mkdir -p maven-mojo-lab/plugin/src/test/java/dev/learning/tools
mkdir -p maven-mojo-lab/consumer
cd maven-mojo-lab
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "maven-mojo-lab/plugin/src/main/java/dev/learning/tools" | Out-Null
New-Item -ItemType Directory -Force -Path "maven-mojo-lab/plugin/src/test/java/dev/learning/tools" | Out-Null
New-Item -ItemType Directory -Force -Path "maven-mojo-lab/consumer" | Out-Null
Set-Location maven-mojo-lab
```

Requires JDK 17+, Maven 3.9.x, an authorized repository mirror, and write access to the workspace/local Maven repository. **The Maven plugin is installed into the local repo via `install` so the consumer can use it**; it is not published to Central/Nexus in this lab.

### 6.2. Complete `plugin/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.tools</groupId>
    <artifactId>greet-maven-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>
    <name>Learning Greeting Maven Plugin</name>
    <description>
        A tiny Maven plugin for learning Mojo goal and parameters.
    </description>

    <prerequisites>
        <maven>3.9.0</maven>
    </prerequisites>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <maven.plugin.tools.version>3.16.0</maven.plugin.tools.version>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <!-- Maven provides this API when the plugin runs. -->
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>3.9.16</version>
            <scope>provided</scope>
        </dependency>

        <!-- Annotations used when building the plugin descriptor. -->
        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>${maven.plugin.tools.version}</version>
            <scope>provided</scope>
        </dependency>

        <!-- Test dependency, excluded from plugin runtime. -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-plugin-plugin</artifactId>
                <version>${maven.plugin.tools.version}</version>
                <configuration>
                    <goalPrefix>greet</goalPrefix>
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

Detailed explanation:

- `packaging=maven-plugin` is not regular `jar`; Maven uses the bindings needed to generate the descriptor.
- `maven-plugin-api` provides `AbstractMojo`, `MojoExecutionException`, and `MojoFailureException`; `provided` avoids bundling Maven runtime APIs as separate libraries inside the plugin JAR.
- `maven-plugin-annotations` provides `@Mojo`, `@Parameter`; `provided` because annotations generate build-time metadata and are not needed as a runtime library.
- Plugin Tools version `3.16.0` is pinned identically for both annotations and the Plugin Plugin to prevent mismatches.
- Java compiler `release=17` means consumers need a runtime supporting Java 17+ plugin bytecode.
- `goalPrefix=greet` sets the intended prefix name; **fully-qualified invocation is used in the lab** so it does not rely on repo `pluginGroups`/metadata.
- Surefire 3.6.1 supports JUnit Jupiter tests.
- The POM has no `distributionManagement` and uses no release credentials. Only local install, no `deploy`.
- `<prerequisites><maven>3.9.0</maven></prerequisites>` documents the minimum Maven version in the plugin project; Maven 4 handles descriptor prerequisites under new rules. To enforce Maven 3.x execution versions in consumers, use a CI matrix and explicit plugin version constraints; `prerequisites` alone does not auto-download Maven.

**The plugin project already declares Maven Plugin Plugin 3.16.0 under `build/plugins`; `plugin:descriptor` is bound by default in the `maven-plugin` packaging lifecycle.** Do not add a custom redundant `descriptor` execution that might generate duplicate descriptors in the wrong phase.

### 6.3. `GreetingFormatter.java`

File `plugin/src/main/java/dev/learning/tools/GreetingFormatter.java`:

```java
package dev.learning.tools;

import java.util.Locale;

/**
 * Pure Java helper, easy to unit test without starting Maven.
 */
public final class GreetingFormatter {

    private GreetingFormatter() {
    }

    public static String format(
            String message,
            String name,
            boolean uppercase) {

        if (message == null || message.isBlank()) {
            throw new IllegalArgumentException(
                "greet.message must not be blank");
        }

        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "greet.name must not be blank");
        }

        String result = message.strip() + ", " + name.strip() + "!";
        return uppercase
            ? result.toUpperCase(Locale.ROOT)
            : result;
    }
}
```

This is **pure Java logic**, independent of the Maven API:
- `strip()` removes Unicode whitespace per JDK rules.
- `isBlank()` rejects whitespace-only input.
- `Locale.ROOT` keeps uppercase behavior independent of the machine's default locale.
- Validation throws `IllegalArgumentException`; the Mojo converts it into an appropriate build error in the adapter layer.

Separating business logic from Maven execution APIs makes testing easier and supports reuse when adding more goals.

### 6.4. `GreetingPreview.java`: Verifiable Pure Java Stdout

File `plugin/src/main/java/dev/learning/tools/GreetingPreview.java`:

```java
package dev.learning.tools;

public final class GreetingPreview {

    private GreetingPreview() {
    }

    public static void main(String[] args) {
        System.out.println(
            GreetingFormatter.format("Hello", "Lan", false));
        System.out.println(
            GreetingFormatter.format("Xin chào", "Mai", true));
    }
}
```

**Exact stdout of this Java program:**

```text
Hello, Lan!
XIN CHÀO, MAI!
```

Command to run after building:

```bash
java -cp plugin/target/classes dev.learning.tools.GreetingPreview
```

This differs from Maven Plugin logging: `getLog().info(...)` is formatted by Maven with prefixes/ANSI/console details depending on Maven and settings. **Do not equate Maven logs verbatim with `GreetingPreview`'s exact stdout.**

### 6.5. `GreetingMojo.java`: A Real Goal with Parameters

File `plugin/src/main/java/dev/learning/tools/GreetingMojo.java`:

```java
package dev.learning.tools;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugin.MojoFailureException;
import org.apache.maven.plugins.annotations.LifecyclePhase;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;

/**
 * Logs a configurable greeting in the current Maven project.
 */
@Mojo(
    name = "greet",
    defaultPhase = LifecyclePhase.VALIDATE,
    requiresProject = true,
    threadSafe = true
)
public final class GreetingMojo extends AbstractMojo {

    /** Greeting prefix, e.g. Hello. */
    @Parameter(property = "greet.message", defaultValue = "Hello")
    private String message;

    /** Name to greet; required from POM or property. */
    @Parameter(property = "greet.name", required = true)
    private String name;

    /** Number of greeting messages. */
    @Parameter(property = "greet.times", defaultValue = "1")
    private int times;

    /** Uppercase using a locale-independent helper. */
    @Parameter(property = "greet.uppercase", defaultValue = "false")
    private boolean uppercase;

    /** Maven project currently consuming the plugin. */
    @Parameter(
        defaultValue = "${project.artifactId}",
        readonly = true
    )
    private String projectArtifactId;

    @Override
    public void execute()
            throws MojoExecutionException, MojoFailureException {

        if (name == null || name.isBlank()) {
            throw new MojoFailureException(
                "greet.name must not be blank");
        }

        if (times < 1 || times > 5) {
            throw new MojoFailureException(
                "greet.times must be between 1 and 5");
        }

        final String line;
        try {
            line = GreetingFormatter.format(
                message, name, uppercase);
        } catch (IllegalArgumentException ex) {
            throw new MojoFailureException(ex.getMessage());
        }

        for (int i = 0; i < times; i++) {
            getLog().info(
                "[" + projectArtifactId + "] " + line);
        }
    }
}
```

This class defines a goal named `greet` with no network or filesystem mutation. After Maven injects parameters, it:
1. Checks `name` and repeat count.
2. Uses `GreetingFormatter` to build the message.
3. Writes `times` lines via the Maven logger.
4. Throws `MojoFailureException` if user configuration is invalid.
5. Lets Maven return a build failure instead of calling `System.exit`.

**Compile note:** imports for `@Mojo` and `@Parameter` reside in `org.apache.maven.plugins.annotations`, distinct from `org.apache.maven.plugin` where `AbstractMojo` lives. Do not mistakenly import `org.apache.maven.plugin.Mojo` (the interface) as an annotation.

### 6.6. Why Not Inject `MavenProject` Here?

The Mojo needs the project `artifactId` to illustrate a Maven expression, which only requires a `String`:

```java
@Parameter(defaultValue = "${project.artifactId}", readonly = true)
private String projectArtifactId;
```

When the consumer `greet-consumer` invokes the goal, the log message carries the `[greet-consumer]` tag. If you genuinely need to read the dependency graph, build directory, or modules, you can inject `MavenProject` using the appropriate API (typically `@Parameter(defaultValue="${project}", readonly=true)`) and add `maven-core` in `provided` scope; **there is no need for that in a simple lesson**, avoiding coupling to Maven internals.

## 7. Unit Tests for the Java Logic

File `plugin/src/test/java/dev/learning/tools/GreetingFormatterTest.java`:

```java
package dev.learning.tools;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingFormatterTest {

    @Test
    void formatsSimpleGreeting() {
        assertEquals(
            "Hello, Lan!",
            GreetingFormatter.format("Hello", "Lan", false));
    }

    @Test
    void trimsMessageAndName() {
        assertEquals(
            "Xin chào, Mai!",
            GreetingFormatter.format(
                "  Xin chào  ", "  Mai  ", false));
    }

    @Test
    void uppercasesWithRootLocale() {
        assertEquals(
            "XIN CHÀO, MAI!",
            GreetingFormatter.format(
                "Xin chào", "Mai", true));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GreetingFormatter.format("Hello", "   ", false));
    }

    @Test
    void rejectsBlankMessage() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GreetingFormatter.format(" ", "Lan", false));
    }
}
```

**5 JUnit Jupiter tests**:
- Basic formatting.
- Trimming.
- Locale-independent uppercase.
- Blank name.
- Blank message.

These are **unit tests of a pure helper**, not integration tests proving Maven injected the annotated fields. For parameter injection, run the consumer goal with the configurations below or use the Maven Plugin Testing Harness/Invoker Plugin.

### 7.1. Building and Installing the Plugin Locally

From the `maven-mojo-lab` root directory:

```bash
mvn --version
java -version
mvn -B -ntp -f plugin/pom.xml clean install
```

Maven runs the `maven-plugin` lifecycle:
- Compiles main Java classes.
- Generates `plugin.xml` during the plugin descriptor goal.
- Runs the 5 JUnit Jupiter tests.
- Packages `plugin/target/greet-maven-plugin-1.0.0.jar`.
- Installs the plugin artifact and POM into the **local Maven repository**.

Expected Surefire summary in the plugin project:

```text
Tests run: 5, Failures: 0, Errors: 0, Skipped: 0
```

These statistics reflect the source code and standard build conditions, **not a full Maven log**; if the environment lacks Maven plugin API/dependencies or has the wrong JDK, the build cannot complete.

### 7.2. Verifying the Descriptor Inside the JAR

Linux/macOS:

```bash
jar tf plugin/target/greet-maven-plugin-1.0.0.jar | grep 'META-INF/maven/plugin.xml'
```

Windows PowerShell:

```powershell
jar tf "plugin/target/greet-maven-plugin-1.0.0.jar" |
    Select-String "META-INF/maven/plugin.xml"
```

**Expected path in the listing:**

```text
META-INF/maven/plugin.xml
```

The descriptor is not a Java source file you write manually; it is produced by the Maven Plugin Plugin. You can inspect `plugin/target/classes/META-INF/maven/plugin.xml` if you need to debug during `process-classes`.

### 7.3. Running the Java Preview

```bash
java -cp plugin/target/classes dev.learning.tools.GreetingPreview
```

Exact stdout result:

```text
Hello, Lan!
XIN CHÀO, MAI!
```

This command **does not invoke a Mojo**; it only executes the compiled Java helper. The consumer step next runs the actual Maven goal.

## 8. Consumer Project: Invoking the Goal and Binding to the Lifecycle

Complete `consumer/pom.xml` file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.demo</groupId>
    <artifactId>greet-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>dev.learning.tools</groupId>
                <artifactId>greet-maven-plugin</artifactId>
                <version>1.0.0</version>

                <configuration>
                    <!-- Name comes from CLI property greet.name. -->
                    <message>Hello</message>
                    <times>2</times>
                    <uppercase>false</uppercase>
                </configuration>

                <executions>
                    <execution>
                        <id>greet-on-validate</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>greet</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why does the consumer use `packaging=pom`?** The lesson only needs project context and a plugin goal, with no consumer Java source. The `validate` build phase is still valid for a POM project. In a real `jar` application, you can attach the plugin to the app's POM without changing goal logic.

### 8.1. Running the Goal Directly

After `plugin clean install`:

```bash
mvn -B -ntp -f consumer/pom.xml dev.learning.tools:greet-maven-plugin:1.0.0:greet -Dgreet.name=Lan
```

Maven resolves the plugin from the installed local Maven repository and injects:
- `name=Lan` from `-Dgreet.name=Lan`.
- `message=Hello` from the POM.
- `times=2` from the POM.
- `uppercase=false` from the POM.
- `projectArtifactId=greet-consumer` from the Maven project expression.

**Payload of the 2 message lines in Maven INFO logs:**

```text
[greet-consumer] Hello, Lan!
[greet-consumer] Hello, Lan!
```

There may be `[INFO]` prefixes, plugin execution banners, project logs, and ANSI differences; this is the **payload of the two log messages**, not the verbatim full stdout of a Maven invocation.

### 8.2. Running the `validate` Phase

```bash
mvn -B -ntp -f consumer/pom.xml validate -Dgreet.name=Lan
```

The consumer POM binds `greet` to `validate`, so the **same two message payloads** are expected. Unlike `mvn plugin:goal`, `mvn validate` executes the lifecycle phase and any goals bound to that phase.

Running `mvn validate` **does not** automatically run the goal on projects that have not declared an `<execution>`. If you remove the `<executions>` section from the consumer POM, the goal is no longer bound to `validate` merely because the Mojo specifies `defaultPhase=VALIDATE`.

### 8.3. Changing the Name from the CLI

```bash
mvn -B -ntp -f consumer/pom.xml validate -Dgreet.name=Mai
```

The POM omits `<name>`, so user property `-Dgreet.name` supplies the parameter. The two message payloads:

```text
[greet-consumer] Hello, Mai!
[greet-consumer] Hello, Mai!
```

If you want to try configuring the name directly in the POM, add `<name>Hoa</name>` under `<configuration>` and drop `-Dgreet.name`. These are two **alternative configuration sources**; do not feed a parameter from both POM and CLI and assume precedence without testing.

### 8.4. Using `defaultValue`

In the consumer POM, if you **delete `<message>Hello</message>`** from `<configuration>`, the annotation default `Hello` still supplies the message. If you also delete `<times>2</times>`, the annotation default `1` causes the goal to log **one** line. Deleting `name` without passing `-Dgreet.name` behaves differently: `@Parameter(required=true)` has no default, so the goal should fail when Maven has no value.

### 8.5. Direct Goal and Lifecycle May Run Twice

A command such as:

```bash
mvn -B -ntp -f consumer/pom.xml validate dev.learning.tools:greet-maven-plugin:1.0.0:greet -Dgreet.name=Lan
```

includes **two requested tasks**:
1. Phase `validate`, which has execution `greet-on-validate`.
2. The `greet` goal invoked directly.

When both execute normally, the goal may log **4 message payloads** because each invocation uses `times=2`. This is not a bug where "Maven ran twice on its own," but because the user requested both the phase and the goal; when debugging, inspect execution banners and goal invocations.

### 8.6. Managing Plugin Versions

Consumer POMs should pin the version:

```xml
<plugin>
    <groupId>dev.learning.tools</groupId>
    <artifactId>greet-maven-plugin</artifactId>
    <version>1.0.0</version>
</plugin>
```

This is a snippet, not the full plugin config. Version pinning supports reproducibility and security reviews. A Maven plugin artifact's bytes should never be overwritten under the same published release version; when fixing plugin code, release **1.0.1** or a new version per policy.

## 9. Parameter Errors to Know

### 9.1. Missing Required Parameter

Run the consumer when `name` is not supplied:

```bash
mvn -B -ntp -f consumer/pom.xml validate
```

Because `@Parameter(property="greet.name",required=true)` has no default and the consumer POM has no `<name>`, Maven reports a goal configuration/injection error. **Do not record a specific error log string as "exact stdout"**, as messages and stack traces vary across Maven/Plugin Tools versions.

To fix, add `-Dgreet.name=Lan` or configure `<name>Lan</name>` in the consumer POM.

### 9.2. Blank Name

```bash
mvn -B -ntp -f consumer/pom.xml validate "-Dgreet.name=   "
```

If the shell preserves the three spaces, Maven can inject the parameter, and `name.isBlank()` causes the Mojo to throw `MojoFailureException` with message `greet.name must not be blank`. **This is a user input failure**, not a reason to disable Maven error handling or edit the descriptor file.

### 9.3. Invalid Repeat Count

To avoid XML/CLI precedence confusion, change consumer POM `<times>2</times>` to `<times>0</times>` and run:

```bash
mvn -B -ntp -f consumer/pom.xml validate -Dgreet.name=Lan
```

The Mojo throws `MojoFailureException("greet.times must be between 1 and 5")`. Restore the POM to a value in `1–5`.

If you write `<times>abc</times>`, Maven can fail **before `execute()`** when the converter cannot parse the string as an `int`. Conversion errors differ from domain validation errors; look for the parameter name and expected Java type in the log.

### 9.4. Blank Message

Change `<message>Hello</message>` to `<message> </message>` and run the goal. The helper catches the blank message and the Mojo reports `greet.message must not be blank`. Maven may normalize XML whitespace during configuration; depending on the injected value, the specific message may be a blank-value error or the default being applied. The takeaway is **do not rely solely on `required`/`default`**: input validation inside `execute()` is still necessary for user-controlled data.

### 9.5. Difference Between the Two Key Exceptions

| Exception | Use When | Example |
| --- | --- | --- |
| `MojoFailureException` | Input/project condition violates policy and is fixable by the user | Blank name, out-of-range count, missing required config |
| `MojoExecutionException` | Technical error prevents the goal from executing | Cannot read file, I/O failure, cannot reach service |

Both can lead to `BUILD FAILURE` and a non-zero exit code. Do not use `System.exit(0)` to mask errors or `System.out.println` as the sole notification channel. These exceptions help Maven and CI handle error context properly.

## 10. Inspecting Metadata and Goal Descriptions

### 10.1. `help:describe`

After `install`ing the plugin, you can use the Apache Maven Help Plugin:

```bash
mvn -B -ntp -f consumer/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=dev.learning.tools:greet-maven-plugin:1.0.0 -Dgoal=greet -Ddetail=true
```

The Help Plugin reads the plugin descriptor and displays the goal, metadata, and parameters. Verify:
- Goal name `greet`.
- Implementation `dev.learning.tools.GreetingMojo`.
- `greet.name` required; `greet.message` default `Hello`.
- `greet.times` default `1`, `greet.uppercase` default `false`.
- `defaultPhase=validate` if shown by the descriptor/help view.
- Java types of fields.

Official documentation: [help:describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html).

### 10.2. Optional `helpmojo` in Plugin Plugin

Apache Maven Plugin Plugin supports the `helpmojo` goal to generate a separate `HelpMojo` in the plugin source/build output. If you want `greet:help`, you can add an optional Plugin Plugin execution:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-plugin-plugin</artifactId>
    <version>3.16.0</version>
    <executions>
        <execution>
            <id>generated-help-goal</id>
            <goals>
                <goal>helpmojo</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

**This is an advanced configuration not included in the basic runnable POM.** It should be merged into the existing Plugin Plugin declaration without creating duplicate plugin entries. `helpmojo` and `descriptor` are distinct goals; generating the descriptor for `@Mojo` normally only needs the `maven-plugin` lifecycle and a compatible Plugin Plugin version.

### 10.3. Do Not Confuse `help:describe` with `help:evaluate`

- `help:describe`: inspects **plugin/goal/parameter metadata**.
- `help:evaluate`: evaluates Maven expressions, such as `project.version`.
- `help:effective-pom`: inspects POM configuration after inheritance/profiles.
- `help:effective-settings`: inspects merged settings, which may contain sensitive information.

When a goal does not receive an expected parameter, inspect the descriptor and effective configuration rather than relying solely on source annotations; the consumer might be running an **older plugin version** from a repository/cache.

## 11. Plugin Prefix and Goal Discovery

### 11.1. Fully-Qualified Invocation Is Safest for the Lab

```bash
mvn -B -ntp -f consumer/pom.xml dev.learning.tools:greet-maven-plugin:1.0.0:greet -Dgreet.name=Lan
```

Advantage: Maven knows the exact `groupId`, `artifactId`, `version`, and `goal`. No guessing plugin prefixes or configuring `pluginGroups` is required.

### 11.2. When Can You Use `greet:greet`?

By the `greet-maven-plugin` naming convention, the expected prefix is `greet`. However, the command:

```bash
mvn greet:greet -Dgreet.name=Lan
```

may fail because Maven cannot find a prefix mapping in the current project's plugins or configured plugin groups. You can add a custom plugin group in `settings.xml`:

```xml
<pluginGroups>
    <pluginGroup>dev.learning.tools</pluginGroup>
</pluginGroups>
```

**This is only a settings fragment**, not a complete `settings.xml`. For CLI commands in CI, use full coordinates and pinned versions instead of relying heavily on prefix discovery/network metadata.

### 11.3. `pluginManagement` Does Not Make a Plugin Run Automatically

`<pluginManagement>` can provide default plugin versions/configurations for child modules, but **does not automatically bind plugin goals to the lifecycle**. To run, the plugin still needs to be declared under `<build><plugins>` with executions or invoked directly as appropriate. This is a common reason why a "configured" custom goal does not run during `mvn verify`.

## 12. Testing a Custom Maven Plugin at the Right Layers

### 12.1. Unit Tests

The lab tested `GreetingFormatter` with 5 JUnit tests. This is a good way to test pure logic, but **it does not prove**:
- That the descriptor includes the `greet` goal.
- That Maven injects `@Parameter` properly.
- That `<executions>` triggers the goal at the desired phase.
- That error mapping is accurate inside a Maven build.
- That the plugin works on target Maven runtime/JDK versions.

Therefore, additional tests that execute the real goal are required.

### 12.2. Integration Tests via Consumer

A simple smoke test from the root:

```bash
mvn -B -ntp -f plugin/pom.xml clean install
mvn -B -ntp -f consumer/pom.xml validate -Dgreet.name=Lan
```

Verify:
- The plugin artifact installs successfully.
- The descriptor exists.
- The consumer resolves the exact plugin coordinates.
- The goal runs cleanly at `validate`.
- The log payload is printed twice due to `times=2`.
- Maven exits with code `0`.
- Missing `name` returns a non-zero exit code.

**Do not use `mvn -fn` or `-DskipTests` to pass checks**. In CI, verify both exit codes and test reports.

### 12.3. Maven Plugin Testing Harness

Apache Maven provides the [Maven Plugin Testing Harness](https://maven.apache.org/plugin-testing/), which helps set up a Mojo testing context and invoke goals in a test environment. As a project grows, you can write tests for:
- Loading a Mojo via the plugin descriptor.
- Field injection from a sample POM.
- Goal execution success/failure.
- Logging, file outputs, and project context.

**You do not need to force the harness into a basic example if test POMs/fixtures are not yet set up.** Do not claim `GreetingFormatterTest` is a harness integration test; it only tests a pure helper.

### 12.4. Maven Invoker Plugin

The [Maven Invoker Plugin](https://maven.apache.org/plugins/maven-invoker-plugin/) can execute example consumer projects as real integration tests. A test fixture can:
1. Build/install the plugin under test into a local test repository.
2. Run example `consumer/pom.xml` with `-Dgreet.name=Lan`.
3. Verify build success and log/payload.
4. Run a scenario missing a required field to verify failure.
5. Avoid publishing any test artifact to a remote repository.

Isolate test repositories/workspaces so you do not accidentally pick up a SNAPSHOT or cached plugin artifact from another version.

### 12.5. Testing the Maven CLI Version Matrix

The plugin targets Java 17, `maven-plugin-api` version `3.9.16`, and Plugin Tools `3.16.0`; test on the **enterprise-supported Maven 3.9.x version** and JDK 17, plus JDK 21 if consumers need it. Do not assume every Maven 3 or Maven 4 version is compatible simply because the package compiles. Maven 4 evolves its API and plugin descriptor semantics separately; when supporting Maven 4, check compatibility and test on an approved Maven 4 release.

## 13. Advanced Parameters and Dependency Injection

### 13.1. `MavenProject`/`MavenSession`

If a goal needs richer project information, you can declare fields with Maven expressions:

```java
// Snippet: requires importing MavenProject and appropriate Maven API dependencies.
@Parameter(defaultValue = "${project}", readonly = true)
private org.apache.maven.project.MavenProject project;
```

Unlike `projectArtifactId` of type `String` in the lab, `MavenProject` requires the appropriate API dependency (usually `maven-core` in `provided` scope for Maven 3 plugins) and should not be mutated arbitrarily. Goals used in a parallel reactor must avoid unsynchronized mutable project state.

### 13.2. `@Component` and Dependency Injection

Plugin Tools offers `@Component` to obtain Maven/Plexus components when genuinely needed, alongside `@Parameter` for configuration/project context. Do not confuse them:
- `@Parameter` -> configuration/expression/field injection.
- `@Component` -> component/service injection.

A custom goal may need Plexus/Sisu container services, but check service lifecycle/scope when running in Maven Daemon or `-T` parallel builds. For plain text utilities, do not add unnecessary service injection.

### 13.3. `@Execute`: Forking a Lifecycle, Not Setting the Goal's Default

Plugin Tools provides `@Execute` for goals that must fork another goal/phase/lifecycle. This is an advanced feature; misuse can run unwanted extra compiles/tests or create invocation loops. **This lab needs no forked lifecycle**: `execute()` only logs.

`@Mojo(defaultPhase=VALIDATE)` is not `@Execute(phase=...)`:
- `defaultPhase` states the default phase when the goal is bound.
- `@Execute` defines a forked execution associated with the goal.

Before using `@Execute`, consult the [Mojo API Specification](https://maven.apache.org/developers/mojo-api-specification.html) and distinguish forked vs. main lifecycles.

### 13.4. Aggregator vs. Per-Module Goals

A goal marked `aggregator=true` can operate across the reactor rather than per project like an ordinary goal, though lifecycle and CLI behavior have nuances. If a goal must produce **a single** combined report for a multi-module build:
- Define when it runs once versus per project.
- Use appropriate `MavenProject`/session APIs.
- Do not assume `aggregator=true` automatically collects dependency graphs or renders reports.
- Avoid shared output paths written concurrently by multiple modules.
- Test with `mvn -T4`, `-pl`, `-am`, and when invoked from submodules.

The lab `GreetingMojo` is a standard **per-project goal** and does not need `aggregator`.

## 14. Security and Designing a Production-Quality Mojo

### 14.1. Validate Inputs Before Side Effects

A goal writing a report file must validate:
- Filename/path falls within an allowed directory.
- No path traversal escaping the workspace.
- Does not overwrite critical files.
- Does not construct arbitrary shell commands from user input.
- Does not log secrets.
- Does not initiate unsolicited network connections.
- Does not alter already published release contents.

The lab avoids side effects to stay focused on annotation/parameter injection. Real goals must define trust boundaries before reading/writing the filesystem or spawning external processes.

### 14.2. Never Log Credentials

Parameters like `apiToken` or `password` must never be printed via `getLog().info`, even if it makes debugging easier. Use a CI secret manager, Maven `settings.xml` server credentials where appropriate, least privilege, and never commit secrets in POMs. Note that a Maven plugin running in CI can see the build's environment and credentials; review plugin dependencies/provenance and isolate CI jobs where needed.

### 14.3. Do Not Use Dynamic Plugin Versions in Release Pipelines

Consumers should pin plugin versions, such as `1.0.0`, instead of depending on changing repository state. If plugin code needs a hotfix, publish a new version and keep `META-INF/maven/plugin.xml` aligned with the new logic. A local `mvn install` can overwrite an artifact of the same version in the cache; never treat that as acceptable practice for immutable remote release repositories.

### 14.4. Thread Safety, Maven Daemon, and Classloaders

A goal with static mutable caches, global mutable fields, or stateful singleton services may not be thread-safe; with `mvnd` or long-lived JVMs, state leaks across builds become even more critical. `@Mojo(threadSafe=true)` must rest on evidence/tests, not be used to silence Maven warnings. If a goal writes to `target/generated-sources`, use a per-module directory and avoid paths shared across the reactor.

### 14.5. Maven Plugin API Version Compatibility

`maven-plugin-api` is supplied by the Maven runtime when the plugin executes. Do not bundle another Maven Core inside a plugin fat JAR. If you call APIs introduced only in Maven 3.9.16, a consumer running Maven 3.9.0 may hit linkage errors even though the code compiled. This lab uses only stable basic APIs; in real projects you must:
- Pin the minimum Maven version matching the APIs used.
- Run compatibility tests.
- Avoid internal/non-public Maven classes.
- Follow Maven 4 migration docs when porting plugins to Maven 4.

## 15. Symptom-Based Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `No plugin descriptor found` | Wrong packaging or descriptor not generated/packaged | Check `maven-plugin`, Plugin Plugin, `plugin.xml` |
| `No plugin found for prefix` | Missing prefix mapping/`pluginGroups`, run from another project | Invoke full `groupId:artifactId:version:goal` |
| `Could not find goal 'greet'` | Descriptor lacks goal or consumer uses older plugin version | Check `@Mojo(name)` and descriptor in the exact JAR |
| `@Mojo cannot be resolved` | Missing `maven-plugin-annotations` dependency | Add `provided` dependency |
| `AbstractMojo cannot be resolved` | Missing `maven-plugin-api` dependency | Add `provided` API dependency |
| Goal does not run on `mvn validate` | Only `defaultPhase` or `pluginManagement` present | Add `build/plugins/executions` |
| Required parameter missing | `name` has no value | `-Dgreet.name=...` or POM `<name>` |
| `-D` parameter has no effect | Wrong property name or explicit POM config overrides it | Inspect descriptor and actual effective config |
| Repeat value `abc` fails before `execute` | Cannot convert to `int` | Provide a valid integer |
| Repeat `0` fails in `execute` | Mojo domain validation | Change to `1–5` |
| `BUILD FAILURE` after `MojoFailureException` | Input/project violates policy | Fix config; do not use `-fn` |
| Java class version error | Runtime JDK older than target 17 | Provision JDK 17+ |
| `ClassNotFoundException` for Maven API | Incorrect plugin dependencies/scope or version incompatibility | Fix POM and compatibility matrix |
| Tests do not run | Surefire/test naming or skip flags | Check `GreetingFormatterTest` and reports |
| `mvn install` passes but consumer fails to resolve | Different local repo or wrong version/`groupId` | Check `-Dmaven.repo.local`, GAV, and POM |
| Plugin output differs from Java stdout | Maven logger adds prefixes/ANSI | Compare log payload, not full console |
| Plugin runs twice | Both phase and goal passed in one command | Inspect executions/task list |
| Reactor parallel conflict | Shared output/static state | `-T1` to reproduce, fix goal thread safety |
| Security scanner flags bundled Maven API | Incorrect scope | Use `provided`, check plugin JAR dependencies |
| Remote `deploy` rejected | Permissions/immutability policy | Do not overwrite; release new version |

### 15.1. Diagnostic Command Checklist

```bash
java -version
mvn --version
mvn -B -ntp -f plugin/pom.xml clean verify
jar tf plugin/target/greet-maven-plugin-1.0.0.jar
mvn -B -ntp -f plugin/pom.xml install
mvn -B -ntp -f consumer/pom.xml validate -Dgreet.name=Lan
```

These commands are for the **lab**; do not run ad-hoc plugin downloads/deploys on production projects just for debugging. For more detail, start with `-e`; `-X` can print sensitive configuration and should not be enabled by default on CI jobs with tokens.

## 16. Exercises and Answers

**Exercise 1 — Distinguish concepts.** How do a Mojo, a plugin, and a goal differ?

**Answer:** A plugin is a Maven artifact that can contain multiple goals; each goal is typically implemented by a Mojo class whose `execute()` method Maven calls.

**Exercise 2 — Naming.** Should a third-party plugin be named `maven-greet-plugin`?

**Answer:** No. The `maven-...-plugin` pattern is reserved for official Apache plugins; use `greet-maven-plugin` or `<prefix>-maven-plugin`.

**Exercise 3 — Descriptor.** Why can `GreetingMojo.class` compile yet Maven still fail to find the goal?

**Answer:** The JAR may lack `META-INF/maven/plugin.xml` or the descriptor may omit `greet`. Check packaging and Maven Plugin Plugin.

**Exercise 4 — Goal name.** Which annotation defines the goal name?

**Answer:** `@Mojo(name="greet")`.

**Exercise 5 — Required.** Which parameter does the lab require from the consumer?

**Answer:** `name`, property `greet.name`, with no default.

**Exercise 6 — CLI.** How do you pass the name `Lan`?

**Answer:** `-Dgreet.name=Lan` or `<name>Lan</name>` in plugin `<configuration>`.

**Exercise 7 — POM.** Why `<times>2</times>` rather than `<greet.times>2</greet.times>`?

**Answer:** The XML element is the field's parameter name, whereas `greet.times` is the property alias for the CLI.

**Exercise 8 — `defaultValue`.** If `message` is not configured, what does the lab use?

**Answer:** `Hello`.

**Exercise 9 — Project expression.** What does `${project.artifactId}` return in the consumer?

**Answer:** `greet-consumer`, not `greet-maven-plugin`.

**Exercise 10 — Lifecycle.** Does `defaultPhase=VALIDATE` make `mvn validate` in every POM run the goal?

**Answer:** No. A binding/execution or direct goal invocation is required.

**Exercise 11 — Test counts.** How many JUnit unit tests are in the lab?

**Answer:** Five; testing the pure `GreetingFormatter`, not Mojo integration tests.

**Exercise 12 — Java Preview.** What is the exact stdout?

**Answer:**

```text
Hello, Lan!
XIN CHÀO, MAI!
```

**Exercise 13 — Logger.** Are `getLog().info` lines identical on stdout on every machine?

**Answer:** No. Maven may add prefixes/ANSI/console UI; the payload content is what to assert.

**Exercise 14 — Error semantics.** Which exception is used for `times=0`?

**Answer:** `MojoFailureException`, because user configuration violates the allowed range.

**Exercise 15 — Java compiler.** Can a plugin targeting Java 17 run on JVM 11?

**Answer:** No. Java 17 bytecode requires a supporting JDK/JRE.

**Exercise 16 — Plugin API.** Why is `maven-plugin-api` in `provided` scope?

**Answer:** The Maven runtime supplies the API; Maven APIs should not be bundled inside the plugin JAR.

**Exercise 17 — Goal discovery.** When `greet:greet` does not resolve, what should you do?

**Answer:** Use full coordinates, and check `pluginGroups`/prefix mapping and the plugin artifact version.

**Exercise 18 — Parallel.** Does `threadSafe=true` automatically protect shared files?

**Answer:** No. It is a declaration; the developer must design and test concurrency.

**Exercise 19 — Help.** Which command reads goal/parameter metadata?

**Answer:** Maven Help Plugin `help:describe`, or inspecting `META-INF/maven/plugin.xml`.

**Exercise 20 — CI.** Should you deploy a new plugin release after only `GreetingFormatter` unit tests pass?

**Answer:** Not yet. You must build the descriptor, integration-test the consumer goal/parameters, and verify Maven/JDK compatibility and security policies.

## 17. Standard Practice Checklist

- [ ] Plugin artifact uses `<packaging>maven-plugin</packaging>`.
- [ ] `artifactId` follows third-party naming conventions.
- [ ] `maven-plugin-api` and `maven-plugin-annotations` have matching versions/scopes.
- [ ] Maven Plugin Plugin version is pinned and generates the descriptor.
- [ ] Descriptor `META-INF/maven/plugin.xml` is inside the built plugin JAR.
- [ ] Mojo extends `AbstractMojo` and overrides `execute()`.
- [ ] `@Mojo(name=...)` has a clear, unique goal name within the plugin.
- [ ] `defaultPhase` and actual lifecycle `<executions>` are distinguished.
- [ ] Parameters have Javadoc/descriptions, types, defaults, properties, and sensible `required` flags.
- [ ] User input validation does not rely solely on `required`.
- [ ] `-D` properties have clear names and do not clash unexpectedly with POM config.
- [ ] Exceptions distinguish config failures from execution/environment failures.
- [ ] Goal uses `getLog()` rather than ad-hoc stdout for automation.
- [ ] Code does not hardcode secrets, user homes, or machine-specific paths.
- [ ] `threadSafe` is true only if code is genuinely safe in a parallel reactor.
- [ ] Does not request dependency resolution or online access unnecessarily.
- [ ] Business logic is separated from the Maven adapter for unit testing.
- [ ] Unit tests run and are not skipped.
- [ ] Consumer test invokes full `groupId:artifactId:version:goal`.
- [ ] Tested goal binding at `validate`, missing parameter, and invalid type/range.
- [ ] Plugin version is pinned in the consumer.
- [ ] Plugin JAR does not unintentionally bundle Maven Core/API.
- [ ] Maven/JDK compatibility matrix tested per policy.
- [ ] Plugin provenance/coordinates reviewed before CI adoption.
- [ ] Do not publish/deploy to remote during the lab.
- [ ] When a released plugin needs fixes, release a new version instead of overwriting.

## 18. Official Apache Maven Documentation

- [Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development.html): creating Mojos, plugin POMs, logging, parameters, invocation, binding.
- [Using Plugin Tools Java Annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html): `@Mojo`, `@Parameter`, `@Execute`, `@Component`, and Plugin Plugin setup.
- [Maven Plugin Plugin](https://maven.apache.org/plugin-tools/maven-plugin-plugin/): goals for generating descriptor/`helpmojo` and versions.
- [plugin:descriptor Goal](https://maven.apache.org/plugin-tools/maven-plugin-plugin/descriptor-mojo.html): generating `plugin.xml`, lifecycle binding, and options.
- [Plugin Plugin Usage](https://maven.apache.org/plugin-tools/maven-plugin-plugin/usage.html): descriptor/`helpmojo`, generated metadata.
- [Maven Plugin Annotations](https://maven.apache.org/plugin-tools/maven-plugin-tools-annotations/index.html): `@Mojo`/`@Parameter` metadata syntax.
- [Mojo API Specification](https://maven.apache.org/developers/mojo-api-specification.html): goal requirements/parameters and execution behavior.
- [Maven Help Plugin — describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html): viewing goal/parameter details.
- [Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): configuration and executions in POMs.
- [Introduction to Plugin Prefix Mapping](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html): how Maven resolves `prefix:goal`.
- [Maven Plugin Testing Harness](https://maven.apache.org/plugin-testing/): testing Mojos in a plugin context.
- [Maven Invoker Plugin](https://maven.apache.org/plugins/maven-invoker-plugin/): running integration test projects/fixtures.
- [Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, goals, plugin bindings.
- [Maven Plugin Tools 3.16.0 annotations API](https://maven.apache.org/plugin-tools/maven-plugin-annotations/apidocs/org/apache/maven/plugins/annotations/Mojo.html): goal annotation fields.