# Merging Execution Configuration When Inheriting a Parent POM in Maven

## 1. The Practical Problem: Why Does a Goal Run Twice or Not Run in a Child?

In a multi-module Maven project, organizations typically place shared tasks in the parent's `pom.xml`. For example, the parent uses `maven-antrun-plugin` to run a check at the `validate` phase, and the `app` module wants to change that check's message or condition. If the module adds an execution with a **different ID**, Maven can keep the old execution and add the new one: the same goal runs twice. If the module declares the **same ID**, Maven can merge the configurations and produce a single effective execution. If the parent sets `<inherited>false</inherited>`, an execution may not be passed down to the child at all.

To control this phenomenon, you need to understand **POM inheritance**, **plugin execution**, **execution ID**, and **XML configuration merge**. These are four distinct layers, though they often appear together.

Lesson objectives:

1. Explain how Maven merges executions from parent and child by ID.
2. Distinguish adding an execution with a new ID from modifying an inherited execution with the existing ID.
3. Determine when to use `<inherited>false</inherited>` at plugin level or execution level.
4. Understand `combine.self="override"`, `combine.children="append"`, and default XML merging.
5. Distinguish `build/plugins` from `build/pluginManagement`, as well as inheritance from aggregation.
6. Run a full lab comprising a parent POM, child POM, Maven AntRun Plugin, and a Java 17 class.
7. Use `help:effective-pom -Dverbose=true` to inspect phase, goals, and configuration after merging.
8. Avoid builds running duplicate tasks, causing side effects, or inheriting executions meant solely for the parent.

Most importantly: **the same ID does not mean the child creates an extra run**, and **a different ID does not mean the child overrides the old execution**. Always inspect the effective POM and execution logs to verify.

## 2. Foundational Concepts

### 2.1. Plugin and goal

A Maven plugin is an artifact containing one or more tasks. For example:

~~~text
org.apache.maven.plugins:maven-antrun-plugin:3.1.0
~~~

This plugin provides the `antrun:run` goal to execute Ant tasks. Similarly, the Maven Compiler Plugin provides `compiler:compile` and `compiler:testCompile`. A **goal** can be invoked directly via CLI or bound to a lifecycle phase.

Example:

~~~bash
mvn compile
mvn org.apache.maven.plugins:maven-compiler-plugin:3.14.0:compile
~~~

The first command invokes the **`compile` phase** of the default lifecycle; Maven runs goals bound to phases up to `compile`. The second requests a **direct `compiler:compile` goal invocation**. The two forms are not equivalent in terms of all phases/goals executed.

### 2.2. Execution and execution ID

An execution declares the goal, phase, and parameters to use:

~~~xml
<execution>
    <id>announce-build</id>
    <phase>validate</phase>
    <goals>
        <goal>run</goal>
    </goals>
    <configuration>
        <target>
            <echo message="BUILD START"/>
        </target>
    </configuration>
</execution>
~~~

The snippet above goes inside `<build><plugins><plugin><executions>`. It is not yet a complete POM.

| Element | Role |
| --- | --- |
| `<id>` | Identifies the execution; used when merging inherited executions and displaying logs |
| `<phase>` | Lifecycle phase to which the execution is bound |
| `<goals><goal>` | Goal(s) to run in the execution |
| `<configuration>` | Parameters applied specifically to the execution |
| `<inherited>` | Allows or blocks inheriting the execution to children |

`<id>` is not the plugin name. One plugin can have multiple execution IDs; two different plugins can have executions with the same ID without Maven merging them.

Per the Maven Model, an execution without `<id>` is treated as having the default ID `default`. Therefore, within **the same plugin in the same POM**, do not create multiple executions omitting ID and expect Maven to assign distinct identifiers automatically. Use meaningful, unique IDs.

### 2.3. Parent vs. aggregator

`<parent>` in a child tells Maven to **inherit** configuration:

~~~xml
<parent>
    <groupId>dev.example</groupId>
    <artifactId>execution-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

Meanwhile, `<modules>` at the root only adds modules to the **reactor**:

~~~xml
<modules>
    <module>app</module>
</modules>
~~~

A root can be both parent and aggregator, but **aggregation does not automatically create inheritance**. If `app/pom.xml` is listed in `<modules>` without declaring a proper `<parent>`, `app` does not automatically receive the root's executions.

This is a common source of confusion when `mvn validate` from the root prints a message you assume came from a child. It may be an execution **of the parent project itself**.

## 3. Merge Rules by Execution ID

### 3.1. Different IDs: executions typically coexist

Parent declares:

~~~xml
<execution>
    <id>parent-check</id>
    <phase>validate</phase>
    <goals><goal>run</goal></goals>
    <configuration>
        <target><echo message="PARENT CHECK"/></target>
    </configuration>
</execution>
~~~

Child declares under the **same plugin**:

~~~xml
<execution>
    <id>child-check</id>
    <phase>validate</phase>
    <goals><goal>run</goal></goals>
    <configuration>
        <target><echo message="CHILD CHECK"/></target>
    </configuration>
</execution>
~~~

