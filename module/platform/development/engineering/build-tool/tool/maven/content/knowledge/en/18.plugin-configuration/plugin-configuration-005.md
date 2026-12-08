# Default Bindings, Additional Executions, and the Risk of Duplicate Maven Plugin Runs

## 1. The Core Problem

In Maven, a **build lifecycle** consists of ordered **phases**; each phase can be bound to one or more **plugin goals**. When invoking `mvn package` for a Java project with `packaging=jar`, Maven automatically runs familiar goals such as:

- `resources:resources` to process resources.
- `compiler:compile` to compile main source code.
- `resources:testResources` and `compiler:testCompile` to prepare tests.
- `surefire:test` to run tests.
- `jar:jar` to package the JAR.

Users **do not need to declare all of these goals themselves in `<executions>`**. Maven already attaches them via **default lifecycle bindings** for `jar` packaging.

The risk arises when a developer wants to adjust a parameter such as Java release, test settings, or JAR manifest, and **creates a new execution for the very goal already bound by default**. Maven can execute that goal twice: once from the packaging binding, and once from the added execution. Consequences can include redundant compilation/resource processing, repeated test runs, overwritten outputs, or errors when packaging two main artifacts.

This lesson aims to distinguish:

1. **Default bindings from packaging** vs. **user-declared executions**.
2. **Plugin-level configuration** vs. **execution-level configuration**.
3. **Default execution IDs** like `default-compile` vs. a new ID like `compile-again`.
4. **Truly running twice** vs. **multiple log lines from a multi-module build**.
5. How to extend configuration **intentionally** without causing duplicate build work.

## 2. Lifecycle, Phase, Plugin, Goal, Execution: Five Concepts

| Term | Example | Meaning |
| --- | --- | --- |
| **Lifecycle** | `default`, `clean`, `site` | Sequence of phases serving a build purpose |
| **Phase** | `compile`, `test`, `package` | Ordered milestone in a lifecycle |
| **Plugin** | `maven-compiler-plugin` | Package containing one or more goals |
| **Goal** | `compiler:compile` | Specific task executed by Maven |
| **Execution** | `<execution><id>...` | Way to configure/bind goals to a phase or customize a run |

Example:

~~~bash
mvn clean package
~~~

Here `clean` belongs to the **clean lifecycle**, while `package` is a phase in the **default lifecycle**. Maven executes clean, then walks through the default lifecycle phases up to `package`. Goals bound to the corresponding phases run according to the execution plan.

Another example:

~~~bash
mvn compiler:compile
~~~

This is a **direct goal invocation**, not invoking the `compile` phase, and it **does not automatically run all phases before `compile`** the way `mvn compile` does. This distinction matters greatly if resources or generated sources must be prepared before the compiler runs.

**A phase does not map 1-to-1 to a single goal by default.** Some phases have zero bound goals. Some phases have multiple goals, and a goal can be bound in multiple executions across different phases.

## 3. Default Bindings Depend on Packaging

In the POM:

~~~xml
<packaging>jar</packaging>
~~~

Maven chooses the default binding set for `jar` packaging. If `<packaging>` is omitted, the default for a typical Maven project POM is `jar`.

Table of main bindings in the **default lifecycle** for Maven 3 `jar` packaging:

| Phase | Default-Bound Goal | Typical Execution ID |
| --- | --- | --- |
| `process-resources` | `resources:resources` | `default-resources` |
| `compile` | `compiler:compile` | `default-compile` |
| `process-test-resources` | `resources:testResources` | `default-testResources` |
| `test-compile` | `compiler:testCompile` | `default-testCompile` |
| `test` | `surefire:test` | `default-test` |
| `package` | `jar:jar` | `default-jar` |
| `install` | `install:install` | `default-install` |
| `deploy` | `deploy:deploy` | `default-deploy` |

In practice, plugin versions and display formatting depend on the Maven installation, `pluginManagement`, and the effective POM. **Execution ID** is the identity of the run, not the goal name.

For example, `mvn compile` already passes through `process-resources` and `compile`; `mvn test` goes further to tests; `mvn package` also runs the packaging goal. Not every phase runs `compiler:compile` again.

