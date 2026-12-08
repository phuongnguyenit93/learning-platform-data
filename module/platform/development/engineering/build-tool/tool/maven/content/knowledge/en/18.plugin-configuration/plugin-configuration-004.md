# Shared Plugin Configuration vs. Execution-Specific Configuration in Maven

## 1. One Plugin, Multiple Ways to Execute

A Maven plugin is a tool responsible for tasks during the build process: compiling code, processing resources, running tests, packaging JARs, generating documentation, or publishing artifacts. Each plugin can provide multiple **goals**; each time Maven places one or more goals into an execution point in the build, it is described by an **execution**.

There are two common places to put parameters for a build plugin in `pom.xml`:

1. **Shared plugin-level configuration**: the `<configuration>` section directly under `<plugin>`. These parameters usually serve as shared defaults across invocations of that plugin's goals.
2. **Execution-specific configuration**: the `<configuration>` section inside `<executions><execution>`. These parameters apply to the corresponding execution and can supplement or override the shared parameters.

For a plugin with multiple executions, configuration can be summarized briefly:

> **Put what is the same for every run at the plugin level; put what differs for a single run inside that execution.**

For example, a project produces two JARs at the `package` phase: the regular JAR and a JAR with classifier `audit`. Both need shared build metadata, but the audit JAR's entry point (`Main-Class`) will differ. There is no need to repeat the entire configuration in both executions.

```text
pom.xml
  |
  +-- build/plugins/plugin: maven-jar-plugin
        |
        +-- configuration (SHARED)
        |     archive/manifest/Main-Class = dev.learn.App
        |     archive/manifestEntries/Built-For = Learning
        |
        +-- default-jar (built-in execution of packaging=jar)
        |     uses shared configuration
        |     => plugin-execution-demo-1.0.0-SNAPSHOT.jar
        |
        +-- audit-jar (execution declared by the POM)
              phase = package
              goal = jar
              configuration (SPECIFIC)
                classifier = audit
                archive/manifest/Main-Class = dev.learn.AuditApp
                archive/manifestEntries/Build-Variant = audit
              => plugin-execution-demo-1.0.0-SNAPSHOT-audit.jar
```

The diagram shows **how configuration is applied and supplemented**, not that every plugin creates two artifacts by default. To get a second JAR, the hands-on exercise declares a new execution for the JAR Plugin and an explicit classifier.

By the end of this lesson, you must be able to distinguish **plugin**, **goal**, **execution**, **phase**, **configuration**, **`pluginManagement`**, and **running goals from the CLI**, as well as find why a parameter takes effect in one execution but not another.

## 2. Reading the XML Structure in `pom.xml` Correctly

Minimal configuration template:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>

            <!-- Shared configuration for applicable runs -->
            <configuration>
                <archive>
                    <manifest>
                        <mainClass>dev.learn.App</mainClass>
                    </manifest>
                </archive>
            </configuration>

            <executions>
                <execution>
                    <id>audit-jar</id>
                    <phase>package</phase>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                    <configuration>
                        <classifier>audit</classifier>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

**This is only a `<build>` snippet**, not a complete POM file. Place it at the same level as project elements like `<dependencies>` under `<project>`.

Meaning of the tags:

| Tag | Location | Role |
| --- | --- | --- |
| `<plugin>` | `build/plugins` | Selects a plugin by `groupId`, `artifactId`, and `version` |
| Direct plugin `<configuration>` | `plugin/configuration` | Shared parameters for corresponding invocations/goals |
| `<executions>` | `plugin/executions` | List of defined executions |
| `<execution>` | `executions/execution` | One goal-run schedule/mode with its own ID and configuration |
| `<id>` | `execution/id` | Identifies the execution; important for merging and debugging |
| `<phase>` | `execution/phase` | Lifecycle phase bound to the execution |
| `<goals>` | `execution/goals` | Goal or group of goals run in the execution |
| `<configuration>` inside execution | `execution/configuration` | Configuration applied specifically to that execution |
| Plugin `<version>` | `plugin/version` | Selects the version of the plugin's code, **distinct** from application dependency versions |

Note that the tag name `configuration` is the same, yet **its placement changes its scope**. If a tag is misplaced under `<execution>` or outside `<plugin>`, Maven will not interpret it the same way as in the proper structure.

## 3. Plugin-Level Configuration: Shared Values