If the plugin and executions are inherited/applied appropriately, the child's effective POM contains both `parent-check` and `child-check`. Because both bind to `validate`, both can run in the same `mvn validate` invocation.

Expected output snippet:

~~~text
PARENT CHECK
CHILD CHECK
~~~

These are the **echo strings to look for in the log**, not the complete stdout; Ant/Maven normally add `[echo]` prefixes and plugin goal headers.

Per the official *Guide to Configuring Plug-ins*, when executions with different IDs apply together, they are combined in hierarchy order (parent before child). The overall order of goals in a phase is also affected by packaging bindings, other plugins, and the execution plan, so do not rely on a single log line order to design complex sequential dependencies.

### 3.2. Matching IDs: child customizes inherited execution

Parent:

~~~xml
<execution>
    <id>shared-check</id>
    <phase>validate</phase>
    <goals><goal>run</goal></goals>
    <configuration>
        <target>
            <echo message="FROM PARENT"/>
        </target>
    </configuration>
</execution>
~~~

Child:

~~~xml
<execution>
    <id>shared-check</id>
    <configuration>
        <target combine.self="override">
            <echo message="FROM CHILD"/>
        </target>
    </configuration>
</execution>
~~~

Maven identifies `shared-check` by ID within the same plugin and **merges them into one logical execution**. The child provides a new `target` configuration. Because `combine.self="override"` is applied on `target`, the inherited target is completely replaced by the child's target.

In this example, the child does not specify `phase` or `goals`, so those fields are kept from the parent source via model merging; the effective execution still binds `antrun:run` to `validate`. When running the child, you expect `FROM CHILD`, not an independent extra execution printing `FROM PARENT`.

Some documentation phrases matching-ID execution handling as "overwritten by child configuration." **Do not interpret this as wiping out every field of the parent execution.** Maven uses a field/XML merge mechanism: fields specified by the child can take precedence, while parent parts that were not replaced can remain. Inspect the effective POM to be sure.

### 3.3. Same ID but wanting to change the phase

The child can change:

~~~xml
<execution>
    <id>shared-check</id>
    <phase>verify</phase>
</execution>
~~~

This expresses the intent to move the inherited execution from `validate` to `verify`, without adding a new execution. `phase` is supplied by the child, while `goals` and other configuration can be retained through merging.

When verifying:

~~~bash
mvn validate
mvn verify
~~~

The execution is no longer expected to run at `validate` once its phase has been overridden to `verify`. However, `verify` passes through earlier phases, so other executions at `validate` can still run during `mvn verify`.

### 3.4. IDs only need to be unique within one plugin

Two different plugins can both use `<id>generate-code</id>` without being merged with each other. Execution matching checks both **plugin coordinates** and the corresponding ID. When locating `generate-code` in the effective POM, record all details:

~~~text
plugin: org.apache.maven.plugins:maven-antrun-plugin
execution id: generate-code
phase: validate
goal: run
~~~

For one plugin, multiple executions with the same ID **within the same POM** is not a way to create two runs; it can trigger a duplicate ID validation error. Matching IDs between **parent and child**, by contrast, are designed for inheritance merging.

## 4. Inheriting or Not Inheriting: `inherited` at Two Levels

### 4.1. `inherited=false` on a single execution

Parent:

~~~xml
<execution>
    <id>parent-only</id>
    <inherited>false</inherited>
    <phase>validate</phase>
    <goals><goal>run</goal></goals>
    <configuration>
        <target><echo message="ONLY IN PARENT"/></target>
    </configuration>
</execution>
~~~

The `parent-only` execution can still run on the **parent project**. However, Maven does not pass that execution down to children during inheritance processing. This fits:

- A check for files that exist only at the root.
- Generating metadata files for the parent/aggregator.
- Tasks that need to run only once per reactor.
- Tasks with side effects that should not run repeatedly on every module.

**Warning:** `inherited=false` does not mean "do not run in the parent." It only controls **propagation down to child POMs**.

### 4.2. `inherited=false` at plugin level

The parent can declare:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <inherited>false</inherited>
    <executions>
        <!-- Executions exclusively for the parent -->
    </executions>
</plugin>
~~~

This blocks inheritance of the **plugin declaration** down to children, which is much broader than putting `inherited=false` on a single execution. If you want children to inherit `shared-check` but not `parent-only`, put `inherited=false` on the **`parent-only` execution**, not on the entire plugin.

| Location | Main Effect |
| --- | --- |
| `plugin/inherited=false` | Parent's plugin declaration is not inherited through normal inheritance |
| `plugin/executions/execution/inherited=false` | Only that specific execution is not passed down to children |
| `inherited` omitted | Defaults to `true` in the Maven Model |

When a child has its own plugin declaration with matching coordinates, Maven also has other management/merge rules to check. Do not infer from a single flag that the child can no longer use that plugin at all.

### 4.3. Reading reactor logs properly

If the root is both parent and aggregator:

~~~bash
mvn -B -ntp -f pom.xml validate
~~~

