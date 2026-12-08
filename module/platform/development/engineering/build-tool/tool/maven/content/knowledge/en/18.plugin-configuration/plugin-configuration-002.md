# configuration and Mapping XML Elements to Plugin Parameters in Maven

In Maven, many build configurations look like arbitrary XML tags:

```xml
<configuration>
    <release>17</release>
    <showWarnings>true</showWarnings>
</configuration>
```

They are **not standard POM elements with global meaning** like `<dependencies>` or `<version>`. Inside `<configuration>`, each tag name usually maps to a **parameter supported by a plugin goal (Mojo)**. Maven reads the configuration, interpolates valid expressions, converts the XML data to the corresponding Java types, and passes them to the Mojo when the goal is executed.

Understanding this mechanism answers common questions: why the tag name must be `<release>` rather than `<javaVersion>`; why `<includes>` contains multiple `<include>` elements; when `-D...` can be used; why plugin configuration in `pluginManagement` does not automatically trigger a goal; and how to verify that a plugin **actually received the intended value**.

This article uses Maven 3.9.x syntax, Java 17, and explicitly specified plugin versions. Some conceptual points apply similarly to Maven 4, though execution/plugin details may vary by version.

## 1. Distinguishing POM, Plugin, Goal, Mojo, and Parameter

Maven organizes a build across several layers:

| Layer | Example | Role |
| --- | --- | --- |
| Project POM | `pom.xml`, `<build>` | Describes the project model and build configuration |
| Maven plugin | `maven-compiler-plugin` | Packages related functionality/goals |
| Goal | `compiler:compile` | A unit of work requested for execution |
| Mojo | Java class implementing the `compile` goal | Receives parameters and performs the action |
| Parameter | `release`, `showWarnings` | Values adjusting Mojo behavior |
| Configuration XML | `<release>17</release>` | Way to declare parameter values in the POM |
| CLI/user property | `-Dmaven.compiler.release=17` | Way to pass values via properties if supported by the plugin or referenced by POM config |

**A single plugin can provide multiple goals**, and each goal has its own set of parameters. For example, the Maven Compiler Plugin has the `compile` goal for main sources and `testCompile` for test sources; the Maven Resources Plugin has `resources` and `testResources`. A tag that makes sense for goal A is not guaranteed to make sense for goal B.

Conceptual example of a custom plugin:

```java
@Mojo(name = "announce")
public final class AnnounceMojo extends AbstractMojo {
    @Parameter(property = "announce.label", defaultValue = "default")
    private String label;

    @Parameter(defaultValue = "3")
    private int repeatCount;

    @Parameter
    private List<String> tags;

    @Override
    public void execute() throws MojoExecutionException {
        // The goal processes the values of parameters injected by Maven.
    }
}
```

**This is a Java snippet illustrating Mojo structure, not a standalone Java file/plugin project**: it requires importing classes from the Maven Plugin API, Maven Plugin Annotations, plugin descriptor configuration, and its own plugin build setup. It lets you see the mapping:

```xml
<configuration>
    <label>hello</label>
    <repeatCount>2</repeatCount>
    <tags>
        <tag>alpha</tag>
        <tag>beta</tag>
    </tags>
</configuration>
```

- `<label>` maps to the `label` field/parameter.
- `<repeatCount>` is converted from the text `2` to `int`.
- `<tags>` contains two entries converted into `List<String>`.
- `@Parameter(property = "announce.label")` specifies the Maven/user property name that can supply a value for the parameter; **it does not change the XML tag name to `<announce.label>`**.
- `defaultValue` is the fallback provided by plugin metadata if no other effective value applies.

### 1.1. Where does the mapping mechanism live?

A Maven plugin is usually packaged as a JAR containing a plugin descriptor (typically `META-INF/maven/plugin.xml`). Plugin Tools generates metadata from Mojo and parameter declarations, including goal names, default phases when present, parameter types, default values, and requirements/configurability.

Maven Core/Plugin Manager uses this metadata and the Plexus/Sisu system to configure the Mojo. XML data is mapped to the corresponding field/setter/bean property and data type. Therefore, **the parameter documentation for the exact plugin, goal, and version is the most reliable source** when choosing XML tag names.

You should not guess from Java class names, documentation of a different plugin version, or a configuration copied from an old blog post from years ago.

## 2. Where Configuration Is Declared in the POM

### 2.1. Plugin-level configuration

Configuration applied across the plugin in the project:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
                <showWarnings>true</showWarnings>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an **XML snippet that must be placed inside `<project>` in the POM**, not a standalone POM file. `release` and `showWarnings` are Compiler Plugin parameters; they do not become top-level tags of the POM model.

Plugin-level configuration is usually the right choice when invocations of the same plugin share the same options, or when goals are invoked by the default lifecycle.

### 2.2. Execution-level configuration

