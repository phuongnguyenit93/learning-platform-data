# Distinguishing Required, Default, and Read-Only Parameters in Maven Plugins

A Maven goal can have many configuration parameters: input filenames, output paths, strictness levels, target groups, or a value derived from the POM. When reading plugin documentation, you often see three labels: **Required**, **Default**, and **Read-only**. These three labels answer **three different questions**, rather than being three mutually exclusive value categories:

- **Required (`required=true`):** Maven needs a valid value to configure the Mojo before invoking the goal. If the parameter is not supplied or cannot be injected, the goal can fail due to missing configuration.
- **Default value (`defaultValue`):** the plugin provides a fallback value or expression for Maven to evaluate when preparing the parameter. The parameter can still be overridden if the plugin allows it and a configuration source with appropriate precedence exists.
- **Read-only (`readonly=true`):** users **cannot configure that parameter directly in plugin configuration**; the value is typically derived by Maven from the project model or runtime context. It **does not mean `final` in Java, is not an OS permission restriction, and is not a secret-hiding mechanism**.

Typical example using Maven Plugin Tools annotations:

```java
@Parameter(property = "lesson.recipient", required = true)
private String recipient;

@Parameter(property = "lesson.greeting", defaultValue = "Hello")
private String greeting;

@Parameter(defaultValue = "${project.build.finalName}", readonly = true)
private String finalName;
```

Within the same Mojo:
- `recipient` requires a recipient; it can come from XML `<recipient>` or user property `-Dlesson.recipient=...` when supported.
- `greeting` defaults to `Hello`; if unconfigured, the goal uses this value.
- `finalName` comes from `project.build.finalName` in the Maven model; users should change **`<build><finalName>...`** in the POM if they want to rename the artifact, instead of trying to set `<finalName>` inside `<plugin><configuration>`.

This article explains the annotations, metadata in the plugin descriptor, value sources (`pom.xml`, `-D`, expressions), verification via `help:describe`, and a Java 17 lab to observe all three mechanisms while running a custom-written Maven plugin.

## 1. What Is a Maven Plugin Parameter?

A plugin goal is executed by a **Mojo** (*Maven plain Old Java Object*), a Java class implementing build logic. Normally in Maven 3, a Mojo extends `org.apache.maven.plugin.AbstractMojo` and provides `execute()`.

Plugin authors can declare fields injected by Maven:

```java
@Parameter(property = "lesson.recipient", required = true)
private String recipient;
```

Maven Plugin Tools reads annotations when building the plugin and generates metadata in **`META-INF/maven/plugin.xml`**. When a user invokes the goal, Maven uses the plugin descriptor and effective configuration to populate fields before calling `execute()`.

A parameter has several attributes:

| Annotation Attribute | Purpose | Annotation Default |
| --- | --- | --- |
| `name` | Parameter name (if different from Java field name). | Empty string, meaning use the field name per plugin tools rules. |
| `alias` | Supported alternative configuration name. | Empty string. |
| `property` | Maven property name that can be used to supply a value. | Empty string. |
| `defaultValue` | Fallback value or expression, evaluated during injection. | Empty string. |
| `required` | Whether the parameter is required when configuring the Mojo. | `false`. |
| `readonly` | Whether direct user configuration is prohibited. | `false`. |

Official documentation for `org.apache.maven.plugins.annotations.Parameter` in Maven Plugin Tools 3.16.0 confirms that `required`, `readonly`, `property`, and `defaultValue` are independent attributes. Hence a parameter **can be both required and have a `defaultValue`**; or **both readonly and rely on an expression `defaultValue`**.

**Note:** "the annotation default is an empty string" does not mean every `String` Java field always receives an empty string. Without a configuration source, the Java value may remain `null`; how Maven Plugin Tools describes metadata and injects a parameter also depends on annotations and data types.

## 2. Comparison Table: `required`, `defaultValue`, and `readonly`

| Question | `required=true` | `defaultValue="..."` | `readonly=true` |
| --- | --- | --- | --- |
| What problem does it solve? | Prevents running a goal when essential config is missing. | Supplies a value when the user leaves it unconfigured. | Prevents direct configuration of a system-managed value. |
| Requires the POM to declare a value? | **Not necessarily**; can come from other sources. | No. | Usually no; value comes from context/model. |
| Can be combined with the other two? | Yes. | Yes. | Yes, when designed properly. |
| Replaces business-logic validation? | No; still need blank, format, permission checks, etc. | No; even default values can be invalid in a given environment. | No; `readonly` does not protect files/secrets. |
| Corresponding metadata | `required` in parameter descriptor. | Configuration attribute such as `default-value`. | `editable=false` in parameter descriptor. |
| When typically used? | Path or value mandatory for the goal. | Encoding, greeting, skip flag, build directory, etc. | `project.build.finalName`, build directories derived from Maven model. |

Example of a document analysis app:
- Goal `analyze` **must** know the input file.
- Warning level can **default** to `normal`.
- Path `project.build.directory` can be treated by the plugin as **read-only** if the author wants users to configure the standard project output directory rather than passing a value out of sync with the model.

The right mental model is that **one parameter has multiple orthogonal traits**. Do not treat "required parameter" as the opposite of "readonly parameter": both can be true at once.

## 3. `required=true`: Maven Needs a Value Before Executing the Goal

Annotation:

```java
@Parameter(property = "lesson.recipient", required = true)
private String recipient;
```