For a plugin, placing `<configuration>` directly under `<plugin>` allows all applicable invocations of that plugin to receive the same default parameters.

Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>dev.learn.App</mainClass>
            </manifest>
            <manifestEntries>
                <Built-For>Learning</Built-For>
            </manifestEntries>
        </archive>
    </configuration>
</plugin>
```

The attributes under `archive` are valid parameters of the `jar:jar` goal via Maven Archiver. Specifically:

- `mainClass` is the value used to create the `Main-Class` manifest entry; it lets `java -jar` determine the class with the `main` method.
- `Built-For` is a custom manifest entry set by the project to demonstrate sharing metadata.
- Both are used by the `jar:jar` goal unless overridden by execution-specific configuration.

**Not every goal shares the same parameter set.** A Maven plugin can contain multiple goals, and an element in `<configuration>` only takes effect if the running goal has a corresponding parameter. Do not assume shared configuration applies mechanically to every goal regardless of goal type and parameter validity.

Common values to consider putting at plugin-level:

- Encoding or paths shared across related executions.
- Identical output-handling rules, provided the plugin supports them.
- Build stability parameters that every execution must use.
- A shared structural configuration section, overriding only the differing parts in specific executions.

However, if two executions truly require completely different configurations, separating each configuration into its respective execution avoids misunderstandings from XML merging behavior.

## 4. Execution-Level Configuration: Applying to a Single Execution

An execution can bind a goal to a specific phase, use an ID for identification, and supply configuration specific to that run.

```xml
<executions>
    <execution>
        <id>audit-jar</id>
        <phase>package</phase>
        <goals>
            <goal>jar</goal>
        </goals>
        <configuration>
            <classifier>audit</classifier>
            <archive>
                <manifest>
                    <mainClass>dev.learn.AuditApp</mainClass>
                </manifest>
                <manifestEntries>
                    <Build-Variant>audit</Build-Variant>
                </manifestEntries>
            </archive>
        </configuration>
    </execution>
</executions>
```

**This is an `<executions>` snippet inside an already declared JAR plugin**, not a complete POM. This section will be integrated into the full example in Section 8.

Reading each part:

1. `id=audit-jar`: assigns a recognizable name; this is neither the JAR filename nor the classifier.
2. `phase=package`: when the lifecycle reaches `package`, this execution is scheduled to run.
3. `goals/goal=jar`: selects the `jar:jar` goal.
4. `classifier=audit`: produces an additional classified artifact instead of trying to replace the main JAR.
5. `mainClass=dev.learn.AuditApp`: changes **only the entry point value** for the audit execution.
6. `Build-Variant=audit`: adds metadata specific to the audit JAR.

Plugin-level configuration still applies for parameters not overridden by the execution according to merge structure. For example, the audit JAR can retain `Built-For: Learning` while adding `Build-Variant: audit`.

**Warning:** if you only put `<configuration>` under `<execution>` with no way for the execution to be invoked, that configuration may **never be used**. You need to understand phases/goals or direct invocation by execution ID.

## 5. Relationship Between Phase, Goal, and Execution

Maven builds a project through lifecycle phases (for example):

```text
validate -> compile -> test -> package -> verify -> install -> deploy
```

The sequence above lists only the major phases; the default lifecycle has many intermediate phases. When running `mvn package`, Maven evaluates goals bound to phases from the start of the lifecycle through `package`, including default packaging executions and configured additional executions.

- **Goal:** a specific plugin task, e.g., `jar:jar`, `compiler:compile`.
- **Execution:** an invocation of a goal or group of goals within a specific configuration context; can be bound to a phase.
- **Phase:** a point in the lifecycle where Maven executes bound goals.
- **Plugin:** a collection of one or more goals.

One plugin can run multiple times:

```text
maven-jar-plugin
  ├── default-jar : jar:jar @ package  -> main JAR
  └── audit-jar   : jar:jar @ package  -> audit classifier JAR