A plugin can execute multiple goals, or the same goal multiple times with different parameters:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>copy-generated-docs</id>
            <phase>prepare-package</phase>
            <goals>
                <goal>copy-resources</goal>
            </goals>
            <configuration>
                <outputDirectory>${project.build.directory}/docs</outputDirectory>
                <resources>
                    <resource>
                        <directory>src/package-docs</directory>
                        <filtering>false</filtering>
                    </resource>
                </resources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is a **plugin snippet placed in `<build><plugins>`**. It binds the `resources:copy-resources` goal to the `prepare-package` phase and supplies dedicated parameters for the `copy-generated-docs` execution.

- `<phase>` belongs to **Maven lifecycle binding**, not an option `copy-resources` receives as a field.
- `<goals><goal>` specifies which goal is run.
- `<id>` distinguishes the execution and affects how it merges with a parent POM.
- `<configuration>` **inside an execution** configures the goal when that execution runs.

If a POM has both plugin-level and execution-level configuration, Maven combines them according to merge rules; the more specific configuration can override or supplement the shared configuration. **Declaring `<configuration>` does not mean the goal will run**: it requires a lifecycle mapping, an execution binding, or direct goal invocation.

### 2.3. `pluginManagement` vs. `plugins`

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

`pluginManagement` is where you **manage versions/configurations applied when a plugin is used** by the project/lifecycle/child. It **does not automatically force every goal of the plugin to run** merely by having an entry. With `jar` packaging, the Compiler Plugin is already lifecycle-bound to `compile` and `test-compile`, so the managed version/configuration can apply directly during those phases.

Using a parent POM to pin plugin versions is good practice, but inspect `<build><plugins>`, `pluginManagement`, and lifecycle bindings together when explaining the actual source of parameters.

### 2.4. Build plugins and reporting plugins

Build plugins reside in `<build><plugins>`; reporting plugins are typically configured in `<reporting><plugins>` to generate reports/sites. Report goal configurations and build goal configurations may not use the exact same set of parameters.

Do not copy a `<reporting>` snippet directly into `<build>` without checking which invocation style the plugin documentation supports. Likewise, a parameter on a `report` goal does not necessarily exist on `compile` even within the same plugin.

## 3. How Are XML Tag Names Chosen?

### 3.1. Parameter names, not plugin names or types

With the Maven Compiler Plugin, for example:

```xml
<configuration>
    <release>17</release>
    <showWarnings>true</showWarnings>
</configuration>
```

`release` is the parameter name declared by the plugin; Maven does not automatically treat `<javaTargetVersion>17</javaTargetVersion>` as equivalent. XML is case-sensitive.

Similarly:

- `<encoding>UTF-8</encoding>` can be a parameter of the Resources/Compiler Plugin when the corresponding goal documentation indicates it.
- `<includes>` can be a collection containing `<include>` elements.
- `<archive>` can map to a composite configuration object containing `<manifest>` and `<mainClass>`.
- Surefire's `<systemPropertyVariables>` maps to system properties configuration passed to the test JVM.

**There is no Maven-wide dictionary of `<configuration>` tags.** Each plugin/goal decides which parameter names and types are supported. A plugin may use historical aliases, CLI property names different from field names, or change parameter names between releases.

### 3.2. `@Parameter`, `property`, `alias`, `defaultValue`

Illustrative example:

```java
@Parameter(property = "demo.retry", defaultValue = "3")
private int retryCount;
```

Intended behavior:

- XML uses the parameter name `<retryCount>5</retryCount>`, unless the plugin defines a different name/alias.
- `-Ddemo.retry=5` is how to pass it via a **user property** when the plugin supports that property and the effective configuration does not override it differently.
- `defaultValue=3` is used by the plugin if no higher-priority value applies.
- `@Parameter(alias = "retries")` (if declared by the plugin) may additionally accept `<retries>` depending on metadata and the plugin version's implementation.

**Do not use `-DretryCount=5` just because the Java field is named `retryCount`.** Maven does not automatically expose a user property for every Mojo field. Check the goal documentation, which usually includes a **User Property: ...** line.

### 3.3. Parameter and user property can have different names

Maven Compiler Plugin is an example:

```xml
<configuration>
    <release>${maven.compiler.release}</release>
</configuration>
```

In the POM:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Here:

- XML element received by the Mojo: `release`.
- Expression interpolated from the POM/Maven session: `${maven.compiler.release}`.
- Property name: `maven.compiler.release`.

The CLI can supply the appropriate property via `-Dmaven.compiler.release=21` in a compatible environment. However, **do not assume CLI `-D...` always overrides a hardcoded XML value** like `<release>17</release>`; the outcome depends on configuration and parameter expressions. The clearest approach is to declare a property and reference it inside `<configuration>`, or use a parameter user property supported by the plugin documentation.

### 3.4. You cannot arbitrarily invent parameters

Incorrect example:

```xml
<configuration>
    <javaVersion>17</javaVersion>
    <doCompilationFaster>true</doCompilationFaster>
</configuration>
```