it can execute executions on the root project first and then on the child. Seeing `ONLY IN PARENT` in the overall log **does not** prove the execution was inherited by `app`.

To focus on checking the child:

~~~bash
mvn -B -ntp -f app/pom.xml validate
~~~

Verify that the log shows `@ app`, the execution ID, and the message; or read `app`'s effective POM.

## 5. Merging XML Elements Inside Configuration

Merging **executions by ID** and merging **configuration XML** are two different layers. Plugin/goal configuration is merged by Maven by XML element name, using default rules and two special attributes.

### 5.1. Default merge: child elements win, other parts can remain

Parent (this is an illustrative structure of a hypothetical plugin, **not a runnable POM**):

~~~xml
<configuration>
    <options>
        <strict>true</strict>
        <language>en</language>
    </options>
    <items>
        <item>parent-a</item>
        <item>parent-b</item>
    </items>
</configuration>
~~~

Child:

~~~xml
<configuration>
    <options>
        <language>vi</language>
        <trace>true</trace>
    </options>
    <items>
        <item>child-a</item>
    </items>
</configuration>
~~~

After default merging, a typical XML outcome is:

~~~xml
<configuration>
    <options>
        <strict>true</strict>
        <language>vi</language>
        <trace>true</trace>
    </options>
    <items>
        <item>child-a</item>
    </items>
</configuration>
~~~

`strict` remains from parent, `language` uses child, `trace` is added. For lists containing repeated `item` elements, **there is no default guarantee that the entire parent list is appended**. Maven merges by XML structure without inferring plugin list semantics on its own.

### 5.2. `combine.self="override"` replaces the entire element

If the child wants to discard all parent `options`:

~~~xml
<configuration>
    <options combine.self="override">
        <language>vi</language>
    </options>
</configuration>
~~~

The result has an `options` element containing only the child's `language=vi`; `strict` from the parent is no longer present in that element.

This is why the AntRun example uses:

~~~xml
<configuration>
    <target combine.self="override">
        <echo message="CHILD OVERRIDES COMMON"/>
    </target>
</configuration>
~~~

With a `target` containing multiple Ant tasks, **replacing the entire target** is usually more predictable than accidentally merging multiple `echo` tags of the same name.

### 5.3. `combine.children="append"` concatenates lists

Parent:

~~~xml
<configuration>
    <items>
        <item>parent-a</item>
        <item>parent-b</item>
    </items>
</configuration>
~~~

Child:

~~~xml
<configuration>
    <items combine.children="append">
        <item>child-a</item>
    </items>
</configuration>
~~~

Illustrative result:

~~~xml
<configuration>
    <items combine.children="append">
        <item>parent-a</item>
        <item>parent-b</item>
        <item>child-a</item>
    </items>
</configuration>
~~~

Use `append` when the plugin truly accepts a list-like element meant to be appended. For Ant tasks, output files, resources, or includes/excludes, appending can create side effects; verify the outcome.

### 5.4. `combine` rules and limits

- `combine.self` supports `merge` (default) or `override`.
- `combine.children` supports `merge` (default) or `append`.
- If the same element has both `override` and `append`, **override wins**.
- The attribute applies to the **annotated element**, and does not automatically cascade to every child element.
- These attributes can **be inherited from parent**, affecting grandchildren too.
- `combine.*` is **not** a mechanism for execution IDs. To add an execution, use a new ID; to modify an execution, use the existing ID and merge configuration in the right place.

This mechanism is described in the Maven POM Reference for plugin configuration; plugins interpret the XML after Maven merges it. Maven does not automatically know whether elements carry "merge by key", "concat tasks", or "replace rule" semantics unless the model/plugin supports it.

## 6. Plugin-Level and Execution-Level Configuration

Inside a plugin there are two places for configuration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>

    <configuration>
        <!-- Shared plugin parameters -->
    </configuration>

    <executions>
        <execution>
            <id>one</id>
            <phase>validate</phase>
            <goals><goal>run</goal></goals>
            <configuration>
                <!-- Parameters specific to execution one -->
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

`plugin/configuration` usually holds shared defaults, while `execution/configuration` applies to the goal in that execution. When Maven executes, parameters can also be combined with the plugin descriptor, system/user properties, and related contexts.

If a child wants to change **only execution `one`**, declare the same ID in `executions` and adjust `execution/configuration`. If the child places parameters in `plugin/configuration`, the change can affect other executions of the plugin.

When inspecting, always trace the full path:

~~~text
project
  build
    plugins
      plugin[artifactId=maven-antrun-plugin]
        executions
          execution[id=one]
            phase
            goals
            configuration
~~~

Do not read `<configuration>` at one level and assume it has the identical effect at every level.

## 7. `pluginManagement` and How Executions Are Applied

The parent can manage a plugin instead of directly activating it:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>managed-announce</id>
                        <phase>validate</phase>
                        <goals><goal>run</goal></goals>
                        <configuration>
                            <target>
                                <echo message="MANAGED ANNOUNCE"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

**Having only the declaration above does not guarantee `antrun:run` automatically runs in every child.** `pluginManagement` stores version/config/executions to apply when the plugin is used. A child can opt into using AntRun:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

