# Configuring Plugin-Specific Dependencies When Needed in Maven

## 1. Objective and Most Important Principle

In Maven, a plugin is a tool that executes build **goals**, such as compiling code (`maven-compiler-plugin`), running tests (`maven-surefire-plugin`), processing resources (`maven-resources-plugin`), or invoking Ant (`maven-antrun-plugin`). Each plugin is an artifact with its own POM and its own dependencies to perform its work.

Sometimes a plugin needs **an extra library that its default published POM does not bring along**, such as a custom Ant task. Maven allows configuring extra libraries directly under the plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.2.0</version>
            <dependencies>
                <dependency>
                    <groupId>ant-contrib</groupId>
                    <artifactId>ant-contrib</artifactId>
                    <version>1.0b3</version>
                    <exclusions>
                        <exclusion>
                            <groupId>ant</groupId>
                            <artifactId>ant</artifactId>
                        </exclusion>
                    </exclusions>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

This is an **XML snippet** placed inside `<project>`; it is not a standalone `pom.xml`. In this example, the `ant-contrib` dependency is added for **Maven AntRun Plugin**, **not** as a dependency of the application's Java code.

**Core message:**

> **Only add `<plugin><dependencies>` when the plugin itself needs an extra JAR to run its goal. If application or test code directly uses the library's API, use `<project><dependencies>` with the appropriate scope.**

Putting a library in the wrong place can bloat the build and still fail with `ClassNotFoundException`, or allow an app to compile by accident on one machine while failing on CI.

Lesson objectives: determine **when it is needed**, **how to configure it properly**, **impact on the plugin class realm**, **handling version/transitive conflicts**, **verification**, and **cases where it should not be used**.

## 2. Distinguishing Project Dependencies from Plugin-Specific Dependencies

Read the two XML structures below.

**Project dependency:**

~~~xml
<project>
    <!-- other required POM elements omitted -->
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>
</project>
~~~

This snippet indicates that **the project's code** needs Commons Lang. With the default `compile` scope, the JAR participates in main compile, test, and runtime classpaths per Maven rules. Code in `src/main/java` can import `org.apache.commons.lang3.StringUtils`.

**Plugin-specific dependency:**

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.2.0</version>
            <dependencies>
                <dependency>
                    <groupId>ant-contrib</groupId>
                    <artifactId>ant-contrib</artifactId>
                    <version>1.0b3</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

This snippet provides Ant-Contrib to the **AntRun plugin**. It does not allow `src/main/java` to import Ant-Contrib automatically.

| Aspect | Project `dependencies` | Plugin `dependencies` |
| --- | --- | --- |
| Where declared | `project/dependencies` | `project/build/plugins/plugin/dependencies` |
| Who needs the JAR? | Main code, tests, or runtime of the project | Plugin code when executing a goal |
| Which classpath does it join? | Compile/test/runtime per scope and how plugins build classpaths | Plugin class realm and custom classloaders used by the plugin |
| Default `mvn dependency:tree` | Displays the project's graph | **Does not** display the full plugin graph |
| Lets `src/main/java` import the API? | Yes, if the artifact is on the compile classpath | Not by default |
| Automatically runs extra goals? | No | Also no |
| Version management | Project `dependencyManagement` can apply | Manage plugin version and explicit plugin dependency declarations; do not rely on project `dependencyManagement` to force internal plugin deps |
| Risk of unnecessary additions | Pollutes the project's runtime or transitive graph | Pollutes the plugin realm, easily causing ABI conflicts |

`maven-compiler-plugin` is a **build plugin**, not a project dependency to put into `<dependencies>` so sources compile. Conversely, `junit-jupiter` is a project test dependency: Surefire having JUnit support logic does not make test sources see the JUnit API automatically.

## 3. Classloading Mechanism: Why Do the Two Dependency Types Not Mix?

Maven 3 uses **Plexus Classworlds** to organize classloaders into **realms**, where each plugin is normally given its own classloading realm by Maven. A plugin's JAR set can include the plugin itself, transitive dependencies from the plugin's POM, and extra dependencies declared by the project in `plugin/dependencies`.

~~~text
Maven Core / Maven API
          |
          +--------> Maven Compiler Plugin realm
          |             + compiler plugin JAR
          |             + internal plugin dependencies
          |
          +--------> Maven AntRun Plugin realm
          |             + antrun plugin JAR
          |             + Ant library dependencies
          |             + ant-contrib (if declared for the plugin)
          |
          +--------> Maven Surefire Plugin realm
                        + surefire plugin JAR
                        + plugin-internal dependencies

Project compile/test/runtime dependencies:
    + commons-lang3 (if used by project)
    + junit-jupiter (test scope)
    + ...
    (queried by plugins via MavenProject and supplied
     to the compiler/child JVM as needed; not automatically
     copied into every plugin realm)
~~~

