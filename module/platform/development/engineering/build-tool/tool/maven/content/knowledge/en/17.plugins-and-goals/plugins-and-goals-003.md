# Declaring Maven Plugins with groupId, artifactId, and version

## 1. What Is a Plugin and Why Must All Three Coordinates Be Declared?

Maven does not natively know how to perform every build task. Maven orchestrates **lifecycle phases** such as `compile`, `test`, and `package`; **plugins** provide **goals** to carry out concrete actions, such as compiling Java, running JUnit, creating a JAR, generating reports, or running an auxiliary tool.

Each Maven plugin is an artifact identified by a set of coordinates:

~~~text
groupId:artifactId:version
~~~

Example:

~~~text
org.apache.maven.plugins:maven-compiler-plugin:3.14.1
~~~

These coordinates state clearly **which plugin, from which publishing group, at which version**. When Maven downloads a plugin from a repository, it does not merely search for a word like "compiler"; Maven must resolve the plugin artifact along with the dependencies required to run that plugin.

Declaring all three fields in `pom.xml`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
</plugin>
~~~

This is a **plugin declaration**, not an application dependency declaration. Place it in `<build><plugins>` or manage it in `<build><pluginManagement><plugins>` depending on your purpose.

### Learning Objectives

After completing this lesson, you will be able to:

1. Correctly explain the roles of `groupId`, `artifactId`, and `version` in a Maven plugin.
2. Write a valid POM declaring plugins in `build/plugins`, distinguishing them from `dependencies` and `reporting/plugins`.
3. Understand when `groupId` may be omitted, why **`version` should not be omitted**, and the consequences of using uncontrolled plugin versions.
4. Distinguish **plugin**, **goal**, **phase**, **execution**, **configuration**, and **pluginManagement**.
5. Invoke goals by prefix or full coordinates, understanding why direct goal invocation differs from invoking a lifecycle phase.
6. Create a working **Maven 3.9.x + Java 17 + JUnit 5** project; declare Compiler, Surefire, JAR, and AntRun Plugins, and inspect logs, marker files, and stdout.
7. Read the effective POM, verify which plugins were selected, and troubleshoot `plugin not found`, wrong version, unresolved prefix, or misplaced XML errors.
8. Apply plugin version management rules in a parent POM so multiple modules build consistently.

The illustrative versions are pinned so the lesson has concrete inputs, **not claiming they are always the latest releases**. When upgrading plugins in a real project, check Maven/JDK requirements and release notes for the target version.

## 2. Explaining Each Component of Plugin Coordinates

### 2.1. groupId: Who Publishes the Plugin?

`groupId` identifies the project group or organization owning the artifact. For official Apache Maven plugins, you will commonly see:

~~~xml
<groupId>org.apache.maven.plugins</groupId>
~~~

Examples of artifacts in the same group:

~~~text
org.apache.maven.plugins:maven-compiler-plugin
org.apache.maven.plugins:maven-surefire-plugin
org.apache.maven.plugins:maven-jar-plugin
org.apache.maven.plugins:maven-resources-plugin
org.apache.maven.plugins:maven-dependency-plugin
~~~

Community or internal plugins can belong to a different groupId, such as `org.codehaus.mojo` or an organization-owned groupId. **Do not assume every Maven plugin carries the `org.apache.maven.plugins` groupId.**

A notable feature in Maven 3: if you declare a plugin in `build/plugins` or `reporting/plugins` and **omit `<groupId>`**, Maven defaults to `org.apache.maven.plugins`. For example:

~~~xml
<plugin>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
</plugin>
~~~

For the official Maven Compiler Plugin, the shorthand declaration above is interpreted as having `groupId=org.apache.maven.plugins`. However, to make reviews easier and avoid confusion with third-party plugins, this lesson **prefers declaring the full `groupId`**.

If a plugin actually belongs to `org.codehaus.mojo` or `com.example.build`, omitting `groupId` causes Maven to look in **the wrong default group**; the result can be a plugin resolution failure or selecting the wrong artifact if names collide.

### 2.2. artifactId: The Plugin Artifact Name

`artifactId` distinguishes a plugin within a group:

~~~xml
<artifactId>maven-compiler-plugin</artifactId>
~~~

Some common pairs:

| artifactId | Typical task |
| --- | --- |
| `maven-compiler-plugin` | Compiles main/test Java code |
| `maven-surefire-plugin` | Runs unit tests |
| `maven-jar-plugin` | Packages JARs |
| `maven-resources-plugin` | Copies/filters resources |
| `maven-clean-plugin` | Cleans build outputs via the clean lifecycle |
| `maven-dependency-plugin` | Analyzes/copies dependencies |
| `maven-help-plugin` | Displays plugin info and effective POM |
| `maven-antrun-plugin` | Runs Ant tasks when configured |

Note that the plugin's artifact name is **`maven-compiler-plugin`**, while on the CLI it is commonly called **`compiler`** for short. The name `compiler` is a **plugin prefix**, neither the artifactId nor the groupId.

The naming convention for many official plugins is `maven-<prefix>-plugin`. Third-party plugins commonly use `<prefix>-maven-plugin`, though not every name follows that pattern and the prefix can be configured by the plugin author. Therefore, you must know the exact **actual artifactId**, rather than concatenating strings from a goal name and treating it as a published artifact.

### 2.3. version: Which Plugin Version Executes

