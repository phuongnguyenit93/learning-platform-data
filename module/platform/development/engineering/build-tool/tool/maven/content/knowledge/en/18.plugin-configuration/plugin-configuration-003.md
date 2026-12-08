# Maven Plugin: executions, execution id, phase, and goals List

## 1. Why Do Plugins Need Execution Configuration?

A Maven build is coordinated by a **lifecycle**, where each lifecycle has **phases** (processing milestones), and at each phase one or more **plugin goals** (actual tasks provided by a plugin) can run. Each plugin can provide multiple goals; for example, the Maven Compiler Plugin has `compile` and `testCompile`, while the Maven JAR Plugin has `jar` and `test-jar`.

When you want Maven to **automatically invoke a goal during the build**, you typically configure **`<build><plugins><plugin><executions>`** in `pom.xml`. An execution describes: **which goal is invoked, at which phase, with what configuration, and what ID identifies it**.

Minimal structural example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <version>3.2.0</version>
            <executions>
                <execution>
                    <id>say-hello</id>
                    <phase>initialize</phase>
                    <goals>
                        <goal>run</goal>
                    </goals>
                    <configuration>
                        <target>
                            <echo message="Hello from initialize"/>
                        </target>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is **only an XML snippet inside `<project>`**, not a complete POM file. With the plugin in this example, running `mvn initialize` or any phase after `initialize` in the **default lifecycle** will trigger the `say-hello` execution, provided Maven and the plugin resolve successfully.

**Key takeaway:** an `execution` is not a new phase. It is a **configuration binding a goal to the build process**, using a phase that already exists in the lifecycle. `id` is only an identifier name for the execution; `goals` is a list of goal names belonging to the **plugin being declared**, not a list of phases.

## 2. Glossary Table: plugin, goal, phase, execution

| Concept | Role | Example |
| --- | --- | --- |
| **Lifecycle** | Process containing ordered phases | `default`, `clean`, `site` |
| **Phase** | A processing milestone; may have 0, 1, or multiple goals | `initialize`, `compile`, `test`, `package` |
| **Plugin** | Artifact providing a set of goals | `maven-antrun-plugin` |
| **Goal** | Specific task of a plugin | `antrun:run`, `compiler:compile` |
| **Execution** | A configured way to run one or more goals during the build | `<execution>...` |
| **Execution ID** | Name distinguishing executions of the same plugin, aiding merge/inheritance and logging | `<id>say-hello</id>` |
| **Execution phase** | Lifecycle milestone to which the goal is attached | `<phase>initialize</phase>` |
| **Goals list** | List of the plugin's goals executed when the execution runs | `<goals><goal>run</goal></goals>` |
| **Configuration** | Configuration parameters for the plugin or a specific execution | `<target><echo .../></target>` |

Three common points of confusion:

1. **`<goal>` only writes the goal name**, e.g., `run`. Do not write `<goal>antrun:run</goal>`: Maven already knows the plugin from `<artifactId>maven-antrun-plugin</artifactId>`.
2. **`<phase>` must be a valid Maven phase** such as `initialize` or `prepare-package`, not a goal name like `run`.
3. **`<id>` is chosen by the POM author**, such as `announce-initialize`. It does not need to match the phase or goal name, and it does not tell Maven when to run on its own.

## 3. Standard XML Structure of a Plugin with Multiple Executions

One plugin can contain **multiple executions**:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.2.0</version>

    <executions>
        <execution>
            <id>first-job</id>
            <phase>initialize</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="First job"/>
                </target>
            </configuration>
        </execution>

        <execution>
            <id>second-job</id>
            <phase>prepare-package</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="Second job"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is a **`<plugin>` snippet to insert into `<build><plugins>`**, not a standalone POM. The first execution runs when the default lifecycle reaches `initialize`; the second execution runs when it reaches `prepare-package`. Both use the `run` goal but with **separate configurations**.