Each realm has specific import relationships; the diagram above is conceptual and does not depict all internal classloaders. According to the [Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html), **the plugin classloader does not automatically contain project dependencies and build output**. A plugin can query the project classpath via `MavenProject` and explicitly construct another classloader or fork a JVM when a goal needs it.

Why does this matter?

- Plugin A and Plugin B can require two different versions of a library. Separate realms reduce mutual interference.
- Adding `commons-lang3` at the project level **does not** by default fix a missing Commons Lang inside a plugin's internal code.
- Adding a JAR inside `plugin/dependencies` **does not** by default fix imports in application source code.
- A plugin may build a custom loader combining the project classpath and plugin classpath; that is **specific plugin behavior**, not a global Maven merging rule.

**Classloader isolation is not a security sandbox.** Plugins execute inside the build process with the corresponding system resource permissions; only load plugins/dependencies from trusted sources.

## 4. When Should You Actually Add a Plugin Dependency?

Not every plugin needs custom dependencies. Most projects only need plugin + version + configuration; the released plugin POM already brings the libraries it needs.

Legitimate scenarios for adding a dependency:

| Scenario | Why Might It Be Needed? | What Must Be Checked |
| --- | --- | --- |
| A plugin supports **extensions/custom tasks** outside its default bundle | The plugin needs to load a JAR containing the task, e.g., Ant-Contrib for AntRun. | Plugin docs on classpath and exact coordinates. |
| A goal uses a **driver/provider** within the plugin's own runtime | The provider class is absent from the default plugin realm. | Do plugin docs ask for the provider in `plugin/dependencies` or project dependencies? |
| Integrating a **generator/formatter/transformer** running inside the plugin | An implementation library for the plugin is optional. | Does the plugin have dedicated parameters or a processor path instead of plugin dependencies? |
| Fixing a verified missing library inside a **plugin goal** | The plugin's classloader lacks a needed API/class. | Stack trace, plugin docs, plugin POM, whether upgrading the plugin first helps. |
| Resolving a well-understood plugin transitive version conflict | Need to control one of the plugin's dependencies. | Binary compatibility, exclusions, clean-build testing. |

Scenarios where you **usually should not** add plugin dependencies:

- `src/main/java` is missing an import → check **project compile dependencies**.
- `src/test/java` is missing JUnit/Mockito → check **project test dependencies**.
- App running via `java -cp ...` is missing a library → check **runtime classpath**, packaging, or launcher.
- `javac` annotation processor is not activating → check **processor path**/Compiler Plugin configuration, rather than adding processors to the plugin realm by default.
- Only wanting to change plugin parameters like `release`, `skipTests`, or output directory → use **`<configuration>`**/published user properties; no extra JAR is needed.
- Very old plugin failing on newer Maven/JDK → **prefer upgrading the plugin** and confirming compatibility instead of overriding lots of internal JARs.

**Decision rule:** only add one when you know the **exact JAR**, the **exact goal**, and **why the plugin itself needs to load that JAR**. If you have not identified those, read the plugin docs and stack trace before editing the POM.

## 5. Standard Syntax and Meaning of Each Element

Basic template:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.2.0</version>

            <configuration>
                <!-- Shared goal configuration parameters, if any -->
            </configuration>

            <dependencies>
                <dependency>
                    <groupId>ant-contrib</groupId>
                    <artifactId>ant-contrib</artifactId>
                    <version>1.0b3</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
~~~

The parts above serve independent purposes:

- `<plugin><version>3.2.0</version>` selects the **Maven AntRun Plugin version**.
- `<plugin><dependencies>` declares **artifacts added to the plugin's graph**.
- `<dependency><version>1.0b3</version>` selects the Ant-Contrib version; it **does not** change the AntRun Plugin version.
- `<configuration>` sets **plugin goal parameters**, such as AntRun's `target`. Not every parameter has a CLI property matching its XML name.
- `<executions>` (absent from the minimal template above) binds one or more goals to a lifecycle phase; **declaring a dependency does not create an execution**.

In plugin dependencies, declare explicit `groupId/artifactId/version` coordinates and only add `type`, `classifier`, or `exclusions` with good reason. Do not copy `<scope>test</scope>` from project dependencies expecting the plugin to load the library only on test goals: **plugin dependencies do not share the semantics of the project test classpath**. Read the POM schema/plugin docs and verify actual plugin resolution.

If a plugin needs multiple extra dependencies, declare multiple `<dependency>` entries inside that same `<plugin><dependencies>`. Do not declare a second `<build>` block at the same POM level to "add separately"; integrate into the existing `build/plugins` structure.

## 6. Configuring a Plugin Dependency with Transitive Exclusions

