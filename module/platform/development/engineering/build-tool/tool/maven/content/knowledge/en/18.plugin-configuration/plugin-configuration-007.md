# Controlling Maven Plugin Configuration Merging with combine.self and combine.children

## 1. Why Control Plugin Configuration Merging?

In multi-module Maven systems, the parent POM typically defines shared configuration for Compiler, Surefire, Resources, JAR, or code-quality plugins. A child module may need to add an option to the parent's list, change a single parameter, or replace an entire configuration branch. Without understanding how Maven merges XML, the result can differ from expectations: a parent item disappears, a task runs twice, or a mandatory Java setting gets accidentally overridden.

Maven has two important XML attributes placed **on an element inside plugin configuration**:

- `combine.children="append"`: keeps the parent's child elements and appends the child's child elements.
- `combine.self="override"`: replaces the parent's entire **corresponding branch** with the branch declared in the child.

When **neither attribute is specified**, Maven defaults to merging by **XML element name**. You can explicitly write `combine.children="merge"` or `combine.self="merge"`, though in practice this is rarely needed.

These are **instructions for the Maven model merger**, not parameters belonging to a specific plugin. The Compiler Plugin has no special "append feature"; Maven itself merges the XML before the plugin receives the effective configuration.

### What will you be able to do after this lesson?

1. Distinguish parent–child inheritance from reactor aggregation, and the conditions for plugin configuration to actually be inherited.
2. Predict the result of default merging by element name.
3. Use `combine.children="append"` for appendable lists and `combine.self="override"` for branches that must be replaced.
4. Understand parent → child ordering when appending, lack of automatic deduplication, and why it does not cascade recursively to grandchild nodes.
5. Understand why setting both on the same element makes override win, and why combine hints can be inherited down to grandchild POMs.
6. Distinguish combine attributes from `<inherited>false</inherited>`, `pluginManagement`, `execution id`, lifecycle goals, and Maven properties.
7. Build a **Maven 3.9.x, Java 17, and JUnit 5** project with parent/child POMs using the AntRun Plugin to observe all three merge modes via marker files.
8. Verify with `help:effective-pom`, Maven logs, and clean build outputs, identify issues, and fix them at the right branch.

## 2. Where Does Merging Happen?

Maven builds the **effective POM** of each project from the source POM, parent, `pluginManagement`, current project configuration, and the effects of active profiles.

Example:

~~~text
merge-demo/
├── pom.xml           parent POM + aggregator
└── app/
    ├── pom.xml       child POM (packaging=jar)
    └── src/
        ├── main/java/vn/example/merge/App.java
        └── test/java/vn/example/merge/AppTest.java
~~~

The parent can declare `<modules><module>app</module></modules>` so the reactor builds `app`. **Having `<modules>` alone does not create POM inheritance**: `app/pom.xml` must declare `<parent>` pointing to the right parent. When parent and child share the same plugin, Maven can merge configurations from both levels.

A plugin is identified by coordinates such as:

~~~text
org.apache.maven.plugins:maven-antrun-plugin:3.1.0
~~~

When parent and child share the same `groupId:artifactId`, Maven merges the plugin according to model rules. `<version>` can be inherited or managed from `pluginManagement`. If the plugin has executions, **`<execution><id>`** is used to match and merge corresponding executions.

### Layers to distinguish

| Layer | Mechanism | Question |
| --- | --- | --- |
| Aggregation | `<modules>` | Which projects are included in the reactor? |
| POM inheritance | `<parent>` | Which configurations does the child module receive from the parent POM? |
| Plugin identity | `groupId:artifactId` | Is this the same plugin or a different plugin? |
| Plugin management | `<pluginManagement>` | How are plugin version and config managed? |
| Execution merge | `<execution><id>` | Are you modifying the same execution or creating a new one? |
| XML configuration merge | `combine.self`, `combine.children` | How are parent/child configuration branches combined? |
| Goal execution | `phase`, `goal`, or CLI command | Does the plugin actually run? |

**Do not confuse them:** a `<configuration>` appearing in the effective POM does not prove a goal ran. You must check phase, execution, and logs.