XML rules:
- `<executions>` contains **multiple** `<execution>` elements.
- Each `<execution>` contains `<id>`, usually `<phase>`, a `<goals>` list, and `<configuration>` if the goal needs it.
- `<goals>` has one or more `<goal>` elements.
- `<configuration>` can be placed at the **plugin level** (shared) and/or **execution level** (customized individually).
- Every execution belongs to the **immediately enclosing plugin declaration**; do not nest a `<plugin>` inside `<execution>`.

Do not redeclare the same plugin in `<build><plugins>` as two duplicate `groupId/artifactId` blocks just to have two executions. The right way is **one plugin, multiple executions**. Maven 3 may warn on duplicate plugin declarations; Maven 4 validates more strictly.

## 4. Phase Controls When a Goal Runs

In Maven's **default lifecycle**, key milestones in order are:

```text
validate
   |
initialize
   |
generate-sources
   |
process-resources
   |
compile
   |
test-compile
   |
test
   |
prepare-package
   |
package
   |
verify
   |
install
   |
deploy
```

This is only **some prominent phases**, not an exhaustive list. Between these milestones are many other phases. When running `mvn package`, Maven walks through phases from `validate` to `package` in order; at each phase that has bound goals, Maven runs them.

Example execution at `initialize`:

```xml
<execution>
    <id>prepare-environment</id>
    <phase>initialize</phase>
    <goals>
        <goal>run</goal>
    </goals>
    <configuration>
        <target>
            <echo message="Preparing build environment"/>
        </target>
    </configuration>
</execution>
```

When executed:
- `mvn validate`: has **not reached** `initialize`, so this execution does not run.
- `mvn initialize`: reached `initialize`, the execution runs.
- `mvn test`: passes through `initialize` on the way to `test`, the execution runs.
- `mvn package` or `mvn verify`: also passes through `initialize`, the execution runs.

**An execution does not run only when you type that exact phase name.** It runs whenever the lifecycle **passes through** the bound phase, unless skipped by plugin configuration or the build fails before reaching it.

### Do not confuse the `clean` lifecycle

`mvn clean` belongs to the **clean lifecycle**, which does not automatically run `initialize` of the default lifecycle. `mvn clean package` requests **two things in order**: run up to `clean` in the clean lifecycle, then run up to `package` in the default lifecycle.

You should not bind a source-processing goal to the `clean` phase if its real target belongs to the default lifecycle. Always pick the phase based on **when inputs are available and when outputs are needed**, avoiding producing artifacts too early or too late.

## 5. `execution id`: Identification, Logging, and Inherited Configuration

An execution ID should have a concrete, meaningful name:

```xml
<id>generate-client-sources</id>
```

It serves three main roles:

1. **Distinguishing multiple executions of the same plugin within the same POM.** For example, `announce-initialize` vs. `announce-prepare-package`.
2. **Aiding identification when reading Maven logs.** Plugin log lines typically include the execution ID in parentheses, e.g., `(announce-initialize)`.
3. **Acting as a key when Maven merges configurations across parent/child POMs or profiles**: executions with the same ID can be matched for merge/override per Maven model rules, whereas different IDs create separate executions.

**Note on uniqueness:** execution IDs must be **unique among executions of the same plugin within a single POM**. It does not have to be globally unique across the repository: different plugins can both have an ID `verify-metadata`; a child POM can intentionally use the same ID as a parent execution to refine inherited configuration.

Do not give every execution the same ID `default`. Meaningful IDs make debugging easier and avoid collisions when parents or profiles add executions.

### Example of parent/child using the same ID

A parent POM can define an execution:

```xml
<execution>
    <id>check-generated-files</id>
    <phase>verify</phase>
    <goals>
        <goal>run</goal>
    </goals>
</execution>
```

A child POM wanting to change some execution parameters **can use the same ID** `check-generated-files` in the same plugin. Maven applies **model merge rules** to the parent/child declaration rather than creating an independent extra execution by default. An execution with a **different** ID will be kept as a separate execution.