indicates that `recipient` is a required parameter. When Maven cannot determine/inject a value per metadata and goal configuration, Mojo configuration can fail **before `execute()` is called**.

There are at least two ways to supply a value:

**Via `<configuration>` in the consumer POM:**

```xml
<plugin>
    <groupId>org.example.training</groupId>
    <artifactId>parameter-demo-maven-plugin</artifactId>
    <version>1.0.0</version>
    <configuration>
        <recipient>Maven</recipient>
    </configuration>
</plugin>
```

**Via a user property in an appropriate invocation:**

```bash
mvn org.example.training:parameter-demo-maven-plugin:1.0.0:say -Dlesson.recipient=CLI
```

The second command example only runs once the plugin has been installed/published and has a suitable POM/context; the full lab appears later.

### 3.1. `required` does not mean "the user must type it in XML"

Value sources can include:
- `<configuration>` at plugin-level or execution-level in the POM.
- User property `-Dlesson.recipient=...` when the annotation/descriptor declares `property`.
- A POM or environment property referenced via an appropriate expression.
- `defaultValue` containing a value or expression that evaluates to valid data.
- Inherited configuration from parent/`pluginManagement` or an active profile when applied.

Thus, a field marked `required=true` **may not need a `<recipient>` line in the consumer POM** if another configuration source already provides it.

### 3.2. `required` does not replace business validation

Suppose a user supplies:

```xml
<configuration>
    <recipient>   </recipient>
</configuration>
```

Depending on injection/trimming and checks, Maven may consider the field populated with a string, yet an all-whitespace value **fails business rules**. The plugin should still check:

```java
if (recipient == null || recipient.isBlank()) {
    throw new MojoFailureException("recipient must not be blank");
}
```

`String.isBlank()` is available since Java 11 and works in Java 17. An error of type `MojoFailureException` helps distinguish user input violations from technical errors preventing the goal from completing.

For numeric or path types, `required` likewise cannot check every rule: whether a file exists, whether a path stays inside an allowed area, whether a version is supported, or whether fields conflict. Validate inside `execute()` or a dedicated validation layer.

### 3.3. `required` and `defaultValue` together

```java
@Parameter(required = true, defaultValue = "public")
private String channel;
```

Without other configuration, `channel` normally receives `public`, so the `required` condition already has a value source. This is **not a syntax contradiction**, though you should ask whether you truly want to force the user to provide the parameter.

- If you **must force the user to decide**, normally **do not add a `defaultValue` that satisfies `required` by itself**.
- If you **always want a value present**, `defaultValue` can help; `required=true` sometimes acts as a guard after expression evaluation.
- If `defaultValue` is `${some.missing.property}`, do not assume every expression always resolves to a usable value; validate the result and report clear errors.

Do not add `required=true` to every field just "to be safe"; that makes metadata confusing and can cause unnecessary configuration failures.

## 4. `defaultValue`: Fallback Value, Not an Immutable Value

Example:

```java
@Parameter(property = "lesson.greeting", defaultValue = "Hello")
private String greeting;
```

If no other configuration source exists, Maven can inject the string `Hello`. Users can change it via mechanisms supported by the plugin:

```bash
mvn ... -Dlesson.greeting=Welcome
```

Here `...` is shorthand for **a specific goal and POM**, not a copy-pasteable command. The lab in Section 8 provides complete commands.

### 4.1. `defaultValue` can be an expression

```java
@Parameter(defaultValue = "${project.build.directory}")
private java.io.File outputDirectory;
```

Maven's `PluginParameterExpressionEvaluator` evaluates the expression in the project/goal context during injection. The expression `${project.build.directory}` does not mean that literal string goes into the Java field; it is resolved to the project's build directory path.

Another example:

```java
@Parameter(defaultValue = "${project.build.finalName}", readonly = true)
private String finalName;
```

This field is **both an expression `defaultValue` and `readonly`**. Users can change the source value in the project model:

```xml
<build>
    <finalName>consumer-release</finalName>
</build>
```

When injected, the readonly parameter `finalName` follows `project.build.finalName` of the matching project, instead of requiring the user to configure the parameter directly inside the plugin.

### 4.2. `defaultValue` and `property` are not the same

```java
@Parameter(property = "lesson.greeting", defaultValue = "Hello")
private String greeting;
```

`property` is the **configuration channel name**; `defaultValue` is the **fallback value**.

Illustrative table when no explicit POM configuration overrides the parameter:

| Source Set | Expected Value in Mojo |
| --- | --- |
| No `lesson.greeting` | `Hello`. |
| CLI has `-Dlesson.greeting=Welcome` | `Welcome`. |
| CLI has `-Dlesson.greeting=Bonjour` | `Bonjour`. |
| POM directly configures `<greeting>Hi</greeting>` | `Hi` in that POM context. |

Do not deduce a single precedence rule for **every configuration type** solely from this table. Maven combines information from the plugin descriptor, plugin-level/execution-level configuration, properties, and default values. When a POM explicitly specifies `<greeting>Hi</greeting>`, adding `-Dlesson.greeting=Welcome` **should not be assumed guaranteed to win** without checking actual Mojo configuration. To prioritize CLI in plugin design, document the supported channel clearly and test that behavior.

### 4.3. Default values are converted to the Java type

Examples:

```java
@Parameter(property = "lesson.enabled", defaultValue = "true")
private boolean enabled;

@Parameter(property = "lesson.maxItems", defaultValue = "10")
private int maxItems;

@Parameter(defaultValue = "${project.build.directory}")
private java.io.File directory;
```

Although the `defaultValue` annotation attribute is a `String`, Maven converts it to the field's type upon injection. For complex types like `List`, `Map`, nested XML objects, or paths, configuration syntax can be more intricate; do not treat strings in documentation as proof that every format works for every type.

If a user supplies `-Dlesson.maxItems=abc` for an `int` field, type conversion can fail with a configuration error before the Mojo runs. If `maxItems` must be greater than `0`, the plugin still needs business validation.

## 5. `readonly=true`: Disallowing Direct Configuration of the Parameter

According to the official Maven Plugin Tools 3.16.0 API, `readonly=true` states that **the parameter cannot be directly configured by users**, especially via POM plugin `<configuration>`.

Example:

```java
@Parameter(
    defaultValue = "${project.build.finalName}",
    readonly = true
)
private String finalName;
```

The value lives in the **Maven project model**. If you need to change it, the sensible way is editing:

```xml
<build>
    <finalName>consumer-release</finalName>
</build>
```

instead of trying to write:

```xml
<plugin>
    <groupId>org.example.training</groupId>
    <artifactId>parameter-demo-maven-plugin</artifactId>
    <version>1.0.0</version>
    <configuration>
        <finalName>override-directly</finalName>
    </configuration>
</plugin>
```

The final snippet is an **anti-pattern to recognize**, not advice to follow. The plugin descriptor marks this parameter as not directly editable; error/warning messages or ignoring the value may vary across Maven/plugin tooling versions. **Do not rely on one Maven version's behavior to claim every version handles invalid syntax identically.**

### 5.1. `readonly` is not Java `final`

Unrelated concepts:

| Concept | What Does It Protect? |
| --- | --- |
| `@Parameter(readonly = true)` | Plugin configuration interface: restricts configuring the parameter directly. |
| `private final String name` in Java | Java field cannot be reassigned after initialization per language rules; not a Maven parameter flag. |
| File system read-only / ACL | Process write permissions on files/directories. |
| Maven repository release immutability | Policy preventing release artifacts from being overwritten. |
| CI secret masking | Mechanism limiting secret exposure in logs; not provided by `readonly`. |

Do not mark a Maven parameter field `final` just because you want it to be `readonly`. Maven needs an appropriate injection mechanism, which may require the field to be writable when configuring the Mojo. Plugin metadata `readonly` **is not Java object immutability**.

### 5.2. `readonly` is not a security boundary

If the value comes from `${project.build.finalName}`, anyone with permission to edit the build POM can still change the expression's source value. For expressions tied to system/environment configuration, the value source can be controlled by other configs.

`readonly=true` does not prevent:
- Java code inside the Mojo from overwriting its own field.
- Someone with POM edit rights from changing the source model element.
- Administrators from changing settings/JDK/environment.
- Secrets being logged via `getLog()` or debug output.
- Another plugin from mutating project state earlier.

Use `readonly` for **consistent plugin API design**, not to protect credentials, enforce permissions, or defend against malicious data tampering.

### 5.3. `readonly` and Maven-provided objects

Older plugins sometimes have:

```java
@Parameter(defaultValue = "${project}", readonly = true)
private org.apache.maven.project.MavenProject project;
```

This is a **Java snippet illustrating a Maven 3 context**, not a standalone file. Maven Plugin Tools docs include examples passing Maven context objects via expressions and marking them `readonly`. In newer Maven 3 plugins, many cases should use Maven APIs/JSR-330 injection as documented instead of relying on all legacy pseudo-parameter expressions. Still, the purpose of `readonly` remains preventing users from supplying a fake object via arbitrary XML.

## 6. From Annotations to Metadata in `plugin.xml`

When Maven Plugin Plugin runs the `plugin:descriptor` goal, Plugin Tools collects annotation/Javadoc metadata and generates **`META-INF/maven/plugin.xml`** inside the plugin JAR.

A Maven 3 descriptor has sections:

```text
plugin
  mojos
    mojo
      goal
      implementation
      parameters
        parameter
          name
          type
          required
          editable
      configuration
        <parameter-name default-value="...">expression</parameter-name>
```

Notable mappings:

- `required=true` on the annotation corresponds to `<required>true</required>` in the parameter descriptor.
- `readonly=true` corresponds to **`<editable>false</editable>`** in the descriptor.
- `defaultValue` is typically represented in **configuration metadata** as the `default-value` attribute rather than always being a `<defaultValue>` tag directly under `<parameter>`.
- `property="lesson.recipient"` informs how the expression/property is used for injection; it does not create a newly named Java field.

An **XML snippet solely for learning structure**, not a full plugin descriptor:

```xml
<parameters>
    <parameter>
        <name>recipient</name>
        <type>java.lang.String</type>
        <required>true</required>
        <editable>true</editable>
    </parameter>
    <parameter>
        <name>finalName</name>
        <type>java.lang.String</type>
        <required>false</required>
        <editable>false</editable>
    </parameter>
</parameters>
<configuration>
    <recipient implementation="java.lang.String">${lesson.recipient}</recipient>
    <greeting implementation="java.lang.String"
              default-value="Hello">${lesson.greeting}</greeting>
    <finalName implementation="java.lang.String"
               default-value="${project.build.finalName}"/>
</configuration>
```