### Other packaging types have different bindings

**`packaging=pom`** is typically for parents, aggregators, or BOMs, and lacks the default Java compilation and JAR packaging goals of a `jar` project. **`war`** has packaging goal `war:war`; **`ear`** has its own bindings; **`maven-plugin`** requires plugin-descriptor goals. Therefore:

- Do not copy the `jar` default binding table and assume every project behaves identically.
- Not seeing `compiler:compile` in the log of a POM-only module is not necessarily an error.
- If a child POM changes packaging, consider its corresponding lifecycle mapping.
- Build extensions/custom packaging can also affect bindings; inspect the actual project setup.

### Key point: "default" does not mean immutable

Which goals Maven binds to phases depends on packaging type. However, **plugin configuration and version** can be altered in the POM, parent, or `pluginManagement`. Thus, the default goal can still use project configuration; **there is no need to create a new goal execution just to change parameters**.

## 4. Three Places Commonly Confused When Configuring Plugins

Suppose a project wants to compile with Java 17. There are three common configurations:

### Approach A — Property supported by the Compiler Plugin

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

With Compiler Plugin versions supporting `release`, this is usually the most concise way to set the Java target. It **does not create an extra compiler execution**.

### Approach B — Plugin-level configuration

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
~~~

**`<configuration>` sits directly under `<plugin>`**, applying to the plugin's applicable goal executions. For `jar` packaging, the default `compiler:compile` is still invoked once via the default binding if no other execution is added.

### Approach C — Configuration for the exact default execution

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <executions>
        <execution>
            <id>default-compile</id>
            <configuration>
                <release>17</release>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

**`default-compile` is the ID of the implied execution** created by the lifecycle binding for `compiler:compile`. When a child/POM supplies configuration for this exact ID, it **customizes the default execution**, without intending to add an independent compile pass.

In this example, there is no need to repeat `<phase>compile</phase>` or `<goals><goal>compile</goal></goals>` to identify the default execution; the ID already points to the corresponding default execution. To configure test compilation separately, the implied ID is `default-testCompile`.

These three approaches should not be used simultaneously for the same goal unnecessarily. **Approach A or B** is usually enough to standardize on Java 17; **C** is useful when individual executions of the same plugin need separate configurations.

## 5. Default Execution IDs: A Crucial Mechanism to Avoid Duplicates

Apache Maven has an identification mechanism for **implied executions**:

- Goals bound by **packaging's lifecycle mapping** have IDs of the form **`default-<goalName>`**.
- Goals invoked **directly from the CLI** have execution ID **`default-cli`**.
- Executions with **custom IDs** are additionally configured runs or inherited ones per the model.

Example with the Compiler Plugin:

| Run Type | Command / Config | ID |
| --- | --- | --- |
| Lifecycle compile | `mvn compile` on a jar project | `default-compile` |
| Lifecycle testCompile | `mvn test` passing through test-compile | `default-testCompile` |
| Direct CLI | `mvn compiler:compile` | `default-cli` |
| Self-declared execution | `<id>compile-again</id>` | `compile-again` |

**`default-cli` is not the default binding of the compile phase.** It applies to goals invoked directly. If you need CLI-specific configuration, you can declare `<execution><id>default-cli</id>...` with appropriate configuration, rather than using it as a way to add a goal to every lifecycle run.

**Execution IDs are only meaningful within the scope of one plugin**: two different plugins sharing the same execution ID do not automatically merge with each other.

## 6. Common Trap: Creating a New Execution for an Already-Bound Goal

**Discouraged** example—suppose the following snippet is placed inside the Compiler plugin of a `packaging=jar` project:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <executions>
        <execution>
            <id>compile-again</id>
            <phase>compile</phase>
            <goals>
                <goal>compile</goal>
            </goals>
            <configuration>
                <release>17</release>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Maven already has a binding:

~~~text
compile phase
    |
    +-- compiler:compile (default-compile)    <- packaging=jar
    |
    +-- compiler:compile (compile-again)     <- newly added execution
~~~

With a single command:

~~~bash
mvn clean compile
~~~

the log can show two goal invocations, illustrated as:

~~~text
--- maven-compiler-plugin:3.13.0:compile (default-compile) @ binding-demo ---
--- maven-compiler-plugin:3.13.0:compile (compile-again) @ binding-demo ---
~~~

These are **two executions of the same goal**, not Maven passing through the `compile` phase twice. The Compiler Plugin may notice classes were updated in the first run and print "Nothing to compile" on the second; **that does not mean the second goal disappeared**. In larger projects or other configurations, repeated work can waste CPU or cause failures.

**Correct fix:** if the sole purpose is setting `release=17`, move the configuration to the `maven.compiler.release` property, plugin-level `<configuration>`, or `<execution><id>default-compile</id>`; **no new execution ID is needed**.

## 7. Duplicate Runs Also Happen with Resources, Surefire, and JAR

### 7.1. Resources Plugin: processing the same resources twice

A jar project already runs `resources:resources` at `process-resources`. If you add:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>copy-resources-again</id>
            <phase>process-resources</phase>
            <goals>
                <goal>resources</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

then the same phase can run:

~~~text
resources:resources (default-resources)
resources:resources (copy-resources-again)
~~~

If both executions use the same source/target, Maven can copy/filter resources twice or create output conflicts. If you only want to change filtering/encoding, configure **default resource processing** via `build/resources` and plugin settings; there is no need to create another `resources` pass.

### 7.2. Surefire Plugin: duplicate test runs

A jar project already binds `surefire:test` at the `test` phase. If you add:

~~~xml
<execution>
    <id>run-unit-tests-again</id>
    <phase>test</phase>
    <goals>
        <goal>test</goal>
    </goals>
</execution>
~~~

under `maven-surefire-plugin`, Maven can invoke the **Surefire `test` goal twice**: `default-test` followed by `run-unit-tests-again`.

That does not guarantee every test method executes twice in all configurations due to test selection, skipping, reports, forks, and plugin behavior; **however, the number of goal invocations is two**. If tests have side effects such as creating data, opening ports, or calling external services, running twice is very dangerous.

If you want to **change `forkCount`, `reuseForks`, `argLine`, or shared test settings**, configure them at plugin-level or on `default-test`. If you want to run integration tests separately, usually use **Failsafe** at appropriate phases with clear naming conventions; do not duplicate Surefire `test` needlessly.

### 7.3. JAR Plugin: two executions both creating the main JAR

`packaging=jar` already has `jar:jar` at `package`. Adding a new execution for `jar` **without a different classifier**:

~~~xml
<execution>
    <id>make-jar-again</id>
    <phase>package</phase>
    <goals>
        <goal>jar</goal>
    </goals>
</execution>
~~~

can create a conflict when the plugin tries to create/attach the main artifact a second time, or overwrite outputs depending on version/configuration. Do not promise one fixed error message across every plugin version.

To modify the manifest/excludes of the main JAR, configure `maven-jar-plugin` or customize **`default-jar`**. If the goal is to produce an **auxiliary artifact**, use a classifier and transparent configuration—such as `jar:test-jar` for test classes—instead of re-running main `jar:jar`.

## 8. Table Determining When an Execution Is Actually Added

| POM Configuration | With `packaging=jar` | Duplicate Risk |
| --- | --- | --- |
| Declare Compiler Plugin **with version only** | Default compile still runs | Does not add an execution |
| Compiler `<configuration><release>17</release>` | Changes config of applicable goals | Does not add an execution |
| `<id>default-compile</id>` config | Customizes implied compile execution | Does not create an independent compile goal |
| `<id>compile-again</id><phase>compile</phase><goal>compile</goal>` | Adds a `compiler:compile` execution | **Yes** |
| Surefire `<id>default-test</id>` config | Customizes default test execution | Does not add a test invocation |
| Surefire `<id>second-tests</id><goal>test</goal>` at `test` | Adds a test execution | **Yes** |
| JAR `<id>default-jar</id>` config | Customizes main JAR | Does not create a new main jar execution |
| JAR `<id>second-jar</id><goal>jar</goal>` at `package` | Adds a JAR invocation | **Yes**, conflict-prone |
| Separate plugin `build-helper:add-source` at `generate-sources` | Adds new task absent from jar defaults | Usually appropriate if truly needed |
| JAR `test-jar` at `package` | Creates separate attached test artifact | Adds an **intentional** goal, not the same main JAR |