~~~xml
<version>3.14.1</version>
~~~

The plugin version affects **the plugin code, parameters, behavior, and Maven/JDK requirements**. A different plugin version can change compiler defaults, test execution methods, JAR packaging, or goal names.

Maven may attempt to resolve a version when `<version>` is omitted in certain cases (for example, via plugin management or repository metadata), but **you should not rely on automatic version selection** for reproducible builds. Per Apache Maven guidance, explicitly specify versions of plugins used; across multiple modules, manage versions in the parent's `pluginManagement`.

Do not confuse:

- `<project><version>1.0.0</version>`: version of the **application artifact**.
- `<dependency><version>5.11.4</version>`: version of an **application/test library**.
- `<plugin><version>3.14.1</version>`: version of a **Maven build tool**.

Changing the project version does not automatically change plugin versions; adding a dependency version does not control plugin versions either.

### 2.4. One Set of Coordinates Does Not Mean One Goal

~~~text
Plugin identity:  org.apache.maven.plugins:maven-compiler-plugin:3.14.1
Goal identity:    compiler:compile
Full CLI goal:    org.apache.maven.plugins:maven-compiler-plugin:3.14.1:compile
~~~

`groupId:artifactId:version` selects **the plugin release**; the goal name `compile` selects **a specific action inside the plugin**. One plugin can provide multiple goals, e.g., Compiler Plugin has `compile` and `testCompile`. You do not need a separate `<plugin>` declaration for each goal of the same plugin.

## 3. Exact Syntax in `pom.xml`

Minimal structure in a Maven project:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>plugin-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is a **structurally complete POM XML**, though without Java source code yet. A full runnable example with Java/JUnit is in Section 8.

A configuration path to remember:

~~~text
project
└── build
    └── plugins
        └── plugin
            ├── groupId
            ├── artifactId
            ├── version
            ├── configuration (optional)
            └── executions (optional)
~~~

If you only want to declare the plugin and let standard lifecycle bindings invoke its goals, the configuration can stop at the three coordinate fields. To change plugin parameters, add `<configuration>`. To bind a custom goal to a phase, use `<executions>`, `<execution>`, `<phase>`, and `<goals>`.

**Do not place a plugin in application `<dependencies>`** thinking Maven will execute the plugin. The `dependencies` block resolves the project's classpath; Maven build plugins are declared under `build/plugins` or managed via `build/pluginManagement`.

## 4. Build Plugins and Reporting Plugins Are Different

Maven has two commonly encountered plugin groups:

| Group | Primary location | Work |
| --- | --- | --- |
| Build plugin | `<build><plugins>` | Compiling, testing, packaging, checking, generating code, preparing artifacts |
| Reporting plugin | `<reporting><plugins>` | Generating reports for site/reporting in the corresponding workflow |

Build plugin example:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
        </plugin>
    </plugins>
</build>
~~~

Reporting plugin example, illustrating placement only (you must choose goals and versions actually matching your reporting workflow):

~~~xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-project-info-reports-plugin</artifactId>
            <version>3.7.0</version>
        </plugin>
    </plugins>
</reporting>
~~~

Some plugins can participate in both build and reporting depending on goals, but `reporting/plugins` does not replace `build/plugins`. To have the compiler participate in the default build lifecycle, configure **build** properly. This lesson focuses mainly on **build plugins**.

**Note:** the reporting example above illustrates only the **XML path**, not a fully configured site project; the runnable example in Section 8 does not use reporting.

## 5. How Do Plugins, Goals, and Lifecycle Phases Relate?

Maven defines phases, then binds **plugin goals** to phases. With `jar` packaging in Maven 3, common bindings are:

| Phase | Typical default-bound plugin goal |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `process-test-resources` | `resources:testResources` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |
| `install` | `install:install` |
| `deploy` | `deploy:deploy` |

**A phase is not a plugin, and a goal is not a phase.** With the command:

~~~bash
mvn package
~~~

Maven runs the phases of the default lifecycle **up through `package`**. For a `jar` project, this sequence typically includes processing resources, compiling, testing, and packaging the JAR.

Conversely:

~~~bash
mvn compiler:compile
~~~

directly invokes a **goal** of the Compiler Plugin. It is not synonymous with `mvn compile`: direct goal invocation does not automatically instruct Maven to run all preceding phases, even though some specific goals may define their own lifecycle forking behavior.

### 5.1. Why Simply Adding a Plugin May Not Trigger New Work

With `jar` packaging, `compiler:compile` and `jar:jar` **already have default lifecycle bindings**. Declaring them with explicit version/configuration controls the plugin Maven runs.

However, for a custom plugin, having only:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
</plugin>
~~~

**does not automatically make `antrun:run` run on every `mvn package`**. To make an Ant target run in the lifecycle, you must declare an execution binding the goal to a phase (see Section 7 and the full example).

### 5.2. Comparing Command-Line Invocation Syntax

~~~bash
mvn compile
mvn compiler:compile
mvn org.apache.maven.plugins:maven-compiler-plugin:3.14.1:compile
~~~

- `mvn compile`: invokes a lifecycle **phase**; Maven traverses preceding phases up to `compile`.
- `mvn compiler:compile`: invokes a plugin goal by **prefix**; Maven must resolve the prefix to a plugin and determine the version.
- `mvn org.apache.maven.plugins:maven-compiler-plugin:3.14.1:compile`: invokes a goal by **full plugin coordinates + goal**; explicitly specifies plugin and version for the invocation.