The snippet above **intentionally omits the root `<plugin>` and several required/generated fields**, so it cannot be copied directly into a working `plugin.xml`. Plugin Tools versions can generate XML differing in order/fields/format. For a real plugin, **read the generated descriptor** rather than relying on guessed samples.

The difference between `readonly` in the annotation and `editable` in the descriptor is well worth remembering: **`readonly=true` → `editable=false`**. That is why documentation/Help Plugin may say "read-only" while XML metadata uses "editable".

## 7. Configuration Sources and Precedence: Reading the Context Correctly

A parameter can receive values from multiple places. For example, a consumer project has:

```xml
<build>
    <finalName>consumer-release</finalName>
    <plugins>
        <plugin>
            <groupId>org.example.training</groupId>
            <artifactId>parameter-demo-maven-plugin</artifactId>
            <version>1.0.0</version>
            <configuration>
                <recipient>Maven</recipient>
            </configuration>
        </plugin>
    </plugins>
</build>
```

- `recipient` is configured directly from `<configuration>`.
- `greeting` has no POM configuration, so it can receive the default `Hello`.
- `finalName` is a read-only parameter whose expression reads `project.build.finalName`, resolving to `consumer-release` in this POM context.

If `<configuration>` is moved inside an `<execution>`, only goal invocations bound to that execution use that configuration per Maven rules; invoking the goal directly may use execution ID `default-cli` instead of the defined execution. Hence **do not assume** all goal invocations share the same configuration when a project contains multiple executions.

Sources can include:
- Plugin-level configuration.
- Execution-specific configuration.
- Managed/inherited configuration from parent or `pluginManagement`.
- Profiles activated via `-P` or environment.
- User properties `-D...` and POM properties.
- Default expressions in the descriptor.
- Maven project model and runtime objects.

**There is no single rule "CLI always beats POM" true for every plugin parameter.** For example, if a user writes `<greeting>Hi</greeting>` directly in effective configuration, property `lesson.greeting` may not be used as expected. To know the actual outcome, inspect the effective POM and test with the exact command/goal; when writing your own plugin, write tests for every configuration channel you advertise.

## 8. Java 17 Lab: A Plugin with `required`, `default`, and `readonly`

This lab builds a small Maven plugin with goal `say`. It demonstrates all three traits with observable behavior.

Requirements:
- JDK 17 or higher.
- Maven 3.x compatible with the Maven Plugin Tools/Compiler Plugin pinned below.
- Machine able to download plugin dependencies from a valid repository if not yet in local cache.
- Write access to local Maven repository to `mvn install` the plugin.

All `org.example.training` coordinates and the consumer project are training data, not to be assumed published on Maven Central.

### 8.1. Project layout

```text
parameter-lab/
├── parameter-demo-maven-plugin/
│   ├── pom.xml
│   └── src/main/java/org/example/training/mojo/SayMojo.java
└── demo-consumer/
    └── pom.xml
```

There is no root aggregator POM. Standing inside `parameter-lab`, commands use `-f` to target the right project.

Linux/macOS:

```bash
mkdir -p parameter-lab/parameter-demo-maven-plugin/src/main/java/org/example/training/mojo
mkdir -p parameter-lab/demo-consumer
cd parameter-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "parameter-lab/parameter-demo-maven-plugin/src/main/java/org/example/training/mojo" | Out-Null
New-Item -ItemType Directory -Force -Path "parameter-lab/demo-consumer" | Out-Null
Set-Location parameter-lab
```

### 8.2. Complete plugin POM

File `parameter-demo-maven-plugin/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>parameter-demo-maven-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <maven.plugin.tools.version>3.16.0</maven.plugin.tools.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>3.9.9</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>${maven.plugin.tools.version}</version>
            <scope>provided</scope>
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
                <artifactId>maven-plugin-plugin</artifactId>
                <version>${maven.plugin.tools.version}</version>
                <configuration>
                    <goalPrefix>parameter-demo</goalPrefix>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation:

- `maven-plugin` packaging marks a Maven plugin project so the lifecycle/Plugin Tools generates the descriptor.
- `maven-plugin-api` provides `AbstractMojo`, `MojoExecutionException`, and `MojoFailureException`.
- `maven-plugin-annotations` provides `@Mojo`, `@Parameter`, and `LifecyclePhase`.
- Both API/annotation dependencies are set to `provided` per standard practice for Maven plugins; they are not consumer application dependencies.
- `maven-plugin-plugin` version 3.16.0 processes Mojo metadata and generates `META-INF/maven/plugin.xml`.
- `maven.compiler.release=17` means plugin bytecode requires Java 17+, since the plugin runs inside Maven's JVM.
- `goalPrefix=parameter-demo` supports prefix resolution; the lab invokes the goal by full GAV so it does not depend on prefix discovery.

Do not create a `main` class for the plugin: Maven invokes the Mojo's `execute()` via the descriptor.

### 8.3. Complete Java Mojo

File `parameter-demo-maven-plugin/src/main/java/org/example/training/mojo/SayMojo.java`:

```java
package org.example.training.mojo;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugin.MojoFailureException;
import org.apache.maven.plugins.annotations.LifecyclePhase;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;

/**
 * A tiny goal that demonstrates three Maven parameter attributes.
 */
