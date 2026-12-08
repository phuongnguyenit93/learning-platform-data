# `inherited` and Controlling Plugin Configuration Propagation in Maven POMs

## 1. Objectives and Practical Problem

When a Maven system has multiple modules, authors typically place shared plugin configuration in a **parent POM** so modules use the same Compiler Plugin version, Surefire Plugin version, and build rules. For instance, a project has `core` and `app`; both need Java 17 compilation, whereas certain tasks such as generating a project-wide report should only run on the parent.

Without properly scoping inheritance, a plugin execution declared in the parent can propagate down to child modules and run redundantly where it is not needed. Maven provides the **`<inherited>`** tag to control propagating **plugin or execution declarations** from a parent POM to child POMs.

After this lesson, you will be able to:

1. Explain why `<parent>` in the child POM creates the inheritance relationship and why `<modules>` does not create inheritance on its own.
2. Distinguish `<build><plugins>` from `<build><pluginManagement>`: executed declarations versus version/configuration management.
3. Place `<inherited>false</inherited>` at the right **plugin level** or **execution level**.
4. Explain how Maven merges plugin configuration when a child overrides it, specifically `combine.self="override"` and `combine.children="append"`.
5. Read the effective POM and build logs of a child module to verify the final configuration instead of guessing from the parent POM.
6. Practice on parent, `core`, and `app` using Maven 3.9.x, JDK 17, and JUnit Jupiter.

**Core meaning:** `inherited=false` does not forbid the plugin from running on the POM that declares it. It prevents a declaration in the parent POM **from being inherited** into child POMs. It is a build-model mechanism, not a temporary skip flag.

## 2. Three Commonly Confused Maven Relationships

| Relationship | Where Declared | What Maven Does |
| --- | --- | --- |
| Aggregation | `<modules><module>core</module><module>app</module></modules>` in root POM | Groups modules into a reactor; by itself does not create POM inheritance |
| Inheritance | `<parent>...</parent>` in child POM | Allows the child to receive inheritable configuration from the parent |
| Dependency | `<dependencies>` in a module using another's code | Adds the artifact to the dependency graph and classpath; governs reactor build order |

Parent and aggregator can be the same POM, though this is not mandatory. If `core` appears in the parent's `<modules>` **without declaring `<parent>`**, `core` can still be built alongside the parent by the reactor, yet it will not receive plugin configuration via inheritance from that POM.

Example in `core/pom.xml`:

~~~xml
<parent>
    <groupId>vn.example</groupId>
    <artifactId>plugin-parent</artifactId>
    <version>1.0.0</version>
</parent>
~~~

Maven 3 checks `../pom.xml` by default as the relative parent POM path when `core/pom.xml` sits one directory level below, then verifies the parent coordinates; `<relativePath>` can override this for different layouts. If the parent is not located there, Maven can resolve it from repositories. A child POM can inherit plugins without living in the same directory tree as the parent, as long as `<parent>` resolves cleanly.

## 3. Where Are Plugins Declared?

### 3.1. `build/plugins`: Plugins Participating in the Build Model

A plugin declared inside `<build><plugins>` can provide configuration and executions. When an execution binds to a phase (for example `validate`), Maven runs that goal if the build reaches that phase and the plugin/goal is valid.

Example snippet:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.1.0</version>
            <executions>
                <execution>
                    <id>create-marker</id>
                    <phase>validate</phase>
                    <goals>
                        <goal>run</goal>
                    </goals>
                    <configuration>
                        <target>
                            <echo message="Validate reached"/>
                        </target>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

If declared in the parent **without restricting inheritance**, this execution propagates down to child POMs and runs whenever a child runs the `validate` phase. Sometimes this is intended: every module should run the same check. Other times it is unwanted: a parent-level summary report gets regenerated inside every module.

### 3.2. `pluginManagement`: Managing Configuration for Used Plugins

Configuration inside `<build><pluginManagement><plugins>` primarily **manages** versions, configuration, and executions to apply when the plugin is activated in an appropriate place.