If the goal does not declare these parameters, Maven/the plugin may warn about unrecognized parameters, ignore the configuration, or fail with an error depending on version/implementation; **there is no guarantee it will understand your intent**. A successful build does not prove that every XML tag had an effect.

Use plugin help/documentation to verify parameter names before editing.

## 4. Mapping Simple Data: String, Boolean, Numbers, File, Enum

Information inside `<configuration>` is XML text, while the Java field may have another type. Maven/Plexus performs conversion when injecting into the Mojo.

| Java parameter type (example) | XML | Points to note |
| --- | --- | --- |
| `String` | `<encoding>UTF-8</encoding>` | String is passed as parameter content |
| `boolean`/`Boolean` | `<showWarnings>true</showWarnings>` | `true`/`false` values; avoid typos or leaving blank |
| `int`/`Integer` | `<retryCount>3</retryCount>` | Must be convertible to a valid integer |
| `long`/`Long` | `<timeoutMillis>5000</timeoutMillis>` | Tag name is illustrative only; must belong to a specific goal |
| `double`/`Double` | `<ratio>0.5</ratio>` | Converted from string to number |
| `java.io.File` | `<outputDirectory>${project.build.directory}/docs</outputDirectory>` | Relative paths are usually resolved against the project basedir |
| `java.net.URL`/`URI` | `<endpoint>https://example.org</endpoint>` | Input must be valid per type and plugin |
| `enum` | `<strategy>FAST</strategy>` | Must match Java enum value (usually case-sensitive) |

**Important note:** names like `retryCount`, `timeoutMillis`, `ratio`, `endpoint`, and `strategy` are **illustrative of data types**, not parameters guaranteed to exist in the Maven Compiler Plugin. When using them on a real goal, check the goal docs.

When XML fails type conversion, you may see messages like `Cannot convert 'abc' to int`, a Mojo configuration error, or plugin failure. Do not fix this error by blindly changing dependency versions; investigate the **parameter type and actual post-interpolation value**.

### 4.1. File paths and platforms

For `File`-type parameters, Maven/Plexus typically normalizes separators and resolves relative paths to absolute ones based on the project directory. You should use:

```xml
<outputDirectory>${project.build.directory}/generated</outputDirectory>
```

instead of an absolute path valid on only one machine. When Windows paths must be used, XML text does not require escaping `\` like a Java String; however, shells/CI have their own escaping rules.

Maven can run in a multi-module build across multiple basedirs, so relative file paths must be tested from the right module.

## 5. Mapping Collections: List, Set, and Array

This is why configuration parameters often have a **plural parent tag** and multiple **singular child tags**:

```xml
<configuration>
    <includes>
        <include>**/*Test.java</include>
        <include>**/*IT.java</include>
    </includes>
</configuration>
```

Suppose a goal supports `List<String> includes` (e.g., Surefire for certain goals); Maven creates a collection containing two patterns. Child element names in a collection usually use a descriptive name; the mapping mechanism can rely on item type, `implementation` hint, and parameter metadata, without necessarily requiring each child tag to have its own Java field.

Corresponding example with a custom Mojo:

```java
@Parameter
private List<String> names;
```

```xml
<configuration>
    <names>
        <name>Alice</name>
        <name>Bob</name>
    </names>