@Mojo(name = "say", defaultPhase = LifecyclePhase.VALIDATE, threadSafe = true)
public final class SayMojo extends AbstractMojo {

    /**
     * Required recipient.
     */
    @Parameter(property = "lesson.recipient", required = true)
    private String recipient;

    /**
     * Optional greeting with a default value.
     */
    @Parameter(property = "lesson.greeting", defaultValue = "Hello")
    private String greeting;

    /**
     * The artifact name from the Maven project model.
     * It is not directly configurable as a plugin parameter.
     */
    @Parameter(defaultValue = "${project.build.finalName}", readonly = true)
    private String finalName;

    @Override
    public void execute() throws MojoExecutionException, MojoFailureException {
        if (recipient == null || recipient.isBlank()) {
            throw new MojoFailureException("recipient must not be blank");
        }
        if (finalName == null || finalName.isBlank()) {
            throw new MojoExecutionException("project finalName is missing");
        }

        getLog().info(greeting + ", " + recipient + "!");
        getLog().info("Project finalName: " + finalName);
    }
}
```

This is a complete Java 17+ class. It produces **two output lines logged by the Mojo**, with no `main` method. `execute()` is called by Maven after the plugin descriptor is read and parameters are injected.

Roles:
- `recipient`: required. If missing, Maven can halt when configuring the goal; the `isBlank()` check in code also rejects all-whitespace strings once injection occurs.
- `greeting`: has literal default `Hello` and property `lesson.greeting` to override it when applicable.
- `finalName`: reads from `project.build.finalName` and is `readonly`, preventing direct separate configuration that would diverge from the project model.
- `getLog().info`: messages appear in the Maven log; Maven may add `[INFO]` prefixes and other lines.

**Note on exact output:** the lines shown below are only the **message contents** emitted by the Mojo, not Maven's entire stdout/stderr, which also depends on version, plugin startup, and environment.

### 8.4. Building, installing, and inspecting the descriptor

From `parameter-lab`:

```bash
mvn -version
mvn -B -ntp -f parameter-demo-maven-plugin/pom.xml clean install
```

With valid configuration and environment, Maven builds the plugin JAR and installs it into the local repository:

```text
parameter-demo-maven-plugin/target/parameter-demo-maven-plugin-1.0.0.jar
parameter-demo-maven-plugin/target/classes/META-INF/maven/plugin.xml
```

Inspect the JAR with the JDK:

```bash
jar --list --file parameter-demo-maven-plugin/target/parameter-demo-maven-plugin-1.0.0.jar
```

Look for entries:

```text
META-INF/maven/plugin.xml
org/example/training/mojo/SayMojo.class
```

These are **two representative entries**, not the full file listing. If the descriptor is missing, check packaging, annotations, and whether Maven Plugin Plugin ran in the lifecycle. Files in `target` are generated outputs; do not edit them manually or commit them.

### 8.5. Complete consumer POM

File `demo-consumer/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.consumer</groupId>
    <artifactId>demo-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <build>
        <finalName>consumer-release</finalName>

        <plugins>
            <plugin>
                <groupId>org.example.training</groupId>
                <artifactId>parameter-demo-maven-plugin</artifactId>
                <version>1.0.0</version>

                <configuration>
                    <recipient>Maven</recipient>
                </configuration>

                <executions>
                    <execution>
                        <id>say-on-validate</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>say</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

Observe the three choices:

1. **Required:** `recipient` is supplied explicitly with `<recipient>Maven</recipient>`.
2. **Default:** `greeting` is **not** declared in the POM. The plugin uses the default `Hello`.
3. **Readonly:** `finalName` is not inside `<plugin><configuration>`; it comes from `<build><finalName>consumer-release</finalName></build>`.

This is the proper use of the Maven model: declaring the artifact name in the build model instead of creating a separate plugin setting that conflicts with the model.

### 8.6. Running via the `validate` phase

From `parameter-lab`:

```bash
mvn -B -ntp -f demo-consumer/pom.xml validate
```

If the plugin installed successfully, the Maven log will contain **the exact two messages** written by `SayMojo`:

```text
Hello, Maven!
Project finalName: consumer-release
```

These are **log message contents**, not Maven's entire stdout. Because the `validate` phase precedes `compile`/`package`, the consumer needs no Java source files for this example and is not expected to produce an application JAR yet.

### 8.7. Overriding default via CLI property

Without adding an explicit `<greeting>` to the POM; from `parameter-lab`:

```bash
mvn -B -ntp -f demo-consumer/pom.xml validate -Dlesson.greeting=Welcome
```

Expected messages:

```text
Welcome, Maven!
Project finalName: consumer-release
```

Compared to the prior run, only `greeting` changed. `recipient` still comes from the POM; `finalName` still comes from the project model. This case clearly illustrates the **`defaultValue` vs. user property** relationship without conflicting with explicit `<greeting>` config.

### 8.8. Supplying `required` via property instead of XML

The custom plugin POM in the lab **does not declare `recipient` for the `say` goal itself**. Once installed, you can use that plugin POM as context to invoke the goal directly:

```bash
mvn -B -ntp -f parameter-demo-maven-plugin/pom.xml org.example.training:parameter-demo-maven-plugin:1.0.0:say -Dlesson.recipient=CLI
```

Expected first message content:

```text
Hello, CLI!
```

The second message prints `Project finalName` of the **plugin project itself**, normally its default artifact/version name when no other `<finalName>` is set, so do not try to treat it as evidence of the consumer project.