In that context, Maven can apply the managed version/execution, and the child can still declare an execution with the same ID to customize it. Without appropriate plugin usage/binding, do not expect a managed execution to run by itself.

**One exception to know:** some plugins are bound by default through packaging, such as the Compiler Plugin for `jar` projects. `pluginManagement` can still manage them when Maven uses them via lifecycle bindings. Therefore, saying "`pluginManagement` only takes effect if the child declares the plugin under `build/plugins`" is an overgeneralization.

| Configuration | Effect |
| --- | --- |
| `parent build/plugins`, `inherited=true` | Plugin and executions can be inherited to run in the child |
| `parent build/pluginManagement` | Only manages version/config/executions for the plugin when used |
| `child build/plugins` with matching plugin coordinates | Can receive/override managed or inherited settings |
| `execution inherited=false` | That execution is not inherited |
| `plugin inherited=false` | The plugin declaration is not inherited in the normal way |

## 8. Complete Lab: One Parent and One Java 17 Child

The goal of the lab is to produce **distinct messages for the executions**, providing direct evidence of which execution runs in which project.

### 8.1. Prerequisites and structure

Requirements:

- JDK 17 or higher; Maven runnable via `mvn -version`.
- Maven 3.9.x (or a tested compatible version) and connectivity to artifact repositories for initial plugin downloads.
- No database, Docker, Spring Boot, or external service accounts required.

Structure:

~~~text
execution-inheritance-lab/
├── pom.xml
└── app/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                └── dev/
                    └── example/
                        └── App.java
~~~

Root `pom.xml` is both parent and aggregator with `packaging=pom`. Child `app` declares `<parent>` pointing to root.

### 8.2. Complete Parent POM

Create `execution-inheritance-lab/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>execution-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.4.1</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>

                <executions>
                    <!-- Shared execution whose target the child will replace -->
                    <execution>
                        <id>common-banner</id>
                        <phase>validate</phase>
                        <goals><goal>run</goal></goals>
                        <configuration>
                            <target>
                                <echo message="PARENT COMMON"/>
                            </target>
                        </configuration>
                    </execution>

                    <!-- Execution shared intact -->
                    <execution>
                        <id>shared-hook</id>
                        <phase>validate</phase>
                        <goals><goal>run</goal></goals>
                        <configuration>
                            <target>
                                <echo message="PARENT SHARED HOOK"/>
                            </target>
                        </configuration>
                    </execution>

                    <!-- Execution that runs only on the parent project -->
                    <execution>
                        <id>parent-only</id>
                        <inherited>false</inherited>
                        <phase>validate</phase>
                        <goals><goal>run</goal></goals>
                        <configuration>
                            <target>
                                <echo message="PARENT ONLY"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Analysis:

1. `common-banner` has a stable ID, phase `validate`, goal `run`, and target printing `PARENT COMMON`.
2. `shared-hook` is in the same plugin with a different ID, inherited by default.
3. `parent-only` sets `inherited=false` on the **execution** so it does not propagate to the child.
4. `pluginManagement` manages Compiler/JAR/Clean versions for the Java build; those are not AntRun executions.
5. A parent with `pom` packaging can still run **AntRun executions bound to `validate`**, even with no Java sources at the root.

### 8.3. Complete Child POM

Create `execution-inheritance-lab/app/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>execution-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>

                <executions>
                    <!-- Same ID as parent: replace the entire target -->
                    <execution>
                        <id>common-banner</id>
                        <configuration>
                            <target combine.self="override">
                                <echo message="CHILD OVERRIDES COMMON"/>
                            </target>
                        </configuration>
                    </execution>

                    <!-- Different ID: new execution added by child -->
                    <execution>
                        <id>child-only</id>
                        <phase>validate</phase>
                        <goals><goal>run</goal></goals>
                        <configuration>
                            <target>
                                <echo message="CHILD EXTRA"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Why `<phase>` and `<goals>` are intentionally omitted in `common-banner` of the child: they are retained from the parent execution with the same ID after merging. The modification is only in `target`.

There is no `<version>` on AntRun in the child because the version is already in the parent. `child-only` has its own ID and full phase/goals, because it is a new execution rather than a customization of a parent execution.

### 8.4. Runnable Java file

Create `app/src/main/java/dev/example/App.java`:

~~~java
package dev.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Execution inheritance demo: " + (7 + 5));
    }
}
~~~

Commands from the root directory `execution-inheritance-lab`:

~~~bash
mvn -B -ntp -f app/pom.xml clean package
java -cp app/target/classes dev.example.App
~~~

With JDK 17+ and a successful build, the **exact stdout from the final Java command**:

~~~text
Execution inheritance demo: 12
~~~

The `mvn clean package` command also prints lifecycle logs, AntRun echoes, and other goals. Do not treat the Java line above as the entire Maven stdout.

### 8.5. Verifying merged executions on the child only

From the lab root:

~~~bash
mvn -B -ntp -f app/pom.xml validate
~~~

Messages to look for in the log:

~~~text
CHILD OVERRIDES COMMON
PARENT SHARED HOOK
CHILD EXTRA
~~~

The three messages may be printed with `[echo]` prefixes and plugin headers. **There is no `PARENT COMMON` message from the matching-ID execution** and **no `PARENT ONLY` in the child project**.

Comparison:

| ID | Source | In child's effective POM? | Effect |
| --- | --- | --- | --- |
| `common-banner` | Parent + child with same ID | Yes, one execution | `CHILD OVERRIDES COMMON` |
| `shared-hook` | Parent only | Yes | `PARENT SHARED HOOK` |
| `parent-only` | Parent, `inherited=false` | No | Does not run in child |
| `child-only` | Child only | Yes | `CHILD EXTRA` |

This is directly observable evidence of **same-ID merge**, **different-ID addition**, and **`inherited=false`**.

### 8.6. Comparing with a reactor build from the root

Run:

~~~bash
mvn -B -ntp -f pom.xml validate
~~~

This command can process **both the parent project and the child module** in the reactor. In the parent's log block, you can see:

~~~text
PARENT COMMON
PARENT SHARED HOOK
PARENT ONLY
~~~

In `app`'s block, look for:

~~~text
CHILD OVERRIDES COMMON
PARENT SHARED HOOK
CHILD EXTRA
~~~

Because `PARENT ONLY` is designed to run on the parent, its appearance in the **overall reactor log** does not prove it leaked into the child. Always verify the project name next to the execution header.

### 8.7. Exporting the child's effective POM

From the lab root:

~~~bash
mvn -B -ntp -f app/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=app-effective-pom.xml
~~~

`help:effective-pom` outputs the model after inheritance/profile interpolation. `-Dverbose=true` (supported since Help Plugin 3.2.0) adds XML comments showing element origins. The path `app-effective-pom.xml` is relative; the output location depends on the goal/project context, so check the log or use an absolute path when needed.

Inside the XML file, locate:

~~~text
project
  build
    plugins
      plugin[maven-antrun-plugin]
        executions
          common-banner
          shared-hook
          child-only
~~~

`common-banner` has phase `validate` and goal `run` from the parent, while its `target` prints `CHILD OVERRIDES COMMON`. `parent-only` is absent from `app`'s effective executions. If the file contains that plugin inside `pluginManagement`, do not confuse it with the list of plugins actually used in `build/plugins`.

### 8.8. Identifying execution headers

In Maven 3.9.x, log headers typically look like:

~~~text
--- maven-antrun-plugin:3.1.0:run (common-banner) @ app ---
--- maven-antrun-plugin:3.1.0:run (shared-hook) @ app ---
--- maven-antrun-plugin:3.1.0:run (child-only) @ app ---
~~~

This is an **identification pattern**, not a required verbatim output. Loggers, console styles, Maven core, and plugin versions can alter display formatting. What you need to verify is **plugin coordinates, execution ID, and running project**.

## 9. Controlled Modification Experiments

### 9.1. Changing the child's ID without adding phase/goal

In `app/pom.xml`, change `<id>common-banner</id>` to `<id>different-banner</id>` without changing other configuration.

Then Maven no longer merges with the parent's `common-banner` execution. Parent `common-banner` continues to be inherited; the new `different-banner` execution **lacks `<phase>` and `<goals>`** in the child POM, so you cannot assume it will run during `mvn validate`.

**This is a trap:** a different ID creates an additional execution model entry, but whether it runs still depends on phase/goal. To prove two runs occur, supply the full execution:

~~~xml
<execution>
    <id>different-banner</id>
    <phase>validate</phase>
    <goals><goal>run</goal></goals>
    <configuration>
        <target><echo message="CHILD SECOND BANNER"/></target>
    </configuration>
</execution>
~~~

Then parent `common-banner` and child `different-banner` are two independent executions, both bound to `validate`; normally both `PARENT COMMON` and `CHILD SECOND BANNER` will appear.

### 9.2. Keeping the ID while changing the phase

In the child's `common-banner` execution, add:

~~~xml
<phase>verify</phase>
~~~

Keep `<id>common-banner</id>` and the new target. Checking the effective POM, you expect the execution to move to the `verify` phase. Run `mvn -f app/pom.xml validate` to see that this specific execution does not run at `validate`; run `mvn -f app/pom.xml verify` to see it run upon reaching `verify`. Other executions at `validate` still run when Maven proceeds to `verify`.

### 9.3. Removing `combine.self`

Change:

~~~xml
<target combine.self="override">
    <echo message="CHILD OVERRIDES COMMON"/>
</target>
~~~

to:

~~~xml
<target>
    <echo message="CHILD OVERRIDES COMMON"/>
</target>
~~~

With default merging, Maven merges XML structure by element name. Having `echo` tags with the same name inside an Ant target can produce results different from what you expect. **Export the effective POM and run the target**; do not deploy this change to production without verifying side effects. `combine.self="override"` in the lab clarifies the intent to **replace the entire target**.

### 9.4. Removing `inherited=false` on `parent-only`