</configuration>
```

In supporting Maven versions, for collections/arrays of simple elements, some configurations also accept a comma-separated list like `<names>Alice,Bob</names>`. **Do not assume this by default for every plugin or every collection type**, especially when items are complex objects; prefer the XML structure shown in the plugin docs.

Things to avoid:

- `<includes>**/*Test.java</includes>` may work for some Lists, but there is no guarantee other goals split strings automatically.
- Placing `<include>` as a sibling of `<includes>` is usually wrong because the Mojo accepts a parameter named `includes`, not a parameter named `include`.
- Item order matters to many plugins (filters, search paths, compiler options); do not reorder them casually when tidying up a POM.
- Do not mix up `combine.children=append` with thinking Maven deduplicates items; appending can retain duplicate elements.

## 6. Mapping Map and Properties: Similar XML, Different Types

### 6.1. `Map<String, String>`

A Java parameter:

```java
@Parameter
private Map<String, String> labels;
```

typically uses XML:

```xml
<configuration>
    <labels>
        <service>orders</service>
        <owner>platform</owner>
    </labels>
</configuration>
```

The two tags `<service>` and `<owner>` are **map keys**, while their text contents are values. In standard Maven mapping, Map keys are Strings, and value types are derived from the generic parameter type (with String as a possible fallback).

In real usage, Surefire Plugin provides `systemPropertyVariables`:

```xml
<configuration>
    <systemPropertyVariables>
        <demo.test.mode>strict</demo.test.mode>
        <feature.enabled>true</feature.enabled>
    </systemPropertyVariables>
</configuration>
```

These are system properties passed to the test JVM **when Surefire runs the test goal**. Dots in key names are valid in XML element names. Do not infer from this XML that Maven automatically calls `System.setProperty(...)` for **every Java process** or production application launched with `java -jar`; it is scoped to Surefire tests.

### 6.2. `java.util.Properties`

A `Properties`-type parameter can use a different structure than `Map`:

```xml
<configuration>
    <myProperties>
        <property>
            <name>color</name>
            <value>blue</value>
        </property>
        <property>
            <name>size</name>
            <value>large</value>
        </property>
    </myProperties>
</configuration>
```

This structure illustrates `java.util.Properties` mapping from the Maven Plugin Configuration Guide. **Do not replace every Surefire `systemPropertyVariables` configuration with the `<property><name>...` pattern**, because each plugin parameter has its own actual type and schema.

`Map` and `Properties` generally do not have a universal CLI `-DsomeMap=...` string-conversion syntax. If a plugin supports another input method, it must be specific documented behavior.

## 7. Mapping Nested Objects: Nested Beans and Plugin-Specific Models

Some parameters are composite objects rather than simple values. Maven uses nested XML:

```xml
<configuration>
    <archive>
        <manifest>
            <mainClass>vn.example.mapping.App</mainClass>
        </manifest>
    </archive>
</configuration>
```

With the Maven JAR Plugin, `archive` is the Maven Archiver configuration parameter; `manifest` is a sub-object and `mainClass` is a property of the manifest configuration. This XML does not mean the Mojo class itself must directly contain a `mainClass` field — it can live **inside the object passed to the `archive` parameter**.

This is a major difference between:

```xml
<configuration>
    <mainClass>vn.example.mapping.App</mainClass>
</configuration>
```

and the correct structure required by the JAR Plugin goal (`archive/manifest/mainClass`). If the plugin only accepts `archive`, hoisting `mainClass` to the outer level can be ignored or cause a configuration error.

Some plugins allow the `implementation` attribute to specify the Java class of a nested object when automatic type inference is insufficient. **Use it only when the plugin docs explicitly state so**, because it depends on classes present in the plugin realm and internal APIs; it is not an unrestricted arbitrary class-injection mechanism.

## 8. Plugin-Level, Execution-Level, and CLI: The Same Goal Can Receive Different Configurations

Given:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <encoding>UTF-8</encoding>
    </configuration>
    <executions>
        <execution>
            <id>copy-extra-resources</id>
            <phase>prepare-package</phase>
            <goals>
                <goal>copy-resources</goal>
            </goals>
            <configuration>
                <outputDirectory>${project.build.directory}/extra</outputDirectory>
                <resources>
                    <resource>
                        <directory>src/extra</directory>
                    </resource>
                </resources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This snippet uses `UTF-8` as shared configuration and configures the specific output of execution `copy-extra-resources`.

If you run `mvn package`, Maven passes through the `prepare-package` phase so this execution has the opportunity to run, provided the file structure and plugin resolution are valid. If you run `mvn resources:copy-resources` directly, the goal is invoked in a **command-line execution context**; do not assume it automatically selects the `copy-extra-resources` execution.

When you need to invoke an execution by ID in Maven 3.3.1+, the syntax can be:

```bash
mvn resources:copy-resources@copy-extra-resources
```

To avoid plugin prefix ambiguity, you can invoke the plugin fully with `groupId:artifactId:version:goal@execution-id` when supported by the corresponding Maven version.

Certain execution IDs tied to lifecycle/default command-line invocations, such as `default-compile` or `default-cli`, have their own merging rules. The official **Guide to Configuring Default Mojo Executions** clearly explains these two configuration levels. Learning principle: **inspect the execution that actually gets invoked**, rather than merely seeing `<configuration>` somewhere.

## 9. A Complete Java 17 Example Verifying Four Mapping Types

Practice goals:

- `maven-compiler-plugin` receives **scalars** `release` (Java version) and `showWarnings` (boolean).
- `maven-resources-plugin` receives **String `encoding`**, collection `delimiters`, and boolean `useDefaultDelimiters` to filter text files.
- `maven-surefire-plugin` receives **List `includes`** and **Map `systemPropertyVariables`** to configure tests.
- `maven-jar-plugin` receives **nested object** `archive/manifest/mainClass` to create a JAR runnable via `java -jar`.

The project only requires **JDK 17+**, Maven 3.9.x, connectivity to resolve Maven plugins/JUnit on the first run, and the files below.

### 9.1. File structure

```text
plugin-config-mapping/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/mapping/App.java
    │   └── resources/banner.properties
    └── test/
        └── java/vn/example/mapping/AppTest.java
```

### 9.2. Complete POM

File `plugin-config-mapping/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>plugin-config-mapping</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.banner>configuration-ok</demo.banner>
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
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
            </resource>
        </resources>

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
                <configuration>
                    <encoding>UTF-8</encoding>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                    <showWarnings>true</showWarnings>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <includes>
                        <include>**/*Test.java</include>
                    </includes>
                    <systemPropertyVariables>
                        <demo.test.mode>strict</demo.test.mode>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.mapping.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Things to notice when reading the POM:**

