# Directly Invoked Plugin Goals and Lifecycle-Bound Goals in Maven

## 1. Learning Objectives

After this lesson, you will be able to explain the difference between **invoking a Maven plugin goal directly** and **letting Maven invoke a goal while executing a build phase**, read `<executions>` configurations, recognize execution IDs in logs, and choose the right command when building, testing, or releasing a project.

The following two commands are **not equivalent in workflow**:

~~~bash
mvn compiler:compile
mvn compile
~~~

In the first command, `compiler:compile` is a **goal** of the Maven Compiler Plugin invoked directly. In the second command, `compile` is a **phase** in the default lifecycle. Maven traverses the phases from the beginning of the lifecycle up to `compile`, invoking every goal bound to those phases.

For a typical `jar` project, `mvn compile` can run `resources:resources` at `process-resources` before running `compiler:compile`. Meanwhile, `mvn compiler:compile` does not automatically handle resources or source-generating goals bound to earlier phases. Sometimes both still produce the same `.class` file in a simple project; identical output **does not prove identical execution**.

The same applies to:

~~~bash
mvn surefire:test
mvn test
~~~

`mvn test` follows the lifecycle, typically compiling main code, compiling tests, and running Surefire. Invoking `surefire:test` alone usually does not recompile test classes from source; if the project was just `clean`ed, the command may find no tests to run or fail depending on configuration. Therefore, **the success of a directly invoked goal does not mean the entire lifecycle passed verification**.

## 2. Three Concepts to Distinguish

| Concept | Role | Example |
| --- | --- | --- |
| **Lifecycle** | Ordered sequence of phases serving a build workflow | `default`, `clean`, `site` |
| **Phase** | Milestone in a lifecycle where zero, one, or more goals can be bound | `compile`, `test`, `package`, `verify` |
| **Plugin goal (Mojo)** | Specific action executed by a Maven plugin | `compiler:compile`, `surefire:test`, `jar:jar` |
| **Plugin execution** | Configuration specifying goals, phase, and parameters for an execution | `<execution><id>verify-jar</id>...` |
| **Binding** | Association causing Maven to invoke a goal when reaching a phase | `jar:jar` at `package` for `jar` packaging |

A Maven plugin can contain multiple goals. Maven Compiler Plugin has `compile` and `testCompile`; Maven Resources Plugin has `resources` and `testResources`. Goal names and phase names can partially overlap, yet **there is no one-to-one relationship**.

In the POM, `<build><plugins>` is where plugins are declared/configured; `<executions>` is normally where **goals are bound to phases**. Meanwhile, `<pluginRepositories>` only specifies where Maven can find plugins, not where goals bind to the lifecycle.

## 3. Which Phases Does Maven Traverse?

Maven has three built-in lifecycles: `clean`, `default`, and `site`. The sequence below shows key milestones of the **default lifecycle**, not every phase:

~~~text
validate
   ↓
process-resources
   ↓
compile
   ↓
process-test-resources
   ↓
test-compile
   ↓
test
   ↓
package
   ↓
pre-integration-test
   ↓
integration-test
   ↓
post-integration-test
   ↓
verify
   ↓
install
   ↓
deploy
~~~

Between those milestones sit additional phases such as `initialize`, `generate-sources`, `process-sources`, and `prepare-package`. A phase can have **zero, one, or multiple goals**. When Maven reaches a phase with no bound goals, it does not automatically perform any special check.

When running:

~~~bash
mvn verify
~~~

Maven traverses the phases of the default lifecycle up to `verify` and executes the bound goals. When running:

~~~bash
mvn clean verify
~~~

Maven executes the clean lifecycle up to `clean`, then the default lifecycle up to `verify`. `clean` is a phase of a **different** lifecycle, not a phase preceding `validate` in the default lifecycle.

## 4. Default Mappings Depend on Packaging

With `<packaging>jar</packaging>`, Maven provides common bindings:

| Phase | Goal typically invoked |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `process-test-resources` | `resources:testResources` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |
| `install` | `install:install` |
| `deploy` | `deploy:deploy` |