In the parent, delete `<inherited>false</inherited>` from the `parent-only` execution. It returns to the default inherited state and can appear and run in the child on `validate`. After reverting, the execution is blocked in the child again while still able to run in the parent.

### 9.5. Moving the whole plugin into `pluginManagement`

Try moving the `maven-antrun-plugin` entry in the parent from `build/plugins` into `build/pluginManagement/plugins`. Now the parent only **manages** the plugin; it no longer declares a direct build plugin to run AntRun goals on the parent project. Because the lab child **still declares AntRun** in `build/plugins`, managed settings/executions can apply to the plugin used in the child.

If you also remove the AntRun entry from the child's `build/plugins`, do not expect `antrun:run` to run automatically at `validate`. This clearly verifies the difference between **`pluginManagement`** and **actually used `plugins`**.

### 9.6. Setting `inherited=false` at plugin level

When the parent sets `<inherited>false</inherited>` directly under the plugin, the child no longer receives the plugin declaration via normal inheritance. If the child still wants to use AntRun, it needs its own configuration or version management via `pluginManagement`. This is a **much broader** measure than blocking a single `parent-only` execution.

### 9.7. Reverting the POM and running verification

After each experiment, revert modified fragments back to the original POMs in Section 8 and run:

~~~bash
mvn -B -ntp -f app/pom.xml validate
mvn -B -ntp -f app/pom.xml clean package
~~~

Do not draw conclusions from a stale output file or a previous log; for executions that generate code/resources, confirm the real effect on artifacts after a clean build.

## 10. Multi-Level Inheritance: Grandparent, Parent, and Child

A large organization often has:

~~~text
company-parent (POM)
      |
      v
service-parent (POM)
      |
      v
payment-service (JAR)
~~~

Suppose grandparent defines `security-check` at `validate`, parent declares the same `security-check` to add some parameters, and child declares the same ID to replace the target. Maven can merge them across **multiple levels of the parent chain**, yielding one logical execution with ID `security-check` and final phase/goal/config.

If parent sets `<inherited>false</inherited>` on the execution, it can block propagating that effect down to the next level. If child declares `security-check-v2` instead of `security-check`, it can create an extra execution. If any level uses `combine.children="append"` or `combine.self="override"`, the XML attributes can also be inherited and affect lower levels.

Therefore, before making edits, determine:

- Which parent is actually resolved (exact GAV and `relativePath`).
- Which POM contains the original execution.
- Whether executions at each level share the same ID or differ.
- Which level sets `inherited=false`.
- Which profiles are active and whether they add executions.
- Which XML sections use `combine.*` and at which level they are merged.

**Do not modify a shared parent just because one child fails without checking the impact on other children.** A parent execution may serve multiple modules for different purposes.

## 11. Profiles Can Add Executions, Though Profiles Themselves Are Not Inherited as a Whole

A profile can add a build plugin when active:

~~~xml
<profiles>
    <profile>
        <id>ci-checks</id>
        <activation>
            <property>
                <name>ci.checks</name>
                <value>true</value>
            </property>
        </activation>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-antrun-plugin</artifactId>
                    <executions>
                        <execution>
                            <id>ci-banner</id>
                            <phase>validate</phase>
                            <goals><goal>run</goal></goals>
                            <configuration>
                                <target>
                                    <echo message="CI PROFILE ACTIVE"/>
                                </target>
                            </configuration>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
~~~

This is an **analysis fragment**, not a complete POM. When the `ci-checks` profile is active in the POM containing it, the profile's effects are applied to the model. If the plugin/execution is inherited, the child can receive that effect; however, the profile itself is not inherited intact as a profile object.

If an execution introduced by a profile has the same ID as an execution in the POM/parent, it can participate in ID-based merging. Thus, two environments using the exact same POM files but different active profiles can produce different effective executions.

Check:

~~~bash
mvn -B -ntp -f app/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp -f app/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=app-effective-pom.xml
~~~

If the actual build command includes `-Pci-checks` or `-Dci.checks=true`, reproduce them in your diagnostic commands. Do not use an effective POM generated without the profile to conclude about CI behavior when the profile is enabled.

## 12. Default Executions and Execution Order

Some execution IDs appearing in logs/effective models are **Maven lifecycle defaults**, for example:

~~~text
default-compile
default-testCompile
default-test
default-jar
default-cli
~~~

They differ from the `default` ID of an execution in the POM that omits `<id>`. When Maven uses `packaging=jar`, certain goals like `compiler:compile` are already bound to the lifecycle. Hence adding a new `compiler:compile` execution at the `compile` phase can cause the goal to **run an extra time**.

If you only want to change the Java release, you should usually use:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

and set an appropriate Compiler Plugin version, rather than declaring a second compiler execution yourself.

Within the same phase:

- Packaging can supply default goals.
- Parent and child can supply their own executions.
- One plugin can have multiple executions in the same phase.
- Profiles can add executions when active.

Maven typically runs goals from packaging bindings before goals added via the POM. For executions with different IDs, parent before child is the principle stated in plugin configuration docs. Still, the **final order** also depends on lifecycle, plugins, execution order, and Maven version; do not use ID naming to "force order" if plugins/phases do not guarantee it.