This is only a **structural/merge** example: in practice, the `antrun:run` goal still needs an appropriate `target` configuration if it is to perform work. Do not copy this parent snippet as a complete build.

If you do not want a parent plugin/execution passed down to children, Maven also supports `<inherited>false</inherited>` where appropriate. Read the Effective POM to determine accurately what is actually inherited, because configuration merging can be more granular than "child replaces everything from parent."

## 6. The `goals` List: One Execution Can Do Multiple Tasks

The `<goals>` element contains **goal names** of the plugin:

```xml
<goals>
    <goal>tree</goal>
    <goal>analyze-only</goal>
</goals>
```

The two goals above belong to the **Maven Dependency Plugin** (`maven-dependency-plugin`), not AntRun. Complete example of binding **two real goals of the same plugin** to one phase:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-dependency-plugin</artifactId>
    <version>3.11.0</version>
    <executions>
        <execution>
            <id>verify-dependency-usage</id>
            <phase>verify</phase>
            <goals>
                <goal>tree</goal>
                <goal>analyze-only</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is an **optional configuration snippet for `<build><plugins>`**, not part of the main lab POM. It requests goals `dependency:tree` and `dependency:analyze-only` to run when the lifecycle reaches `verify`, in the order declared inside `<goals>`. Results may warn about unused or undeclared dependencies; both goals require Maven to resolve the Dependency Plugin and project dependencies.

**Distinguishing two ways to organize:**
- **One execution, multiple goals**: use when goals share the same phase milestone, ID, and shared configuration.
- **Multiple executions for the same plugin**: use when goals need to run in **different phases**, or in the same phase but need **different configuration/ID**, or when you want explicit control over ordering.

You cannot put an arbitrary name inside `<goal>` like `build-everything` if the plugin does not provide that goal. Check the plugin descriptor/docs for valid goals.

## 7. Plugin-Level Configuration vs. Execution-Level Configuration

Example of a plugin with shared configuration:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.2.0</version>

    <configuration>
        <skip>false</skip>
    </configuration>

    <executions>
        <execution>
            <id>announce-step-a</id>
            <phase>initialize</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="Step A"/>
                </target>
            </configuration>
        </execution>
        <execution>
            <id>announce-step-b</id>
            <phase>prepare-package</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="Step B"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
```

Meaning:
- The plugin level contains `skip=false`, shared across applicable invocations.
- Execution `announce-step-a` has its own Ant `target`.
- Execution `announce-step-b` has a different Ant `target`.
- If the same parameter appears at both levels, execution-level configuration can override/merge the shared configuration according to Maven rules and parameter type. Do not assume "copy-overwrites the entire XML" for every complex element.

**Avoid changing global configuration just to fix one execution** if the plugin is used across multiple phases. When runs need to differ, configuring on the specific `<execution>` is usually easier to understand.

An important warning: `<configuration>` holds parameters of a **specific goal/plugin**. Not every plugin has `skip` or `target`. The tags above are valid for AntRun Plugin in the example, not universal tags for all Maven plugins.

## 8. Complete Java 17 Hands-on Example with Three Executions

To observe **ID, phase, and goal ordering** in the log, we create a small Java application and bind three executions of **Apache Maven AntRun Plugin 3.2.0**. AntRun provides the `run` goal, taking an Ant `target` containing tasks such as `echo`.

The executions:
- `announce-initialize` runs at `initialize`;
- `announce-prepare-a` runs at `prepare-package`;
- `announce-prepare-b` also runs at `prepare-package` but appears **after** `announce-prepare-a` in the POM.

### 8.1. Project structure

```text
maven-executions-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/example/executions/App.java
```

The Java file must be placed in the proper package directory `com/example/executions`. The example uses JDK 17+, Maven 3.9.x (or a version meeting AntRun Plugin requirements), and access to download plugins from a repository if not cached.

### 8.2. Complete `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>maven-executions-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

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
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.2.0</version>
                <executions>
                    <execution>
                        <id>announce-initialize</id>
                        <phase>initialize</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo message="LAB initialize: announce-initialize"/>
                            </target>
                        </configuration>
                    </execution>

                    <execution>
                        <id>announce-prepare-a</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo message="LAB prepare-package: announce-prepare-a"/>
                            </target>
                        </configuration>
                    </execution>

                    <execution>
                        <id>announce-prepare-b</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo message="LAB prepare-package: announce-prepare-b"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