Parent example:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
                <configuration>
                    <release>17</release>
                    <showWarnings>true</showWarnings>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

A child module with `packaging=jar` already has the Compiler Plugin bound to the `compile` phase by the default lifecycle. Thus, the parent-managed compiler version and settings **take effect**, even if the child does not write a Compiler Plugin entry inside `build/plugins`.

However, if you merely list an arbitrary plugin in `pluginManagement`, Maven **does not automatically create a new goal execution** just because a management entry exists. The plugin must be used, bound by a lifecycle, or invoked explicitly. Distinguish *configuration ready to be used* from *a goal guaranteed to run*.

## 4. Two Places for `inherited` and Their Difference

### 4.1. `inherited=false` at the Plugin Level

Example in the parent's `build/plugins`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <inherited>false</inherited>
    <executions>
        <execution>
            <id>parent-report</id>
            <phase>validate</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="Only parent uses this plugin declaration"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Maven can still run `antrun:run` on the **parent POM itself**. However, **this entire plugin declaration** is not propagated from the parent down to child POMs. If a child declares the same plugin on its own, that is the child's own configuration and is handled separately.

The default `<inherited>` value for a plugin is `true`. Write `false` only when deliberately blocking inheritance. Do not confuse it with `<skip>true</skip>`, which some plugins support to bypass work at runtime.

### 4.2. `inherited=false` at the Execution Level

A plugin can have multiple executions, and you may want to stop only **one execution** from propagating down:

~~~xml
<executions>
    <execution>
        <id>shared-task</id>
        <phase>process-classes</phase>
        <goals>
            <goal>run</goal>
        </goals>
    </execution>

    <execution>
        <id>parent-only-task</id>
        <inherited>false</inherited>
        <phase>validate</phase>
        <goals>
            <goal>run</goal>
        </goals>
    </execution>
</executions>
~~~

This is a **snippet illustrating placement**, omitting AntRun's `<configuration><target>` so it is not a complete runnable example. The runnable version in section 6 provides complete configuration for each execution.

In the snippet above, `shared-task` propagates down to children by default, while `parent-only-task` stays only on the parent. **The plugin itself is still inherited**; only that one execution is blocked. If `<inherited>false</inherited>` were placed on `<plugin>` instead of `<execution>`, both executions would be blocked from propagating to children.

| Parent Declaration | Can Parent Run It? | Does Child Inherit It? |
| --- | --- | --- |
| Plugin without `inherited` | Yes, if goal is triggered | Yes, by default |
| Plugin with `inherited=false` | Yes | Does not receive that plugin declaration from parent |
| One execution with `inherited=false` | Execution can still run on parent | Does not receive that execution; other executions may remain |
| Plugin only in `pluginManagement` | Does not create a new execution on its own | Configuration is managed and applies when the plugin is used |

`inherited=false` can also apply to a plugin entry inside `pluginManagement`: it prevents that management entry from propagating to children. This **does not remove default compiler/test bindings** created by `packaging` or a child's own declarations; goals may still run with other configuration.

## 5. Why Prefer Blocking at the Right Execution Level?

Suppose the parent uses a plugin with two tasks:

- Execution `shared-marker` marks that every module reached `process-classes`.
- Execution `parent-only-marker` marks that the parent reached `validate`.

If the whole plugin is inherited, every module produces both markers. If you block **plugin-level inheritance**, children receive **neither**. Yet if you place `<inherited>false</inherited>` only on `parent-only-marker`, children still run `shared-marker`.

Execution-level blocking fits when one plugin serves **two groups of work**: one shared and one exclusive to the parent POM. Plugin-level blocking fits when the entire plugin only makes sense on the parent.

Project diagram:

~~~text
plugin-parent/pom.xml
├── compiler in pluginManagement
│   └── version 3.14.1, release 17
├── antrun in build/plugins
│   ├── shared-marker            inherited=true (default)
│   └── parent-only-marker       inherited=false
├── core/pom.xml
│   ├── <parent>plugin-parent</parent>
│   └── receives shared-marker; does not receive parent-only-marker
└── app/pom.xml
    ├── <parent>plugin-parent</parent>
    ├── dependency on core
    └── receives shared-marker; does not receive parent-only-marker