Note: the table illustrates **typical Maven 3 and `jar` packaging**. In real projects, parent POMs, profiles, custom packaging, lifecycle extensions, or other executions can change the final picture.

## 9. Java 17 Demo: Standard Configuration Without Creating Duplicate Executions

This standalone example uses Maven 3.9+ and JDK 17+ to build a small application. The POM only configures plugin versions/parameters, **without declaring extra `compiler:compile`, `surefire:test`, or `jar:jar` executions under new execution IDs**.

### 9.1. Project structure

~~~text
binding-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/com/example/binding/App.java
    └── test/
        └── java/com/example/binding/AppTest.java
~~~

### 9.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>binding-demo</artifactId>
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
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <reuseForks>true</reuseForks>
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
~~~

Here:

- **`packaging=jar`** determines default lifecycle bindings.
- Plugins have **pinned versions** to keep the build controlled.
- Compiler receives Java 17 target from `maven.compiler.release`.
- Surefire receives `reuseForks=true` at plugin-level.
- There are no new `<executions>` for goals bound by default.
- JUnit Jupiter is used only in `test` scope, not as a runtime dependency of the regular main JAR.

### 9.3. Production Java class

Create file **src/main/java/com/example/binding/App.java**:

~~~java
package com.example.binding;

public final class App {

    private App() {
    }