## 3. Default Merge: Matching Names Prefer Child, Unmatched Parent Nodes Remain

Consider an **illustrative XML example**, not yet attached to a specific plugin.

Parent:

~~~xml
<configuration>
    <items>
        <item>parent-1</item>
        <item>parent-2</item>
    </items>
    <properties>
        <parentKey>parent</parentKey>
    </properties>
</configuration>
~~~

Child:

~~~xml
<configuration>
    <items>
        <item>child-1</item>
    </items>
    <properties>
        <childKey>child</childKey>
    </properties>
</configuration>
~~~

Default merge outcome for these branches:

~~~xml
<configuration>
    <items>
        <item>child-1</item>
    </items>
    <properties>
        <childKey>child</childKey>
        <parentKey>parent</parentKey>
    </properties>
</configuration>
~~~

Why?

- The `items` node exists in both parent and child. The child's `item` takes precedence under element-name merge rules; the parent's two `item` elements are **not automatically appended** to the list.
- `childKey` is only in the child, so it stays in the result.
- `parentKey` is only in the parent, so it is preserved.

Values like `parent-1` or `child-1` are **not matching keys**. Maven resolves this as an XML DOM by element name, without inferring "task list", "compiler flags", or "resource list".

### Example with Compiler Plugin parameters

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

Result:

~~~xml
<configuration>
    <release>17</release>
    <showWarnings>false</showWarnings>
</configuration>
~~~

This is a **very sensible** case of default merging: the child overrides one option while keeping `release=17` specified by the parent.

**Note:** `items`/`properties` in the first example are dummy names to explain the XML mechanism, not parameters guaranteed to exist in the Maven Compiler Plugin.

## 4. `combine.children="append"`: Concatenating Direct Child Elements

To keep both parent and child lists, place the attribute in the **child POM** on the node to be combined:

~~~xml
<configuration>
    <items combine.children="append">
        <item>child-1</item>
    </items>
</configuration>
~~~

When the parent has two items as in Section 3, the result is:

~~~xml
<configuration>
    <items combine.children="append">
        <item>parent-1</item>
        <item>parent-2</item>
        <item>child-1</item>
    </items>
</configuration>
~~~

Rules:

1. **Parent children first, child children after.**
2. **Direct child elements** are appended as siblings, without deduplicating elements with identical content.
3. The attribute affects **the branch containing it**, without automatically turning all nested XML into append mode.
4. A plugin may reject multiple elements after appending if the parameter only allows a single value; consult the plugin docs.

### Real example with the Compiler Plugin

Parent:

~~~xml
<compilerArgs>
    <arg>-Xlint:deprecation</arg>
</compilerArgs>
~~~

Child:

~~~xml
<compilerArgs combine.children="append">
    <arg>-Xlint:unchecked</arg>
</compilerArgs>
~~~

The merged configuration section contains:

~~~xml
<compilerArgs combine.children="append">
    <arg>-Xlint:deprecation</arg>
    <arg>-Xlint:unchecked</arg>
</compilerArgs>
~~~

The Compiler Plugin receives both options when the `compilerArgs` parameter is used properly. If the child also adds `-Xlint:deprecation`, it can appear **twice**; Maven does not deduplicate based on identical text content.

### When is `append` the right choice?

Appropriate for a plugin-specific list where adding items is **intentional and safe**: compiler flags, resource filter lists, or a set of Ant tasks. Do not use `append` on a branch where the plugin expects only a single entry; valid XML does not guarantee the plugin handles it properly.

## 5. `combine.self="override"`: Replacing the Entire Annotated Branch

Parent:

~~~xml
<configuration>
    <properties>
        <parentKey>parent</parentKey>
        <sharedKey>old</sharedKey>
    </properties>
    <otherSetting>kept</otherSetting>
</configuration>
~~~

Child:

~~~xml
<configuration>
    <properties combine.self="override">
        <childKey>child</childKey>
    </properties>
</configuration>
~~~

Result:

~~~xml
<configuration>
    <properties combine.self="override">
        <childKey>child</childKey>
    </properties>
    <otherSetting>kept</otherSetting>
</configuration>
~~~

`combine.self="override"` on `properties` discards all **parent `properties` contents** and keeps the child's branch. However, `otherSetting` is a **sibling node**, so it is not deleted by overriding `properties`.

Practical example: parent has `<compilerArgs>` with deprecation warnings and child wants to **replace** it with unchecked warnings:

~~~xml
<configuration>
    <compilerArgs combine.self="override">
        <arg>-Xlint:unchecked</arg>
    </compilerArgs>
</configuration>
~~~

The child's `compilerArgs` node replaces the parent's corresponding node, while options in **sibling branches** like `<release>17</release>` can still be inherited via default merging.

**Principle:** place `override` on the **smallest branch sufficient to express your intent**. Do not override the entire `<configuration>` just to drop one arg if the parent also defines mandatory Java release, security scanning, or output rules.

## 6. What If Both Attributes Are Placed on the Same Node?

This is a **discouraged** example:

~~~xml
<items combine.children="append" combine.self="override">
    <item>child-only</item>
</items>
~~~

According to Apache Maven, **override wins over append**. There is no meaningful "append and then replace half" operation here.

| Intent | Usage |
| --- | --- |
| Keep parent nodes absent in child, child wins on same name | Omit combine; default merge |
| Concatenate full parent list then child list | `combine.children="append"` |
| Replace a parent branch with the child branch | `combine.self="override"` |
| Both append and override on the exact same element | Avoid; override takes precedence |
| Block plugin or execution propagation from parent to child | `<inherited>false</inherited>`, not combine |

You can use `append` on `compilerArgs` and `override` on **another branch** of the same configuration if plugin semantics call for it.

## 7. Attribute Scope and Three Generations of POMs

Two facts must be read together:

- `combine.children="append"` on `items` only governs merging **direct child elements** of `items`. It **does not automatically cascade to every nested node** such as `items/item/flags/flag`.
- However, **combine hints can be inherited from parent through child down to grandchild**. If an ancestor leaves a combine attribute on a node, how that corresponding node merges in subsequent POM generations can continue to be affected.

Illustration:

~~~text
company-parent
    compilerArgs: -Xlint:deprecation
    combine.children="append"
         |
         v
service-parent
    compilerArgs: -Xlint:unchecked
         |
         v
service-app
    compilerArgs: -Xlint:fallthrough
~~~

If the hint is inherited and not replaced, effective `compilerArgs` at the deepest level can contain multiple args across generations. Do not read `service-app/pom.xml` alone and conclude with certainty that it only has one arg.

Distinguish clearly:

- **XML tree**: the attribute does not automatically change the strategy for all descendants.
- **POM inheritance tree**: the attribute on the same branch can remain active as another generation continues merging.

Therefore, when you see "append happened even though the child did not write append," inspect the parent chain and effective POM.

## 8. Plugin-Level Config, Execution-Level Config, and `inherited=false`

A plugin can declare:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <configuration>
        <!-- Shared parameters at plugin level -->
    </configuration>
    <executions>
        <execution>
            <id>check-files</id>
            <phase>validate</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <!-- Execution-specific parameters -->
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This snippet **only illustrates structure**, not a runnable POM or Ant target. In real projects, plugin-level and execution-level configurations can combine when the goal runs. If the parent places a target inside an execution while the child overrides **a different target at plugin-level**, the result can differ from single-layer reasoning.

Maven also uses **execution ID** to merge executions between parent/child. If parent has ID `check-files`, a child declaring the same ID can customize that execution. If the child declares ID `child-files`, it typically creates a **second execution** rather than modifying the existing one.

### `inherited=false` does not mean the same thing

- `<inherited>false</inherited>` at **plugin** level prevents the parent's plugin declaration from propagating down to child POMs.
- `<inherited>false</inherited>` at **execution** level prevents only that execution from propagating down; other executions can still be inherited.
- `combine.*` only processes **the XML of configurations already included in the merge**.