This is a **complete POM**; there is no need to wrap it in an outer `<project>` or `<build>`.

Constraints:
- `jar` packaging binds default Maven goals to `compile`, `test`, and `package`.
- Maven Compiler Plugin has a pinned version and uses Java release `17`.
- Maven Surefire Plugin has a pinned version. Since the example has no test sources, it may report no tests to run; this is not an AntRun execution error.
- Maven JAR Plugin has a pinned version to build the main JAR.
- AntRun Plugin 3.2.0 has a pinned version and appears **once** in `<plugins>`, containing **three executions** with distinct IDs.
- Each execution configures its own `<target><echo>` so the log has clear observable markers.
- The two executions at `prepare-package` are listed in order A then B; they run in that order in the standard Maven 3 model.

### 8.3. `src/main/java/com/example/executions/App.java`

```java
package com.example.executions;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Java 17 execution demo");
    }
}
```

This is complete Java 17 code. The class does not use AntRun directly: AntRun runs during the **Maven build**, whereas the Java program runs separately after compilation. That separates "plugin log lines" from "application stdout".

### 8.4. Running `validate`

```bash
mvn -B -ntp validate
```

Expected result: Maven processes the POM up to the `validate` phase; there are **no** AntRun `LAB initialize` or `LAB prepare-package` messages because it has not reached `initialize`.

### 8.5. Running `initialize`

```bash
mvn -B -ntp initialize
```

Now Maven passes through `validate` and reaches `initialize`. Execution `announce-initialize` runs; you expect to see the **message content**:

```text
LAB initialize: announce-initialize
```

The content above is only the **marker emitted by Ant `echo`**, not verbatim Maven stdout: the actual log may include `[INFO]`, `[echo]`, plugin/ID lines, and timestamps.

The two executions `announce-prepare-a`/`announce-prepare-b` **have not run yet**.

### 8.6. Running `test`

```bash
mvn -B -ntp test
```

Maven passes through `initialize` to reach `test`, so the **initialize marker appears again in the new Maven invocation**. However, `prepare-package` comes after `test`, so the two prepare-package executions do not appear.

If there are no test classes, Surefire may report "No tests to run"; it can still complete the `test` phase. Do not conclude AntRun failed just because the sample project has no JUnit tests.

### 8.7. Running `package` and observing order

```bash
mvn -B -ntp clean package
```

`clean` deletes old build output in the clean lifecycle, then the default lifecycle runs from the start to `package`. The three AntRun markers **appear in order**:

```text
LAB initialize: announce-initialize
LAB prepare-package: announce-prepare-a
LAB prepare-package: announce-prepare-b
```

These are the **three markers in order of appearance**, not three consecutive lines of raw console output: between them may be many lines of resource, compiler, test, and JAR Plugin logs.

Successful build output typically produces these files:

```text
target/classes/com/example/executions/App.class
target/maven-executions-demo-1.0.0.jar
```

To run the application program, from the directory containing the POM:

```bash
java -cp target/classes com.example.executions.App
```

**Exact stdout of the `java` command:**

```text
Java 17 execution demo
```

Do not use `java -jar target/maven-executions-demo-1.0.0.jar` unless `Main-Class` is configured in the manifest. The sample POM does not configure a manifest main class, so use the classpath as shown above.

### 8.8. Running `verify`

```bash
mvn -B -ntp verify
```