    public static String message() {
        return "Default binding works";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 9.4. JUnit test

Create file **src/test/java/com/example/binding/AppTest.java**:

~~~java
package com.example.binding;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {

    @Test
    void messageMatches() {
        assertEquals("Default binding works", App.message());
    }
}
~~~

### 9.5. Running the build and reading results

From the directory containing **pom.xml**:

~~~bash
mvn -version
mvn -B clean verify
java -cp target/binding-demo-1.0.0.jar com.example.binding.App
jar tf target/binding-demo-1.0.0.jar
~~~

With valid Maven/JDK and resolved plugins/dependencies, `clean verify` traverses the required phases, compiles Java 17, runs **1 JUnit test**, and packages the JAR. The Java command prints **exactly**:

~~~text
Default binding works
~~~

The `jar tf` listing must contain:

~~~text
com/example/binding/App.class
~~~

Additionally there may be `META-INF/` and metadata entries; this is **not the entire stdout of `jar tf`**. The POM does not declare `Main-Class` in the manifest, so the example uses `java -cp` instead of assuming `java -jar`.

### 9.6. Inspecting the executions in the log

In the `mvn -B clean verify` log, look for lines containing goal and execution ID. Illustration of goal labels that may appear:

~~~text
resources:resources (default-resources)
compiler:compile (default-compile)
resources:testResources (default-testResources)
compiler:testCompile (default-testCompile)
surefire:test (default-test)
jar:jar (default-jar)
~~~

These are **illustrative labels extracted from log format**, not the complete stdout. In the sample project, each default goal listed above is expected to have **one invocation per module per build**, with no `compile-again` or `run-unit-tests-again`.

Important: `mvn verify` passes through `compile`, `test`, and `package` in order; **it does not re-run compile just because you chose a higher phase**. Maven executes phases from the start up to the requested milestone and invokes the goals in the execution plan.

## 10. Controlled Experiment Causing Duplicates, Then Fixing It

To **recognize** the problem without modifying a real project, copy the demo project to a separate test directory and add the `compile-again` execution from Section 6 to **maven-compiler-plugin**.

Run:

~~~bash
mvn -B clean compile
~~~

Observe the log and count within the **same module**:

~~~text
compiler:compile (default-compile)
compiler:compile (compile-again)
~~~

**Two goal lines** are evidence of two executions. When code has not changed on the second pass, the Compiler Plugin may report "Nothing to compile", yet it was still invoked twice.

Then remove the `compile-again` execution, keeping:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

or move the configuration to plugin-level. Run `clean compile` again to confirm only `default-compile` remains for that module.

**Do not perform this experiment on your team's release POM** if the project has plugin goals with side effects, such as deploying, uploading, or database migrations. Test on a demo copy or a dedicated managed branch.

## 11. A Proper Extension Example: Attaching a Test JAR Instead of Building the Main JAR Twice

If a project genuinely needs to publish test classes for another module to use as test fixtures, you can add **a different goal**, `jar:test-jar`. Place the following configuration **inside `maven-jar-plugin`** of the demo POM (this is a plugin configuration fragment, not a standalone POM):

~~~xml
<executions>
    <execution>
        <id>attach-test-classes</id>
        <phase>package</phase>
        <goals>
            <goal>test-jar</goal>
        </goals>
    </execution>
</executions>
~~~

When running:

~~~bash
mvn -B clean package
~~~

in a project with compiled test classes, you expect:

~~~text
target/binding-demo-1.0.0.jar
target/binding-demo-1.0.0-tests.jar
~~~

The log typically shows **main `jar:jar (default-jar)`** and **extra `jar:test-jar (attach-test-classes)`**. These are **two different goals producing two artifacts with distinct roles**, not pointlessly re-running `jar:jar`.

If another module only needs to reuse test fixtures, consider designing a separate fixture module when appropriate; publishing a test JAR is not always necessary. A test JAR only exists if the plugin actually attaches the artifact; declaring a consumer dependency does not produce a test JAR by itself.

## 12. New Executions and Default Configuration Are Independent Mechanisms

A **plugin goal** sometimes declares a default phase in its plugin descriptor. For instance, `compiler:compile` has a default phase of `compile`. When a self-declared execution has `<goals><goal>compile</goal></goals>` without `<phase>`, Maven can bind the goal based on the goal's default phase.

This differs from **packaging default binding**:

- **Goal's default phase:** the plugin developer documents a sensible phase for a goal when a custom execution omits `<phase>`.
- **Packaging binding:** Maven specifies which goals should run **by default** for `jar`, `war`, `pom`, etc. packaging.
- **Execution declared in POM:** has an ID and can supply its own phase/goals/configuration.
- **Directly invoked goal:** can execute outside the normal lifecycle sequence.

Therefore, **omitting `<phase>` from a new execution ID does not guarantee the goal will not run**. If the goal has a default phase, it can still bind and cause duplication. To check, inspect plugin goal docs (`mvn plugin:help` or `help:describe` as appropriate), then inspect actual logs.

If you want to change parameters of a **default execution**, use the ID `default-<goalName>` or plugin-level config, rather than thinking omitting `<phase>` is enough.

## 13. Execution Order When Multiple Goals Share a Phase

Apache Maven documents that when a phase has both **goals bound by packaging** and **goals added by the POM**, goals from packaging bindings run first, followed by goals configured in the POM.

Example in the `compile` phase:

~~~text
compile:
  1) compiler:compile        (default-compile; jar packaging)
  2) compiler:compile        (compile-again; custom execution)
~~~

Within the same POM, the order of configured goals also relates to declaration order. When inheritance, profiles, or multiple plugins interact, reasoning from a single XML snippet can be wrong; inspect the effective POM and logs.

**Do not design a required producer and consumer in the same phase if implicit ordering could shift.** When a generator must run before the compiler, usually place the generator in **generate-sources**, register the compile source root, and let the default Compiler Plugin run in **compile**. This is clearer than relying on the order of two executions within `compile`.

Similarly, files needing copying should be prepared before `process-resources`; tests are compiled before the `test` phase; packaging follows compilation. The Maven lifecycle is the tool for expressing these ordering relationships.

## 14. Parent POM, `pluginManagement`, Profiles: Duplicate Executions Can Come From Outside the Child POM

A child POM might **not write any duplicate execution itself**, yet still see a goal run twice because it was **inherited**.

Sources to inspect:

1. **Parent POM:** does `<build><plugins><plugin><executions>` bind a goal already bound by default?
2. **`pluginManagement`:** does it provide versions/configurations for a plugin when used?
3. **Active profiles:** do they add an execution for the same goal or another plugin doing the same work?
4. **Child POM:** does it introduce a new execution ID or customize the default execution?
5. **Packaging:** is the child actually `jar` or custom packaging?
6. **Invocation:** did the CLI also invoke a goal directly outside the lifecycle?