1. `<resources><resource><filtering>true</filtering>` at the `<build>` level is part of the **POM build model** specifying resource sources to filter; `<delimiters>` inside `maven-resources-plugin/<configuration>` is a **Mojo parameter** defining interpolation markers.
2. `<release>${maven.compiler.release}</release>` is a **plugin parameter** receiving a string interpolated from a POM property; not every tag under `<properties>` automatically becomes a plugin parameter.
3. `<includes>` is a List of patterns; `systemPropertyVariables` is a Map creating the test JVM property `demo.test.mode`.
4. `<archive><manifest><mainClass>...` creates a manifest with `Main-Class`, allowing the JAR to run via `java -jar` for a project with no runtime libraries beyond the JDK.
5. Plugin versions are pinned rather than randomly relying on whatever latest version is found in a repository.
6. `junit-jupiter` in `test` scope is only needed for unit tests; it is not a runtime dependency to bundle into the JAR.

### 9.3. Resource template with `@` delimiter

File `src/main/resources/banner.properties`:

```properties
banner=@demo.banner@
```

`@demo.banner@` is replaced by the Maven Resources Plugin when running the `resources:resources` goal in the `process-resources` phase. Because of `<filtering>true</filtering>` and `<delimiters><delimiter>@</delimiter></delimiters>`, the result at `target/classes/banner.properties` is:

```properties
banner=configuration-ok
```

This is a **file in the output directory**, not a modified source file. The plugin copies/filters resources into `target`; `src/main/resources/banner.properties` still keeps the placeholder.

Do not blindly enable resource filtering for images, zips, PDFs, or binary files: text interpolation can corrupt bytes. In real projects, separate resource directories needing filtering from binary resources.

### 9.4. Main Java file

File `src/main/java/vn/example/mapping/App.java`:

```java
package vn.example.mapping;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class App {
    private App() {
    }

    public static String banner() {
        try (InputStream in = App.class.getResourceAsStream("/banner.properties")) {
            if (in == null) {
                throw new IllegalStateException("Missing /banner.properties");
            }
            return new String(in.readAllBytes(), StandardCharsets.UTF_8).strip();
        } catch (IOException e) {
            throw new IllegalStateException("Cannot read /banner.properties", e);
        }
    }

    public static void main(String[] args) {
        System.out.println("Resource: " + banner());
    }
}
```

The class uses standard Java APIs. `getResourceAsStream("/banner.properties")` looks up the resource at the classpath root inside the JAR or `target/classes`. `strip()` removes leading/trailing newlines and whitespace so stdout does not depend on the resource file's line endings. If the resource has not been copied, the program fails clearly instead of staying silent.

### 9.5. Unit test for resource filtering and Surefire property

File `src/test/java/vn/example/mapping/AppTest.java`:

```java
package vn.example.mapping;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void readsFilteredResource() {
        assertEquals("banner=configuration-ok", App.banner());
    }

    @Test
    void receivesSurefireProperty() {
        assertEquals("strict", System.getProperty("demo.test.mode"));
    }
}
```

The first test confirms that the Resources Plugin replaced the placeholder with the right value. The second test confirms that **Surefire's `systemPropertyVariables` Map** passed the property to the test runtime. If `systemPropertyVariables` is removed without another property source, the second test will no longer receive `strict` as expected.

Do not equate a Java system property in the test VM with the `demo.banner` resource property in the Maven model; those are two different sources and usage times.

### 9.6. Build and verification stdout

Standing in the `plugin-config-mapping` directory:

```bash
java -version
mvn --version
mvn -B clean verify
java -jar target/plugin-config-mapping-1.0.0.jar
```

**Conditions:** Maven runs on JDK 17+ (per `mvn --version`) and can download plugins/JUnit from configured repositories. `clean verify` proceeds through `resources`, `compile`, `test`, `jar`, and `verify` phases.

The **exact stdout of the `java -jar` command** is:

```text
Resource: banner=configuration-ok
```

This is not the entire `mvn clean verify` log. Maven/Surefire will print test summaries and plugin logs that vary by version, environment, and flags. Build success together with the stdout above verifies that several parameters took effect:

- Resources Plugin filtered `@demo.banner@` to `configuration-ok`.
- Compiler Plugin compiled targeting release 17.
- Surefire ran two JUnit tests, one of which reads `demo.test.mode=strict`.
- JAR Plugin wrote `Main-Class` into the manifest, enabling `java -jar`.

### 9.7. Inspecting the artifact and effective configuration

```bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
jar tf target/plugin-config-mapping-1.0.0.jar
```

Look for two entries in the `jar tf` output:

```text
vn/example/mapping/App.class
banner.properties
```

These are the entries to look for, **not the entire stdout of `jar tf`**. The JAR file also contains `META-INF` metadata and the manifest.

To inspect the manifest:

```bash
unzip -p target/plugin-config-mapping-1.0.0.jar META-INF/MANIFEST.MF
```

`unzip` is only available if this utility is installed; Windows does not include `unzip` by default. You can use `jar xf` in a separate test directory to extract the manifest if `unzip` is unavailable.

Inside `META-INF/MANIFEST.MF`, look for a corresponding line:

```text
Main-Class: vn.example.mapping.App
```

Similarly, inspect `target/classes/banner.properties` after the `resources` phase to confirm filtering; use a text reader rather than editing output files manually.

**Limitation of the effective POM:** it shows the merged and interpolated configuration at the model level, but **it is not an exact dump of every Java field after Mojo injection**. For runtime parameters, combine goal docs, Maven/plugin logs, and run/test outcomes.

## 10. Commands to Check Exact Plugin Parameters and XML Names

### 10.1. Plugin `help` goal

Many official Maven plugins provide a `help` goal supporting `-Ddetail` and `-Dgoal`. Example:

```bash
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:help -Ddetail -Dgoal=compile
mvn org.apache.maven.plugins:maven-resources-plugin:3.3.1:help -Ddetail -Dgoal=resources
mvn org.apache.maven.plugins:maven-surefire-plugin:3.5.2:help -Ddetail -Dgoal=test
mvn org.apache.maven.plugins:maven-jar-plugin:3.4.2:help -Ddetail -Dgoal=jar
```

These commands require a repository containing the corresponding plugins. Each goal's documentation usually provides:

- **Parameter name**: XML tag name inside `<configuration>`.
- **Type**: `String`, `boolean`, `List`, `File`, object, etc.
- **Required**: whether it is mandatory.
- **Default Value**: default value for that goal/version.
- **User Property**: corresponding `-D...` if supported.
- **Since/Read-only**: which version introduced the parameter or whether it is user-configurable.

Do not take the latest `maven-compiler-plugin` docs and apply them unconditionally to version `3.6.1` in an old project. Parameters may be added, have changed defaults, or not exist in older versions.

### 10.2. Maven Help Plugin

Another way:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
```

The `help:describe` goal displays plugin/goal descriptions based on the plugin descriptor. If you want to lock the version, check the full-coordinates option accepted by your Help Plugin version, or call the plugin's own `help` goal with an explicit version as in Section 10.1.

### 10.3. When to use `-X`?

```bash
mvn -B -X compile
```

The debug log can print the **Mojo configuration** section and resolved values. This is useful when an XML parameter has no effect. However:

- Debug logs can be very long and depend on plugin/version/transport.
- They may expose paths, repository URLs, tokens, or infrastructure details; **scrub secrets before sharing**.
- Do not assume every value appearing in the log was used by the plugin as intended; still test the behavior.
- When a goal does not run, there will be no corresponding Mojo configuration to observe; check lifecycle/execution first.

## 11. Interpolation: Maven Expressions, Profiles, and Reproducibility

Parameters can use interpolated values:

```xml
<configuration>
    <release>${maven.compiler.release}</release>
    <encoding>${project.build.sourceEncoding}</encoding>
</configuration>
```

These expressions are only meaningful **for goals that actually have a `release` or `encoding` parameter**. Maven does not require arbitrary plugins to understand both tags.

Value sources can include:

- POM `<properties>` and properties inherited from the parent.
- Properties supplied by active profiles.
- Maven session/user properties via CLI `-Dname=value`.
- Model information such as `${project.build.directory}`, `${project.basedir}`.
- Special expressions supported by the Plugin Parameter Expression Evaluator.

**Never put secrets into POM plugin configuration**, even via `${env.SECRET}`, if it could appear in logs/debug/build output. Use settings credentials, CI secret stores, and plugin mechanisms designed for secrets.

With parents, profiles, or `-D`, the same source POM can yield **different effective configurations**. For reproducible builds, pin versions, record Maven/JDK/profile/CLI options, and avoid letting critical parameters depend on environment variables accidentally present on a laptop.

### 11.1. Hardcoded values vs. overridable properties

If the goal is to fix Java 17 across the organization, you can write:

```xml
<configuration>
    <release>17</release>
</configuration>
```

If the goal is to allow individual CI pipelines to choose an approved target:

```xml
<configuration>
    <release>${maven.compiler.release}</release>
</configuration>
```

and manage `maven.compiler.release` in parent/child/CI. The latter is flexible but increases testing and policy-enforcement requirements. Especially when testing on JDK 17 while passing compiler release 21, compilation will fail because JDK 17 cannot emit Java 21 targets; a property does not install a new JDK.

### 11.2. Distinguishing Maven properties from test JVM system properties

`${demo.banner}` is resolved by the Maven Resources Plugin when copying/filtering resources. Conversely, Surefire's `systemPropertyVariables` are passed to the test-running JVM according to Surefire configuration. Do not expect `System.getProperty("demo.banner")` to exist merely because the POM has:

```xml
<properties>
    <demo.banner>configuration-ok</demo.banner>