A custom task JAR can pull in legacy JARs. The official AntRun 3.2.0 example uses Ant-Contrib 1.0b3, which can transitively pull in an old `ant:ant` dependency. To avoid interfering with the modern Ant version already used by AntRun, you can exclude the legacy dependency from **specifically the Ant-Contrib branch**:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.2.0</version>
    <dependencies>
        <dependency>
            <groupId>ant-contrib</groupId>
            <artifactId>ant-contrib</artifactId>
            <version>1.0b3</version>
            <exclusions>
                <exclusion>
                    <groupId>ant</groupId>
                    <artifactId>ant</artifactId>
                </exclusion>
            </exclusions>
        </dependency>
    </dependencies>
</plugin>
~~~

This is an **XML snippet inside `<build><plugins>`**, not yet a complete POM.

The exclusion here is scoped to the **dependency path from Ant-Contrib to legacy Ant**, not "banning all Ant libraries across the entire project." If AntRun needs other Ant libraries to operate, an exclusion on one branch does not remove every artifact with "ant" in its `groupId`/`artifactId`.

Checks to verify after adding an exclusion:

1. Does the plugin still resolve and load the custom task properly?
2. Are any classes needed by the custom task missing from the excluded library itself?
3. Did you accidentally force a version incompatible with the plugin's API?
4. Has plugin behavior on the current JDK/Maven been tested from a clean build?
5. If the build runs in CI, does CI's repository have the right plugin and artifacts?

**Do not treat exclusions as a fix-all for every `NoSuchMethodError`.** Binary compatibility issues sometimes should be solved by upgrading the plugin or switching implementations rather than arbitrarily pruning branches.

## 7. Complete Example: AntRun Uses Ant-Contrib While the Java App Uses Only the JDK

The example below builds with **Maven 3.9.x** and **JDK 17+**, provided plugins/dependencies resolve normally.

Goals:

1. AntRun plugin runs the custom `if` task from Ant-Contrib at the `validate` phase.
2. Ant-Contrib appears **only in plugin dependencies**, not in `project/dependencies`.
3. The project has a JUnit Jupiter unit test illustrating a **separate test dependency**.
4. Main Java code uses standard JDK and runs standalone without Ant-Contrib.
5. Output of `mvn dependency:tree` can be compared with the AntRun log to prove the two graphs are distinct.

Project structure:

~~~text
maven-plugin-deps-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/org/example/lesson/DemoApp.java
    └── test/
        └── java/org/example/lesson/DemoAppTest.java
~~~

### 7.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.lesson</groupId>
    <artifactId>maven-plugin-deps-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- This is a PROJECT TEST dependency, not an AntRun library. -->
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
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.2.0</version>

                <executions>
                    <execution>
                        <id>run-custom-task</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <!-- The task is NOT inside Ant by default. -->
                                <taskdef
                                    resource="net/sf/antcontrib/antcontrib.properties"
                                    classpathref="maven.plugin.classpath"/>

                                <if>
                                    <equals arg1="plugin" arg2="plugin"/>
                                    <then>
                                        <echo message="custom-task=ACTIVE"/>
                                    </then>
                                </if>
                            </target>
                        </configuration>
                    </execution>
                </executions>

                <!-- These libraries are loaded for the AntRun plugin. -->
                <dependencies>
                    <dependency>
                        <groupId>ant-contrib</groupId>
                        <artifactId>ant-contrib</artifactId>
                        <version>1.0b3</version>
                        <exclusions>
                            <exclusion>
                                <groupId>ant</groupId>
                                <artifactId>ant</artifactId>
                            </exclusion>
                        </exclusions>
                    </dependency>
                </dependencies>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**This is a complete POM**, not the loose XML fragments from earlier sections. The pinned versions are training examples, **not automatically recommendations for the latest production versions**. In real projects, check compatibility, vulnerabilities, and team policy before choosing plugin/dependency versions.

Placement explanation:

- `junit-jupiter` is in **project dependencies** with `test` scope, because `src/test/java` imports JUnit.
- `maven-compiler-plugin` is in `build/plugins` to compile Java 17.
- `maven-surefire-plugin` is in `build/plugins` to run unit tests.
- `maven-antrun-plugin` has execution `run` bound to `validate`.
- `<target><taskdef .../>` declares task definitions from the Ant-Contrib JAR using **`maven.plugin.classpath`**.
- `<if>` is an Ant-Contrib custom task running Ant `equals` and `echo` when the condition holds.
- `<plugin><dependencies>` contains `ant-contrib`. If Ant-Contrib were only added to project dependencies, `taskdef` using the plugin classpath is **not guaranteed** to see it.

### 7.2. Java 17 code: `DemoApp.java`

Create file `src/main/java/org/example/lesson/DemoApp.java`:

~~~java
package org.example.lesson;

public final class DemoApp {
    private DemoApp() {
    }

    public record Label(String value) {
    }

    public static String greeting(String name) {
        Label label = new Label(name.strip());
        return "Hello, " + label.value() + "!";
    }

    public static void main(String[] args) {
        System.out.println(greeting(" Maven "));
    }
}
~~~