If a parent execution was blocked from inheritance, using `combine.children="append"` in the child does not "revive" that blocked execution. Likewise, overriding `target` **does not** stop AntRun from running if the execution remains bound to a phase.

## 9. Hands-on Practice: A Java 17 Project Showing All Three Merge Modes via Files

We use **Maven AntRun Plugin 3.1.0** because its `run` goal has a `<target>` parameter accepting Ant tasks. The parent creates:

- `shared.marker` via `touch`;
- `parent.marker` via `echo`;
- the `target` directory via `mkdir`.

The child declares an `echo` creating `child.marker`. We change only a single XML attribute in `app/pom.xml` to observe:

1. Default merge: keeps parent's `touch`, child `echo` replaces parent `echo` of the same name.
2. Append: keeps **all tasks** from parent then child.
3. Override: keeps only the tasks declared by the child in `target`.

Java source and tests stay unchanged across all three runs. The goal is testing **plugin configuration**, not writing an application with complex business logic.

### 9.1. Directory tree

~~~text
merge-demo/
├── pom.xml
└── app/
    ├── pom.xml
    └── src/
        ├── main/java/vn/example/merge/App.java
        └── test/java/vn/example/merge/AppTest.java
~~~

You need Maven 3.9.x, JDK 17+, and a repository able to resolve Maven plugins/JUnit. Create the exact files below and run commands from the `merge-demo` directory.

### 9.2. Complete parent POM: `merge-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>merge-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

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
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>

                <configuration>
                    <target>
                        <mkdir dir="${project.build.directory}"/>
                        <touch file="${project.build.directory}/shared.marker"/>
                        <echo file="${project.build.directory}/parent.marker"
                              message="PARENT"/>
                    </target>
                </configuration>

                <executions>
                    <execution>
                        <id>make-markers</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation:

- `packaging=pom`: parent acts as configuration/aggregator, not building an application JAR.
- `modules`: reactor locates module `app`; does not create inheritance on its own.
- `pluginManagement`: manages plugins used by the child's `jar` lifecycle.
- AntRun sits in `build/plugins`, with execution `make-markers` at phase `validate`, so goal `antrun:run` is invoked when the build passes through that phase.
- AntRun `<configuration><target>` is at **plugin-level**, not inside the execution. This makes merging in the demo easier to observe.
- `${project.build.directory}` resolves to the `target` path of the effective project. Parent and child have two separate `target` directories.
- `mkdir` creates the directory before tasks write files; `touch` creates `shared.marker`, and `echo` writes `parent.marker`.
- There is no `<inherited>false</inherited>`; the execution is propagated down to the child by default.

### 9.3. Complete child POM: `merge-demo/app/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example</groupId>
        <artifactId>merge-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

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
                <artifactId>maven-antrun-plugin</artifactId>
                <configuration>
                    <target>
                        <mkdir dir="${project.build.directory}"/>
                        <echo file="${project.build.directory}/child.marker"
                              message="CHILD"/>
                    </target>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.merge.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Reading the configuration properly:

- `app`'s `<parent>` points to `merge-parent:1.0.0`.
- Child declares **the same plugin identity** for AntRun without repeating `version` and `execution`. It receives version `3.1.0` and execution `make-markers` from parent.
- The `<target>` node in child currently has **no combine attribute**. This is **State A — default merge**.
- Child has its own `mkdir` to guarantee the directory exists even when merging omits parent tasks. When appending, two `mkdir` tasks for the same target can appear, which is harmless in the demo.
- JAR Plugin in child receives its version from parent `pluginManagement`; manifest configuration lets `java -jar` run the app with no external runtime dependencies.
- JUnit Jupiter is a **test dependency**, not a Maven plugin; Surefire Plugin runs JUnit per lifecycle.

### 9.4. Runnable Java source: `App.java`

File `app/src/main/java/vn/example/merge/App.java`:

~~~java
package vn.example.merge;

public final class App {
    private App() {
    }

    public static String message(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        return "Merge configuration OK: " + name.trim();
    }

    public static void main(String[] args) {
        System.out.println(message("Maven"));
    }
}
~~~