**Important about `pluginManagement`:** placing a plugin in **`pluginManagement`** is normally for managing version/configuration, not enabling an arbitrary execution by itself. However, **a plugin already used by a default lifecycle binding** can still receive managed configuration and version. Do not say "`pluginManagement` has zero effect on default goals."

### Execution IDs and inheritance

Within the same plugin of **one POM**, execution IDs should be unique. When parent and child have executions with the same ID, Maven **merges/overrides configuration per model rules**. If IDs differ, both executions can coexist.

Example where parent already has:

~~~xml
<execution>
    <id>compile-secondary</id>
    <phase>compile</phase>
    <goals><goal>compile</goal></goals>
</execution>
~~~

Child adds:

~~~xml
<execution>
    <id>compile-child</id>
    <phase>compile</phase>
    <goals><goal>compile</goal></goals>
</execution>
~~~

If both are inherited/active in a `jar` project, there can be **three invocations of `compiler:compile`**: default `default-compile`, `compile-secondary`, and `compile-child`. This is a **risk example**, not a pattern to adopt.

If the child needs to change config for an execution **that already exists** in the parent, use the **same execution ID** for controlled customization instead of inventing a new ID for a goal with the same purpose.

### `inherited=false` for tasks that run only on the parent

A plugin/execution serving only the aggregator sometimes should not propagate to children. The parent can declare:

~~~xml
<execution>
    <id>parent-only-check</id>
    <phase>verify</phase>
    <goals><goal>run</goal></goals>
    <inherited>false</inherited>
    <configuration>
        <target><echo message="Parent-only check"/></target>
    </configuration>
</execution>
~~~

This is an **execution snippet** of `maven-antrun-plugin` with goal `run`; it must be placed under the full plugin declaration to be used. The **`inherited=false`** flag stops that execution from being inherited down to children; it **does not disable it in the parent**.

Avoid using `inherited=false` as a "quick fix" for every duplicate: first understand why the execution exists and which parent/child should own the work.

## 15. Maven Commands Can Also Cause Two Goal Passes By Themselves

### 15.1. Invoking both a phase and a direct goal

~~~bash
mvn compile compiler:compile
~~~

First Maven runs the lifecycle up to the `compile` phase (already including default `compiler:compile`), then directly invokes `compiler:compile` as a CLI goal. This produces two compiler invocations from **two requests in the same command**, even if the POM has no custom executions.

If you just want a full source build per lifecycle, use:

~~~bash
mvn compile
~~~

If you only want to run the goal directly for diagnostics, use:

~~~bash
mvn compiler:compile
~~~

but remember direct goal invocation does not automatically ensure resources/generated sources are ready.

### 15.2. Invoking multiple phases in the same lifecycle

~~~bash
mvn test package
~~~

Maven processes specified tasks in order; requesting `test` and then `package` can cause phases prior to `package`, including tests, to execute again. Do not use this to "make sure tests run." If you want to build and test through packaging, simply run:

~~~bash
mvn package
~~~

Or if checks up to `verify` are needed:

~~~bash
mvn verify
~~~

### 15.3. `clean` is not a second compile pass

~~~bash
mvn clean package
~~~

`clean` belongs to the **clean lifecycle**, and then `package` traverses the default lifecycle once. It **does not automatically run `compiler:compile` twice** just because `clean` is present. Do not confuse the number of lifecycle phases traversed with the number of executions of the same goal.

### 15.4. Multi-module logs do not mean duplicate goals

In a reactor:

~~~text
parent/
├── pom.xml
├── module-a/pom.xml
└── module-b/pom.xml
~~~

A single `mvn verify` command can show `compiler:compile (default-compile)` in **both `module-a` and `module-b`**. To identify duplicates, count by **module**, **phase**, **goal**, and **execution ID**, instead of grepping the whole log and seeing multiple `compile` lines.

If Maven runs the reactor in parallel with `-T`, logs from multiple modules can even interleave. Do not infer duplicate goal execution merely from log print timing.