This file is a complete Java class using `record` (supported in Java 17) and the JDK's `String.strip()`. The code **does not import Ant-Contrib, Ant, or JUnit classes**.

With `name=" Maven "`, `strip()` returns `Maven`, so `greeting` returns `Hello, Maven!`.

### 7.3. Java test: `DemoAppTest.java`

Create file `src/test/java/org/example/lesson/DemoAppTest.java`:

~~~java
package org.example.lesson;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DemoAppTest {
    @Test
    void createsGreeting() {
        assertEquals("Hello, Maven!", DemoApp.greeting(" Maven "));
    }
}
~~~

The test uses JUnit from the **project test classpath** and invokes main code from `target/classes`. It does not need to know what Ant-Contrib did in the plugin realm.

### 7.4. Building and running

In the directory containing `pom.xml`:

~~~bash
mvn -B -ntp clean verify
~~~

Maven runs the standard phases of the `jar` lifecycle. Reaching `validate`, the AntRun goal executes the custom task; if Ant-Contrib downloaded/loaded cleanly, the log contains a message with **content**:

~~~text
custom-task=ACTIVE
~~~

AntRun/Maven may add logger prefixes such as `[echo]` or `[INFO]`, so the snippet above is **not the exact entire stdout of the Maven command**. Only conclude the goal succeeded when the build report/log confirms it appropriately.

After `compile`, test compilation, and test execution, one test method runs if plugins/runners work as in the sample POM. To run the application:

~~~bash
java -cp target/classes org.example.lesson.DemoApp
~~~

**Exact stdout of the `java` command alone:**

~~~text
Hello, Maven!
~~~

The `java` command does not need the Ant-Contrib JAR on the classpath because `DemoApp` uses solely standard JDK APIs. This is the desired outcome: **the plugin gets an extra library for building, while the app does not depend on that library**.

Key output files after the build:

~~~text
target/
├── classes/org/example/lesson/DemoApp.class
├── classes/org/example/lesson/DemoApp$Label.class
├── test-classes/org/example/lesson/DemoAppTest.class
├── surefire-reports/
│   ├── TEST-org.example.lesson.DemoAppTest.xml
│   └── org.example.lesson.DemoAppTest.txt
└── maven-plugin-deps-demo-1.0.0.jar
~~~

This is an abbreviated tree; Maven can generate additional `maven-status`, metadata, and other reports. The project POM does not request a fat JAR and does not bundle Ant-Contrib into the application JAR.

## 8. Verifying That a Library Is Truly a Plugin Dependency

There are three complementary checks; do not rely on only one.

### 8.1. Running the actual AntRun goal

~~~bash
mvn -B -ntp clean validate
~~~

With the sample POM, AntRun is bound at `validate`; if the goal succeeds, the log contains `custom-task=ACTIVE`. `clean validate` **does not run compiler/tests yet**; it is a quicker plugin check than `verify` when you only want to verify whether the Ant-Contrib task loads.

If AntRun errors out, inspect the `taskdef` resource/`classpathref` and Ant's message rather than immediately editing the JUnit dependency.

### 8.2. Checking the project dependency graph

~~~bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

In the sample POM, the project graph focuses on `test`-scoped JUnit Jupiter and JUnit's transitive dependencies. **Ant-Contrib is not in `project/dependencies`**, so do not expect Ant-Contrib to appear in the default project tree.

**However, Ant-Contrib being absent from `dependency:tree` does not prove the plugin failed to download it**: plugin dependencies are resolved separately.

### 8.3. Checking final plugin configuration and class realm

~~~bash
mvn help:effective-pom
mvn -X validate
~~~

`help:effective-pom` shows plugins, executions, versions, and `plugin/dependencies` after Maven applies parents/profiles. `-X` can print details on how Maven constructs/populates the plugin realm and which plugin artifacts are resolved. Debug log formatting depends on Maven and plugin versions.

Points to remember:

- Do not equate `dependency:tree` with the plugin graph.
- Do not equate `help:effective-pom` with proof a goal ran; the goal still needs to be bound/invoked.
- Do not equate a JAR existing in `~/.m2/repository` with it being loaded into a specific classloader.
- Only share debug logs after stripping secrets/private paths if working in an organizational environment.

## 9. Which Classpath References Does AntRun Provide?

Maven AntRun Plugin gives Ant tasks access to path references created for the project/goal. According to AntRun 3.2.0's **Using the Classpaths** page:

~~~text
maven.compile.classpath
maven.runtime.classpath
maven.test.classpath
maven.plugin.classpath
~~~

In the sample POM, `maven.plugin.classpath` is the appropriate path for Ant-Contrib task definitions. If you want to observe them inside the AntRun target, you can add the snippet:

~~~xml
<property name="plugin_cp" refid="maven.plugin.classpath"/>
<property name="compile_cp" refid="maven.compile.classpath"/>
<property name="test_cp" refid="maven.test.classpath"/>
<echo message="plugin-cp=${plugin_cp}"/>
<echo message="compile-cp=${compile_cp}"/>
<echo message="test-cp=${test_cp}"/>
~~~

This is an **Ant target XML snippet** and must be placed **inside AntRun's `<target>`** if used. The printed lines will contain machine-specific paths/local Maven repository locations, so **there is no single exact stdout across all environments**.

When reading the log:

- `plugin-cp` can contain AntRun/Ant, Ant-Contrib, and the plugin's own dependencies.
- `compile-cp` reflects the project compile classpath; in this example main uses JDK, so Ant-Contrib is absent.
- `test-cp` adds JUnit test dependencies.
- These are **AntRun's Ant references**, not general user properties defined by Maven Core for every goal.

To avoid noisy logs and exposing personal directories, remove the classpath-printing snippet once diagnostics finish. In CI, never print repository URLs/credentials or sensitive paths.

## 10. Why Adding `<dependencies>` Alone May Not Be Enough

A plugin needs the extra library **and** instructions on how to use that library. Typical steps are:

1. **Declare the exact plugin version**.
2. **Add the plugin dependency** under `<plugin><dependencies>`.
3. **Configure the goal** via `<configuration>` (e.g., AntRun `taskdef` pointing to the right resource).
4. **Bind the goal to the lifecycle** via `<executions>` or invoke the goal directly.
5. **Run under the right conditions**: matching profile/module/JDK/repository.
6. **Inspect actual output** to verify the custom task worked.

For instance, omitting `<taskdef>` in AntRun can leave `<if>` unrecognized even though the Ant-Contrib JAR was downloaded. Conversely, having `<taskdef>` while missing the plugin dependency can cause a resource/class-not-found error. Adding a dependency **does not automatically trigger the goal** and does not auto-generate task definitions.

In other plugins, the parameter may be named `implementation`, `provider`, `task`, or `classpath`; **do not guess** names. Read the official documentation for the **goal and version** in use, because some plugins support project dependencies or custom loaders through their own mechanisms instead of `plugin/dependencies`.

## 11. Plugin Dependencies, `pluginManagement`, and Parent POMs

In multi-module projects, the parent POM typically manages shared plugins:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This is a **parent POM snippet**. It manages default plugin version/config when the plugin is used, yet **does not automatically bind `antrun:run` to the lifecycle** merely by appearing in `pluginManagement`.

A child module that actually wants to run Ant-Contrib tasks can declare the plugin in `<build><plugins>` and configure the corresponding execution/dependency. If the parent already manages the version and matching plugin, the child can omit repeating `<version>` on the plugin config; however, check the **effective POM**.

Inheritance considerations:

- Parent `build/plugins` can be inherited and affect children; `<inherited>false</inherited>` can restrict inheritance where appropriate.
- If Ant-Contrib is needed in **only one module**, avoid declaring the plugin dependency in the parent in a way that gives it to all modules unnecessarily.
- `pluginManagement` is for managed defaults; it is not something that forces every module to execute the plugin.
- `project/dependencyManagement` **does not automatically control internal transitive dependencies of plugins**.
- When modules need different dependencies, place them inside the corresponding module's plugin config and check merge/inheritance rather than blindly overriding the parent POM.

A module can choose project dependencies independently of the plugin dependencies it needs to build. Maven reactor aggregation (`<modules>`) likewise does not mean all modules share a single plugin realm or application Java classpath.

## 12. Process for Determining Compatible Plugin and Dependency Versions

When adding a plugin dependency, pin and control **two types of versions**:

- **Maven plugin version**: the version defining the goal, plugin implementation, and the plugin's default dependencies.
- **Extra library version**: the version of the API/implementation that the plugin or custom task needs to load.

Example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.2.0</version>
    <dependencies>
        <dependency>
            <groupId>ant-contrib</groupId>
            <artifactId>ant-contrib</artifactId>
            <version>1.0b3</version>
        </dependency>
    </dependencies>
</plugin>
~~~

This snippet **lacks exclusions**, so it is not the complete recommended template for the Ant-Contrib example. It only illustrates two versions playing different roles.

Why inspect carefully?

- A plugin is compiled against a certain API version. Adding a new JAR that causes another transitive version to be selected can make the plugin throw `NoSuchMethodError`, `AbstractMethodError`, or `LinkageError`.
- A plugin dependency can pull in a library already exposed by Maven Core/API in a specific way, leading to classloader mismatches.
- An older library may fail on newer JDKs; upgrading a library is not always binary-compatible with an older plugin.
- If versions use `SNAPSHOT` or mutable repositories, the same POM can resolve different contents on another day.
- If multiple modules use the same plugin, inconsistent overrides can yield unpredictable build behavior.

Recommended steps:

1. Check **documentation and release notes** of the current plugin version.
2. Confirm the dependency is accepted by the plugin via that channel.
3. Choose a library version compatible with both the plugin and task.
4. Check the library's transitive dependencies and whether justified exclusions are needed.
5. Pin both the plugin version and the library version.
6. Run the exact goal and full build/tests in CI's Maven/JDK environment.
7. Document why the custom plugin dependency exists in a comment or project docs.

Prefer fixing via an **official plugin release** if an internal plugin dependency has bugs or CVEs, instead of overriding versions everywhere without verification.

## 13. Version Conflicts and Exclusions in the Plugin Graph

Plugin dependencies also have a transitive graph. Suppose:

~~~text
maven-antrun-plugin:3.2.0
  +-- Ant libraries compatible with plugin
  +-- plugin dependency ant-contrib:1.0b3
         +-- legacy ant:ant (transitive, older)
~~~

Classes with the same qualified name coming from two incompatible JARs in the **same realm** can cause AntRun/custom tasks to hit the wrong API. The exclusion in the AntRun example itself:

~~~xml
<exclusions>
    <exclusion>
        <groupId>ant</groupId>
        <artifactId>ant</artifactId>
    </exclusion>
</exclusions>
~~~

blocks **one branch** of the plugin graph. An exclusion does not remove all Ant libraries everywhere, nor does it alter the application's project dependencies.

Do not add exclusions indiscriminately "just to clean up the dependency tree": if the custom task requires an API only present in the excluded library, you will introduce new classloading errors. Some dependencies may be optional/provider/runtime-only; inspect actual POMs/artifacts before deciding.

**Distinguish dependency conflict from classloader conflict:** Maven can mediate to pick one version within a single realm's graph, yet if two different classloaders define the same class, Java treats them as distinct types. `ClassCastException` or linkage errors can stem from class identity, not just version strings.

## 14. Annotation Processors and Special Cases

Some tools also "run during the build", yet **not all of them should be configured via `plugin/dependencies`**.

### 14.1. Annotation processors

For MapStruct, Lombok, or custom processors, modern versions of Maven Compiler Plugin have `annotationProcessorPaths` or version-appropriate processor dependencies/types. Processors are loaded by `javac` via the processor path/module path depending on configuration, **not the plugin class realm by default**.

Example Compiler Plugin config snippet:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <annotationProcessorPaths>
            <path>
                <groupId>org.mapstruct</groupId>
                <artifactId>mapstruct-processor</artifactId>
                <version>1.6.3</version>
            </path>
        </annotationProcessorPaths>
    </configuration>
</plugin>
~~~

**This snippet illustrates the processor path mechanism**, not a general plugin dependency, and must not be pasted arbitrarily into the lab POM. If source imports MapStruct annotations, add the matching annotation API to project dependencies; the separate processor path handles code generation. When upgrading JDK/Compiler Plugin, check release notes and annotation-processing requirements for that version.

### 14.2. Test providers and Surefire

JUnit imported by test sources needs a project dependency with `scope=test`. Maven Surefire Plugin has its own provider/runner logic and test execution classpath design. Placing JUnit in Surefire's `<plugin><dependencies>` is not the standard way to solve missing `org.junit.jupiter.api.Test` during `testCompile`.

If Surefire finds no tests even though test sources compile, check test naming, provider, Java version, fork/module path, and plugin config instead of simply adding libraries to the plugin realm.

### 14.3. Build extensions

Plugins with `<extensions>true</extensions>` or build extensions in `build/extensions` have classloading behavior different from ordinary plugin goals. Core extensions in `.mvn/extensions.xml` load even earlier. **Do not turn a regular Maven plugin into an extension just to make it "see" extra JARs**; that is a build-architecture change with broad side effects.

### 14.4. Codegen plugins that fork a JVM

A code-generation plugin can use a separate loader or fork a JVM. JARs in `plugin/dependencies` are not necessarily forwarded to the child JVM. If a library is missing inside the forked process, check goal docs for `classpath`, `javaagent`, `toolchain`, or an appropriate provider path; do not assume the plugin realm and forked JVM share a classpath.

## 15. Troubleshooting by Symptom