The application uses JDK 17 APIs, needing no external runtime libraries. **Exact stdout** when invoking `App.main`:

~~~text
Merge configuration OK: Maven
~~~

### 9.5. Unit test: `AppTest.java`

File `app/src/test/java/vn/example/merge/AppTest.java`:

~~~java
package vn.example.merge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void formatsMessage() {
        assertEquals("Merge configuration OK: Lan",
                App.message(" Lan "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> App.message("   "));
    }
}
~~~

With the POM properly declared, Surefire runs **2 tests PASS**, 0 failures/errors. To compare all three merge modes, no Java/test edits are needed.

## 10. Experiment A — Default Merge

From the `merge-demo` root directory:

~~~bash
java -version
mvn -version
mvn clean verify
~~~

`clean` deletes old outputs of parent and `app`, then `verify` runs up to the required phase of the default lifecycle. AntRun goal `run` executes at the `validate` phase of both parent and `app`. Compiler/Surefire/JAR goals do their work on the `jar` module.

With default configuration, the child's target section is merged by name:

- `mkdir`: present in both parent and child; child's same-named node takes precedence.
- `touch`: present only in parent; preserved to create `shared.marker`.
- `echo`: present in both parent and child; child `echo` replaces parent `echo` under default merging.

Therefore, after a clean build:

| Marker | Root parent | `app` child |
| --- | --- | --- |
| `shared.marker` | **Yes** | **Yes** |
| `parent.marker` | **Yes** | **No** |
| `child.marker` | **No** | **Yes** |

Files reside at `target/<marker>` at the root and `app/target/<marker>` in `app`. This outcome only holds after running **a clean build**; do not infer from leftover files from prior builds.

The JAR is at:

~~~text
app/target/app-1.0.0.jar
~~~

Run:

~~~bash
java -jar app/target/app-1.0.0.jar
~~~

Stdout:

~~~text
Merge configuration OK: Maven
~~~

AntRun creating markers and `java -jar` stdout are two independent outputs. Passing tests verify the Java code, while marker files verify AntRun merging/goal execution.

### Inspecting `app`'s effective POM

~~~bash
mvn -pl :app help:effective-pom
mvn -pl :app help:effective-pom -Dverbose
~~~

Inside the `maven-antrun-plugin` plugin, find `<configuration><target>`. For Experiment A, you should see `mkdir`, `touch shared.marker`, and `echo child.marker`; there is no task writing `parent.marker` in `app`.

`-Dverbose` helps trace the origin of declarations. Do not count occurrences of the string `parent.marker` across the entire POM output if it appears inside comments/metadata; inspect the **effective target of that specific plugin**.

## 11. Experiment B — Concatenating Lists with `combine.children="append"`

In `app/pom.xml`, **only change AntRun's target** to:

~~~xml
<target combine.children="append">
    <mkdir dir="${project.build.directory}"/>
    <echo file="${project.build.directory}/child.marker"
          message="CHILD"/>
</target>
~~~

Do not add attributes to the parent and do not modify execution ID `make-markers`.

The `target` section in `app`'s effective POM is now equivalent to:

~~~xml
<target combine.children="append">
    <!-- Parent tasks -->
    <mkdir dir="${project.build.directory}"/>
    <touch file="${project.build.directory}/shared.marker"/>
    <echo file="${project.build.directory}/parent.marker"
          message="PARENT"/>

    <!-- Child tasks appended after -->
    <mkdir dir="${project.build.directory}"/>
    <echo file="${project.build.directory}/child.marker"
          message="CHILD"/>
</target>
~~~

Comments in this snippet only explain **task origin** and are not necessarily printed by Help Plugin. Parent-first, child-second ordering is the rule of `append`. Two `mkdir` tasks appear because `append` **does not deduplicate**.

Run:

~~~bash
mvn clean verify
mvn -pl :app help:effective-pom
~~~

Marker results:

| Marker | Root parent | `app` child |
| --- | --- | --- |
| `shared.marker` | Yes | **Yes** |
| `parent.marker` | Yes | **Yes** |
| `child.marker` | No | **Yes** |