If one task must run after another task, choose the appropriate phase and execution strategy, then verify via logs/tests rather than hoping alphabetical order of IDs decides it.

## 13. Common Errors and How to Diagnose Them

### 13.1. Goal runs twice instead of once

**Symptom:** the log shows two execution headers for the same goal, or an output file is written twice.

**Cause:** parent execution has ID `generate-code`, and child creates a new execution with ID `generate-code-child`. Because the IDs differ, both can exist.

**Fix:** if you intend to **modify the inherited execution**, use the **same ID**. If you genuinely need two executions, keep different IDs and ensure outputs do not collide.

### 13.2. Parent execution is missing in the child

Check:

1. Does the child have `<parent>` with the right GAV/`relativePath`?
2. Is the plugin in `build/plugins` or only `pluginManagement`?
3. Does the plugin or execution have `inherited=false`?
4. Is the profile containing the execution active?
5. Does the execution have valid phase/goals?
6. Did the Maven command reach that phase?
7. Are you reading the log of the **right module**?

Do not copy the entire parent POM into the child as a first resort; that defeats centralized management.

### 13.3. Parent-only execution leaks down to the child

**Cause:** missing `<inherited>false</inherited>` on the execution or plugin.

**Fix:** add `inherited=false` at the **right level**. If other shared executions remain, block inheritance on the parent-only execution, not on the entire plugin.

### 13.4. Seeing `PARENT ONLY` in the root log even though inheritance is blocked

**Cause:** the root reactor executes the **parent project itself**. `inherited=false` does not disable an execution on the parent.

**Fix:** inspect project headers; check `mvn -f app/pom.xml validate` and the child's effective POM.

### 13.5. Child edits XML yet retains parent parameters

**Cause:** default merging preserves XML elements the child did not replace.

**Fix:** use `combine.self="override"` on the element to replace wholesale, or explicitly declare all fields to override; then inspect the effective POM.

### 13.6. Child adds a list yet parent items disappear

**Cause:** default XML merging does not unconditionally append repeated elements.

**Fix:** check `combine.children="append"` on the list element, while verifying whether the plugin supports those semantics.

### 13.7. Child changes phase yet goal does not run when expected

**Cause:** same-ID execution received a new phase, or the execution lacks goals, or Maven did not run up to that phase.

**Fix:** inspect effective execution `phase` and `goals`, check the plugin descriptor for default phase if omitted, and invoke a command reaching that phase.

### 13.8. Only `pluginManagement` exists and goal does not run

**Cause:** managing a plugin does not automatically activate every goal.

**Fix:** declare the plugin in `build/plugins` or use an appropriate binding. For plugins bound by default through packaging, check effective version/config instead of assuming redeclaration is always required.

### 13.9. Same plugin declared twice in the same POM

**Cause:** the author created two `<plugin>` entries with the same `groupId`/`artifactId` to split executions.

**Fix:** consolidate into **one plugin declaration** with multiple `<execution>` IDs. Maven 3 commonly warns on duplicate plugin declarations and Maven 4 validates more strictly.

### 13.10. Two executions of the same plugin omit IDs

**Cause:** both use the default ID `default`, easily causing a collision.

**Fix:** use meaningful, unique IDs within the same plugin of the same POM.

### 13.11. Local build differs from CI

Check Maven Wrapper, JDK, parent version, profiles, CLI `-D`/`-P`, `.mvn/maven.config`, and plugin versions. In particular, compare the **effective POM** after merging, not just the child POM file.

### 13.12. Execution appears in effective POM yet has no effect

The effective POM reflects the **configuration model**; it does not prove the goal was invoked, the phase ran, or the plugin processed parameters as expected. Inspect goal logs and actual output. If a goal is skipped due to a property/CLI flag or conditional failure, the execution can still appear in the model.

## 14. Repeatable Investigation Workflow

**Step 1 — confirm environment and project:**

~~~bash
mvn -version
mvn -B -ntp -f app/pom.xml validate
~~~

Ensure the right Maven core, JVM, and POM.

**Step 2 — identify the plugin and execution in question:**

~~~text
plugin = org.apache.maven.plugins:maven-antrun-plugin:3.1.0
execution id = common-banner
phase = validate
goal = run
~~~

**Step 3 — export the effective POM with source annotations:**

~~~bash
mvn -B -ntp -f app/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=app-effective-pom.xml
~~~

**Step 4 — inspect the exact XML branch:** `project/build/plugins/plugin/executions/execution` for the right plugin. If `pluginManagement` is present, compare the managed config branch separately.

**Step 5 — trace parents and profiles:** check parent GAV/`relativePath`, same/different execution IDs, `inherited`, `combine.*`, and active profiles.

**Step 6 — evaluate behavior:** run the appropriate phase and inspect per-module output/logs. If the execution generates files, verify the new artifact was actually created, not just `BUILD SUCCESS` in the log.

**Step 7 — make a minimal change:** adjust the exact ID/phase/configuration/inheritance instead of copying whole POMs.