## 16. Using Help Plugin and Logs to Inspect the Execution Plan

Diagnostic commands:

~~~bash
mvn help:effective-pom
mvn help:active-profiles
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
mvn -X clean compile
~~~

**`help:effective-pom`** shows merged configuration from parent/profiles and executions declared in the model. However, **do not treat this file as the sole complete/authoritative dump of the entire implied default binding plan** across all Maven versions. **The goal/phase execution log is critical evidence** of which goals were actually invoked.

**`help:describe`** shows parameters and metadata of a plugin goal, including default phase info when published by the plugin. It does not tell you whether an actual build adds extra executions from a parent/profile.

For duplicate-execution issues:

1. Run the build on the module under investigation, preferably in a test environment.
2. Record Maven/JDK versions and active profiles.
3. Find `plugin:goal (executionId) @ artifactId` lines in the log.
4. If the same goal appears multiple times in the same module/lifecycle, record each ID.
5. Search for matching IDs in the **effective POM**, parent POM, and profiles; remember default bindings too.
6. Determine whether each invocation has a distinct purpose.
7. If not, fix it in the right place: plugin-level config, default execution ID, or removing the redundant execution.
8. Re-run and compare invocation counts **within the same module**.

Enable `-X` when additional info is needed. Debug logs can be huge and contain sensitive paths or settings; filter before sharing.

## 17. Consequences of Duplicate Executions

The consequence is not merely a slow build:

| Repeated Goal | Potential Effect | What to Verify |
| --- | --- | --- |
| `compiler:compile` | Wasted CPU/IO, re-running incremental compiler, altered class output | Execution IDs, source roots, compiler config |
| `resources:resources` | Copying/filtering files twice, output overwrites | Input/output directories, filtering |
| `surefire:test` | Test classes may re-run, external side effects | Reports, test counts, skip/fork settings |
| `jar:jar` | Overwriting/attaching main artifact twice, classifier errors | Main artifact vs. attached artifact |
| Code generator goal | Duplicate generated sources/data, file conflicts | `generate-sources` phase, outputs, source roots |
| Signing/assembly goal | Signing/packaging multiple times, conflicting attached artifacts | Classifiers, artifact IDs, output files |
| Goal with external side effects | Repeated upload/deploy/migration | Permissions, idempotency, target environment |

**Two goal invocations do not guarantee both perform the exact same amount of work.** Compiler may skip unchanged code, Resources Plugin may skip up-to-date files, or a test goal may skip via flags. Still, an extraneous execution remains a configuration issue that needs to be understood.

When a plugin has side effects, do not use a production environment to test duplicate-run scenarios. Diagnose safely using logs in a local/CI sandbox.

## 18. Choosing the Right Configuration Approach

| Purpose | Preferred Approach |
| --- | --- |
| Change shared Java release | `maven.compiler.release` or Compiler plugin-level config |
| Change a shared Surefire value | Surefire plugin-level `<configuration>` |
| Customize `compile` and `testCompile` separately | `default-compile` / `default-testCompile` |
| Change main JAR config | JAR plugin-level config or `default-jar` |
| Add a new goal with a different task | `<executions>` with clear ID and proper phase |
| Create auxiliary test JAR | `jar:test-jar` instead of a second main `jar:jar` |
| Create generated sources | Generator in `generate-sources`, register source root |
| Run goal directly from CLI with custom config | `default-cli` when truly needed |
| Parent-only execution | `inherited=false` at the appropriate level |
| Keep versions/plugins consistent across modules | `pluginManagement` in parent; activate goals where needed |

Quick review checklist before adding an execution:

1. Is the goal already in **packaging's default bindings**?
2. Has a parent or profile already bound that goal?
3. Do you need a **new run**, or only to change the configuration of an existing run?
4. If adding one is needed, how do **outputs and side effects differ**?
5. Is the new ID meaningful and distinct? Does the phase respect producer/consumer ordering?
6. Is there a separate classifier/output path to avoid overwrites?
7. In each module's log, does the goal invocation count match the design?

If you cannot clearly answer question 3, **do not add a new execution** yet.