</properties>
```

If you want the test JVM to receive it, pass it through the appropriate plugin mechanism (such as Surefire `systemPropertyVariables`), while checking how properties are merged and CLI precedence applies.

## 12. Inheritance and Configuration Merging Across Parent, Child, and Profile

Plugin configuration can come from the parent POM, `pluginManagement`, child POM, and active profiles. Maven merges XML configuration according to specific rules, **not an all-or-nothing replacement of every node**.

### 12.1. Child values can override parent values

Parent:

```xml
<configuration>
    <release>17</release>
    <showWarnings>true</showWarnings>
</configuration>
```

Child of the same plugin:

```xml
<configuration>
    <showWarnings>false</showWarnings>
</configuration>
```

After merging, the child's effective configuration can retain `release=17` and override `showWarnings=false`. This fits when an organization wants shared defaults while letting projects customize specific parameters.

Do not assert that every parent node is always overridden by the child, because merging depends on structure/IDs and inheritance conditions. Check the module's own effective POM.

### 12.2. `combine.children="append"` for collections

Example from the POM Reference: parent has:

```xml
<configuration>
    <includes>
        <include>parent-a</include>
        <include>parent-b</include>
    </includes>
</configuration>
```

Child defines:

```xml
<configuration>
    <includes combine.children="append">
        <include>child-c</include>
    </includes>
</configuration>
```

When merged, the collection can have three items in order: `parent-a`, `parent-b`, `child-c`. `combine.children="append"` is a **POM merge-control attribute**, not a Java parameter of the plugin.

If the child simply wants to **replace** the parent's list/section, use:

```xml
<configuration>
    <includes combine.self="override">
        <include>child-only</include>
    </includes>