Compared to default, **`app/target/parent.marker` now appears as well**. This is tangible proof that the child retained the parent's `echo` task **and** added its own `echo` task.

**Operational note:** in real projects, appending a code-generation or data-sending task can cause duplicate runs and errors. Use `append` only when both sides are genuinely safe to concatenate as a list.

## 12. Experiment C — Replacing the Target with `combine.self="override"`

Change AntRun's target **in the child** to:

~~~xml
<target combine.self="override">
    <mkdir dir="${project.build.directory}"/>
    <echo file="${project.build.directory}/child.marker"
          message="CHILD"/>
</target>
~~~

Do not simultaneously leave `combine.children="append"` on that node. Now the child target replaces the parent's **entire** target: the parent's `touch shared.marker` and `echo parent.marker` are not merged into `app`.

Run:

~~~bash
mvn clean verify
mvn -pl :app help:effective-pom
~~~

Results:

| Marker | Root parent | `app` child |
| --- | --- | --- |
| `shared.marker` | Yes | **No** |
| `parent.marker` | Yes | **No** |
| `child.marker` | No | **Yes** |

`mkdir` in the child is mandatory for this demo: when overriding `target`, you can no longer rely on the parent's `mkdir` to create the output directory.

**Important observation:** AntRun in `app` **still runs** at the `validate` phase. `combine.self="override"` **does not disable the execution**. It only replaces the `target` content being executed.

### Restoring after the exercise

Change `<target combine.self="override">` back to `<target>` in `app/pom.xml`, then run `mvn clean verify` to return to State A. Do not edit the parent, Java source, or JUnit simultaneously with this step.

## 13. Comparison Table of the Three States

| Target in `app` | `app/shared.marker` | `app/parent.marker` | `app/child.marker` | Outcome |
| --- | --- | --- | --- | --- |
| `<target>` | Yes | No | Yes | Default XML merge: non-colliding parent tasks are kept |
| `<target combine.children="append">` | Yes | Yes | Yes | Concatenates all parent tasks then child tasks |
| `<target combine.self="override">` | No | No | Yes | Uses exclusively tasks in the child target |

### 13.1. Verification commands on Linux/macOS

After each `mvn clean verify`:

~~~bash
test -f app/target/shared.marker && echo "shared=yes" || echo "shared=no"
test -f app/target/parent.marker && echo "parent=yes" || echo "parent=no"
test -f app/target/child.marker && echo "child=yes" || echo "child=no"
~~~

Result for **default**:

~~~text
shared=yes
parent=no
child=yes
~~~

For **append**:

~~~text
shared=yes
parent=yes
child=yes
~~~

For **override**:

~~~text
shared=no
parent=no
child=yes
~~~

### 13.2. Verification commands on Windows PowerShell

~~~powershell
"shared=$(Test-Path 'app\target\shared.marker')"
"parent=$(Test-Path 'app\target\parent.marker')"
"child=$(Test-Path 'app\target\child.marker')"
~~~

PowerShell prints `True` or `False` instead of `yes/no`. The contents of files created by `echo` can be read with:

~~~powershell
Get-Content 'app\target\child.marker'
~~~

File `child.marker` contains the word `CHILD`; if `parent.marker` exists, it contains `PARENT`. Trailing newlines may depend on how Ant writes files, which is not a criterion for comparing XML merges.

### 13.3. Why must `clean` be used?

If Run A created `app/target/shared.marker`, and then Run C only runs `mvn verify`, the old marker can remain on disk even though the new target no longer creates it. Conclusions from stale files would be wrong. Always use `mvn clean verify` in these experiments and inspect the **goal log of that exact run**.

## 14. What If Configuration Is Inside an Execution Instead of the Plugin?

`<configuration>` can be placed inside an execution:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <executions>
        <execution>
            <id>write-files</id>
            <phase>validate</phase>
            <goals><goal>run</goal></goals>
            <configuration>
                <target>
                    <!-- Ant tasks of the execution -->
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **placement snippet**, not a standalone runnable example. To modify a parent execution's configuration from a child:

- The child must declare the **same plugin identity**.
- The child must use the **same execution ID `write-files`** if modifying that execution.
- `combine.*` is placed on the **exact node inside the execution configuration**.
- You must check whether plugin-level configuration interacts with execution-level configuration.

If the child sets ID `child-files` instead of `write-files`, Maven can treat it as **a new execution**, causing the goal to run twice. `combine.children` on the `target` node does not replace the rule of matching executions by ID.

## 15. What Does Using `combine.*` in `pluginManagement` Mean?

The parent can manage the Compiler Plugin:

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
                    <compilerArgs>
                        <arg>-Xlint:deprecation</arg>
                    </compilerArgs>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Child wants to add a flag:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <compilerArgs combine.children="append">
                    <arg>-Xlint:unchecked</arg>
                </compilerArgs>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

When the plugin is used in the child and parent management applies, the final configuration has `release=17`, `showWarnings=true`, and both compiler args `-Xlint:deprecation` and `-Xlint:unchecked`.

If the child wants to replace the old flag, use:

~~~xml
<compilerArgs combine.self="override">
    <arg>-Xlint:unchecked</arg>
</compilerArgs>
~~~

This replaces only `compilerArgs`, **without deleting `release=17`** in the sibling branch.

**Remember:** merely listing a plugin in `pluginManagement` **does not create a new goal execution on its own**. Compiler Plugin has a standard binding in the `jar` lifecycle so it is normally used; for plugins without a binding such as AntRun, you need `build/plugins` + an execution or an appropriate goal invocation.

## 16. Eight Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Child loses parent items in a list | Default merge by name | Consider `append` on the right list node |
| Child retains parent items when trying to remove them | `append` is active, possibly inherited from an ancestor | Use `override` on the branch to replace |
| Child loses extra mandatory settings | `override` placed on too broad a branch | Narrow the `override` or redeclare needed parameters |
| Wrote both `append` and `override` yet parent items are gone | Override wins | Keep only the single attribute matching intent |
| Plugin runs two executions | Child uses a new execution ID or has an extra binding | Check execution IDs and logs |
| Child does not receive parent plugin | Missing valid parent or plugin/exec has `inherited=false` | Check POM inheritance and effective POM |
| Valid XML yet plugin reports unknown parameter | Attribute/node placed at wrong level, or parameter name unsupported by plugin | Check plugin docs/Help Plugin `describe` |
| Marker remains after removing task | Stale output in `target` | Run `mvn clean verify` and check again |

In addition, CI may run different Maven/JDK versions or active profiles than a laptop. If the same POM builds differently, compare `mvn -version`, effective POM, plugin versions, profiles, settings, and actual outputs.

### Do not confuse with `dependencyManagement`

`dependencyManagement` resolves versions/configurations of **project dependencies**, not controlling plugin XML merging by adding `combine.*` to dependency declarations. `pluginManagement` manages **build plugins**, while `combine.*` handles merging parameters inside plugin configurations.

To avoid confusion:

- Plugin version: `build/plugins` or `pluginManagement`.
- Dependency version: `dependencies`/`dependencyManagement`/BOM.
- Plugin/execution inheritance permission: `inherited`.
- Plugin XML config merging: `combine.self`/`combine.children`.
- When a goal runs: lifecycle binding and execution phase.

## 17. Verification Workflow Before Merging a PR

1. **Identify parent/child POMs** and matching plugin `groupId:artifactId`; do not confuse `modules` with inheritance.
2. **Read parent and child configuration** for the same plugin, including `pluginManagement` and execution-level configs.
3. **Pinpoint the changing node.** Is the intent to append a list, replace a branch, or change just one value?
4. **Predict the merged XML** under default/append/override, noting parent parts that must be preserved.
5. **Inspect the effective POM** of the exact module:

   ~~~bash
   mvn -pl :app help:effective-pom
   mvn -pl :app help:effective-pom -Dverbose
   ~~~

6. **Run a clean build** and check logs/plugin outputs:

   ~~~bash
   mvn clean verify
   java -jar app/target/app-1.0.0.jar
   ~~~