```

The same goal, yet **two executions and two different configuration outcomes**. When outputs have different classifiers, Maven can attach the additional artifact to the project.

Not every execution is forced to declare `<phase>`: some goals have a default phase defined in the plugin descriptor. If there is no explicit phase and the goal has no default phase, the execution may not run in the lifecycle. For clarity in this lesson, the audit execution explicitly specifies `<phase>package</phase>`.

### 5.1. Ordering of multiple executions

When multiple executions are bound to the same phase, they execute in the order Maven constructs its execution plan; the order usually depends on default mappings, plugin/execution declaration order, and POM inheritance. Avoid relying on accidental ordering if two goals write to the same file or depend on each other's output.

In this example, the main JAR is created by the default lifecycle mapping for `jar` packaging, while the `audit-jar` execution is added to the `package` phase. Each run generates a different artifact filename, so they do not overwrite the same file.

## 6. How Are Configurations Merged?

Do not think of execution-level `<configuration>` as "completely replacing every tag" from plugin-level. Maven generally **merges XML elements by tag name and position**. Specific values in the narrower scope can win on matching nodes, while non-conflicting nodes are preserved.

Conceptual example with JAR Plugin:

**Plugin level**:

```xml
<configuration>
    <archive>
        <manifest>
            <mainClass>dev.learn.App</mainClass>
        </manifest>
        <manifestEntries>
            <Built-For>Learning</Built-For>
        </manifestEntries>
    </archive>
</configuration>
```

**Audit execution level**:

```xml
<configuration>
    <classifier>audit</classifier>
    <archive>
        <manifest>
            <mainClass>dev.learn.AuditApp</mainClass>
        </manifest>
        <manifestEntries>
            <Build-Variant>audit</Build-Variant>
        </manifestEntries>
    </archive>
</configuration>
```

Expected effective configuration for the audit execution, written as an **illustrative model**:

```xml
<configuration>
    <classifier>audit</classifier>
    <archive>
        <manifest>
            <mainClass>dev.learn.AuditApp</mainClass>
        </manifest>
        <manifestEntries>
            <Built-For>Learning</Built-For>
            <Build-Variant>audit</Build-Variant>
        </manifestEntries>
    </archive>
</configuration>
```

This is not XML to copy separately into the POM; it illustrates the effect of configuration merging. The `mainClass` node is overridden for the audit execution, while `Built-For` is still retained and `Build-Variant` is added.

**Watch out with lists and complex structures:** how Maven merges collections, repeated elements, and inherited configurations can differ from the intuition that "everything gets added together." In advanced cases, the Maven model provides merge attributes such as `combine.self="override"` or `combine.children="append"` in appropriate contexts. Do not use them as a default fix-all: first understand the exact XML Maven produces for the execution and how the plugin goal interprets it.

**The standard way to verify** is to inspect `mvn help:effective-pom` and, more importantly, **inspect the goal's output** (here, the two JAR files and their manifests). The effective POM describes the combined model, though some parameters or properties are only evaluated by the plugin when the goal runs.

## 7. Precedence Rules and Limitations to Remember

There are often multiple layers:

```text
Parent POM / pluginManagement / profiles (if any)
                 |
           Effective POM
                 |
        build/plugins/plugin
                 |
        shared configuration
                 |
         specific execution
                 |
      executed plugin goal parameters
```

When constructing configuration for a goal, understand:

- Plugin-level configuration provides shared values for applicable invocations.
- An execution's configuration can add to or override corresponding nodes of the shared configuration.
- Configuration inherited from a parent or profile can participate in merging, with precedence rules governed by the Maven model.
- Default parameters of the plugin goal itself are used if no matching configuration applies.
- `-Dkey=value` only takes effect when Maven/the plugin supports that property; there is no universal rule that every `-D` overrides hardcoded XML configuration.

**There is no single rule that "execution always wins everything"** in all situations. An execution cannot arbitrarily change project identity, cannot add project dependencies via an unnamed property, and cannot use parameters that do not exist in the running goal.

To look up actual parameter names, check goal documentation or use the Maven Help Plugin:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-jar-plugin -Dgoal=jar -Ddetail
```

Goal documentation shows description, data type, default value, and **User Property** if any. XML parameter names do not always match CLI property names.

## 8. Complete Runnable Example: Creating Two JARs with One Plugin

To see directly how shared and specific configurations differ, we create a project using **Java 17**, a compatible Maven 3.9.x, and JUnit Jupiter 5.

### 8.1. Directory structure

```text
plugin-execution-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/learn/
    │       ├── App.java
    │       ├── AuditApp.java
    │       └── ManifestInspector.java
    └── test/
        └── java/dev/learn/
            └── EntryPointTest.java
```

In this lesson, both JARs contain the main classes from the same source tree. **The difference lies in the manifest (`Main-Class` and metadata) and classifier**, not each JAR having its own separate source code.

### 8.2. Complete POM