For a standard JAR project, the `verify` phase **does not automatically run scanners or integration tests just because the phase name implies verification**. To run coverage checks, integration tests, or quality rules, the project must configure and bind the appropriate plugins/goals.

Different packagings have different mappings. `war` has a WAR packaging goal, while `pom` does not by default compile Java and produce a JAR. Hence, never assert that every `mvn package` invokes `jar:jar`.

Default bindings also carry **execution IDs**. For example, the compiler goal in JAR packaging typically appears under ID `default-compile`, Surefire under `default-test`, and JAR plugin under `default-jar`. The ID helps diagnose whether a goal came from default mapping or a custom execution.

## 5. Direct Goal Invocation Syntax

Common forms:

~~~bash
mvn compiler:compile
mvn surefire:test
mvn dependency:tree
mvn help:effective-pom
~~~

In `compiler:compile`, `compiler` is the plugin prefix and `compile` is the goal name. Maven must locate the matching plugin via metadata, plugin groups, plugin repositories, and the POM.

To specify the version explicitly:

~~~bash
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile
~~~

General syntax:

~~~text
groupId:artifactId:version:goal
~~~

This is still a **direct goal invocation**; it does not turn into the `compile` phase. Using a fully qualified goal helps avoid prefix/version ambiguity; it does not substitute for a project's prerequisite phases.

Diagnostic goals such as `dependency:tree` and `help:effective-pom` are useful when invoked standalone. Goals that process artifacts like `jar:jar` or run tests like `surefire:test` usually depend on outputs from earlier steps; invoking them directly from a clean state may yield incomplete results.

## 6. Binding a Goal to the Lifecycle with `<executions>`

Declaring a plugin in `<build><plugins>` **does not necessarily make it run automatically**. To ensure a goal runs at a specific phase, declare an execution:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <executions>
        <execution>
            <id>verify-jar</id>
            <phase>verify</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <available
                        file="${project.build.directory}/${project.build.finalName}.jar"
                        property="jar.ready"/>
                    <fail unless="jar.ready"
                          message="Expected JAR is missing"/>
                    <echo message="VERIFY-JAR: expected archive exists"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is an **XML snippet inside `<build><plugins>`**, not a standalone POM. Maven AntRun Plugin has the `antrun:run` goal, allowing Ant tasks to execute. In the snippet above:

- `<id>verify-jar</id>` names the execution for identification and configuration targeting.
- `<phase>verify</phase>` specifies when Maven automatically invokes the goal in the lifecycle.
- `<goals><goal>run</goal></goals>` specifies executing `antrun:run`.
- `<target>` contains three Ant tasks: `available` checks if the JAR exists, `fail` stops the build if missing, and `echo` prints confirmation if found.
- `${project.build.directory}` and `${project.build.finalName}` are Maven model properties; in the demo POM, this resolves to `target/goal-lifecycle-lab-1.0.0.jar`.

**Scope warning:** this check only proves **the JAR file exists**; it does not prove the JAR has valid contents, safe dependencies, or passing integration tests. The purpose is to clearly demonstrate phase binding vs. direct invocation.

During `mvn verify` on a JAR project, the JAR packaging goal normally runs at `package` before `verify-jar` checks. However, invoking `antrun:run` alone **does not mean Maven automatically runs up to `package`**.

## 7. Complete Java 17 Project for Practice

We use a simple project with a main class, a JUnit test, and an execution checking the JAR at the `verify` phase. Structure:

~~~text
goal-lifecycle-lab/
├── pom.xml
└── src/
    ├── main/java/demo/goals/App.java
    └── test/java/demo/goals/AppTest.java
~~~

Requires JDK 17+, Maven 3.9+ or a Maven version compatible with the declared plugins, and the ability to download artifacts from Maven Central or a configured repository. Plugin versions below are **fixed example versions**, not claims of being the latest releases.