## 19. Common Errors and Resolutions

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| `compiler:compile` appears twice in the same module | Custom execution with new ID duplicates bound goal | Keep default execution; move config to plugin-level or `default-compile` |
| Test reports look unusual | Surefire is bound and has an extra `test` execution | Inspect `default-test`, custom IDs, and plugin config |
| `jar:jar` reports artifact attachment error | Two goals both build the main JAR | Only one main JAR is allowed; use a classifier/different goal if needed |
| Resource files filtered twice | Custom `resources:resources` sharing the same output | Remove duplicate, configure resources/default execution |
| Config in `pluginManagement` yet custom goal does not appear | Management does not bind arbitrary goals automatically | Declare actual plugin execution or use matching default binding |
| Child runs parent goal unintentionally | Execution was inherited | Check IDs, `inherited=false`, and parent plugin config |
| Goal does not run despite adding `<execution>` | Goal lacks matching phase/default phase or profile inactive | Specify phase, inspect plugin descriptor, and check active profiles |
| One phase shows multiple lines from multiple modules | Reactor is building multiple projects | Count by `@ artifactId` and execution ID |
| `mvn compile compiler:compile` invokes compiler twice | Invoked both phase and direct goal | Pick one appropriate invocation style |
| `mvn test package` duplicates tests | Requested two phases of the same lifecycle in sequence | Run `mvn package` or `mvn verify` |
| `mvn clean package` mistaken for compiling twice | Confused clean lifecycle with default lifecycle | Read goal logs; `clean` does not add a compile execution |
| Parent + child share execution ID yet config unexpected | Merge/override rules by ID | Check effective POM; use stable IDs |
| Duplicate plugin entry in `<plugins>` | Same plugin declared twice in one POM | Merge into one plugin with intentional multiple executions |

## 20. Self-Check Exercises

**Question 1.** A `packaging=jar` project has no compiler `<executions>`. Does running `mvn compile` invoke `compiler:compile`?

**Answer:** Yes, due to the default binding `compiler:compile` at the `compile` phase.

**Question 2.** To target Java release 17, do you have to add `<execution><id>my-compile</id>`?

**Answer:** No. Using `maven.compiler.release` or plugin-level configuration is sufficient in most projects.

**Question 3.** Do `default-compile` and `compile-again` play the same role?

**Answer:** No. `default-compile` is the ID of the implied execution; `compile-again` is a user-declared ID that can create an additional execution.

**Question 4.** If you add `resources:resources` at `process-resources` with ID `copy-again`, how many times can the goal run in a `jar` project?

**Answer:** At least the default execution and this custom execution, i.e., **two goal invocations**, unless special configuration disables them.

**Question 5.** Since `mvn verify` passes through `compile`/`test`/`package`, does it re-run `compiler:compile` at each phase?

**Answer:** No. Maven traverses ordered phases; the default compiler goal is bound at `compile`, not repeated at `test`/`package`.

**Question 6.** Are two `compiler:compile (default-compile)` lines across two modules necessarily a duplicate?

**Answer:** No. That can be one valid compilation per module.

**Question 7.** Does `mvn compiler:compile` run `process-resources` fully like `mvn compile`?

**Answer:** No. A directly invoked goal does not automatically execute the entire chain of phases before `compile`.

**Question 8.** To produce an auxiliary JAR of test classes, should you add a `jar:jar` execution with ID `make-jar-again`?

**Answer:** No. Use the `jar:test-jar` goal or a suitable fixture artifact design.

**Question 9.** Parent already has execution ID `quality-check`; child wants to change config of that exact execution. Should it create a different ID?

**Answer:** No, if the goal is just to customize the inherited execution; use the same ID to merge/override config in a controlled way.

**Question 10.** Does running `mvn clean package` automatically double compilation?

**Answer:** No. `clean` is a separate lifecycle, and `package` runs the default lifecycle up to `package`.

## Official References

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Guide to Configuring Default Mojo Executions](https://maven.apache.org/guides/mini/guide-default-execution-ids.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven Compiler Plugin — compile goal](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Apache Maven Surefire Plugin — test goal](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven JAR Plugin — test-jar goal](https://maven.apache.org/plugins/maven-jar-plugin/test-jar-mojo.html)