| Symptom | Possible Cause | Check and Fix |
| --- | --- | --- |
| `mvn dependency:tree` does not show Ant-Contrib. | Ant-Contrib is only a plugin dependency. | Normal; inspect `build/plugins` and AntRun goal/debug logs. |
| AntRun does not recognize the `if` task. | Missing `taskdef` or Ant-Contrib missing from `maven.plugin.classpath`. | Check resource path, plugin dependency, and `antrun:run` log. |
| AntRun loads Ant-Contrib yet task throws `NoSuchMethodError`. | Conflicting Ant version or other dependency inside plugin realm. | Inspect Ant-Contrib transitive graph, legacy Ant exclusion, and plugin/JDK compatibility. |
| Main Java fails to compile when importing Ant-Contrib. | Ant-Contrib exists only in the plugin realm. | If source genuinely needs the API, declare a matching project dependency; do not substitute a plugin dependency. |
| JUnit fails to compile even though Surefire runs. | Missing project test dependency. | Declare JUnit `scope=test`; test APIs do not come from the plugin realm. |
| Added plugin dependency yet goal does not run. | Plugin not bound/missing execution or inactive profile. | Check `<executions>`, phase, and goal invocation command. |
| Ran `help:describe` yet custom task does not appear. | Only reads plugin goal metadata; does not execute Ant target. | Run `validate`/actual execution and read AntRun logs. |
| `PluginResolutionException`. | Wrong plugin/dependency coordinates, missing repository, proxy, credentials, or offline mode. | Verify coordinates, `pluginRepositories`, mirrors, and read access. |
| Works locally, CI reports missing plugin dependency. | Different repository/mirror/policy, local cache hiding error, or unpinned version. | Run clean build on CI and inspect resolution logs. |
| `project/dependencyManagement` sets a version yet plugin uses another. | Project management does not manage internal plugin transitive deps. | Check plugin POM, plugin dependencies, versions, and how resolver handles the realm. |
| `ClassNotFoundException` in packaged app at runtime. | App's runtime classpath is missing a library. | Investigate project runtime dependencies/packaging/launcher, not plugins by default. |
| Error in Java annotation processor. | Misconfigured processor path/annotation API or JDK/Compiler Plugin config. | Check processor-specific docs instead of blindly adding plugin dependencies. |
| Child inherits unexpected extra plugin dependency. | Plugin config inherited/merged from parent. | Run `help:effective-pom` on exact module; restrict inheritance if justified. |
| Plugin fails with Java `UnsupportedClassVersionError`. | Plugin or plugin dependency bytecode is too new for the JDK running Maven. | Choose compatible JDK/plugin versions; `maven.compiler.release` does not change the JDK running Maven. |

**Short workflow:** identify **which goal failed** → whether missing class belongs to **plugin or project/test/runtime** → plugin version and plugin dependency graph → goal/execution configuration → CI repositories and JDK → fix in the right place and re-test.

## 16. CI and Security for Plugin Dependencies

A Maven plugin is **code executed on the build machine**, usually with permissions to read/write the workspace, repositories, environment, and potentially access the network. Therefore, plugin dependencies are not merely a matter of "making it compile."

Checklist:

- [ ] Only add a dependency when you know **which JAR the goal needs and why**.
- [ ] Pin plugin versions and dependency versions instead of relying on uncontrolled values.
- [ ] Never use plugins/dependencies from untrusted repositories.
- [ ] Review licenses, maintenance status, and vulnerabilities of both the plugin and transitive JARs.
- [ ] If an old plugin has a CVE, consider upgrading the plugin rather than merely overriding one JAR.
- [ ] Never hardcode credentials in `pom.xml`, committed `settings.xml`, or `-Dpassword` arguments in CI logs.
- [ ] Never publish `maven.plugin.classpath` or full `-X` logs publicly if they expose internal paths/repositories and secrets.
- [ ] Test clean builds across key environments (local, CI, matching JDK versions).
- [ ] Document reasons for exclusions to avoid confusing future maintainers upgrading versions.
- [ ] With parent POMs, scope plugin dependencies only to the modules/goals that need them.
- [ ] Never treat classloader isolation as a sandbox restricting plugin permissions.
- [ ] When using Java 17 or newer, verify plugin/tool compatibility separately from compiler release.

Sample CI workflow for a repository with Maven Wrapper and JDK 17:

~~~yaml
name: Verify Maven plugin dependencies
on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Verify plugin and Java build
        run: ./mvnw -B -ntp clean verify
~~~

This example is for a repository that **already committed Maven Wrapper** with execute permission on `mvnw`; the sample project in Section 7 **does not create a Maven Wrapper itself**. Without a Wrapper, use the runner's managed `mvn` and pin versions per team policy. `setup-java` selects the JDK; the POM's `maven.compiler.release` does not install a JDK.

## 17. Steps to Apply in a Real Project

When configuring plugin-specific dependencies, follow this order:

1. **Identify the specific plugin and goal.** Note `groupId/artifactId/version` and the running goal, e.g., `maven-antrun-plugin:3.2.0:run`.
2. **Read plugin/goal documentation.** Confirm the plugin supports extensions via JARs in `plugin/dependencies` and how custom tasks/providers are loaded if needed.
3. **Identify the extra artifact.** Look up exact `groupId/artifactId/version/type/classifier`; do not guess from Java package names.
4. **Check whether the JAR is already in the plugin graph.** If the plugin already bundles the library and works well, do not add duplicates "just to be safe."
5. **Add `<dependency>` under the right `<plugin><dependencies>`.** Do not accidentally place it in `project/dependencies` or another plugin.
6. **Configure the corresponding goal.** For AntRun, add `taskdef classpathref=maven.plugin.classpath` and the task you want to run.
7. **Limit transitive conflicts.** Only add exclusions that are explained and verified; do not prune branches at random.
8. **Ensure the goal actually runs.** Bind `<execution>` to a phase or invoke the plugin goal appropriately.
9. **Test quickly then run the full lifecycle.** For example, `mvn clean validate` to test AntRun; `mvn clean verify` to test Java/JUnit.
10. **Inspect the project graph and plugin execution separately.** Use `dependency:tree`, `help:effective-pom`, and controlled debug logs; do not infer plugin realm contents from the project tree.
11. **Inspect the application runtime.** It must not unexpectedly receive plugin-only libraries; the app JAR and its dependencies should stay clean.
12. **Review and document.** Pin versions, document reasons for custom dependencies/exclusions, run clean CI builds, and track plugin upgrades.

This workflow applies to many plugins, though **each plugin's mechanism for loading extra libraries may differ**. Goal-specific documentation always takes precedence over mechanically copying the AntRun pattern to another plugin.

## 18. Self-Check Questions

1. **Does adding Ant-Contrib to `project/dependencies` guarantee AntRun loads the `if` task on the plugin classpath?**  
   No. You must use the mechanism AntRun supports, here `plugin/dependencies` together with `taskdef` pointing to `maven.plugin.classpath`.

2. **Does `<plugin><dependencies>` automatically allow main Java code to import that library?**  
   No. The project compile classpath is a separate set.

3. **A plugin is declared yet its goal has not run; is adding a plugin dependency enough?**  
   No. You must invoke the goal or bind an execution to the lifecycle.

4. **Why does Ant-Contrib 1.0b3 need an `ant:ant` exclusion in the sample?**  
   To prevent legacy transitive Ant from conflicting with the modern Ant used by AntRun Plugin; the exclusion applies only to that dependency branch.

5. **Does `mvn dependency:tree` not showing Ant-Contrib mean it was not downloaded?**  
   No. The project dependency tree does not list full plugin dependencies.

6. **What should you use to inspect plugin version/configuration after parent inheritance?**  
   `mvn help:effective-pom` on the exact module, combined with goal execution logs.

7. **Must annotation processors always live under Compiler Plugin's `plugin/dependencies`?**  
   No. Compiler/`javac` has its own processor path or processor declaration mechanism depending on version.

8. **Does an isolated plugin realm prevent a malicious plugin from reading files or making network calls?**  
   No. Realms isolate classloading, not security sandboxing.

9. **If main code uses only the JDK while AntRun uses Ant-Contrib, why does `java -cp target/classes ...` still run?**  
   The app does not need Ant-Contrib at runtime; that library only supports the plugin during the build stage.

10. **Should you override a plugin dependency to pick up the newest version regardless of plugin version?**  
    No. Verify API/binary compatibility and try upgrading the official plugin first if appropriate.

## 19. Official Sources

- [Apache Maven — Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html) — explains plugin realms, Core/API/project realms, custom classloaders, and plugin dependencies.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — structure of `build/plugins/plugin/dependencies`, `dependencies`, `pluginManagement`, and inheritance.
- [Apache Maven AntRun Plugin — Using tasks not included in Ant's default jar](https://maven.apache.org/plugins/maven-antrun-plugin/examples/customTasks) — Ant-Contrib 1.0b3 example, legacy Ant exclusion, `taskdef` with `maven.plugin.classpath`.
- [Apache Maven AntRun Plugin 3.2.0 — Using the classpaths](https://maven.apache.org/components/plugins-archives/maven-antrun-plugin-3.2.0/examples/classpaths.html) — `maven.compile.classpath`, `maven.runtime.classpath`, `maven.test.classpath`, `maven.plugin.classpath`.
- [Apache Maven AntRun Plugin — antrun:run](https://maven.apache.org/plugins/maven-antrun-plugin/run-mojo.html) — goal and Ant target parameter.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — project scopes, transitivity, and dependency management.
- [Apache Maven Surefire Plugin — Configuring the Classpath](https://maven.apache.org/surefire/maven-surefire-plugin/examples/configuring-classpath.html) — test runtime classpath distinct from plugin realm.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html) — inspecting plugin config after inheritance/profiles.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — inspecting project dependencies, not a substitute for plugin-graph analysis.

**Conclusion:** `<plugin><dependencies>` is a mechanism to **supply extra libraries to the Maven plugin itself when a goal genuinely requires them**, not a place to declare APIs used by application/test code. Pick the exact plugin/version/goal, place dependencies in the right location, use appropriate configuration/Ant `taskdef`/provider mechanisms, check transitive conflicts, and observe actual build behavior. **Do not add plugin dependencies out of habit**, because every added JAR is also a compatibility and supply-chain security decision.