### 7.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.goals</groupId>
    <artifactId>goal-lifecycle-lab</artifactId>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>verify-jar</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <available
                                    file="${project.build.directory}/${project.build.finalName}.jar"
                                    property="jar.ready"/>
                                <fail unless="jar.ready"
                                      message="Expected JAR is missing"/>
                                <echo message="VERIFY-JAR: expected archive exists"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This POM uses Compiler, Surefire, and JAR plugins for the default lifecycle; AntRun has a dedicated execution at `verify`. Maven uses Compiler Plugin to compile Java 17 and Surefire to run JUnit 5 tests. AntRun Plugin is solely for the demo file-check step.

### 7.2. `src/main/java/demo/goals/App.java`

~~~java
package demo.goals;

public final class App {
    private App() {
    }

    public static String greet(String name) {
        return "Hello, " + name.trim();
    }

    public static void main(String[] args) {
        System.out.println(greet("Maven"));
    }
}
~~~

The class uses only the standard JDK library, letting learners run it directly from `target/classes` after compilation without assembling additional runtime JARs.

### 7.3. `src/test/java/demo/goals/AppTest.java`

~~~java
package demo.goals;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void greetsWithNormalizedName() {
        assertEquals("Hello, Maven", App.greet(" Maven "));
    }
}
~~~

Unit test in `src/test/java`. JUnit Jupiter uses `test` scope, not a normal runtime dependency of `App.main`.

## 8. Experiment A: Invoking Compiler Plugin Directly

From the directory containing the POM:

~~~bash
mvn -B -ntp clean compiler:compile
~~~

The command runs the clean lifecycle and then invokes **one goal**, `compiler:compile`:

1. `clean` removes old outputs in `target` under standard configuration.
2. `compiler:compile` compiles code in `src/main/java`.
3. `testCompile`, Surefire, JAR Plugin, and the AntRun execution at `verify` **are not requested by this command**.

Expected output: `target/classes/demo/goals/App.class` is created. From a clean state, `target/test-classes/demo/goals/AppTest.class` and `target/goal-lifecycle-lab-1.0.0.jar` **do not yet exist**.

Run the program:

~~~bash
java -cp target/classes demo.goals.App
~~~

**Exact stdout of the application:**

~~~text
Hello, Maven
~~~

`mvn compiler:compile` **does not automatically invoke `App.main`**; this line comes from the separate `java` command. In the demo project, no generated resources are needed, so the direct goal suffices to compile `App`. However, in projects with source generation at `generate-sources` or resource filtering at `process-resources`, invoking compiler alone can miss essential inputs.

## 9. Experiment B: Invoking the `compile` Phase

~~~bash
mvn -B -ntp clean compile
~~~

This command requests the clean lifecycle followed by the default lifecycle up to `compile`. With `jar` packaging, Maven normally passes through `process-resources` and invokes `resources:resources` before `compiler:compile`.

Comparison table starting from a clean project:

| Outcome | `mvn clean compiler:compile` | `mvn clean compile` |
| --- | --- | --- |
| Deletes old outputs | Yes | Yes |
| Invokes `compiler:compile` goal | Yes | Yes (via lifecycle binding) |
| Executes goals bound before `compile` phase | Not by default | Yes |
| Runs JUnit tests | No | No |
| Packages JAR | No | No |
| AntRun execution at `verify` | No | No |

For an example without resources, both commands may produce identical `App.class` files. **The difference lies in the execution plan**, not necessarily in the class content of a small example.

## 10. Experiment C: `test`, `package`, `verify` Phases

Run each command **separately** to compare from a clean state:

~~~bash
mvn -B -ntp clean test
mvn -B -ntp clean package
mvn -B -ntp clean verify
~~~

### 10.1. `mvn clean test`

Maven executes bindings before and at the `test` phase: main compile, test compile, and Surefire. The `greetsWithNormalizedName` unit test PASSES.

Expected test summary snippet:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

Maven has not reached `package` and `verify`, so it does not request JAR creation nor invoke the `verify-jar` execution.

### 10.2. `mvn clean package`

Maven runs phases up to `package`:

- Runs compilation and tests as above.
- Maven JAR Plugin packages `target/goal-lifecycle-lab-1.0.0.jar`.
- **Does not automatically run** the AntRun execution because it is bound to the `verify` phase, which comes **after** `package`.

This illustrates why "a JAR file exists" is not equivalent to "every post-packaging verification step ran."

### 10.3. `mvn clean verify`

Maven runs phases up to `verify`, so in the demo project:

- Compiler produces `App.class` and the test class.
- Surefire runs one JUnit test.
- JAR Plugin creates the JAR.
- AntRun execution `verify-jar` is invoked; `available` finds the file, `fail` does not trigger, and `echo` prints:

~~~text
[echo] VERIFY-JAR: expected archive exists
~~~

This line belongs to **AntRun's log**, not `App.main`'s stdout. The `[echo]` prefix is a common display format; Maven also prints plugin/version/timing info. If all steps succeed, the command ends with `BUILD SUCCESS`.

### 10.4. Summary Table

| Command from clean state | Main compile | Run tests | Build JAR | Run `verify-jar` |
| --- | :---: | :---: | :---: | :---: |
| `mvn clean compile` | Yes | No | No | No |
| `mvn clean test` | Yes | Yes | No | No |
| `mvn clean package` | Yes | Yes | Yes | No |
| `mvn clean verify` | Yes | Yes | Yes | Yes |

This table applies only to **the demo project configuration**. Another POM may bind additional goals at any phase or use a different packaging.

## 11. Experiment D: Directly Invoking a Goal Bound to `verify`

This exposes the sharpest difference. The AntRun goal has its own configuration inside the `verify-jar` execution. Since Maven 3.3.1, Maven supports the **`goal@executionId`** syntax for direct goal invocation:

~~~bash
mvn -B -ntp clean antrun:run@verify-jar
~~~

Execution order:

1. Runs the clean lifecycle up to `clean`, deleting the JAR from the prior build.
2. Directly invokes `antrun:run`, picking up the configuration of execution ID `verify-jar`.
3. Does not request the default lifecycle up to `package`, so the JAR does not exist yet.
4. Ant task `available` does not set property `jar.ready`; `fail unless="jar.ready"` fails the goal.

**Expected** error snippet:

~~~text
Expected JAR is missing
BUILD FAILURE
~~~

This failure is **deliberately designed** in the example. It does not prove the POM is broken; it proves that `@verify-jar` **only selects the execution's configuration, without automatically running up to the `verify` phase**.

Next, run:

~~~bash
mvn -B -ntp clean verify
~~~

Expected result is `BUILD SUCCESS`, because Maven created the JAR during the `package` phase before the AntRun execution at `verify` checked for it.

### What About `mvn antrun:run` Without `@verify-jar`?

~~~bash
mvn -B -ntp antrun:run
~~~

In the example, `<target>` resides only inside execution `verify-jar`, with no plugin-level `<configuration>` or `default-cli` execution. Therefore, **do not assume** this command runs the JAR-check logic. AntRun Plugin 3.1.0 can run the goal without a configured `<target>` and perform no useful Ant task in that case.

Distinguish:

- `mvn verify`: Maven follows the lifecycle and **automatically invokes** execution `verify-jar` at the `verify` phase.
- `mvn antrun:run@verify-jar`: Maven **directly invokes** the goal with that execution's configuration, **without automatically running prior phases**.
- `mvn antrun:run`: Maven **directly invokes** the goal using CLI/shared configuration, without automatically pulling configuration from another execution ID.

## 12. `default-cli` and `default-compile`

Maven uses execution IDs to identify configuration for each invocation:

- **`default-cli`**: ID for a goal invoked directly from the command line when no execution ID is specified.
- **`default-<goalName>`**: ID for a goal bound by the packaging's default lifecycle mapping. For instance, `default-compile` for `compiler:compile` and `default-testCompile` for `compiler:testCompile`.
- **Custom IDs**: e.g., `verify-jar`, `check-style`, `integration-test`.

These are **execution IDs**, not phase names. In Maven logs, lines may look roughly like:

~~~text
--- compiler:3.13.0:compile (default-compile) @ goal-lifecycle-lab ---
--- antrun:3.1.0:run (verify-jar) @ goal-lifecycle-lab ---
~~~

The pattern above illustrates how to identify them, not a verbatim transcript from a specific run. Different versions/formats and plugins can alter log output.

### Example Dedicated CLI Configuration

The XML below is an **alternative configuration for illustration**; do not paste it straight into the complete POM in Section 7 without understanding its effect:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <executions>
        <execution>
            <id>default-cli</id>
            <configuration>
                <target>
                    <echo message="DIRECT INVOCATION"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

When directly invoking `antrun:run`, Maven can pick up the `default-cli` configuration to print `DIRECT INVOCATION`. However, having only a `default-cli` execution **does not automatically bind the goal to the `verify` phase**.

`default-cli` is often useful when a goal's parameters should differ between direct invocation and lifecycle invocation without duplicating the whole POM.

## 13. Plugin-Level Config vs. Execution-Level Config

Two important locations:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>

    <configuration>
        <target>
            <echo message="PLUGIN-LEVEL"/>
        </target>
    </configuration>

    <executions>
        <execution>
            <id>bound-check</id>
            <phase>verify</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="EXECUTION-LEVEL"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This snippet is only for learning configuration structure, **not a direct replacement for the demo POM**. Normally:

- Plugin-level `<configuration>` sets shared parameters across plugin invocations.
- Execution-level `<configuration>` holds parameters specific to the chosen execution.
- Maven merges configurations according to model/Plexus configuration rules; certain elements can be merged rather than replaced wholesale.
- When parent/child POMs both configure a plugin, inheritance and execution IDs can change the effective configuration.

**Do not conclude that every execution-level config automatically applies when invoking `plugin:goal`.** For typical direct invocations, check `default-cli`/plugin-level configuration or deliberately invoke `goal@executionId`.

## 14. Packaging Bindings, POM Executions, and Default Phases

There are at least three sources that cause a goal to run when a phase is reached:

1. **Default lifecycle mapping by packaging**. With `jar`, Maven already binds `compiler:compile` to the `compile` phase.
2. **Execution declaring a phase in the POM**. E.g., `<phase>verify</phase>` with `antrun:run` in this lesson.
3. **Default phase from the goal descriptor**, when a valid execution declares a goal having a `defaultPhase` without specifying `<phase>` itself.

The third case is easy to misunderstand. A goal having a default phase in metadata **does not mean it runs automatically in every project merely because the plugin is present in the POM**. There must be a valid execution/binding or an explicit direct invocation.

Do not write:

~~~xml
<execution>
    <id>my-check</id>
    <goals><goal>check</goal></goals>
</execution>
~~~

and blindly assert that `check` will run at `verify`. First you must know which plugin provides `check`, that goal's default phase metadata, and whether Maven binds the execution. When targeting a specific milestone, explicitly declaring `<phase>` is usually easier to verify.

## 15. One Phase Can Invoke Multiple Goals

There is no rule saying "one phase runs only one goal." For example, multiple executions on the same phase (a snippet inside an already-defined plugin):

~~~xml
<executions>
    <execution>
        <id>check-first</id>
        <phase>verify</phase>
        <goals><goal>run</goal></goals>
        <configuration>
            <target><echo message="FIRST"/></target>
        </configuration>
    </execution>
    <execution>
        <id>check-second</id>
        <phase>verify</phase>
        <goals><goal>run</goal></goals>
        <configuration>
            <target><echo message="SECOND"/></target>
        </configuration>
    </execution>
</executions>
~~~

Maven can execute `antrun:run` twice at `verify`, each with a different ID and target. Each execution ID must be unique **within the same plugin declaration**. Under parent/child inheritance, executions sharing the same ID can merge/override according to Maven rules.

If you want to use a plugin twice, do not duplicate the plugin as two separate entries in `<build><plugins>`. The clean approach is **one plugin with multiple executions**.

Ordering among goals in the same phase can be influenced by default bindings, declaration order, and inheritance. When ordering truly matters, inspect the lifecycle execution plan and logs on your Maven version rather than inferring from an isolated POM snippet.