Create `plugin-execution-demo/pom.xml` with the following content:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learn</groupId>
    <artifactId>plugin-execution-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <!-- Same plugin, two ways of packaging -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>

                <!-- Shared for both main JAR and audit JAR -->
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.learn.App</mainClass>
                        </manifest>
                        <manifestEntries>
                            <Built-For>Learning</Built-For>
                        </manifestEntries>
                    </archive>
                </configuration>

                <executions>
                    <execution>
                        <id>audit-jar</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar</goal>
                        </goals>

                        <!-- Applied only to audit-jar -->
                        <configuration>
                            <classifier>audit</classifier>
                            <archive>
                                <manifest>
                                    <mainClass>dev.learn.AuditApp</mainClass>
                                </manifest>
                                <manifestEntries>
                                    <Build-Variant>audit</Build-Variant>
                                </manifestEntries>
                            </archive>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a **standalone** POM; no separate parent POM is needed and no plugins are assumed from another lesson. Maven needs access to an appropriate repository to download plugins and JUnit on the first build if not already cached in the local repository.

Analyzing key locations:

- `maven-compiler-plugin` has a pinned version; `maven.compiler.release=17` selects the Java release for compilation.
- `maven-surefire-plugin` runs JUnit Jupiter tests per POM and lifecycle configuration.
- `maven-jar-plugin` is declared with a specific version.
- **Shared JAR Plugin configuration** sets `Main-Class=dev.learn.App` and `Built-For=Learning`.
- **Audit execution** sets `classifier=audit` and changes `Main-Class=dev.learn.AuditApp`; the shared `Built-For` manifest entry is still used.
- With `<packaging>jar</packaging>`, Maven already has a default execution to create the main JAR. The `audit-jar` execution **adds** an extra run of the `jar:jar` goal, rather than replacing the default execution.

### 8.3. Java code for the main JAR

Create `src/main/java/dev/learn/App.java`:

```java
package dev.learn;

public final class App {
    private App() {
    }

    public static String message() {
        return "APP: main";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Create `src/main/java/dev/learn/AuditApp.java`:

```java
package dev.learn;

public final class AuditApp {
    private AuditApp() {
    }