~~~

## 6. Verifiable Example: Maven 3.9, Java 17, Two Modules, and Markers

### 6.1. Create the Project Layout

~~~text
plugin-demo/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/vn/example/core/Calculator.java
│       └── test/java/vn/example/core/CalculatorTest.java
└── app/
    ├── pom.xml
    └── src/main/java/vn/example/app/Main.java
~~~

Each file's contents are shown below. Create the exact file names and package directories. The example requires JDK 17+, Maven 3.9.x, and initial network access to download plugins/JUnit if not already cached. Run Maven commands from `plugin-demo`.

### 6.2. Parent POM: `plugin-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>plugin-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
                    <configuration>
                        <release>17</release>
                        <showWarnings>true</showWarnings>
                    </configuration>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.4</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>shared-marker</id>
                        <phase>process-classes</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo file="${project.build.directory}/shared.marker"
                                      message="Shared execution ran"/>
                            </target>
                        </configuration>
                    </execution>
                    <execution>
                        <id>parent-only-marker</id>
                        <inherited>false</inherited>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo file="${project.build.directory}/parent-only.marker"
                                      message="Parent-only execution ran"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Key details to read accurately:

- The parent uses `packaging=pom`: it does not build a Java JAR itself.
- `core` and `app` are declared in `modules` so the reactor knows about them.
- Compiler/Surefire in `pluginManagement` supply standard versions/configuration for modules.
- The two AntRun executions are named `shared-marker` and `parent-only-marker`. They have **different IDs**.
- Execution `parent-only-marker` sits in the parent POM yet declares `inherited=false`. It still runs at the parent when `validate` is reached.
- Both `echo` tasks write to `${project.build.directory}` of the current project. When an execution runs in a child, the target directory is `core/target` or `app/target` respectively.
- Markers are placed **outside `target/classes`**, because the goal is verifying which phases ran without packing markers into the JAR.

The AntRun Plugin executes the Ant `echo` task, and `<target>` is part of the execution configuration. Do not create the marker files manually.

### 6.3. Child POM: `core/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example</groupId>
        <artifactId>plugin-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

`core` does not redeclare `groupId`/`version`, JUnit version, Compiler Plugin, or Surefire Plugin. The parent supplies them. This works strictly because `core` declares the right `<parent>`.

**Note:** the parent's `dependencyManagement` only manages JUnit's version. The `junit-jupiter` dependency actually enters `core` because `core` declares it in `<dependencies>`. Do not confuse dependency management with plugin management.

### 6.4. Child POM: `app/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example</groupId>
        <artifactId>plugin-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
~~~

In module `app`, `${project.version}` is `app`'s effective version, equal to `1.0.0` inherited from the parent in this sample. This declaration lets `app` depend on the exact artifact `vn.example:core:1.0.0`. The reactor relies on this dependency relationship to order `core` before `app` when needed.

### 6.5. Java Code for `core`

File `core/src/main/java/vn/example/core/Calculator.java`:

~~~java
package vn.example.core;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return Math.addExact(left, right);
    }
}
~~~

File `core/src/test/java/vn/example/core/CalculatorTest.java`:

~~~java
package vn.example.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(7, Calculator.add(3, 4));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> Calculator.add(Integer.MAX_VALUE, 1));
    }
}
~~~

These are two JUnit 5 tests. `Math.addExact` returns the sum when `int` does not overflow and throws `ArithmeticException` on overflow. The second test verifies intentional error behavior rather than environment-dependent behavior.

### 6.6. Java Code for `app`

File `app/src/main/java/vn/example/app/Main.java`:

~~~java
package vn.example.app;

import vn.example.core.Calculator;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("3 + 4 = " + Calculator.add(3, 4));
    }
}
~~~