## 16. Mixing Phases and Goals on One Command Line

Maven allows:

~~~bash
mvn clean dependency:tree package
~~~

Execution order is:

1. Run the clean lifecycle up to `clean`.
2. Directly invoke the `dependency:tree` goal.
3. Run the default lifecycle up to `package`.

A different command:

~~~bash
mvn clean package dependency:tree
~~~

invokes `dependency:tree` **after** the packaging step. That difference can matter for goals needing outputs from earlier steps.

Do not confuse `mvn package clean` with `mvn clean package`. The former can build the JAR and then delete outputs afterward because phases were requested in an unintended order.

Likewise, there is no need to run `mvn compile test` when the goal is simply reaching the `test` phase: `mvn test` already traverses `compile`. Specifying extra phases can cause some goals to run again without adding value.

## 17. Exception: Direct Goals Can Fork a Lifecycle

Saying "invoking a goal directly **never** runs other phases" is too absolute. Some plugin goals can request a **forked lifecycle** via dedicated metadata (such as the Maven Plugin API's `@Execute` mechanism), causing Maven to run additional phases/goals during execution.

However, that is **goal-specific behavior**, not because every `plugin:goal` command is an alias for a phase. To be certain:

- Read the goal's documentation and plugin descriptor.
- Check whether the goal forks a lifecycle or requires preparatory conditions.
- Inspect logs of an actual invocation.
- Distinguish a goal requiring **dependency resolution** from a goal requiring **prior phases to run**; those two are not the same.

For instance, direct `compiler:compile` should still not be used as a substitute for full `mvn compile` in projects with source/resource generation.

## 18. How to Diagnose Which Execution Actually Ran

### 18.1. Reading Build Logs

Run:

~~~bash
mvn -B -ntp clean verify
~~~

Look for lines matching:

~~~text
... resources:...:resources (default-resources) ...
... compiler:3.13.0:compile (default-compile) ...
... compiler:3.13.0:testCompile (default-testCompile) ...
... surefire:3.2.5:test (default-test) ...
... jar:3.4.2:jar (default-jar) ...
... antrun:3.1.0:run (verify-jar) ...
[echo] VERIFY-JAR: expected archive exists
~~~

Ellipses represent log details that vary by Maven/plugin. What you need to verify is **plugin goal + execution ID + execution result**.

### 18.2. Effective POM

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

In the effective file, search for `maven-antrun-plugin`, `verify-jar`, `<phase>verify</phase>`, and `<goal>run</goal>`. If a plugin/goal is declared in a profile or parent, the effective POM reflects the applied context.

With Help Plugin supporting verbose mode:

~~~bash
mvn -B -ntp help:effective-pom -Dverbose=true -Doutput=effective-verbose.xml
~~~

Additional comments can help trace the origin of elements. **The effective POM shows configuration**, not proof an execution ran; cross-check with logs, test reports, and artifacts.

### 18.3. Describing Goals and Parameters

~~~bash
mvn -B -ntp help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
~~~

Help Plugin can display parameters and goal metadata. Do not blindly guess that parameter `<foo>` can always be configured via `-Dfoo=...`; the property expression declared by the plugin may differ from the XML parameter name.

### 18.4. Right Profile and Module

If a goal is configured only inside a `ci` profile, diagnose with the matching flags:

~~~bash
mvn -Pci help:active-profiles
mvn -Pci help:effective-pom -Doutput=effective-ci.xml
mvn -Pci verify
~~~

In multi-module builds, child modules can have different effective POMs/executions from the root. When investigating, inspect the **right module**, `-pl`/`-am` CLI flags, and execution IDs in logs rather than reading only the aggregator's `pom.xml`.

## 19. Troubleshooting by Symptom

| Symptom | Common possibilities | Resolution |
| --- | --- | --- |
| `mvn surefire:test` runs no tests | Test classes not compiled, different plugin detection, or tests skipped | Use `mvn test`, check `target/test-classes` and Surefire reports |
| `mvn compiler:compile` misses generated sources | Goal in `generate-sources` was skipped | Use `mvn compile`; check source-generation execution |
| `mvn jar:jar` builds JAR missing classes | Invoked JAR goal before compile | Run `mvn package` after clean |
| `mvn verify` skips quality scanner | Plugin goal not bound or profile inactive | Check `<executions>` and effective POM |
| `mvn antrun:run` does not run `verify-jar` | Execution-level config is not `default-cli` | Run `verify` phase or direct `antrun:run@verify-jar` |
| `antrun:run@verify-jar` fails missing JAR | Direct goal does not run package automatically | Use `mvn clean verify` or build the artifact first |
| Goal executes twice | Bound to lifecycle and also invoked directly, or multiple executions | Compare command line and execution IDs |
| Maven cannot find plugin prefix | Plugin metadata/group/repository mismatch | Use fully qualified goal to isolate prefix errors |
| Goal runs at unexpected phase | Wrong phase, defaultPhase, or packaging mapping | Check descriptor, effective POM, and logs |
| Local differs from CI | Different profile, parent, plugin versions, settings, or Maven/JDK | Reproduce with same `-P`/`-D`/`-s` flags and versions |

Before editing configuration, **pinpoint which goal failed**. A `PluginResolutionException` where Maven cannot download a plugin differs from a downloaded plugin whose execution is unbound. A `BUILD SUCCESS` log also does not guarantee the expected plugin ran.

## 20. The `integration-test` and `verify` Case

For integration testing, phases serve distinct purposes:

~~~text
pre-integration-test  → prepare environment
integration-test      → run integration tests
post-integration-test → clean up environment and collect results
verify                → evaluate results, perform final checks
~~~

Do not stop the pipeline at `mvn integration-test` if the project needs cleanup/evaluation in later phases. Typically choose `mvn verify` and bind the needed goals—for example, Failsafe Plugin provides `integration-test` and `verify` goals.

Likewise, invoking `failsafe:integration-test` or `failsafe:verify` directly does not always reproduce the full lifecycle setup/run/teardown workflow. Plugin documentation and the actual POM govern which steps must run.

## 21. Designing Pipelines and Avoiding Redundant Runs

For **verifying from a clean state**:

~~~bash
mvn -B -ntp clean verify
~~~

is an appropriate choice when the project properly configures all required checks. There is no need to hand-craft a chain of standalone goals `compiler:compile` → `surefire:test` → `jar:jar` → custom check to mimic the lifecycle; such a chain easily omits generated resources, test compilation, Failsafe cleanup, and POM-specific executions.

For **diagnostics**, direct goal invocation is appropriate:

~~~bash
mvn -B -ntp dependency:tree
mvn -B -ntp help:effective-pom
~~~

For **running a check on demand**, `goal@executionId` can be used if preconditions are understood. For instance, the JAR check in Section 7 requires the artifact to already exist before calling it directly.

When binding a goal with side effects (uploads, API calls, modifying files outside `target`), carefully review safety and phase placement. Configuring it in the POM means the goal may execute automatically in CI whenever any environment runs up to that phase.

## 22. Self-Check Questions

1. **How do `mvn compile` and `mvn compiler:compile` differ?** The first requests the phase and all bindings prior/at it; the second requests the goal directly.
2. **Does `mvn test` automatically pass through `compile` in the default lifecycle?** Yes, following phase order.
3. **Does `mvn surefire:test` guarantee tests are compiled from clean sources?** You should not assume so.
4. **Does placing a plugin in `<build><plugins>` make it run automatically at `verify`?** No, unless there is a matching binding/execution or it is invoked separately.
5. **Does `mvn package` in the demo run `verify-jar`?** No, because that execution is bound to the `verify` phase.
6. **What steps does `mvn verify` run in the demo?** Compile, test, package JAR, then AntRun `verify-jar` and related bindings.
7. **Why does `mvn clean antrun:run@verify-jar` intentionally fail?** Because clean deletes the artifact and the direct goal does not run package first.
8. **Does `goal@executionId` mean running the lifecycle up to the execution's phase?** No, it selects the execution config for a direct invocation.
9. **What execution ID does a directly invoked goal usually get?** `default-cli`.
10. **What is the usual default execution ID for compiler compile in the JAR lifecycle?** `default-compile`.
11. **Does `<pluginManagement>` automatically bind every plugin to a phase?** No, it manages versions/configurations to be used when plugins are applied.
12. **To run the same goal twice in the same phase, what do you do?** Create two executions with distinct IDs inside a single plugin declaration.
13. **Which tools inspect effective versions, goals, and phases?** `help:effective-pom` and build logs.
14. **Can a direct goal still run another lifecycle?** Yes, if the goal is designed to fork a lifecycle; check metadata/documentation.
15. **Why is `mvn compile test` usually unnecessary when the target is testing?** `mvn test` already passes through `compile`.
16. **When a plugin downloads yet does not run, should you fix `pluginRepositories` first?** No. Inspect execution bindings and profiles first.
17. **When a goal only has configuration inside execution `verify-jar`, does `mvn antrun:run` automatically use that config?** Not automatically; check `default-cli` and plugin-level configuration.
18. **In the demo, is the `VERIFY-JAR` line stdout from the Java App?** No. It is a log line from AntRun; App only prints `Hello, Maven` when run with `java`.
19. **Can a phase have zero goals?** Yes. An empty phase performs no automatic checks.
20. **When releasing, should you run `jar:jar` alone or `verify`?** Usually run an appropriate lifecycle phase so configured verification steps have a chance to run; `jar:jar` alone does not replace full verification.

## 23. Checklist When Configuring Maven Plugins

- [ ] Clearly identified intent: invoking a single goal or running a full phase/lifecycle.
- [ ] Read goal documentation, parameters, and required input preconditions.
- [ ] Checked `packaging` and its default lifecycle mapping.
- [ ] If automatic execution is desired, explicitly declared `<executions>`, `<phase>`, and `<goals>`.
- [ ] Each execution uses a clear ID; multiple executions sit under a single plugin declaration.
- [ ] Distinguished plugin-level configuration, execution-level configuration, and `default-cli`.
- [ ] For direct `goal@executionId`, verified Maven support and prerequisite outputs exist.
- [ ] Pinned important plugin versions to avoid environment-dependent discrepancies.
- [ ] Inspected `help:effective-pom`, active profiles, and logged execution IDs.
- [ ] Verified test reports, generated resources, and actual artifacts.
- [ ] Checked whether goals fork a lifecycle if designed to do so by the plugin.
- [ ] Distinguished multi-module/parent inheritance from root aggregation.
- [ ] Avoided placing tokens/passwords in POMs or debug logs.
- [ ] For CI, executed appropriate verification phases rather than convenient isolated goals.

## Official References

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, goals, ordering, default bindings, and command combinations.
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): `<executions>`, `<phase>`, goal default phase, and `goal@executionId`.
- [Apache Maven — Configuring Default Mojo Executions](https://maven.apache.org/guides/mini/guide-default-execution-ids.html): `default-cli` and `default-compile`.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `<build><plugins>`, executions, inheritance, and pluginManagement.
- [Maven AntRun Plugin — Usage](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/usage.html): `antrun:run` goal and `<target>` configuration.
- [Apache Ant — Available](https://ant.apache.org/manual/Tasks/available.html) and [Fail](https://ant.apache.org/manual/Tasks/fail.html): checking files and failing builds when conditions are unmet.
- [Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): viewing the effective POM.
- [Maven Help Plugin — describe](https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html): viewing plugin goals and parameters.

**Conclusion:** `mvn plugin:goal` invokes **one specific task**; `mvn phase` asks Maven to traverse a **sequence of phases** and execute all bound goals along the way. `<executions>` connects goals to lifecycle timing, while `goal@executionId` selects an execution's configuration during direct invocation **without automatically running earlier phases**. When verifying or releasing, prefer target phases with configured quality gates and confirm goals actually ran via logs and reports.