7. **Cross-check markers and tests** against the Section 13 table; passing tests alone do not prove tasks merged properly.
8. **Check the parent chain** if a combine attribute does not appear directly in the child being read.
9. **Review duplicate tasks/options** when using `append`; review lost settings when using `override`.
10. **Change one factor at a time**, without simultaneously altering Java version, plugin version, phase, and merge strategy.

There is no need to enable Maven `-X` debug if effective POM and outputs suffice. When debugging is required, review logs before sharing because they may contain paths, repository hostnames, or internal properties.

## 18. Exercises and Guided Answers

**Exercise A — Default merge.** Parent has `<options><option>A</option><option>B</option></options>` and `<format>strict</format>`. Child has `<options><option>C</option></options>`. Predict: the child's option list replaces the parent's options in this case, while `format=strict` remains because the child did not specify `format`.

**Exercise B — Append.** Put `combine.children="append"` on the child's `options` node. Predict `A, B, C` in exact order. What if the child also contains `A`? Maven can keep **two `A`s**, without deduplicating.

**Exercise C — Override.** Put `combine.self="override"` on the child's `options` node. Only `C` remains inside `options`; the outer `format` node is still preserved.

**Exercise D — Run the sample setup.** Build `merge-demo` with the exact POM/Java/test, run `mvn clean verify` and `java -jar app/target/app-1.0.0.jar`. Record 2 tests PASS, stdout, and markers in State A.

**Exercise E — Change one attribute.** Change the child's target to `combine.children="append"` and do a clean build. Confirm all three files `shared.marker`, `parent.marker`, and `child.marker` exist in `app`, and compare with the effective POM.

**Exercise F — Replace the whole branch.** Change the child's target to `combine.self="override"` and do a clean build. Prove only `child.marker` exists in `app`, while the parent root still has its two markers.

**Exercise G — Compiler flags.** Parent has `-Xlint:deprecation`, child has `-Xlint:unchecked`. Compare merged `compilerArgs` under default, append, and override. Explain why `release=17` in a sibling node can remain.

**Exercise H — `inherited=false`.** If the parent blocks inheritance of the AntRun Plugin, can a child target with `append` re-merge the blocked parent execution? No. For the goal to run, the child needs an appropriate plugin/execution configuration.

**Exercise I — Three generations of POMs.** An ancestor has `combine.children="append"` on `compilerArgs`. Why does a grandchild POM without the attribute still append args in effective config? Because combine hints can be inherited along the same branch.

**Exercise J — PR review.** A PR adds `combine.self="override"` to `compilerArgs`. List which parent flags are lost, which siblings remain, which tests to run, and how to verify with `help:effective-pom`.

### Self-check

You have met the objectives when you can explain:

- Maven defaults to **merging by XML element name**.
- `combine.children="append"` means **appending parent children then child children**, without deduplicating.
- `combine.self="override"` means **replacing the entire branch** bearing the attribute, without deleting the plugin.
- Both attributes on the same node **do not combine into a third strategy**; override wins.
- Attributes do not cascade recursively down to nested nodes, yet can be inherited across multiple POMs.
- `inherited=false`, `pluginManagement`, execution ID, and lifecycle phase are separate mechanisms.
- Never infer final configuration from a single snippet when parent/profile/management exist; inspect the effective POM and run verification.

**Remember:** *append to concatenate, override to replace, omit both to merge by element name*. Always pick the right XML branch and verify on the actual module.

## 19. Official Documentation for Further Reading

- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): *Default plugin configuration inheritance* and *Advanced configuration inheritance*, examples and rules for `combine.children`/`combine.self`.
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): structure of plugin configuration, executions, and inheritance.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases and plugin goals.
- [Apache Maven AntRun Plugin 3.1.0 — Usage](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/usage.html): `target` parameter, Ant tasks, and `run` goal.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing the effective POM after inheritance, management, and profiles.
- [Apache Maven Compiler Plugin 3.14.1](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.14.1/): details on `release`, `compilerArgs`, and compilation goals.