### 8.9. Observing the missing `required` scenario

If you invoke the same goal from the plugin POM while **omitting `-Dlesson.recipient=CLI`**, there is no valid `<recipient>` configuration:

```bash
mvn -B -ntp -f parameter-demo-maven-plugin/pom.xml org.example.training:parameter-demo-maven-plugin:1.0.0:say
```

Expected result is a **build failure due to an unconfigured required parameter**, typically occurring while Maven prepares/injects the Mojo before any greeting logic executes. **Do not hardcode exact verbatim stderr** because exception message details can vary across Maven/Plugin Tools versions.

This is a **negative test**: the goal is to observe `required=true` preventing a goal from running without necessary input data, not to assert that every Maven version prints the exact same error string.

### 8.10. Changing `read-only` properly through the POM model

In the consumer, replace:

```xml
<finalName>consumer-release</finalName>
```

with:

```xml
<finalName>consumer-v2</finalName>
```

This is an **XML snippet inside `<build>`**, not a standalone POM. Re-run:

```bash
mvn -B -ntp -f demo-consumer/pom.xml validate
```

Expected messages:

```text
Hello, Maven!
Project finalName: consumer-v2
```

The Mojo's `finalName` field is still marked `readonly=true`, yet **the source value in the project model changed**. This proves `readonly` **is not immutability of the input data**, but rather a constraint on how the plugin parameter can be configured.

## 9. Viewing `required`/`default`/`read-only` via `help:describe`

Use `help:describe` with `-Ddetail` to read metadata of a real plugin:

```bash
mvn -f demo-consumer/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.example.training:parameter-demo-maven-plugin:1.0.0 -Dgoal=say -Ddetail
```

When the plugin resolves properly, Help Plugin describes goal `say` and its parameters per displayable metadata: type, required, user property, default value, and description from Javadoc/descriptor when present.

Points to note:
- Help Plugin shows the **configuration contract**, not the full ordering of every injection step.
- Metadata such as "Required: Yes/No" does not mean every value is business-validated.
- If **read-only** info does not appear in a particular Help Plugin version's output, inspect `META-INF/maven/plugin.xml`, where the parameter has `<editable>false</editable>`.
- Do not use `help:describe` to expose secrets: metadata may contain paths, default expressions, or sensitive details in internal company plugin descriptions.

To test with publicly available plugins from Maven Help Plugin:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.14.1 -Dgoal=compile -Ddetail
```

This uses a public plugin, letting you compare how official docs display `Required`, `Default`, and `User Property`. Do not assume every plugin displays read-only info identically.

## 10. Inspecting the Plugin Descriptor Directly

After the lab builds successfully, open:

```text
parameter-demo-maven-plugin/target/classes/META-INF/maven/plugin.xml
```

Locate:
- `<goal>say</goal>`.
- `<implementation>org.example.training.mojo.SayMojo</implementation>`.
- `<name>recipient</name>` and `<required>true</required>`.
- `<name>greeting</name>` and default configuration `Hello`.
- `<name>finalName</name>` with `<editable>false</editable>`.
- Expression `${project.build.finalName}` in configuration metadata.

You can use JDK `jar` to verify the file was packaged into the JAR:

```bash
jar --list --file parameter-demo-maven-plugin/target/parameter-demo-maven-plugin-1.0.0.jar
```

To read the XML file, use an editor on the file under `target/classes` or extract it into a separate temporary directory; **do not edit it manually**. Maven Plugin Plugin is responsible for regenerating the descriptor from source and annotations on the next build.

**Trap:** a plugin JAR containing `SayMojo.class` yet missing its descriptor can still cause Maven to report a missing plugin descriptor. Conversely, a descriptor can point to the wrong implementation class if the artifact was built/packaged abnormally. Check both the class and the metadata.

## 11. When Parameters Have Complex Types or Are Inherited

### 11.1. Boolean with a default value

Example goal running an optional check:

```java
@Parameter(property = "lesson.skip", defaultValue = "false")
private boolean skip;
```

The plugin can use:

```java
if (skip) {
    getLog().info("Skipping lesson");
    return;
}
```

This is a **code snippet inside `execute()`**, not a standalone Java class. Users can choose `-Dlesson.skip=true` in appropriate contexts. Even though primitive `boolean` defaults to `false` in Java, you should declare the default explicitly so metadata and plugin documentation are clear.

### 11.2. Numbers and file paths

```java
@Parameter(property = "lesson.maxItems", defaultValue = "100")
private int maxItems;

@Parameter(defaultValue = "${project.build.directory}")
private java.io.File outputDir;
```

`defaultValue` does not guarantee `maxItems` is always sensible. The plugin still needs to validate `maxItems > 0`, that the output path is writable, and that it does not point outside allowed bounds when required by the plugin's purpose.

### 11.3. Complex `required` types

A `List<String>` parameter marked `required` does not mean the list always contains at least one useful element. An injected yet empty Java collection still needs business validation depending on the goal. Check for null/empty, element format, and duplicates if necessary.

### 11.4. Parent POM and `pluginManagement`

A parent can define plugin version and default configuration in `<pluginManagement>`, while a child module uses the plugin in `<plugins>`. Configuration can be inherited or overridden per Maven rules. Do not deduce whether a child has a required parameter solely by looking at one child POM file. Use `help:effective-pom` to inspect the final model, then run the goal with actual parameters.

### 11.5. Execution-specific configuration

The same goal can be configured in two different executions:

```xml
<executions>
    <execution>
        <id>say-first</id>
        <phase>validate</phase>
        <goals><goal>say</goal></goals>
        <configuration>
            <recipient>Alpha</recipient>
        </configuration>
    </execution>
    <execution>
        <id>say-second</id>
        <phase>validate</phase>
        <goals><goal>say</goal></goals>
        <configuration>
            <recipient>Beta</recipient>
        </configuration>
    </execution>