`app` imports `core`'s API; `core` has no knowledge of `app`. This is a one-way dependency that can run directly with a classpath containing both JARs.

## 7. Building and Verifying Inheritance via Actual Files

From `plugin-demo`:

~~~bash
mvn -version
mvn clean verify
~~~

Maven must run on a JDK supporting `release=17`. When the build succeeds, the reactor includes the parent POM and both child modules. With the POMs and source above, both tests in `core` must PASS, and `core-1.0.0.jar` and `app-1.0.0.jar` are produced.

Files to verify **after a clean build command**:

| Location | Expected | Why |
| --- | --- | --- |
| `target/shared.marker` | Present | Parent runs `shared-marker` |
| `target/parent-only.marker` | Present | Parent runs its own `parent-only-marker` |
| `core/target/shared.marker` | Present | `core` inherits `shared-marker` |
| `app/target/shared.marker` | Present | `app` inherits `shared-marker` |
| `core/target/parent-only.marker` | **Absent** | Parent-only execution is not inherited |
| `app/target/parent-only.marker` | **Absent** | Parent-only execution is not inherited |
| `core/target/core-1.0.0.jar` | Present | `core` is a JAR module |
| `app/target/app-1.0.0.jar` | Present | `app` is a JAR module |

Additional metadata and report files may exist under `target`. What you can rely on is the **presence/absence of the exact markers** after a clean build, together with the effective POM and execution logs.

In the Maven log, look for `maven-antrun-plugin:3.1.0:run` and the execution ID printed per project, typically `(shared-marker)` or `(parent-only-marker)`. Count accurately which project ran which execution, rather than merely counting total lines mentioning "antrun."

Run the application on Linux/macOS:

~~~bash
java -cp "app/target/app-1.0.0.jar:core/target/core-1.0.0.jar" vn.example.app.Main
~~~

Hold on — notice line 486 in VI `pom-inheritance-007.md` was `~~~`! Let's make sure we keep `~~~` here, not ```! Let's continue writing cleanly with `~~~`.

On Windows PowerShell or CMD:

~~~bat
java -cp "app\target\app-1.0.0.jar;core\target\core-1.0.0.jar" vn.example.app.Main
~~~

The **exact** stdout of the application is:

~~~text
3 + 4 = 7
~~~

The classpath needs both JARs because `app` depends on `core`. A standard Maven JAR does not embed sibling dependencies and does not automatically declare a `Main-Class` manifest entry for `java -jar`.

## 8. Using Effective POM to Prove the Final Configuration

Do not draw conclusions merely by reading the parent `pom.xml`. Ask Maven **what the child module actually receives**:

~~~bash
mvn -pl :core help:effective-pom
mvn -pl :app help:effective-pom
mvn -pl :core help:effective-pom -Dverbose
~~~

In the effective POM of `core` and `app`, look for:

- Maven Compiler Plugin managed at version `3.14.1`, configured with `release=17`.
- Maven Surefire Plugin managed at version `3.5.4`.
- Maven AntRun Plugin with execution `shared-marker`, phase `process-classes`.
- No **inherited `parent-only-marker` execution from the parent**.

In the parent's effective POM, both AntRun executions will appear. `inherited=false` only controls propagation to children; it does not delete the execution from the POM that declares it.

Help Plugin's `-Dverbose` prints origin metadata when supported by the plugin version. A plugin's configuration can be merged from parent, `pluginManagement`, child declarations, and active profiles. Thus, **effective POM** is proof of configuration, whereas **logs + artifacts** are proof that goals executed.

## 9. Experiment A: Removing `inherited=false` from the Execution

In the parent `pom.xml`, locate execution `parent-only-marker` and temporarily remove the line:

~~~xml
<inherited>false</inherited>
~~~

Re-run:

~~~bash
mvn clean verify
~~~

Expect all three projects (parent, `core`, `app`) to have `parent-only.marker`, because the execution now propagates down to children by default. `shared.marker` also remains in all three projects.