Maven passes through `initialize` and `prepare-package` on the way to `verify`, so the markers above all appear in this run. However, there is **no new execution bound directly to `verify`** in the sample POM; after `package`, Maven still traverses subsequent phases up to `verify`.

Runtime duration, the number of other plugin goals, and dependency download details may vary, but the **execution selection logic by phase** must remain consistent with the configuration.

## 9. In What Order Do Two Executions in the Same Phase Run?

Within the same plugin, Maven allows multiple executions bound to `prepare-package`:

```xml
<execution>
    <id>step-a</id>
    <phase>prepare-package</phase>
    <goals><goal>run</goal></goals>
</execution>
<execution>
    <id>step-b</id>
    <phase>prepare-package</phase>
    <goals><goal>run</goal></goals>
</execution>
```

This is a **structural illustration**: if using AntRun in a runnable POM, each execution needs its corresponding `<configuration><target>...`.

According to Apache Maven, **multiple executions bound to the same phase** are invoked in **declaration order** in the POM, after Maven processes inheritance/model rules appropriately. In the runnable POM, `announce-prepare-a` precedes `announce-prepare-b`, so marker A appears before marker B.

There are several subtleties:
- **Phase order always takes priority first.** An execution in `initialize` runs before `prepare-package` even if written lower down in the XML.
- Within a phase, goals bound by default through packaging may run **before** user-added goals in the POM.
- When there are inherited executions from a parent and executions from a child, Maven must merge the model; distinct executions typically follow **parent before child** order, except when matching IDs merge/override configuration.
- With multiple plugins or different packaging, inspect the **effective model and actual build log**; do not rely on a handwritten XML table to claim an immutable execution order across all Maven versions.
- Maven 4 adds phase ordering syntax with numbers in brackets, such as `test[100]`; **do not bring that syntax into the Maven 3 POM** of this lesson. If targeting Maven 4, read the exact documentation for the version in use.

**Do not create hidden dependencies between two goals** if a plugin can invoke them independently or if changing POM order breaks the result. When one goal needs the output of another goal, choose the proper phase and express the pipeline dependency clearly.

## 10. Omitting `phase`: Does the Goal Have a Default Phase?

An execution can omit `<phase>`:

```xml
<execution>
    <id>attach-extra-artifact</id>
    <goals>
        <goal>test-jar</goal>
    </goals>
</execution>
```

This is **an execution of the Maven JAR Plugin**, not AntRun; it must be placed inside the corresponding `maven-jar-plugin`. The `jar:test-jar` goal has a **default phase of `package`** per plugin metadata, so Maven can bind this execution to `package` even without `<phase>`.

Conversely:
- If a goal **has a default phase**, Maven can use the goal's default phase when the execution omits `<phase>`.
- If a goal **has no default phase** and the execution does not specify `<phase>`, it usually **does not run as part of the normal lifecycle**. The goal can still be invoked directly via CLI.
- Not all goals of a plugin share the same default phase.
- If an execution has multiple goals with different default phases, **specify `<phase>` explicitly** and check the plugin docs instead of guessing from goal names.

Hence a POM-authoring rule: for goals without a clear lifecycle binding or that can bind to multiple phases, **write `<phase>` explicitly** for readable, reproducible behavior. The lesson's AntRun example intentionally sets explicit phases on all three executions.

## 11. Invoking a Phase vs. Invoking a Plugin Goal Directly Are Two Different Things

Example in the lesson POM:

```bash
mvn package
```

This command runs the default lifecycle up to `package`, so the three phase-bound AntRun executions will run along the way.

However:

```bash
mvn antrun:run
```

This command requests the **`run` goal directly**. It does not mean "run all AntRun executions by phase", nor does it invoke the default lifecycle up to `package`. Because `<target>` is placed inside individual executions in the sample POM, a direct invocation without the right configuration may not perform what you expect.

Since Maven 3.3.1, Maven supports invoking a **goal directly with an execution ID** via the `goal@executionId` syntax:

```bash
mvn org.apache.maven.plugins:maven-antrun-plugin:3.2.0:run@announce-initialize
```

This command targets the `announce-initialize` execution and uses its associated configuration. **This is a direct goal invocation**, not a request for Maven to run the entire default lifecycle up to `initialize`; for goals depending on outputs from earlier phases, ensure input conditions are met appropriately.

Comparison:

| Command | Meaning |
| --- | --- |
| `mvn initialize` | Runs from the start of the default lifecycle to `initialize`; runs executions bound to that phase |
| `mvn package` | Runs up to `package`; triggers executions in phases up to/including `package` |
| `mvn antrun:run` | Runs the `run` goal directly, without replaying lifecycle executions by default |
| `mvn antrun:run@announce-initialize` | Directly invokes the goal using the configuration of the matching execution ID |
| `mvn clean package` | Runs the clean lifecycle, then the default lifecycle up to `package` |
| `mvn -B -ntp verify` | Runs up to `verify`; `-B/-ntp` only adjust interactivity/progress display |

Do not use `mvn initialize prepare-package package` as a way to "force" Maven to run once from the start: each phase target is a CLI request that can cause earlier phases to be traversed again; normally **you only need to invoke the final target phase**.

## 12. How Does `pluginManagement` Differ from `build/plugins`?

Two XML regions share plugin tags but have different purposes:

```xml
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

    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-antrun-plugin</artifactId>
            <executions>
                <execution>
                    <id>announce-initialize</id>
                    <phase>initialize</phase>
                    <goals><goal>run</goal></goals>
                    <configuration>
                        <target>
                            <echo message="Managed plugin version"/>
                        </target>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is an illustrative `<build>` snippet, not a complete POM, and **does not need to be added** to the POM in Section 8.

- `<pluginManagement>` manages version, configuration, and execution defaults for a plugin **when the plugin is used**. Putting AntRun here **does not guarantee** a new execution will run in every module.
- `<build><plugins>` is where plugins are declared for use in the project's build. The AntRun execution in the example is placed here, so the `run` goal is bound to the lifecycle.
- For plugins already bound by packaging/lifecycle by default (such as compiler for `jar`), `pluginManagement` can adjust the version/configuration of the invoked plugin.
- A parent POM often uses `pluginManagement` to keep versions consistent across many child POMs; children select needed plugins/executions in `build/plugins`.

To know which plugins and executions are actually present after inheritance/management, use `help:effective-pom` and inspect the build log. Looking at a `pluginManagement` block alone does not prove a goal was invoked.

## 13. Inheritance, Profiles, and Matching Execution IDs

A parent POM can define:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <executions>
        <execution>
            <id>shared-check</id>
            <phase>verify</phase>
            <goals><goal>run</goal></goals>
        </execution>
    </executions>
</plugin>
```

A child POM can define the **same plugin and the same ID** `shared-check` to change `phase`, `configuration`, or fields merged by Maven. If the child POM uses a different ID, it normally creates an **additional execution**, rather than modifying the parent's execution.

Rules:
- **Same ID between parent and child:** Maven matches and merges/overrides the execution via the model builder, with child configuration taking appropriate precedence.
- **Different IDs:** both executions can coexist in the effective model, resulting in two executions.
- **`<inherited>false</inherited>`:** restricts inheritance of the corresponding plugin or execution depending on where it is placed.
- **Profiles:** executions from an active profile can participate in merging; executions in an **inactive** profile are not included in the build simply by appearing in the source POM.

Do not conclude an execution was duplicated or disappeared merely by counting XML blocks in two source POMs. **Generate the effective POM for the exact module and exact active profile set**, then check the phase log to know the outcome.

## 14. Checking Which Executions Maven Actually Uses

### 14.1. Reading normal logs

```bash
mvn -B -ntp clean package
```

Maven typically prints plugin name, version, goal, and execution ID in lines resembling:

```text
--- antrun:3.2.0:run (announce-initialize) @ maven-executions-demo ---
--- antrun:3.2.0:run (announce-prepare-a) @ maven-executions-demo ---
--- antrun:3.2.0:run (announce-prepare-b) @ maven-executions-demo ---
```

This is an **illustrative excerpt**, not verbatim output from a run; `[INFO]` prefixes, formatting, and intervening lines vary by Maven version.

### 14.2. Inspecting the Effective POM

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
```

Look for `maven-antrun-plugin` inside `<build><plugins>` and its `<executions>`. Check ID/phase/goals to verify whether a parent/profile overrode or added unexpected executions.

You can enable verbose mode on a supporting version of the Maven Help Plugin:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-verbose.xml
```

XML comments help trace declaration sources, but **Effective POM is not a record guaranteeing all goals executed successfully**. Goals can be skipped, the build may stop on an error, or the CLI may only run up to an earlier phase. You must inspect the actual command and log.

### 14.3. Inspecting goal metadata

To inspect details about AntRun's `run` goal:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-antrun-plugin -Dgoal=run -Ddetail
```

Goal metadata can list supported parameters, default phase, Maven/JDK requirements, and invocation styles. When considering omitting `<phase>`, **read the default phase entry of that exact goal** instead of guessing from its name.

### 14.4. Debugging when needed

```bash
mvn -X -B -ntp package
```

Debug mode provides extra details on the build plan, goal configuration, and dependencies. **Do not share unfiltered debug logs in public channels**: plugins and environments can print internal repository URLs, properties, or sensitive data.

## 15. Common Configuration Errors and Fixes

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Plugin declared yet goal does not run | Only plugin/version added, missing execution/goals or goal lacks default binding | Add valid `<executions>` and `<goals>` to `build/plugins` |
| Execution has `id` yet Maven does not invoke it | `id` is just a label, `<phase>` is missing and goal lacks default phase | Set `<phase>` properly and check plugin docs |
| `mvn validate` has no AntRun marker | Execution bound to `initialize`, which is after `validate` | Run `mvn initialize` or a later phase |
| `mvn test` does not have `prepare-package` marker | `prepare-package` comes after `test` | Run `mvn package` |
| `announce-prepare-b` marker is missing | Build failed earlier, execution skipped, or POM lacks execution after merge | Inspect error logs, effective POM, and target module |
| `MojoNotFoundException` or goal does not exist | Misspelled `<goal>` or used a goal from another plugin | Check the goal list of the right plugin |
| AntRun cannot find `target` | Configuration at wrong level or goal invoked directly without configured execution | Check `<configuration><target>` and `run@executionId` |
| Execution runs twice unexpectedly | Two different IDs bind goal to phase or CLI invokes multiple phases | Check effective POM, Maven command, and IDs |
| Duplicate execution ID error | Two executions of the same plugin in one POM share an ID | Use distinct IDs or intentional parent-child merge |
| Two plugin blocks with the same `artifactId` | Duplicate plugin declaration in `<plugins>` | Consolidate into one plugin with multiple executions |
| Order in the same phase differs from prediction | Default lifecycle goal, inherited execution, profile, or different Maven version | Inspect effective model and actual log; check POM order |
| Parent configuration not inherited | `<inherited>false</inherited>` or `pluginManagement` not yet activated | Check the child module's effective POM |
| `mvn antrun:run` differs from `mvn package` | Direct goal does not automatically run full lifecycle/bindings | Use appropriate phase or `goal@executionId` |
| Plugin goal failure stops build | Ant task/goal failed or missing dependency/permission | Fix the underlying goal error; do not skip by default to hide failures |
| Maven uses wrong plugin version | Unpinned version or different parent/`pluginManagement` | Pin compatible version and check effective POM |
| `-Pprofile` has execution yet does not run | Profile not active in that run or bound phase not reached | Run `help:active-profiles` with same `-P`, check phase |
| Ran right phase yet Java sources are missing | Code-generation goal bound too late, e.g., after `compile` | Move generator goal to `generate-sources` and add proper source root |

**Be careful when moving phases:** a goal that needs compiled Java classes **should not** be bound to `generate-sources` if its inputs reside in `target/classes`. Conversely, a goal generating sources for the Compiler Plugin must run **before `compile`**, typically at `generate-sources`, and may need a plugin to register the source root. Choose phases by input/output data dependencies, not by how nice the name sounds.

## 16. Principles for Writing Maintainable Executions

1. **ID names express purpose**, e.g., `generate-openapi-client`, `attach-test-fixtures`, `verify-license-header`, rather than `run1`/`run2` when clearer names are possible.
2. **Pin plugin versions** in the POM or parent `pluginManagement` for reproducible builds.
3. **Bind goals to the earliest phase where inputs are ready**, but no earlier.
4. **Do not bind the same goal twice** when packaging already binds it by default unless there is a clear reason: e.g., adding a `compiler:compile` execution can cause duplicate compilation, and `jar:jar` can produce a duplicate main JAR.
5. **Use execution-specific configuration** when each run needs different parameters.
6. **Prefer one plugin declaration with multiple executions**, not duplicate plugin entries.
7. **Set `<phase>` explicitly** if the default phase is unclear; read docs when omitting phase.
8. **Maintain intentional POM order** if multiple executions in the same phase have logical dependencies.
9. **Check parent/profiles** before adding IDs to avoid unintended merges.
10. **Distinguish lifecycle goals from direct CLI goals**: `package` differs from `plugin:goal`.
11. **Test at least two target phases**: one before the execution and one after it to prove the binding is right.
12. **Read logs and Effective POM**, because valid XML does not prove a goal ran.

## 17. Self-Check Exercises

1. Why is `<execution><id>announce-initialize</id>` **not enough** to determine which phase a plugin runs in?
2. In the lesson POM, how many AntRun executions does `mvn validate` run? Why?
3. Does `mvn test` run `announce-prepare-a`? Why?
4. Which AntRun executions does `mvn package` run, and in what order?
5. Why does `mvn clean package` **not** mean `clean` belongs to the default lifecycle?
6. When `<goals>` contains `tree` and `analyze-only`, which plugin do those goals belong to? Why can't these two goals be placed inside AntRun Plugin?
7. What can sharing the same ID `shared-check` in parent and child be used for? How does it differ from using two separate IDs?
8. Why does `<pluginManagement>` not mean an AntRun execution runs in every module?
9. When calling `mvn antrun:run`, does Maven necessarily run the `initialize` and `prepare-package` executions?
10. Under what circumstance can a goal without a declared phase run automatically in the lifecycle?
11. Why should you check `help:effective-pom` in addition to reading the source POM?
12. If a code-generation goal runs after `compile`, what can happen and which phase should it be placed in?

**Summary:** An `<execution>` defines **one binding of plugin goal(s) into the build**, identified by `<id>`, scheduled by `<phase>` (or the goal's default phase when applicable), and specifying work via `<goals>`. You can have **multiple executions per plugin**, multiple goals per execution, and per-execution configuration. Maven executes phases in lifecycle order; executions in the same phase typically follow declaration order and are affected by packaging, parents, and profiles. To verify, use **`mvn <phase>`, build logs, `help:effective-pom`**, and the exact plugin's documentation.

## Official References

- [Apache Maven — Guide to Configuring Plug-ins (executions, id, phase, goals, inheritance)](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Introduction to the Build Lifecycle (phase, goals, ordering)](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven AntRun Plugin 3.2.0 — antrun:run](https://maven.apache.org/components/plugins-archives/maven-antrun-plugin-3.2.0/run-mojo.html)
- [Apache Maven AntRun Plugin — Usage](https://maven.apache.org/plugins/maven-antrun-plugin/usage.html)
- [Apache Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