</configuration>
```

`combine.self="override"` instructs the child node to replace the parent node. Do not place both `combine.self="override"` and `combine.children="append"` on the same node expecting both to apply; override takes precedence.

### 12.3. Configurations in executions are merged by ID

Two POMs in a parent–child chain with executions sharing the same `<id>` can be merged with child configuration taking precedence according to rules; executions with different IDs are kept as separate executions. Therefore:

- Changing `execution.id` can cause a goal to run twice instead of overriding the old execution.
- Configuration in execution A does not automatically apply to execution B.
- `inherited=false` can be used to restrict plugin/execution inheritance when appropriate.
- An active profile in a parent can add an execution to the model that children inherit, even though the profile definition itself is not inherited as a whole.

In multi-module systems, a small change in the parent can affect all children. When editing plugin configs, verify other modules as well, especially when parameters are `List`/`Map` or executions have phase bindings.

## 13. Common Errors When Mapping XML to Parameters

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Plugin does not recognize `<javaVersion>17</javaVersion>` | Parameter name does not exist | Check goal help: the right name may be `release` |
| `-Dtimeout=10` has no effect | CLI property differs from parameter name or hardcoded XML overrides it | Check **User Property** in goal docs, effective configuration |
| Edited `pluginManagement` yet goal still does not run | Only declared management; no execution/lifecycle mapping | Check `<build><plugins>`, phase, packaging |
| List is missing parent items or has duplicates | XML merge rules differ from expectation | Check `combine.children`, effective POM |
| `systemPropertyVariables` Map does not reach production Java app | Surefire passes properties to test process, not every process | Check test JVM scope and launch command |
| Nested `<mainClass>` has no effect | Wrong XML level relative to plugin archiver model | Use `archive/manifest/mainClass` |
| `Cannot convert ...` | Cannot convert from string to parameter type | Fix value to match type, check docs |
| POM parses cleanly yet tests do not run | Wrong Surefire includes pattern, class naming, or JUnit provider | Check Surefire reports, goal config, and test files |
| `mvn compiler:compile` behaves differently from `mvn compile` | Different execution/lifecycle context | Compare plugin-level and execution-level configs |
| Ran `mvn package` yet `verify` goal did not run | `package` stops before `verify` phase | Invoke `mvn verify` when needed |
| XML contains raw `&` character | XML parsing requires `&amp;` | Escape XML entities properly |
| Resource keeps `@demo.banner@` | `filtering=false`, wrong delimiter, or missing property | Check `target/classes` and Resources Plugin config |
| Maven build succeeds yet typo option has no effect | Unknown parameter may be warned/ignored | Read logs and plugin docs, test output |
| Two plugin versions differ across machines | Unpinned plugin version or different parent/profiles | Pin versions; `help:effective-pom` |
| Maven debug log leaks internal details | `-X` prints configs/paths/repositories | Restrict logs, scrub secrets and access permissions |

### 13.1. Diagnostic order

1. **Read the error and identify the plugin + goal + version** actually running.
2. **Verify phase/execution**: was the goal invoked? From CLI or lifecycle?
3. **Open parameter docs for the exact goal/version**, checking Type, Default, and User Property.
4. **Check XML tag placement**: plugin-level, execution-level, build vs. reporting, POM model vs. Mojo parameter.
5. **Check the effective POM** to see inheritance/merge/profile and interpolation.
6. **Check plugin log or `-X`** in a permitted environment if wrong injected values are suspected.
7. **Test observable behavior**: output files, manifest, JUnit assertions, Java stdout.
8. **Fix only one cause**, rebuild to prove it; do not reflexively change plugin versions or clear caches.

## 14. Checklist for Designing Maintainable Plugin Configurations

- Pin plugin `groupId/artifactId/version`; do not rely on random versions.
- Use exact parameter names and XML nesting per goal docs.
- Put shared values at plugin-level; per-run differences at execution-level.
- Use `pluginManagement` for shared policy/versions, keeping in mind it does not enable every goal automatically.
- Pin Java compiler release to match the JDK running Maven and the deployment environment.
- Prefer explicit properties for values needing overrides; avoid multiple overlapping config sources without control.
- Keep `List`/`Map`/`Properties` in proper format and verify merges when parent-child exists.
- Avoid `combine.children="append"` when the goal is to replace a list.
- Test actual plugin output, not merely a valid POM.
- Separate credentials from POM/CI logs; parameters holding secrets must be managed via secret stores and suitable plugin mechanisms.
- On plugin upgrades, review changelogs and help for the **new version**, and run tests on modules using that goal.
- In multi-module builds, check the effective POM of **each affected module**.
- Distinguish build configuration in the POM from Maven environment settings in `settings.xml`: mirrors/servers/proxies are not Mojo parameters.

## 15. Self-Practice Questions with Answers

**Question 1.** In the Compiler Plugin, why does `<release>17</release>` work while `<javaVersion>17</javaVersion>` may have no effect?

**Answer:** Maven injects XML children by the parameter names supported by the goal; the valid name for the corresponding compiler goal is `release`. `javaVersion` is not a universal alias. Check help for the exact plugin version.

**Question 2.** A Mojo has `@Parameter(property="demo.label") private String label`. How are values set via XML and CLI?

**Answer:** XML uses `<label>hello</label>` inside `<configuration>`; CLI can use `-Ddemo.label=hello` when the plugin supports that user property and precedence/configuration does not prevent it. Do not automatically use `-Dlabel` just because the field is named `label`.

**Question 3.** Surefire declares `<systemPropertyVariables><feature.enabled>true</feature.enabled></systemPropertyVariables>`. Does `java -jar app.jar` automatically receive this property?

**Answer:** No. This is a Surefire configuration when running tests; a standalone application JVM does not automatically receive system properties just because the POM configured Surefire.

**Question 4.** A parent plugin has `<includes>` with two elements; the child wants to keep them and add one more element. What should you check?

**Answer:** Check how Maven merges `<configuration>` and use `combine.children="append"` on the collection node when appropriate. Verify the effective POM to confirm the list was appended as intended.

**Question 5.** To make a JAR runnable via `java -jar` using `Main-Class`, how should the XML be placed in Maven JAR Plugin?

**Answer:** Inside `<configuration>`, use `<archive><manifest><mainClass>...</mainClass></manifest></archive>` per the Maven Archiver model. Do not guess `<mainClass>` as a root parameter of the Mojo.

**Question 6.** A plugin has `<configuration>` yet does not execute when running `mvn package`. Why?

**Answer:** Configuration only supplies parameters; the goal must also be bound to a traversed phase or invoked directly. If the execution is bound to `verify`, `mvn package` has not reached that phase; if it is only in `pluginManagement`, the goal will not run automatically unless a lifecycle or plugin declaration invokes it.

**Question 7.** Can you confirm a parameter was used solely via `mvn help:effective-pom`?

**Answer:** No, that is not enough. The effective POM shows merged configuration; you also need goal docs and output/test/plugin log verification to prove the Mojo used the parameter as intended.

## Official Documentation

- [Apache Maven — Guide to Configuring Plug-ins: Generic Configuration, Mapping Value Objects, Collections, Maps, Properties, Executions](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — POM Reference: Plugin Configuration Inheritance, combine.children, combine.self](https://maven.apache.org/pom.html)
- [Apache Maven — Guide to Configuring Default Mojo Executions](https://maven.apache.org/guides/mini/guide-default-execution-ids.html)
- [Apache Maven Plugin Tools — @Parameter Annotation API](https://maven.apache.org/plugin-tools/apidocs/org/apache/maven/plugins/annotations/Parameter.html)
- [Apache Maven Compiler Plugin — compiler:compile Parameters](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Apache Maven Resources Plugin — resources:resources Parameters](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html)
- [Apache Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [Apache Maven Surefire Plugin — Using System Properties](https://maven.apache.org/surefire/maven-surefire-plugin/examples/system-properties.html)
- [Apache Maven JAR Plugin — Executable JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/executable-jar.html)
- [Apache Maven Help Plugin — describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html)