**Step 8 — final verification:** re-export the effective POM, run `validate` or `verify`, and compare results. For the Java 17 lab, run `clean package` and the Java `main` class to verify the build is unaffected.

## 15. Practice Exercises with Answers

**A — different IDs:** Parent has `prepare-A` at `generate-sources`, child has `prepare-B` at the same phase/goal. Can the child have both?

**Answer:** yes, if both executions apply and the phase/goal targets are valid. Because their IDs differ, they do not automatically merge into one.

**B — same ID:** Parent and child both declare `prepare-A`, and child only edits configuration. Does it run twice by default?

**Answer:** no. Maven merges by ID within the same plugin and gives child configuration precedence on matching elements; check the effective POM to see what remains from the parent.

**C — `inherited=false`:** Parent has `root-only` with `inherited=false`. When `mvn validate` from root logs `root-only`, does it mean the child received it?

**Answer:** not necessarily. That may be the parent project's own execution; inspect `-f app/pom.xml` and the child's effective POM.

**D — default merge:** Parent has `<options><strict>true</strict><lang>en</lang></options>`, child declares `<options><lang>vi</lang></options>`. Does `strict` remain?

**Answer:** under default XML merging, `strict` can be kept from the parent while `lang` comes from the child. To discard the entire parent block, use `combine.self="override"` on `options`.

**E — appending lists:** Child wants to keep parent's two `<item>` elements and add one more item. What should be used?

**Answer:** `combine.children="append"` on the appropriate list element; still verify that the plugin receives the list in the right order.

**F — `pluginManagement`:** Parent manages an AntRun execution in `pluginManagement`, and child does not use AntRun via `build/plugins` or a binding. Is AntRun guaranteed to run on `mvn validate`?

**Answer:** no. Management does not equal activation.

**G — parent/aggregator:** Root has `<modules>`, yet child has no `<parent>`. Are plugin executions inherited automatically?

**Answer:** no. `<modules>` defines reactor membership; `<parent>` establishes the inheritance relationship.

**H — duplicate IDs:** Two executions of one plugin in the same POM both omit IDs. Does Maven assign unique IDs automatically?

**Answer:** do not assume so; the default ID is `default`, which can collide and cause a validation error. Set explicit IDs.

**I — default compile:** A `jar` project already has the `compiler:compile` binding, and someone adds a new execution for the same goal at the `compile` phase. Can the compiler run twice?

**Answer:** yes. To change Compiler Plugin version or Java release, use proper plugin management/configuration instead of adding an execution just to change parameters.

**J — experiment:** With the two sample POMs, run `mvn -f app/pom.xml validate`. Which lines do you look for?

**Answer:** `CHILD OVERRIDES COMMON`, `PARENT SHARED HOOK`, and `CHILD EXTRA`. Do not expect `PARENT ONLY` in the child's log.

## 16. Checklist Before Merging Parent POM Changes

- [ ] Distinguished parent inheritance from reactor aggregation.
- [ ] Identified the exact plugin `groupId`/`artifactId`/`version`.
- [ ] Each execution has a meaningful ID unique within the same plugin of the same POM.
- [ ] Child uses the same ID when modifying a parent execution, and a different ID when intentionally adding an execution.
- [ ] Inspected `phase`/`goals`/configuration after merging, rather than reading only the child POM.
- [ ] Distinguished `inherited=false` at plugin level vs. execution level.
- [ ] Did not confuse root/parent logs with child module logs.
- [ ] Considered `combine.self="override"` when wanting to replace an entire XML element.
- [ ] Considered `combine.children="append"` and plugin semantics when wanting to append a list.
- [ ] Distinguished `build/plugins` from `build/pluginManagement`.
- [ ] Accounted for active profiles and other parent levels.
- [ ] Did not add goals already bound by packaging unless intentionally adding extra runs.
- [ ] Exported `help:effective-pom -Dverbose=true` for the exact module.
- [ ] Matched execution IDs in logs against the effective POM and checked actual outputs.
- [ ] Tested on CI Maven/JDK versions and checked for side effects.
- [ ] When changing a shared parent, evaluated the impact on all inheriting modules.

## 17. Official Apache Maven Documentation

1. [Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): execution IDs, hierarchy merging, execution ordering.
2. [POM Reference](https://maven.apache.org/pom.html): plugin/execution inheritance, `combine.children`, `combine.self`, `pluginManagement`.
3. [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): project inheritance, merging plugin executions, aggregation.
4. [Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, goals, default packaging bindings, execution order.
5. [Maven Model 3.9.9](https://maven.apache.org/ref/3.9.9/maven-model/maven.html): execution ID, phase, goals, `inherited`, configuration.
6. [Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): exporting effective model and source annotations.
7. [Maven Help Plugin — help:active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html): inspecting active profiles.
8. [Maven AntRun Plugin 3.1.0 — Usage](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/usage.html): `run` goal and Ant `target`/`echo`.
9. [Maven AntRun Plugin 3.1.0 — Target attributes](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/examples/tasksAttributes.html): configuring Ant targets.