    public static String message() {
        return "APP: audit";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Both classes have valid `public static void main(String[] args)` methods. Maven JAR Plugin picks one of them as the entry point based on each JAR's manifest, **not based on which class appears first in the source directory**.

### 8.4. Java code reading the manifest to verify plugin parameters

Create `src/main/java/dev/learn/ManifestInspector.java`:

```java
package dev.learn;

import java.io.IOException;
import java.util.jar.Attributes;
import java.util.jar.JarFile;
import java.util.jar.Manifest;

public final class ManifestInspector {
    private ManifestInspector() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Exactly one JAR path is required");
        }

        try (JarFile jar = new JarFile(args[0])) {
            Manifest manifest = jar.getManifest();
            if (manifest == null) {
                throw new IllegalStateException("JAR has no manifest");
            }

            Attributes main = manifest.getMainAttributes();
            String variant = main.getValue("Build-Variant");

            System.out.println("Main-Class="
                    + main.getValue(Attributes.Name.MAIN_CLASS));
            System.out.println("Built-For="
                    + main.getValue("Built-For"));
            System.out.println("Build-Variant="
                    + (variant == null ? "(none)" : variant));
        }
    }
}
```

This is standalone Java 17 code using only the JDK, with no external libraries. `JarFile` directly reads metadata inside the JAR file, showing the **actual output** of the execution rather than merely guessing from the POM.

### 8.5. Unit test using JUnit 5

Create `src/test/java/dev/learn/EntryPointTest.java`:

```java
package dev.learn;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class EntryPointTest {
    @Test
    void mainEntryPointMessage() {
        assertEquals("APP: main", App.message());
    }

    @Test
    void auditEntryPointMessage() {
        assertEquals("APP: audit", AuditApp.message());
    }
}
```

The two tests check the actual methods of the two entry points. They do not depend on network, time, or JAR files, helping separate **correct Java code** from **correct plugin packaging configuration**.

### 8.6. Building once and observing two artifacts

From the `plugin-execution-demo` directory, using Maven 3.9.x (or a compatible version) and JDK 17+:

```bash
mvn -version
mvn clean package
```

If plugins/dependencies resolve and the source code is valid, Maven compiles, passes **2 tests**, and produces two JARs:

```text
target/plugin-execution-demo-1.0.0-SNAPSHOT.jar
target/plugin-execution-demo-1.0.0-SNAPSHOT-audit.jar
```

**Why are there two files?** The default lifecycle mapping of `jar` packaging creates the main JAR, and the `audit-jar` execution has goal `jar:jar` at phase `package` with classifier `audit`, producing an additional attached artifact.

Maven will report `BUILD SUCCESS` once packaging finishes. Filenames follow `artifactId`, `version`, and `classifier` applied by the JAR Plugin in the lesson's default configuration. Changing `finalName`, `outputDirectory`, or plugin settings can alter filenames/paths.

### 8.7. Verifying runtime behavior

Run the main JAR:

```bash
java -jar target/plugin-execution-demo-1.0.0-SNAPSHOT.jar
```

**Exact stdout**:

```text
APP: main
```

Run the audit JAR:

```bash
java -jar target/plugin-execution-demo-1.0.0-SNAPSHOT-audit.jar
```

**Exact stdout**:

```text
APP: audit
```

No dependencies outside the JDK are needed at runtime here, because both entry points use only standard Java APIs. If a real application has extra libraries, configuring `Main-Class` alone does not create a fat JAR or supply a runtime classpath for those libraries.

### 8.8. Verifying shared and specific values in the manifest

No need to extract manually: from the built project directory, run the manifest inspector class:

```bash
java -cp target/classes dev.learn.ManifestInspector target/plugin-execution-demo-1.0.0-SNAPSHOT.jar
```

**Expected output**:

```text
Main-Class=dev.learn.App
Built-For=Learning
Build-Variant=(none)
```

For the audit artifact:

```bash
java -cp target/classes dev.learn.ManifestInspector target/plugin-execution-demo-1.0.0-SNAPSHOT-audit.jar
```

**Expected output**:

```text
Main-Class=dev.learn.AuditApp
Built-For=Learning
Build-Variant=audit
```

This verifies **three distinct observations**:

1. The plugin-level parameter `Built-For=Learning` is present in **both JARs**.
2. The `mainClass` parameter is **overridden only in the audit execution**.
3. The execution-specific parameter `Build-Variant=audit` appears only in the audit JAR, while the main JAR lacks that entry.

You can also run:

```bash
jar tf target/plugin-execution-demo-1.0.0-SNAPSHOT.jar
jar tf target/plugin-execution-demo-1.0.0-SNAPSHOT-audit.jar
```

Both JARs in the example typically contain `dev/learn/App.class`, `dev/learn/AuditApp.class`, and `dev/learn/ManifestInspector.class`, because we **did not configure class filtering** for the audit execution. Classifiers/manifests do not automatically split source classes into two separate sets.

### 8.9. On Windows PowerShell

No special Unix shell features are required:

```powershell
mvn -version
mvn clean package
java -jar target/plugin-execution-demo-1.0.0-SNAPSHOT.jar
java -jar target/plugin-execution-demo-1.0.0-SNAPSHOT-audit.jar
java -cp target/classes dev.learn.ManifestInspector target/plugin-execution-demo-1.0.0-SNAPSHOT-audit.jar
```

If the project provides a Maven Wrapper, replace `mvn` with `./mvnw` on Linux/macOS or `mvnw.cmd` on Windows. The sample project does not bundle a wrapper, so learners are not required to run wrapper commands.

## 9. Default Executions: `default-jar`, `default-compile`, and `default-cli`

Some executions are not explicitly written in the POM but exist due to packaging's **default lifecycle mapping**.

For example, with `<packaging>jar</packaging>`:

- Compiler Plugin has default executions bound to `compile`/`test-compile` by the lifecycle.
- Surefire Plugin is typically invoked in the `test` phase.
- Jar Plugin is bound at `package` with an execution ID of the form **`default-jar`**.
- When a user invokes a goal directly from the CLI, Maven typically uses execution ID **`default-cli`** for that invocation.

If you want to configure **only the default JAR** without altering every `jar:jar` invocation, you can target the `default-jar` ID.

Example **illustrative snippet—do not combine with the practice POM unless you understand the intent**:

```xml
<executions>
    <execution>
        <id>default-jar</id>
        <configuration>
            <archive>
                <manifest>
                    <mainClass>dev.learn.App</mainClass>
                </manifest>
            </archive>
        </configuration>
    </execution>
</executions>
```

An execution with ID `default-jar` lets you customize the corresponding default execution; it does not create a completely separate `jar:jar` execution like `audit-jar` in the example. **Do not add `<goals><goal>jar</goal></goals>` redundantly to the default ID just to produce the main JAR**, unless you understand how it merges with the existing lifecycle.

### Direct goal invocation vs. running a lifecycle

Compare:

```bash
mvn clean package
mvn jar:jar
```

- `mvn clean package` runs the lifecycle through `package`, including compile/test and default plus additional executions.
- `mvn jar:jar` invokes a plugin goal directly; **it does not guarantee compiling/testing source code within that same command**. If `target/classes` does not exist, the output can be empty or unexpected.

A direct invocation does not automatically select `audit-jar` simply because that ID exists. Maven 3.3.1+ has syntax to select a declared execution by ID:

```bash
mvn jar:jar@audit-jar
```

This command only makes sense when the `audit-jar` execution is already declared in the POM and the appropriate plugin inputs exist. Do not use it as a replacement for `mvn clean package` in normal build workflows.

To give CLI invocations a dedicated configuration, you can declare an execution with ID `default-cli`; that is an advanced case when the same goal needs different configurations between lifecycle builds and manual CLI runs. For common needs, placing shared values at plugin-level and differing values at execution-level is easier to maintain.

## 10. How Does Plugin-Level Differ from `pluginManagement`?

These two locations are also easy to confuse:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.learn.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

This is a **POM snippet for plugin management**, not a complete POM. It can define managed versions/configurations/executions for related plugins to use when activated or bound in the lifecycle.

Distinguish them clearly:

| Declaration Location | Typical Effect |
| --- | --- |
| `build/plugins/plugin` | Declares a plugin used in the build; can declare executions/goal bindings |
| `build/plugins/plugin/configuration` | Shared configuration for the plugin being used |
| `build/plugins/plugin/executions/execution/configuration` | Configuration for that exact execution |
| `build/pluginManagement/plugins/plugin` | Supplies managed version/configuration/executions; by itself **not a command forcing Maven to run a new goal** |
| `reporting/plugins/plugin` | Configures reporting plugins for site/reporting rather than normal build executions |

Merely adding a plugin to `pluginManagement` **does not create an extra execution on its own**. However, a plugin already used by default lifecycle mapping, or appropriately declared in `build/plugins`, can receive the managed configuration/version from `pluginManagement`.

In child POMs inheriting from a parent, `pluginManagement` is usually the right place to pin plugin versions and shared standard settings, while child modules enable plugins or add needed executions.

## 11. Inheritance from Parent and Profiles: Execution ID Matters

Maven has an **inheritance and merge** mechanism for plugin configuration:

- Plugins configured in a parent can be inherited by child POMs per Maven rules.
- Executions of the same plugin with **different IDs** normally coexist after merging and may all run.
- Executions with the **same ID** in parent and child are merged/overridden per the inheritance model; the child can customize inherited parts.
- `<inherited>false</inherited>` where supported by Maven can control whether a plugin/execution is passed down to child POMs.

Example of **two separate snippets**, not two parts of the same POM:

Parent POM defines:

```xml
<execution>
    <id>generate-report</id>
    <phase>verify</phase>
    <goals>
        <goal>some-goal</goal>
    </goals>
</execution>
```

The child POM defines the same plugin with an execution having ID `generate-report` but changes `<configuration>`. When the model is merged, they do not necessarily become two independent runs; Maven relies on the ID to identify the matching execution.

**`some-goal` above is a hypothetical goal name to explain the structure**, not a real goal of the JAR Plugin or a runnable example. Do not copy this snippet directly into the practice POM.

Do not give the same ID to two executions **within the same plugin and same POM**. Use meaningful IDs: `generate-api`, `run-unit-tests`, `create-audit-jar` instead of `first`, `second`; this makes build logs easier to read and helps locate the effective execution.

Profiles in a POM can add or adjust plugin configurations/executions when active. Therefore, if local and CI builds differ, check **which profiles are actually active**, rather than only reading `build/plugins` in the base POM.

## 12. Can Configuration Be Placed on Any Plugin Goal?

**Not arbitrarily.** Maven maps elements inside `<configuration>` to parameters supported by the plugin goal. If a goal does not have an `outputDirectory` or `archive` parameter as you assumed, placing an XML tag with that name does not guarantee the goal will follow it.

To find reliable information:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-jar-plugin -Dgoal=jar -Ddetail
mvn help:effective-pom
mvn help:active-profiles
```

Explanation:

- `help:describe`: looks up the goal, its parameters, default values, and supported user property names.
- `help:effective-pom`: inspects configuration after Maven merges parents and profiles.
- `help:active-profiles`: confirms which profiles participate in the model.

When you need to see which execution was invoked and final parameters:

```bash
mvn -X clean package
```

The debug log can display plugin execution IDs, parameters, and artifact creation traces. However, `-X` logs are very verbose and may contain internal paths or sensitive environment details. Do not share raw logs publicly without reviewing them.

**Do not edit the POM file blindly based on a snippet in the log** when the outcome is explained by a default lifecycle execution or an active profile/parent.

## 13. Why Doesn't Execution-Level Configuration Affect CLI Invocations?

Common mistake:

1. A learner puts an important parameter **only** inside `execution id=report`.
2. Then runs `mvn plugin:goal` from the terminal.
3. The result does not use the values from `report`, because direct invocation usually does not pick that execution.

In Maven, **a direct goal invocation** is not by default equivalent to **a lifecycle-bound execution**. If you need to run using the configuration of a named execution, use the `plugin:goal@execution-id` syntax in supporting Maven versions; if values are needed for both CLI and lifecycle, consider moving them to plugin-level.

Example:

```bash
mvn jar:jar@audit-jar
```

Only test this after compiled classes exist, and note that running `jar:jar` alone does not run tests. The lesson recommends `mvn clean package` to produce both JARs consistently.

Some plugins also provide user properties via `-D`, though **property names do not necessarily equal XML parameter names**. If a POM hardcodes an XML value, passing `-DsomeName=...` is not guaranteed to override it. Check the plugin goal documentation and verify the actual output.

## 14. Common Errors and How to Diagnose Them

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Shared parameter appears only in the main JAR | Execution overrode an entire XML block or merge did not match expectations | Inspect effective XML and each JAR's manifest; avoid uncontrolled config copying |
| Execution-specific parameter applies to all executions | Misplaced `<configuration>` at plugin-level | Move specific parameters into `execution/configuration` |
| Goal does not run on `mvn verify` | Execution lacks valid phase/goal or plugin is not enabled | Check `<phase>`, `<goals>`, goal default phase, and build log |
| `mvn package` builds only one JAR | Missing `audit-jar` execution or misconfigured classifier/execution | Check execution ID, `package` phase, `jar` goal, and classifier |
| `You have to use a classifier ...` when building second JAR | Invoked `jar:jar` a second time without a classifier | Set `<classifier>audit</classifier>` on the additional execution |
| JAR has no `Main-Class` | Missing manifest configuration or inactive for that execution | Check POM, actual manifest, and JAR Plugin goal |
| Audit JAR runs yet prints `APP: main` | Audit execution did not override `mainClass` or ran wrong JAR | Check filename, `Main-Class`, and execution ID |
| Main JAR has `Build-Variant=audit` | Audit metadata placed mistakenly at plugin-level | Move audit-only metadata down to the execution |
| Running `mvn jar:jar` ignores audit config | CLI invocation uses default `default-cli` execution | Run the lifecycle, or select `@audit-jar` when appropriate |
| Config in `pluginManagement` does not create extra artifact | Plugin management does not add new executions to the build | Declare plugin/execution in `build/plugins` properly |
| Configuration differs between local and CI | Different profiles, parent POM, or user properties | Inspect `help:effective-pom` and `help:active-profiles` |
| Project compiles yet `java -jar` reports missing library | Main JAR does not automatically bundle dependencies | Build runtime classpath or dedicated packaging; do not confuse with execution error |
| Two executions write the same output file | Missing classifier or unintentionally shared `outputDirectory` | Design safe artifact/output names to avoid overwrites |
| Parent changed and child runs an extra goal | Inherited/merged executions with different IDs | Check IDs, `inherited`, and execution plan |
| `-D` option has no effect | Plugin goal lacks property support or XML hardcodes value | Check goal User Property and verify output |

**Evidence-based diagnosis:** confirm Maven/JDK versions, effective POM, execution IDs in the log, and actual artifacts. Maven printing `BUILD SUCCESS` alone does not prove both artifacts have the right manifests unless you inspect the output.

## 15. Design Rules for Maintainability

A development team can follow these rules:

1. **Pin plugin versions** in the POM or parent/`pluginManagement` to reduce unexpected changes.
2. Put truly shared values at **plugin-level**.
3. Put parameters meant for a single run at **execution-level**, with a clear `id`.
4. Specify `phase` and `goals` explicitly when binding is not obvious.
5. Do not recreate an execution already provided by the default lifecycle if you only need to configure it; use the appropriate default ID when per-execution customization is needed.
6. If an execution creates an **additional artifact**, use a classifier or valid publishing method so it does not overwrite the main artifact.
7. If configuration spans multiple complex XML layers, confirm merge behavior via output or plugin logs; do not assume every list appends.
8. Separate **application dependencies** from **build plugin dependencies/configuration**.
9. When configuration varies by environment, prefer a reproducible POM and intentional profiles/properties.
10. Write tests or verification steps for the final artifact if manifest, classifier, or archive contents matter to downstream consumers.

For release pipelines, do not skip tests and force builds just to see two JAR files. Packaging results must be verified against the right sources, plugin versions, and runtime conditions.

## 16. Practical and Self-Check Exercises

1. In the `maven-jar-plugin` example, pinpoint exactly what is **plugin-level configuration** and what is **execution-level configuration**. Which part contains `Built-For`? Which part contains `classifier`?
2. Run `mvn clean package`. Explain why Maven creates both the main JAR and the audit JAR; where does the classifier name come from?
3. Use `ManifestInspector` to inspect both JARs. Why do both have `Built-For=Learning`, whereas only the audit JAR has `Build-Variant=audit`?
4. Run the two `java -jar ...` commands. Why is stdout `APP: main` on the first run and `APP: audit` on the second despite sharing the same source tree?
5. Try changing the shared `Main-Class` to `dev.learn.AuditApp` and observe the main JAR. Does the audit JAR still keep its own entry point?
6. Temporarily remove `<classifier>audit</classifier>` from the audit execution **on a test branch**, run `mvn clean package`, and explain the error if the plugin tries to create two main artifacts. Restore the POM after the experiment.
7. Compare `mvn clean package` with `mvn jar:jar`. Why does the latter not guarantee compilation or tests?
8. Find the default execution ID when Maven runs the JAR Plugin with `jar` packaging. If you want to change configuration only for the default execution, which ID would you use?
9. A parent POM has execution ID `generate-report` and a child also declares an execution with the same ID. Which tool do you use to inspect merge/override?
10. If a plugin has two executions with different IDs both bound to `verify`, can Maven execute both? Why?
11. Distinguish `build/plugins` from `build/pluginManagement`. Why does declaring a plugin only in `pluginManagement` usually not create a new execution by itself?
12. If a parameter placed in plugin XML has no effect, what command do you run to look up **goal parameters** and **User Property**?
13. Pick another plugin (Resources/Compiler/Surefire) and describe a scenario with two executions needing different configurations. Specify shared values and specific values, without inventing parameter names absent from the goal docs.
14. What syntax lets a direct CLI command use specifically the execution with ID `audit-jar` instead of `default-cli`?
15. Explain why creating a classifier JAR does not automatically create a fat JAR, and when runtime dependencies need separate management.

## 17. Summary

**Plugin-level `<configuration>`** holds shared values, while **execution-level `<configuration>`** tailors a single goal invocation. Maven combines configurations according to the model and goal parameters, so overlapping values can be overridden while non-conflicting settings continue to apply.

Three things to distinguish when reading `pom.xml`:

- **Which goal runs?** Determined in `<goals>` or the default lifecycle mapping.
- **When and under what ID does it run?** Determined by `<phase>` and `<id>`, including default IDs like `default-jar`.
- **Which configuration is used?** Combined from plugin-level, execution-level, parent/profile/`pluginManagement`, and effective plugin goal parameters.

In the Java 17 example, the two JARs share `Built-For` while differing in `Main-Class` and audit metadata. The build output, stdout, and manifests provide direct evidence for understanding this mechanism.

## 18. Official Documentation

- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Guide to Configuring Default Mojo Executions](https://maven.apache.org/guides/mini/guide-default-execution-ids.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven JAR Plugin — Additional Attached JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/attached-jar.html)
- [Maven JAR Plugin — Manifest Customization](https://maven.apache.org/plugins/maven-jar-plugin/examples/manifest-customization.html)
- [Maven JAR Plugin — jar:jar goal](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Help Plugin](https://maven.apache.org/plugins/maven-help-plugin/plugin-info.html)