The full form is useful when prefixes are ambiguous, settings vary, or you need to test an exact plugin release. **Do not use direct goal invocations as a substitute for the full build pipeline** when you need assurance that resources, tests, and packaging have run.

## 6. Prefix Resolution and Its Relationship to groupId

### 6.1. A Prefix Is Not an artifactId

Users may be familiar with commands such as:

~~~bash
mvn compiler:compile
mvn surefire:test
mvn jar:jar
mvn help:effective-pom
~~~

The names `compiler`, `surefire`, `jar`, and `help` are **prefixes**, mapped by Maven to plugin artifactIds using plugin metadata and search groups. For example, `compiler` normally maps to `maven-compiler-plugin`.

In Maven 3, default plugin groups for prefix lookup include `org.apache.maven.plugins` and `org.codehaus.mojo`. You can add another group in `~/.m2/settings.xml` under `<pluginGroups>` when needing to invoke a third-party plugin by short prefix:

~~~xml
<pluginGroups>
    <pluginGroup>com.example.build</pluginGroup>
</pluginGroups>
~~~

**This is only a snippet to place inside `<settings>`**, not a complete `settings.xml`. The group `com.example.build` is an illustrative name, not a verified existing plugin group. If you have no plugins under that group, adding `pluginGroup` produces no artifacts or goals.

### 6.2. When a Prefix Cannot Be Found

A common error:

~~~text
No plugin found for prefix 'example' in the current project and in the plugin groups
~~~

Check:

1. Does the prefix match the actual plugin metadata?
2. Is the plugin declared in the POM or is the settings plugin group configured properly?
3. Does the repository contain the plugin artifact and metadata that Maven is authorized to download?
4. Are proxies, mirrors, or credentials blocking metadata resolution?
5. Can you run using **full coordinates** instead of the prefix to eliminate ambiguity?

For approved third-party plugins, prefer declaring full `groupId`, `artifactId`, and `version` in the POM. When direct invocation is needed, use full plugin coordinates and a goal published in plugin documentation. **Do not treat successful prefix resolution as proof of the right plugin version**; inspect logs and the effective POM.

### 6.3. Prefix Resolution Differs from Version Resolution

Two separate questions:

- Which **plugin artifact** does the `compiler` prefix correspond to?
- Which **version** of that plugin will run?

Declaring an explicit `<version>` answers the second question for plugins used via the POM; invoking the CLI with `groupId:artifactId:version:goal` answers both. `<pluginGroups>` helps locate the groupId when using a prefix; it is **not where versions are chosen for every plugin**.

## 7. Placing `configuration` and `executions` Properly

### 7.1. Plugin-Level Configuration

To make the Compiler Plugin target Java 17:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
~~~

`<release>17</release>` is a **parameter of the Compiler Plugin**, not a plugin coordinate field. Maven uses elements inside `configuration` to configure goals according to the plugin descriptor. Parameter names and types must match plugin documentation.

The configuration above does not **install JDK 17**. The JDK actually used by Maven must support `--release 17`. Verify with `mvn -version` and your terminal/IDE/CI JDK settings.

The same requirement can be placed in a POM property:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

In the full example in Section 8, this property is used to reduce repetition. Either approach can be used depending on project standards; avoid declaring conflicting values unnecessarily.

### 7.2. Execution Binding a Goal to a Phase

A valid execution typically looks like:

~~~xml
<execution>
    <id>write-marker</id>
    <phase>validate</phase>
    <goals>
        <goal>run</goal>
    </goals>
    <configuration>
        <target>
            <mkdir dir="${project.build.directory}"/>
            <echo file="${project.build.directory}/plugin-execution.marker">
                AntRun executed at validate
            </echo>
        </target>
    </configuration>
</execution>
~~~

This is a **child snippet for `maven-antrun-plugin`**; it must sit inside `<plugin><executions>` in a complete POM. Meaning:

- `id`: name identifying the execution in the effective POM and logs.
- `phase`: point in the lifecycle where Maven invokes the goal.
- `goals/goal`: the `run` goal provided by the AntRun Plugin.
- `configuration/target`: Ant tasks to execute.
- `mkdir`: ensures `target` exists in a clean build before `echo` writes the file.

At the `validate` phase, `antrun:run` executes and writes the marker file. **Maven does not create this marker automatically** without the execution; it serves only as an observable sign that the plugin goal ran.

### 7.3. Difference Between Plugin-Level and Execution-Level Configuration

~~~xml
<plugin>
    ...
    <configuration>
        <!-- Parameters applied at the plugin level -->
    </configuration>
    <executions>
        <execution>
            <id>custom-execution</id>
            <configuration>
                <!-- Parameters applied to this execution -->
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Maven has configuration merging mechanisms, allowing shared parameters at the plugin level and specialized parameters per execution. When parent/child POMs declare the same plugin and execution id, configurations can merge according to model rules. **Do not assume every execution receives the same parameters if overrides exist**; use `help:effective-pom` to verify.

## 8. Complete Hands-On Project: Java 17, JUnit 5, JAR, and AntRun Plugin

In this example, we **declare full groupId/artifactId/version** for the main plugins. Compiler, Surefire, and JAR use the standard lifecycle bindings of `jar` packaging. AntRun is an additional plugin with an explicit execution in the `validate` phase.