</executions>
```

This is a **snippet inside `<plugin>`** (not a complete project POM). Each execution can have its own `recipient` value while sharing default `greeting` and the readonly expression from the project model. When Maven runs `validate`, both executions can produce two messages; exact ordering also depends on the order of plugin executions/bindings in the effective execution plan.

**Keep the right meaning of `required`:** each Mojo invocation must be sufficiently configured for its own requirements, rather than once across the whole project.

## 12. Why You Should Not Put Secrets in `defaultValue` or Logs

The following examples are **anti-patterns** and must not be copied into real projects:

```java
@Parameter(defaultValue = "ACTUAL_PASSWORD_HERE")
private String password;
```

Hardcoding credentials in source puts them into Git, plugin descriptors, artifact JARs, help docs, and build systems. **`readonly` does not hide or protect passwords**:

```java
@Parameter(defaultValue = "ACTUAL_PASSWORD_HERE", readonly = true)
private String password;
```

This remains dangerous because the value lives in metadata/binaries, accessible to anyone with read access to the artifact.

For plugins needing authentication:
- Use Maven `settings`/servers or an approved secret-manager mechanism.
- Scope permissions strictly and avoid hardcoding in POMs or source.
- Never print secrets via `getLog().info`, exception messages, or debug logs.
- Do not assume `-X` or `help:describe` masks all sensitive values.
- Only share log excerpts from which secrets have been scrubbed.

A "missing required parameter" error message must not dump the entire configuration object to the log on failure. Report only the **parameter name** and how to configure it, never secret values.

## 13. Common Mistakes

**Mistake 1 — Thinking `required=true` always forces writing in `pom.xml`.** The value can come from a user property, inheritance, a default expression, or another configuration source. Check metadata and all eligible value sources.

**Mistake 2 — Thinking `required=true` validates non-blank strings.** Maven checks that required configuration is present; business checks like `isBlank()`, file existence, or positive numbers must be handled explicitly by the plugin.

**Mistake 3 — Thinking `defaultValue` is an unchangeable constant.** If the parameter allows it and another source with higher precedence exists, the default can be overridden.

**Mistake 4 — Confusing `property` and `defaultValue`.** `property` is the configuration channel name; `defaultValue` is the fallback value/expression.

**Mistake 5 — Believing `-D...` always beats POM plugin configuration.** No general rule applies when XML configuration is explicitly set; test the exact invocation and inspect effective configuration.

**Mistake 6 — Thinking `readonly=true` is Java `final`.** It is metadata restricting user configuration, not a language keyword or filesystem lock.

**Mistake 7 — Trying to set `<finalName>` inside `<plugin><configuration>` even though the field is `readonly`.** Edit `<build><finalName>` if the parameter comes from the project model.

**Mistake 8 — Assuming `readonly` blocks all changes from the environment.** If the expression reads project data, that source can still change; `readonly` does not protect secrets or files.

**Mistake 9 — Reading `readonly` in the annotation and searching for that exact word in the descriptor.** Maven descriptors use `<editable>false</editable>`.

**Mistake 10 — Skipping the descriptor by only reading Java source.** Plugin Tools must generate and package the metadata; having annotations in a class is not enough if the JAR lacks `plugin.xml`.

**Mistake 11 — Running `mvn validate` yet not seeing the goal.** `@Mojo(defaultPhase=VALIDATE)` does not auto-register an execution; a binding or direct goal invocation is still required.

**Mistake 12 — Testing parameters by calling the goal from a different POM.** Different execution or plugin configurations produce different injected values; use the exact target POM/module/phase/CLI.

**Mistake 13 — Putting a password in `defaultValue`.** The descriptor can store that data; use a properly designed secret mechanism instead.

**Mistake 14 — Using an `int` field yet passing an unconvertible string.** Type conversion can fail before `execute()`; metadata and messages should be clear.

**Mistake 15 — Marking a Maven parameter field `final` to make it `readonly`.** The injection framework may fail to configure it as expected; use the `readonly` annotation and an appropriate model source.

## 14. Diagnostic Workflow When a Parameter Behaves Unexpectedly

1. **Identify the goal actually running.** `mvn validate` (phase) differs from `mvn plugin:goal` (direct); plugin version and execution ID may differ.
2. **Check Maven/JDK:** run `mvn -version`, verify Java 17+ when using Java 17 plugin bytecode.
3. **Inspect the effective POM:** use `help:effective-pom` to inspect plugin config, profiles, inheritance, and executions.
4. **Inspect goal description:** use `help:describe -Dplugin=... -Dgoal=... -Ddetail` to see Required/Default/User Property.
5. **Inspect the plugin descriptor if needed:** `META-INF/maven/plugin.xml` confirms `required`, `editable`, `default-value`, and goal implementation.
6. **List value sources:** plugin-level config, execution config, `-D`, POM properties, model expressions, default values.
7. **Verify `read-only` at the right layer:** if the parameter comes from `project.build.finalName`, edit the build model rather than forcing direct configuration on the readonly field.
8. **Read the root cause of failures:** missing required, type conversion error, Java validation, or runtime error are distinct cases.
9. **Test minimally:** run the lab with default, user property, and missing required separately to observe each behavior.
10. **Document results without leaking secrets:** provide only parameter names, value sources (not secret values), plugin/version, and scrubbed error messages.

Use Maven Help Plugin to inspect the project:

```bash
mvn -f demo-consumer/pom.xml help:effective-pom
```

When debugging, remember the effective POM does not contain the entire final state of plugin parameter injection. To inspect what a field actually received in your own plugin, add tests or log **non-sensitive values** in accordance with security policy.

## 15. Self-Check Exercises

**Question 1.** Does `@Parameter(required=true)` always require `<configuration>` in the POM?

**Answer:** No. The parameter can come from a property, inheritance, a default expression, or another configuration source. `required` only means a value must be available when Maven configures the goal.

**Question 2.** What does `@Parameter(defaultValue="Hello")` mean?

**Answer:** When no other eligible configuration source exists, Maven injects the fallback value `Hello`. It does not mean users cannot override it.

**Question 3.** How does `@Parameter(property="lesson.greeting", defaultValue="Hello")` differ from `@Parameter(defaultValue="lesson.greeting")`?

**Answer:** The first has property channel `lesson.greeting` and literal default `Hello`. The second defaults to the literal string `"lesson.greeting"`, without treating it as a property name to look up.

**Question 4.** Does `@Parameter(readonly=true)` make a Java field `final`?

**Answer:** No. It restricts direct user configuration in plugin configuration, not Java syntax or filesystem protection.

**Question 5.** If a readonly field reads `${project.build.finalName}`, where should users configure it?

**Answer:** Edit `<build><finalName>...` in the project POM for proper semantics, instead of trying to set the readonly parameter inside `<plugin><configuration>`.

**Question 6.** Does a plugin descriptor record a readonly field as `readonly=true` or `editable=false`?

**Answer:** In Maven 3 descriptors, the corresponding element is `<editable>false</editable>`.

**Question 7.** Does a field with `required=true, defaultValue="x"` necessarily fail when omitted from the POM?

**Answer:** No. The default can supply the value, satisfying the `required` check; business-rule validation may still be needed.

**Question 8.** A user passes a negative number to `maxItems`, which has `required=true`. Does `required` check for a positive number?

**Answer:** No. `required` does not replace content validation; the plugin must check `maxItems > 0` if that is the contract.

**Question 9.** In the lab, when running `mvn validate` on the initial consumer POM, what are the two messages?

**Answer:** `Hello, Maven!` and `Project finalName: consumer-release`.

**Question 10.** Adding `-Dlesson.greeting=Welcome` with no explicit `<greeting>` configured—what changes?

**Answer:** `greeting` changes from `Hello` to `Welcome`; `recipient` remains `Maven` and `finalName` still comes from the project model.

**Question 11.** If `recipient` is removed and `-Dlesson.recipient` is not passed, what happens to the `say` goal?

**Answer:** It can be rejected by Maven during Mojo configuration due to a missing required parameter. Do not rely on a fixed verbatim stderr string across versions.

**Question 12.** What can `help:describe` help investigate?

**Answer:** Goal name, parameter types, Required, Default, User Property, and descriptor info formatted according to the Help Plugin version.

**Question 13.** Why should you never put a password into `defaultValue`, even with `readonly=true`?

**Answer:** `readonly` is not secret protection; defaults can reside in source, descriptors/JARs, or logs, leaking sensitive information.

**Question 14.** Two executions of the same goal use two different `<recipient>` values. How many times is `required` checked?

**Answer:** Each Mojo invocation must have valid configuration; one execution having data does not satisfy all executions.

## Official Reference Documentation

- [Maven Plugin Tools 3.16.0 – `@Parameter` API](https://maven.apache.org/components/plugin-tools/maven-plugin-annotations/apidocs/org/apache/maven/plugins/annotations/Parameter.html): `required`, `readonly`, `defaultValue`, `property`, and official semantics.
- [Maven Plugin Tools – Java Annotations](https://maven.apache.org/plugin-tools/maven-plugin-tools-annotations/index.html): ways to describe parameters/Mojos and Maven injection.
- [Maven Plugin API 3.9.9 – Plugin Descriptor](https://maven.apache.org/ref/3.9.9/maven-plugin-api/plugin.html): `plugin.xml`, `<required>`, `<editable>`, and `default-value`.
- [Maven Plugin Plugin – `plugin:descriptor`](https://maven.apache.org/plugin-tools/maven-plugin-plugin/descriptor-mojo.html): goal generating the plugin descriptor.
- [Maven Plugin Plugin – Usage](https://maven.apache.org/plugin-tools/maven-plugin-plugin/usage.html): `target/classes/META-INF/maven/plugin.xml` file and packaging.
- [Maven Help Plugin – `help:describe`](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html): displaying goal/parameter info and `-Ddetail`.
- [Apache Maven – Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development): creating Maven plugins, Mojos, and using metadata.
- [Apache Maven – Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): `<plugins>`, `<executions>`, `<configuration>`, and inheritance.
- [Apache Maven – Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, goals, and bindings during execution.