Next, **restore** `<inherited>false</inherited>` inside execution `parent-only-marker` and re-run `mvn clean verify`. Both `core/target/parent-only.marker` and `app/target/parent-only.marker` must disappear after the fresh clean build, while the marker at root remains.

The result proves: **only that single execution was blocked from inheritance**, without affecting execution `shared-marker`.

## 10. Experiment B: Setting `inherited=false` at the Plugin Level

Return to the original POM (where `parent-only-marker` already has `inherited=false`). Add:

~~~xml
<inherited>false</inherited>
~~~

to **maven-antrun-plugin**, right after `<version>3.1.0</version>`, at the same level as `<executions>`. Run:

~~~bash
mvn clean verify
~~~

Expected after a clean build:

| Marker | Parent | Core | App |
| --- | --- | --- | --- |
| `shared.marker` | Present | **Absent** | **Absent** |
| `parent-only.marker` | Present | **Absent** | **Absent** |

This time children receive **none of the AntRun Plugin declaration from the parent**, including execution `shared-marker`. The parent still runs both executions on the parent POM itself.

Remove the `<inherited>false</inherited>` line just added at the **plugin level**, keep the line inside execution `parent-only-marker`, and rebuild to return to the baseline state.

Remember this test: it is the same `<inherited>false</inherited>` tag, yet **its position in the XML tree** determines its scope of impact. Placing it at the wrong level can wipe out a whole group of shared tasks.

## 11. Experiment C: Overriding Plugin Configuration in One Module

In the sample, the parent configures Compiler Plugin in `pluginManagement`:

~~~xml
<configuration>
    <release>17</release>
    <showWarnings>true</showWarnings>
</configuration>
~~~

If `core` alone needs to disable compiler warnings (solely to test merge behavior), add a `build` section alongside `dependencies` in `core/pom.xml`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <showWarnings>false</showWarnings>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Then run:

~~~bash
mvn -pl :core help:effective-pom
mvn -pl :app help:effective-pom
mvn clean verify
~~~

The merged compiler configuration in `core` still keeps `release=17`, while `showWarnings=false`. `app` does not override, so it uses `release=17` and `showWarnings=true`. Compiler Plugin version `3.14.1` continues to be managed by the parent.

This is a common pattern: **the parent manages shared configuration; the child writes only the differences**. To finish the experiment, remove the `build/plugins` block added to `core` to restore the original setup.

**Note:** when a child declares a plugin already managed by the parent, it does not create a second independent plugin; Maven merges plugin entries by coordinates and corresponding model rules.

## 12. Distinguishing `inherited` from XML Configuration Merge

`inherited` answers **whether configuration propagates from parent to child**. Once content propagates, Maven also uses XML merge rules to decide **whether to retain parent values, prefer child values, append lists, or replace an entire branch**.

### 12.1. Default Merge

Parent:

~~~xml
<configuration>
    <release>17</release>
    <showWarnings>true</showWarnings>
</configuration>
~~~

Child:

~~~xml
<configuration>
    <showWarnings>false</showWarnings>
</configuration>
~~~

Result for these two elements in the effective configuration:

~~~xml
<configuration>
    <release>17</release>
    <showWarnings>false</showWarnings>
</configuration>
~~~

This allows shared parent configuration to persist when a child only needs to change one property.

### 12.2. `combine.self="override"`

If the child declares:

~~~xml
<configuration combine.self="override">
    <showWarnings>false</showWarnings>
</configuration>
~~~

then **the child's entire `configuration` branch** replaces the parent's corresponding branch. `<release>17</release>` is no longer retained from the parent's configuration **through this branch merge**. In the sample project, this can leave the compiler without Java 17 target configuration unless another source sets release.

`combine.self="override"` is useful when a completely independent configuration is needed; however, if you only wanted to flip warnings, it is overly broad. Override specific elements whenever possible, and never wipe a large branch without checking the effective POM.

### 12.3. `combine.children="append"`

For list-shaped configuration, sometimes you want to **append** elements rather than merge by tag name. Illustrative XML example:

Parent:

~~~xml
<configuration>
    <items>
        <item>parent-1</item>
        <item>parent-2</item>
    </items>
</configuration>
~~~

Child:

~~~xml
<configuration>
    <items combine.children="append">
        <item>child-1</item>
    </items>
</configuration>
~~~

The resulting `items` element will contain `parent-1`, `parent-2`, `child-1` in order. `items` here is a **fictional name to illustrate the XML merge mechanism**, not a parameter guaranteed to exist in the Compiler Plugin. Always consult the parameters of the actual plugin in use.

The `combine.self` and `combine.children` attributes affect **only the configuration element carrying the attribute**, unlike plugin/execution `<inherited>`. Do not combine `combine.self="override"` and `combine.children="append"` on the same element; override takes precedence and renders append ineffective.

## 13. Execution IDs and How a Child Modifies an Inherited Execution

Maven merges plugin executions with the **same id** between parent and child when valid inheritance conditions hold. If the child introduces an execution with a new id, it can become **a second task** alongside the inherited execution.

For example, suppose you want `core` to change the target of execution `shared-marker`, still running at `process-classes` yet producing a uniquely named marker. In `core/pom.xml`, declare the plugin and execution with the same id:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <executions>
                <execution>
                    <id>shared-marker</id>
                    <configuration>
                        <target combine.self="override">
                            <echo file="${project.build.directory}/core.marker"
                                  message="Core-specific marker"/>
                        </target>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

This example **replaces the compiler experiment from section 11** in `core`; do not paste two separate `<build>` snippets into one POM. Execution id `shared-marker` matches the parent, so phase/goal configuration is inherited during the merge while `target` is overridden by the child.

After `mvn clean verify`, `core` is expected to create `core/target/core.marker`; parent and `app` still create `shared.marker`. Inspect `core`'s effective POM if unsure what `<phase>`, `<goals>`, or `<configuration>` remains.

If you use a new id `core-marker` instead of `shared-marker`, the parent's `shared-marker` execution **remains** in the child, causing AntRun to run the new execution in addition to the inherited one. Do not change the id arbitrarily when intending to customize an inherited execution.

## 14. `inherited` Does Not Mean `skip` or Module Selection

| Goal | Mechanism | Effect |
| --- | --- | --- |
| Stop a parent plugin from propagating to child | `<inherited>false</inherited>` in `plugin` | Child model does not inherit that plugin declaration |
| Stop one execution from propagating to child | `<inherited>false</inherited>` in `execution` | Other executions can still be inherited |
| Skip running tests for one build | `-DskipTests` if supported by Surefire/Failsafe | Changes test plugin behavior for that run without removing plugin from POM |
| Build only module `core` | `mvn -pl :core test` | Selects project in reactor without changing inheritance config |
| Build `app` along with internal dependencies | `mvn -pl :app -am package` | Adds needed dependent projects to the reactor |
| Avoid descending into submodules from root | `mvn -N validate` | Selects non-recursive mode for that run without breaking parent relationship |
| Manage compiler version | Parent `pluginManagement` | Provides version/config when plugin is used in child |

When a task must run only on the parent, consider plugin-level or execution-level `inherited`, depending on whether the parent has other tasks to pass down to children. When merely trying to speed up a local build, use the appropriate CLI flags; altering POM inheritance for a temporary need is usually wrong.

**Profiles also differ from inheritance.** Maven does not pass down raw `<profile>` definitions like ordinary parent configuration; only the effects of **active profiles** contribute to the effective POM once the model is constructed. When a plugin runs only in CI, inspect active profiles and the effective POM before concluding `inherited` was ignored.

## 15. Reading Errors and Finding Root Causes Systematically

### 15.1. Verification Steps