### 8.1. File Structure

~~~text
plugin-coordinates-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/vn/example/plugins/App.java
    └── test/
        └── java/vn/example/plugins/AppTest.java
~~~

Requirements: **Maven 3.9.x**, **JDK 17+**, repository able to download plugins/JUnit on the first run. If your company uses a proxy/mirror, use an authorized `settings.xml` instead of editing plugin URLs arbitrarily.

### 8.2. Complete `pom.xml`

File `plugin-coordinates-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>plugin-coordinates-demo</artifactId>
    <version>1.0.0</version>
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
                <version>3.5.4</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.plugins.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>write-plugin-marker</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}"/>
                                <echo file="${project.build.directory}/plugin-execution.marker"
                                      message="AntRun executed at validate"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Exact explanation of each plugin:**

| Plugin coordinates | Role in sample POM | How the goal is triggered |
| --- | --- | --- |
| `org.apache.maven.plugins:maven-compiler-plugin:3.14.1` | Compiles Java 17 | `jar` packaging binds `compiler:compile` and `compiler:testCompile` to lifecycle |
| `org.apache.maven.plugins:maven-surefire-plugin:3.5.4` | Executes JUnit unit tests | `jar` packaging binds `surefire:test` to the `test` phase |
| `org.apache.maven.plugins:maven-jar-plugin:3.4.2` | Packages JAR, adds Main-Class | `jar` packaging binds `jar:jar` to `package` |
| `org.apache.maven.plugins:maven-antrun-plugin:3.1.0` | Writes illustrative marker | **POM-declared execution** binds `antrun:run` to `validate` |

`maven-jar-plugin` receives `<archive><manifest><mainClass>` to add the `Main-Class` entry, allowing `java -jar` to work in an example without external runtime dependencies. **Main-Class is plugin configuration, not part of the three coordinate fields.**

**Why not declare JUnit as a plugin?** JUnit Jupiter is a test library in `dependencies` with `scope=test`. Surefire is a build plugin that uses JUnit to execute tests. The two artifacts belong to two different functional groups.

**Why does AntRun have `executions` while the other three plugins do not?** The other three plugins are already bound to the `jar` lifecycle by Maven. AntRun is not a default goal needed in every project; we add an explicit execution to demonstrate it.

### 8.3. Main Java: App.java

File `src/main/java/vn/example/plugins/App.java`:

~~~java
package vn.example.plugins;

public final class App {
    private App() {
    }

    public static String greeting(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        return "Hello, " + name.trim() + "!";
    }

    public static void main(String[] args) {
        System.out.println(greeting("Maven"));
    }
}
~~~

All APIs in `App.java` are built into JDK 17. No runtime dependency outside the JDK is needed. The `greeting` method trims whitespace from both ends of the name and rejects blank names.

**Exact** stdout when running the program:

~~~text
Hello, Maven!
~~~

This is the stdout of **`App.main`**, excluding Maven logs. The AntRun marker does not alter Java stdout.

### 8.4. JUnit Test: AppTest.java

File `src/test/java/vn/example/plugins/AppTest.java`:

~~~java
package vn.example.plugins;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void formatsGreeting() {
        assertEquals("Hello, Lan!", App.greeting(" Lan "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> App.greeting("   "));
    }
}
~~~

JUnit Jupiter is declared in `dependencies` with `scope=test`. Maven Surefire Plugin 3.5.4 executes these tests when the build reaches the `test` phase; with the exact POM and source code, expect **2 tests PASS, 0 failures, 0 errors**.

## 9. Running Each Phase to Identify Plugin Goals

### 9.1. Checking the Environment

From the `plugin-coordinates-demo` directory:

~~~bash
java -version
mvn -version
~~~

Maven must run on a JDK supporting Java 17. `mvn -version` shows the actual Maven and Java runtime; it does not verify whether plugins have been downloaded yet.

### 9.2. Trying Only up to validate

~~~bash
mvn clean validate
~~~

Once `clean` deletes old outputs, the default lifecycle runs up to `validate`, and the `write-plugin-marker` execution triggers AntRun's `run` goal. File created:

~~~text
target/plugin-execution.marker
~~~

Contents:

~~~text
AntRun executed at validate
~~~

In a **`clean validate`** build, `target/classes/vn/example/plugins/App.class` has not been created yet because the `compile` phase comes after `validate`. The application JAR has not been packaged either.

Look in the log for something similar to (display format may vary by Maven version):

~~~text
maven-antrun-plugin:3.1.0:run (write-plugin-marker)
~~~

That line is evidence that a goal **of the plugin declared with the exact coordinates** is being invoked in its corresponding execution.

### 9.3. Trying compile

~~~bash
mvn clean compile
~~~

Maven passes through `validate` (AntRun marker) and the phases up to `compile` (Compiler Plugin). Key files after a clean build:

~~~text
target/
├── plugin-execution.marker
└── classes/
    └── vn/example/plugins/App.class
~~~

You can run the compiled code directly without waiting for a JAR:

~~~bash
java -cp target/classes vn.example.plugins.App
~~~

Result:

~~~text
Hello, Maven!
~~~

**`mvn compile` does not automatically run `App.main`.** The stdout line appears only because you invoked the `java` command separately.

### 9.4. Trying package

~~~bash
mvn clean package
~~~

For a `jar` project, Maven runs through resources/compile/test and then calls the JAR Plugin. Check:

~~~text
target/
├── plugin-execution.marker
├── classes/vn/example/plugins/App.class
├── test-classes/vn/example/plugins/AppTest.class
├── surefire-reports/
└── plugin-coordinates-demo-1.0.0.jar
~~~

In the log, expect the following goals to be invoked in the corresponding lifecycle:

~~~text
antrun:run
compiler:compile
compiler:testCompile
surefire:test
jar:jar
~~~

These are **goal names**, not every log line. Maven also invokes the Resources Plugin, Clean Plugin, and other lifecycle goals not explicitly declared in the sample POM.

Use the JDK `jar` tool to inspect the manifest:

~~~bash
jar xf target/plugin-coordinates-demo-1.0.0.jar META-INF/MANIFEST.MF
~~~

After the command above, `META-INF/MANIFEST.MF` is extracted into the current directory. Open it in an editor; the manifest must contain the line:

~~~text
Main-Class: vn.example.plugins.App
~~~

**Note:** `jar xf` creates a `META-INF` directory in the working directory; it is not Maven modifying the POM. If you only want to list files inside the JAR, run `jar tf`. Do not treat the entire manifest ordering as a fixed standard, as metadata may differ across tool versions.

Run:

~~~bash
java -jar target/plugin-coordinates-demo-1.0.0.jar
~~~

Stdout:

~~~text
Hello, Maven!
~~~

Reasons `java -jar` works here:

1. Compiler Plugin generated the `App.class` bytecode.
2. JAR Plugin packaged the class into the JAR and wrote `Main-Class`.
3. `App` uses only JDK APIs, needing no external runtime JARs.

In a project with external dependencies, declaring `Main-Class` **does not automatically create a fat JAR**. If the application needs external libraries, you must still use an appropriate distribution/classpath/launcher setup.

### 9.5. Trying verify

~~~bash
mvn clean verify
~~~

Maven traverses phases before `verify`, including `package`, so the corresponding artifacts and tests are still produced. `verify` does not mean "Maven automatically verifies every plugin configuration the way you expect"; it is a phase where additional check goals can be bound. For this lesson, `BUILD SUCCESS` along with two passing tests and running the JAR provides clear practical evidence.

## 10. Checking Which Plugin Version Maven Actually Used

### 10.1. Maven Logs

When running `mvn clean package`, look for lines like:

~~~text
--- compiler:3.14.1:compile (...)
--- surefire:3.5.4:test (...)
--- jar:3.4.2:jar (...)
--- antrun:3.1.0:run (write-plugin-marker) ...
~~~

Prefixes and Maven display formatting can vary. Each line indicates the **plugin, version, goal, and execution id** chosen by Maven.

### 10.2. Effective POM

~~~bash
mvn help:effective-pom
mvn help:effective-pom -Dverbose
~~~

This Help Plugin goal displays the **effective POM** after Maven resolves inheritance, pluginManagement, active profiles, and other configurations. In the output for the hands-on project, look for the plugins:

~~~text
maven-compiler-plugin = 3.14.1
maven-surefire-plugin = 3.5.4
maven-jar-plugin = 3.4.2
maven-antrun-plugin = 3.1.0
~~~

`-Dverbose` can add information about where each configuration originated. If a module is not using the expected version, inspect the **effective POM of that specific module**, not just the parent POM.

### 10.3. Using Help Plugin to Describe Goals and Parameters

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin:3.14.1 -Dgoal=compile -Ddetail=true
~~~

Help Plugin documentation allows `-Dplugin` by prefix, `groupId:artifactId`, or `groupId:artifactId:version`. Output describes the goal, parameters, required Maven properties, and corresponding requirements. This is useful when unsure whether a parameter is named `release`, `source`, or something else.

You can also inspect AntRun:

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-antrun-plugin:3.1.0 -Dgoal=run -Ddetail=true
~~~

`help:describe` may need to download Help Plugin itself on the first run; if the repository/proxy is unreachable, a plugin download failure is not an error in the compiler or antrun `<configuration>`.

### 10.4. Inspecting Artifacts from the Local Maven Repository

Plugins are resolved from a Maven repository and normally cached in `~/.m2/repository`, for example at a path similar to:

~~~text
~/.m2/repository/org/apache/maven/plugins/maven-compiler-plugin/3.14.1/
~~~

Merely having a JAR file in the cache **does not prove the current build used that plugin**: the local repository can hold multiple versions. Evidence should come from **effective POM + goal logs**, combined with outputs from a clean build.

## 11. Practice: Distinguishing Phases and Direct Goal Invocations

In the sample project, try the following commands in separate build runs, without mixing outputs in `target` without cleaning.

| Command | Meaning | Does AntRun run at validate by default? |
| --- | --- | --- |
| `mvn clean validate` | Runs clean lifecycle then default lifecycle up to validate | Yes |
| `mvn clean compile` | Runs up to compile, including validate | Yes |
| `mvn clean package` | Runs up to package, including validate/test | Yes |
| `mvn compiler:compile` | Invokes compiler goal directly | **Not guaranteed**, because it does not run the lifecycle from validate |
| `mvn org.apache.maven.plugins:maven-compiler-plugin:3.14.1:compile` | Invokes exact plugin/version/goal directly | **Not guaranteed** to run earlier phases |
| `mvn help:describe ...` | Describes plugin/goal | Not a way to build the app via lifecycle |

If you invoke `mvn compiler:compile` in a previously built workspace, the marker `target/plugin-execution.marker` may **still remain from the previous run**. Do not treat the existence of a stale file as proof the AntRun goal just ran; use `mvn clean compile` or read the goal log of that specific run.

A directly invoked goal may have its own requirements or lifecycle fork depending on the plugin. This lesson uses the general rule: **a phase command guarantees traversing preceding lifecycle phases**, whereas invoking a goal directly does not turn it into a phase command.

## 12. Centralized Plugin Version Management with a Parent POM

When multiple modules use Compiler, Surefire, and JAR Plugins, versions can be managed in a parent to avoid repetition:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This is a **snippet placed in a parent POM**, not a complete standalone runnable POM.

The child POM declares the relationship:

~~~xml
<parent>
    <groupId>vn.example</groupId>
    <artifactId>company-build-parent</artifactId>
    <version>1.0.0</version>
</parent>
~~~

Maven applies plugin management when the parent relationship is properly established. For `jar` packaging, Compiler/Surefire have lifecycle bindings, so managed versions can be used when the corresponding goals run. In a module wanting to declare plugin usage explicitly without repeating the version, you can write:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

Version `3.14.1` comes from the parent's `pluginManagement`, rather than Maven choosing one arbitrarily at build time.

**Note the distinctions:**

- `pluginManagement` **manages versions/configurations/executions** for plugins when used; for a plugin with no lifecycle binding, merely managing it **does not create a new goal that runs automatically**.
- `build/plugins` declares plugins used in the build; a custom goal usually needs `executions` or must be invoked directly.
- `dependencyManagement` manages **application dependencies**; it does not replace `pluginManagement`.
- `modules` in an aggregator does not automatically create a parent relationship; child modules must declare `<parent>` explicitly.

### 12.1. Should Versions Be Placed in Both Parent and Child?

If the parent already manages `maven-compiler-plugin:3.14.1`, the child only needs to declare the plugin without repeating `<version>3.14.1</version>`. If the child specifies a different version, it can override central management and cause version drift across modules.

An exception may be valid when a module requires a different plugin version, but it should have a technical reason, tests, and a Maven/JDK compatibility check. When the whole team agrees to upgrade a plugin, update **the central management source**, then build and test the full reactor.

### 12.2. Execution Inheritance Can Cause Unintended Effects

If the parent places AntRun Plugin **in `build/plugins`** with the `write-plugin-marker` execution, child POMs that actually inherit the parent can receive that execution. If you only want the parent to run an execution, Maven provides `<inherited>false</inherited>` at the plugin or execution level to prevent propagation within the corresponding scope.

Do not place an execution that writes a file at the root in a parent and assume all children will skip it. In multi-module builds, inspect **each module's effective POM** and plugin output paths to avoid overwriting a shared directory.

## 13. Plugin Versions: Errors and Risks to Avoid

### 13.1. Not Pinning Plugin Versions

A declaration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
</plugin>
~~~

without matching `pluginManagement` can cause Maven to pick a version using environment rules/metadata or default bindings. Build results across different Maven installations or over time can become harder to control.

**Best practice:** pin `<version>` on used plugins, or manage it in the parent's `pluginManagement`. Do not pin only the compiler while forgetting test/packaging plugins important to the product.

### 13.2. Using a Non-Existent or Unauthorized Version

For example:

~~~xml
<version>99.99.99</version>
~~~

is a **dummy version to illustrate an error**, not a version you should try downloading in a real system. If Maven cannot find the plugin artifact at the exact coordinates, the build can fail during resolution before the Java compiler ever runs.

Do not guess version numbers. When updating, verify published releases, Maven/JDK requirements, and whether your organization's mirror has synced them.

### 13.3. Plugin Version Is Not a Dependency Version

This configuration has the wrong meaning:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
    </dependency>
</dependencies>
~~~

The XML above declares a **project dependency** on the plugin artifact; it **is not how to configure Compiler Plugin as a build plugin** and does not instruct Maven to run `compiler:compile` with that version.

To use Compiler Plugin properly, place it under `<build><plugins>` or manage its version in `<build><pluginManagement>`. In custom Maven plugin development, a plugin artifact might appear in specialized contexts, but that does not change the rule for application projects.

### 13.4. Placing a Plugin in the Wrong Section

For Compiler Plugin in a `jar` module, `build/plugins` is the standard location. Placing it only in `reporting/plugins` and running `mvn compile` is not how you configure the build plugin to use.

For a parent aggregator with `pom` packaging, do not assume every compile/test goal runs in the parent the same way as in a `jar` module. Default bindings depend on **packaging**, and plugin executions bind per POM.

### 13.5. Configuring a Non-Existent Goal

For instance, invoking:

~~~bash
mvn compiler:unknownGoal
~~~

Maven has no obligation to provide a goal named `unknownGoal` in the Compiler Plugin. Errors like `Could not find goal` must be resolved by reading plugin goal documentation and `help:describe`; do not add arbitrary goals into `<executions>` expecting Maven to understand them.

### 13.6. Upgrading Versions While Ignoring Compatibility

A newer plugin version may require a newer Maven/JDK, change default parameters, or alter packaging behavior. Even if Java compilation passes, that does not guarantee the manifest, test reports, or packaging remain identical.

To upgrade a plugin version safely:

1. Check the released version and the plugin's Maven/JDK runtime requirements.
2. Read release notes/changelogs and impactful parameter changes.
3. Update the exact version in the POM or parent `pluginManagement`.
4. Run `mvn clean verify` in a standardized environment and inspect tests/logs.
5. Verify the artifact according to how the product will actually consume it.
6. Record the commit, plugin version, JDK/Maven versions, and CI results for traceability.

## 14. Debugging Plugin Resolution and Goal Execution

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `No plugin found for prefix` | Unmapped prefix, wrong plugin group, or metadata download failure | Use full coordinates, check `pluginGroups` and repositories |
| `PluginResolutionException` | Plugin artifact or its dependencies cannot be resolved | Check groupId/artifactId/version, mirrors/proxies/credentials |
| `Could not find goal ...` | Goal does not exist in selected plugin/version | Use `help:describe` and plugin docs |
| Plugin runs a different version from the POM being viewed | Version comes from parent/pluginManagement/profile or another module | View effective POM of the right module + logs |
| `mvn compile` succeeds but creates no JAR | `compile` is not `package` | Run `mvn package` when a JAR is needed |
| `mvn package` runs without AntRun marker | Missing execution, wrong phase, or goal did not execute | Check `<executions>` and AntRun logs |
| Marker exists even though current build did not call AntRun | Stale file from a previous build | Use `mvn clean validate` and inspect logs |
| Maven reports invalid XML | Plugin placed in wrong structure, unclosed tags, or duplicate `build` | Check `project/build/plugins/plugin` and XML syntax |
| `release version 17 not supported` | Maven is using an older JDK | `mvn -version`, `JAVA_HOME`, CI toolchain |
| Surefire runs but finds no tests | Test discovery, class name, JUnit dependency, or skip options | Check `AppTest.java`, `target/surefire-reports` |
| `java -jar` reports `no main manifest attribute` | JAR Plugin has not added `Main-Class` | Check `archive/manifest/mainClass` and actual manifest |
| `java -jar` reports missing external classes | JAR does not embed runtime dependencies | Use appropriate distribution/classpath/packaging |
| Plugin downloads on laptop but fails in CI | Mirror/proxy/offline/cache or Maven/JDK differences | Compare effective settings and build environments |
| Plugin declared in pluginManagement but custom goal does not run | Management does not automatically activate new goals | Declare plugin usage/execution or invoke goal explicitly |
| Maven fails after upgrading plugin version | API/configuration changes or runtime requirements | Check plugin docs/changelog, build/test with target version |

### Short Debugging Workflow

1. **Read the plugin name and version in the error message.** Do not start by changing application dependencies if the error belongs to plugin resolution.
2. **Inspect the effective POM.** `mvn help:effective-pom` shows merged plugin management and configuration.
3. **Find the exact goal in documentation.** `help:describe` lists goals/parameters of a specific plugin version.
4. **Check the phase and execution ID.** The goal is to verify whether the goal **is bound** and **whether the phase was reached**.
5. **Read build logs** using `mvn -e ...` or `mvn -X ...` when needed; consider redacting before sharing since logs may expose internal info.
6. **Use a clean build to verify outputs.** Leftover files from an earlier build do not prove a goal just ran.

Do not delete all of `~/.m2/repository` indiscriminately. Plugin and dependency caches serve many projects; first pinpoint the error from logs and repository details.

## 15. Which Plugins Should Be Declared in Parent vs. Module?

In a multi-module system, a parent commonly manages:

- The `maven-compiler-plugin` version for the shared Java level.
- The `maven-surefire-plugin` version for consistent test discovery and test runtime.
- The `maven-jar-plugin`/WAR/shade plugin versions by packaging.
- Versions of static analysis, checkstyle, code generation, or plugins used across multiple modules.

In each module, you still need to decide **which plugins should actually run** and any module-specific configuration. For example, a `pom` aggregator module has no main Java source code; do not force AntRun or JAR-specific tasks onto every project without checking packaging.

Selection table:

| Goal | Usually appropriate location |
| --- | --- |
| Pin standard shared plugin versions | Parent `build/pluginManagement` |
| Use plugin in child inheriting parent version | Child `build/plugins` without repeating version |
| Override one plugin parameter in child | Child plugin `configuration` |
| Bind a plugin's specific goal to a phase | `build/plugins/plugin/executions/execution` |
| Run a plugin only at root | Parent execution or plugin with `inherited=false` when appropriate |
| Run a single goal from CLI | `mvn prefix:goal` or full coordinates |
| Standardize library versions | `dependencyManagement`, **not** `pluginManagement` |
| Generate site reports | `reporting/plugins` and the corresponding site/reporting lifecycle |

When a plugin appears in **both parent and child**, Maven merges by plugin coordinates and POM model rules. If two executions share the same id, child configuration can override parent configuration; different ids can add an extra execution. Read the effective POM instead of inferring from XML at a single level.

## 16. End-of-Lesson Exercises

### Exercise A — Identify Coordinates

From:

~~~text
org.apache.maven.plugins:maven-surefire-plugin:3.5.4
~~~

identify `groupId`, `artifactId`, and `version`. Explain why `surefire:test` is not a complete set of plugin coordinates and why Maven must resolve the `surefire` prefix.

### Exercise B — Declare Compiler Plugin

Write `<build><plugins>` declaring the Compiler Plugin with all three fields and configured for Java 17. Validate the XML, then run `mvn -version` to confirm your JDK supports that release level.

### Exercise C — Observe Execution

Set up the `plugin-coordinates-demo` project and run `mvn clean validate`. Verify `target/plugin-execution.marker` contains `AntRun executed at validate`, then explain the execution id and `run` goal appearing in the log.

### Exercise D — Distinguish compile/test/package

Run `mvn clean compile`, `mvn clean test`, and `mvn clean package` in turn, comparing `App.class`, Surefire reports, and the JAR. Start each with `clean` to avoid stale files. Which command actually runs `App.main`? **None of the three Maven commands automatically invokes main**; run Java separately to get stdout.

### Exercise E — Configure JAR Plugin

With the sample POM, use `jar xf` to verify the manifest contains `Main-Class`, then run `java -jar ...`. Temporarily remove the `<mainClass>` part, rebuild, and predict why `java -jar` can no longer find the main class automatically. Restore the configuration after testing.

### Exercise F — Invoke Goal by Full Coordinates

Compare:

~~~bash
mvn compiler:compile
mvn org.apache.maven.plugins:maven-compiler-plugin:3.14.1:compile
~~~

Identify which parts belong to `groupId`, `artifactId`, `version`, and `goal` in the second command. Why should neither be treated as a full replacement for `mvn clean compile` when all preceding phases must run?

### Exercise G — Version Pinning

Remove `<version>3.14.1</version>` from Compiler Plugin in a copy of the POM **without pluginManagement**, see what Maven selects and whether there are warnings. Restore the explicit version and use `help:effective-pom` to compare. Do not use this exercise to release artifacts without version pinning.

### Exercise H — Parent pluginManagement

Create a parent POM with `pluginManagement` managing Compiler/Surefire versions; a child POM declaring `<parent>` and using Compiler Plugin without specifying a version. Explain why the child receives the version, and why an AntRun Plugin listed only in management does not automatically run its custom goal.

### Exercise I — Handling Wrong groupId Error

In a project copy, change AntRun Plugin's groupId to `com.example.build` (an illustrative group only). Predict the resolution error when Maven cannot find a real plugin at those coordinates, then restore `org.apache.maven.plugins`. The objective is to see that **the same artifactId with a different groupId is not treated as the same plugin**.

### Exercise J — Distinguish Plugin and Library

Read the sample POM, locate JUnit Jupiter in `dependencies` and Surefire in `build/plugins`. Clearly explain which provides the test library, which coordinates running tests, and why placing Surefire in project dependencies is not the standard way to control the build.

## 17. Self-Check Before Applying to a Real Project

You can use this checklist:

- [ ] Plugin is placed properly under `project/build/plugins` or `project/build/pluginManagement/plugins`.
- [ ] Correct `groupId`, `artifactId`, `version`; for third-party plugins, do not rely on the default groupId.
- [ ] Versions are explicitly pinned or centrally managed traceably; never guess the latest plugin.
- [ ] If goal configuration is needed, `<configuration>` parameters actually exist in the documentation for that exact plugin version.
- [ ] If a goal must run in a phase, `execution/id/phase/goals` is declared or a standard lifecycle binding exists.
- [ ] CLI prefixes are distinguished from plugin artifactIds, and phase goals from plugin goals.
- [ ] Effective POM and logs of the right module were checked, especially with parent/profile/pluginManagement.
- [ ] Maven/JDK versions were verified compatible with plugin versions.
- [ ] Clean build/tests ran and plugin outputs were verified; for Java applications, runtime was verified the way it will be deployed.
- [ ] When sharing POMs/CI logs, secrets, credentials, and sensitive internal hostnames were excluded from public docs.

In summary: **`groupId` answers "whose plugin?", `artifactId` answers "which plugin?", `version` answers "which release?", and the goal answers "what task to perform?"** Declaring full coordinates and controlling versions keeps builds explainable, reproducible, and upgradable. For a plugin to perform work, you still need **a lifecycle binding, an execution, or an explicit goal invocation**.

## 18. Official Apache Maven Documentation

- [Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): default `groupId`, `artifactId`, `version`, configuration, execution, and plugin version pinning rules.
- [Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases/goals, packaging bindings, and execution order.
- [Introduction to Plugin Prefix Resolution](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html): prefix mapping, plugin groups metadata, and `settings.xml`.
- [Apache Maven POM Reference](https://maven.apache.org/pom.html): `build/plugins`, `pluginManagement`, `reporting/plugins`, execution structure.
- [Apache Maven Compiler Plugin 3.14.1](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.14.1/plugin-info.html): Compiler Plugin and compilation goals.
- [Apache Maven Surefire Plugin 3.5.4](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/plugin-info.html): unit test execution goal.
- [Apache Maven JAR Plugin 3.4.2](https://maven.apache.org/plugins-archives/maven-jar-plugin-3.4.2/plugin-info.html): `jar:jar` goal and version requirements.
- [Maven Archiver — Make the JAR Executable](https://maven.apache.org/components/shared/maven-archiver/examples/classpath.html): `archive/manifest/mainClass` configuration.
- [Apache Maven AntRun Plugin 3.1.0](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/plugin-info.html): `antrun:run` goal and Ant `target`.
- [Apache Maven Help Plugin — help:describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html): inspecting plugins/goals/parameters by coordinates.