1. Verify the child has `<parent>` pointing to the exact `groupId:artifactId:version` of the parent.
2. Check whether the plugin sits in `build/plugins` or `pluginManagement`.
3. Look for `<inherited>false</inherited>` and check whether it sits **inside `plugin` or `execution`**.
4. Check whether `<execution><id>` in the child matches the parent's ID.
5. Check whether `<configuration>` was overridden by the child via `combine.self` or matching element names.
6. Run `mvn -pl :core help:effective-pom -Dverbose` to inspect the model of the module being explained.
7. Run `mvn clean verify` from root so logs/artifacts reflect a clean build, then compare which executions actually ran.

### 15.2. Symptom Table

| Symptom | What to Check |
| --- | --- |
| Child does not receive parent's plugin | Is `<parent>` accurate? Is `inherited=false` at plugin level? Did child override it? |
| Parent has marker, child lacks marker | Does execution have `inherited=false`? Was the whole plugin blocked? Did build reach that phase? |
| Meant to block one execution, yet entire plugin disappeared from child | `inherited=false` was placed on `plugin` by mistake |
| Plugin appears in effective POM, yet goal does not run | Entry may only be in `pluginManagement`, or execution lacks a bound phase / phase did not run |
| Plugin runs twice | Different execution IDs or another lifecycle binding; check IDs in log |
| Child lost `release 17` | Compiler config may have been wiped by `combine.self="override"`; check effective POM |
| Compiler version differs from expectations | Check `pluginManagement` across ancestor POMs and plugin declarations in child |
| `release version 17 not supported` | Maven is running on a JDK older than 17; check `mvn -version`, `JAVA_HOME` |
| Missing `core/target/shared.marker` after build | Check whether execution is inherited, AntRun goal ran, and output file path is right |
| Tests did not run despite `BUILD SUCCESS` | Read `target/surefire-reports`, Surefire configuration, and skip flags |
| Marker file remains after blocking inheritance | Likely stale output from an earlier build; re-run `mvn clean verify` |
| Build missing `core` when selecting only `app` | Dependency not in local repository yet; use `mvn -pl :app -am verify` from reactor root |

**Do not infer POM behavior from files left over from a previous build.** Move from the effective POM to determine configuration, Maven logs to determine executed goals, and clean build outputs to confirm results.

## 16. End-of-Lesson Exercises

**Exercise A — Structural explanation:** Distinguish the aggregator and parent roles in `plugin-demo`. Explain why `core` and `app` receive compiler configuration, and why `app` still must declare a dependency on `core`.

**Exercise B — Verify with markers:** Run `mvn clean verify` on the original POMs and create a table marking present/absent for `shared.marker` and `parent-only.marker` in parent/`core`/`app`. Compare against the table in section 7.

**Exercise C — Change `inherited` level:** Remove only `inherited=false` from execution `parent-only-marker`, run a clean build, and note the difference. Restore it; place `inherited=false` on the AntRun plugin itself, run a clean build, and explain why `shared.marker` disappears in children.

**Exercise D — `pluginManagement`:** Change `showWarnings=false` only in `core`, keeping compiler release unchanged. Use the effective POM to prove that the compiler version and `release=17` still come from the parent.

**Exercise E — XML merge:** Explain the difference between overriding `showWarnings` alone, overriding the entire `configuration`, and appending a list. State when `combine.self`/`combine.children` are genuinely necessary.

**Exercise F — execution id:** Try overriding execution `shared-marker` with the same id in `core`. Then try a different id in a copy of the project and compare how many AntRun executions run. Restore the original POM after testing.

You have mastered the lesson when you can answer: **"If a shared plugin should still run in children, while one specific execution must run only on the parent, where do you place `inherited=false`?"** — inside the exact `<execution>` to block, verified using the effective POM and files generated from a clean build.

## 17. Official Documentation

- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): plugin inheritance, `pluginManagement`, `inherited`, execution id, and `combine.self`/`combine.children`.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): parent POM and inheritance mechanism.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, default plugin bindings, and executions.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor, aggregation, and dependencies.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): reading effective POM configuration.
- [Apache Maven AntRun Plugin — Usage](https://maven.apache.org/plugins/maven-antrun-plugin/usage.html): `run` goal and Ant `<target>`.
