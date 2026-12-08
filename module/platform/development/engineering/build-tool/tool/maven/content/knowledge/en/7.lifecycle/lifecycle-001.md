# Maven Lifecycle, Phase, and Goal: Distinguishing the Three Concepts

## 1. Why Do We Need to Distinguish Them?

When running `mvn package`, Maven may validate the project, process resources, compile Java, compile tests, run tests, and then create a JAR file. However, the word `package` in the command is **not** a plugin name; it is a **phase** within a build **lifecycle**. The actual work at each phase is performed by the **goals** of Maven plugins.

A common mistake is treating `mvn test` as equivalent to `mvn surefire:test` or treating `mvn clean` as equivalent to `mvn clean:clean`. These pairs of commands may invoke a certain goal in common, but their execution scope and preparation steps are different.

After this lesson, you will be able to:

1. State precisely the difference between a **lifecycle**, a **phase**, and a **plugin goal**.
2. Explain why invoking a phase traverses every phase preceding it in the same lifecycle.
3. Distinguish Maven's three built-in lifecycles: `default`, `clean`, and `site`.
4. Describe how `packaging` and `pom.xml` determine which goals are bound to which phases.
5. Compare `mvn compile`, `mvn test`, `mvn package`, `mvn verify`, `mvn install`, `mvn deploy`, and direct `plugin:goal` invocations.
6. Read logs to identify goals, execution IDs, and execution order; configure a plugin goal for a phase using `<executions>`.
7. Practice with a Java 17 project containing real source code and tests; troubleshoot errors caused by choosing the wrong phase or goal.

**Three core concepts:**

| Concept | Simple Meaning | Example | Role |
| --- | --- | --- | --- |
| **Lifecycle** | A build process consisting of multiple ordered stages | `default`, `clean`, `site` | Defines the sequence of phases and their before–after relationships |
| **Phase** | A milestone/stage within a lifecycle | `compile`, `test`, `package`, `verify` | Serves as the stopping point when the user asks Maven to run a lifecycle |
| **Goal** | A specific task provided by a plugin | `compiler:compile`, `surefire:test`, `jar:jar` | Actually performs work such as compiling, testing, and packaging |

Mental model:

~~~text
Lifecycle: default
   ├── validate
   ├── ...
   ├── compile ───────────> compiler:compile  (goal of Compiler Plugin)
   ├── ...
   ├── test ──────────────> surefire:test      (goal of Surefire Plugin)
   ├── ...
   ├── package ───────────> jar:jar            (goal of JAR Plugin if packaging=jar)
   ├── ...
   ├── verify
   ├── install ───────────> install:install
   └── deploy ────────────> deploy:deploy
                          `
                      plugin goals do the work
~~~

The diagram only shows **some typical phases/goals** of a `packaging=jar` project. In practice, there are intermediate phases, multiple goals on the same phase, and goals configured by the project itself. **Not every phase has a default goal**, so Maven can pass through a phase without running any visible task at that phase.

## 2. Lifecycle: An Ordered Process

A **build lifecycle** is a sequence of phases defined by Maven. Users typically invoke a **target phase**, for example:

~~~bash
mvn package
~~~

Maven identifies the lifecycle containing the `package` phase, then processes the phases in order **from the beginning up to and including `package`**. Any goals bound to the phases along the way are executed. This explains why `mvn package` normally compiles and runs unit tests before packaging without requiring you to type separate commands.

Maven has three built-in lifecycles:

| Lifecycle | Memorable Phases | Objective |
| --- | --- | --- |
| `default` | `validate` → `compile` → `test` → `package` → `verify` → `install` → `deploy` | Build, verify, install, and distribute artifacts |
| `clean` | `pre-clean` → `clean` → `post-clean` | Clean outputs from the previous build |
| `site` | `pre-site` → `site` → `post-site` → `site-deploy` | Generate and publish the project site/documentation |

The three lifecycles are separate sequences. `mvn clean` follows the **clean lifecycle**; it **does not automatically** compile the project. `mvn package` follows the **default lifecycle**; it **does not automatically** delete the `target/` directory before building. If you want both to clean and to build, invoke:

~~~bash
mvn clean package
~~~

The command above has two target phases belonging to two different lifecycles: Maven runs the `clean` part first, then the `default` part up to `package` in the order the tasks are requested on the command line. There is no single lifecycle named `clean package`.

A familiar command in CI is:

~~~bash
mvn -B -ntp clean verify
~~~

`-B` is batch mode; `-ntp` reduces download progress output. This command cleans outputs and then traverses the default lifecycle up to `verify`. The actual level of verification depends on the configured plugins/tests; the phase name `verify` **does not automatically create** tests that do not yet exist.

## 3. Phase: Milestones in Each Lifecycle

### 3.1. Full Order of the default Lifecycle

The phases of the default lifecycle in Maven 3 include:

~~~text
validate
initialize
generate-sources
process-sources
generate-resources
process-resources
compile
process-classes
generate-test-sources
process-test-sources
generate-test-resources
process-test-resources
test-compile
process-test-classes
test
prepare-package
package
pre-integration-test
integration-test
post-integration-test
verify
install
deploy
~~~

**Important to understand:** `mvn test` does not just run the two phases `compile` and `test`. Maven traverses **all** phases from `validate` through `test`, including phases that do not appear in the log because they have no bound goals.

Typical phase groups:

| Phase Group | Common Role |
| --- | --- |
| `validate`, `initialize` | Check conditions/configuration and prepare initial information |
| `generate-sources`, `process-sources` | Generate and process source code if the project has corresponding plugins |
| `generate-resources`, `process-resources` | Prepare/copy resources used when running the application |
| `compile` | Compile main Java sources when a Compiler Plugin is bound |
| `generate-test-sources` through `test-compile` | Prepare test resources/sources and compile tests |
| `test` | Run unit tests using the configured plugin/framework |
| `prepare-package`, `package` | Prepare and create artifacts such as JAR/WAR |
| `pre-integration-test`, `integration-test`, `post-integration-test` | Prepare, run, and clean up the integration test environment if configured |
| `verify` | Perform additional verification checks/criteria bound to the phase |
| `install` | Place the artifact into the Maven local repository for other projects on the machine to use |
| `deploy` | Upload the artifact to a configured and accessible remote repository |

Do not treat a phase name as a guarantee. For example, **`test` is a phase name**, but to run JUnit you need test dependencies, suitable test classes, and the corresponding test runner plugin. If a project has no tests, Maven can still pass through `test` successfully. Similarly, if integration tests are not configured, the integration test phases may not run any integration tests at all.

### 3.2. A Phase May Have No Work

A phase is **not an executable program itself**. It is a slot where Maven arranges goals. For a simple project, `initialize` or `generate-sources` may have no goals. The fact that Maven “passes through” a phase does not mean the log must print a corresponding task line.

Therefore:

- `mvn validate` can finish very quickly if no extra goals are bound to `validate`.
- `mvn generate-sources` may generate no files if the project has not declared a code-generation plugin.
- `mvn verify` passes through `verify` but does not automatically run quality checks beyond the goals already bound.

To add work at a phase, you must choose a plugin goal and configure binding that goal to the phase, or rely on the default binding from packaging.

### 3.3. `clean` and `site` Have Their Own Phases

`clean` lifecycle:

~~~text
pre-clean → clean → post-clean
~~~

`mvn clean` traverses `pre-clean` and then `clean`; by default `maven-clean-plugin:clean` cleans build output directories such as `target/`. It does not mean deleting sources, the POM, the `~/.m2` cache, or files you created manually outside the output directory, unless suitable additional cleanup configuration is present.

`site` lifecycle:

~~~text
pre-site → site → post-site → site-deploy
~~~

`mvn site` asks Maven to generate a site according to the configured report/site plugins. `mvn site-deploy` proceeds to the site publishing phase (and preceding site phases), but to publish successfully a configured destination is required. **Site deployment** is different from the `deploy` of an artifact in the default lifecycle.

## 4. Goal: A Specific Task Belonging to a Plugin

A Maven plugin contains one or more goals. The common representation on the command line is `pluginPrefix:goal`:

~~~bash
mvn compiler:compile
mvn surefire:test
mvn jar:jar
mvn clean:clean
~~~

The name before the `:` is the **plugin prefix**, not a lifecycle. The part after the `:` is the **goal** name of that plugin. The shorthand invocation depends on Maven's plugin/prefix resolution mechanism; to avoid depending on plugin resolution, you can invoke the full plugin coordinates, version, and goal:

~~~bash
mvn org.apache.maven.plugins:maven-compiler-plugin:3.14.0:compile
~~~

Corresponding goals operate at a concrete level:

| Goal | Plugin | Work |
| --- | --- | --- |
| `compiler:compile` | Maven Compiler Plugin | Compile application sources |
| `compiler:testCompile` | Maven Compiler Plugin | Compile test sources |
| `resources:resources` | Maven Resources Plugin | Process/copy application resources |
| `resources:testResources` | Maven Resources Plugin | Process/copy test resources |
| `surefire:test` | Maven Surefire Plugin | Run unit tests |
| `jar:jar` | Maven JAR Plugin | Create a JAR from project outputs |
| `clean:clean` | Maven Clean Plugin | Clean output directories |
| `install:install` | Maven Install Plugin | Install artifact into the local repository |
| `deploy:deploy` | Maven Deploy Plugin | Push artifact to a remote repository |

**Goals can be invoked via two mechanisms:**

1. **Through lifecycle binding:** When running `mvn package`, Maven reaches the `compile` phase and executes `compiler:compile` if this goal is bound to that phase; the same applies to related goals.
2. **Direct invocation:** When running `mvn compiler:compile`, you request a specific goal, **not automatically asking Maven to traverse all phases from `validate` to `compile`**.

A plugin goal may have a **default phase** in its metadata. This only suggests a phase to bind the goal when the plugin is included in the lifecycle via appropriate configuration; it **does not turn a direct goal invocation into running the entire lifecycle**. The `<executions>` configuration in the POM helps declare when a goal is run.

## 5. Who Decides Which Goal Binds to Which Phase?

Maven assembles an **execution plan** (the plan of goals to execute) by considering:

1. The target phase requested by the user, for example `package`.
2. The lifecycle containing that phase.
3. The project's **packaging** and the default goal mappings for that packaging.
4. Plugin executions declared or inherited in `pom.xml` (including parent/active profiles).
5. Specific configurations of plugins, Java, dependencies, and the environment.

### 5.1. Packaging Creates Default Bindings

In the POM:

~~~xml
<packaging>jar</packaging>
~~~

For a standard `jar` project, Maven typically has the following default bindings:

| Phase | Typical Goal |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `process-test-resources` | `resources:testResources` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |
| `install` | `install:install` |
| `deploy` | `deploy:deploy` |

This is the **typical mapping for packaging=jar**. Default plugin versions, execution details, and additional goals may depend on the Maven version, parent POM, and plugin configuration. With `packaging=war`, the `package` phase may use the WAR packaging goal instead of `jar:jar`. With `packaging=pom`, Java compilation/JAR packaging phases are typically not bound like in a JAR project, though `install`/`deploy` still apply to the POM artifact.

**Important rule:** with the same `mvn package` command, two projects with different `packaging` values can produce different artifacts. The lifecycle and phase order are the shared framework; which goals are bound depends on the project type.

### 5.2. Configuration in the POM Can Add Goals to a Phase

For example, suppose you want to print a marker to the log every time the build passes through `validate`. You can use the Maven Antrun Plugin and declare an execution:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <executions>
        <execution>
            <id>announce-validate</id>
            <phase>validate</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="VALIDATE: checked project configuration"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is an **XML snippet placed inside `<build><plugins>`**, not a standalone POM file. Explanation:

- `artifactId` and `version` identify the plugin and plugin version.
- `<execution>` is a specific execution configuration of the plugin.
- `<id>announce-validate</id>` helps distinguish the execution in logs and when configuration is inherited.
- `<phase>validate</phase>` specifies the stage the goal must participate in.
- `<goal>run</goal>` selects the `antrun:run` goal.
- `<configuration><target>...` passes the Ant `echo` task to the goal.

Thus `mvn validate` **now has** a goal doing work: `antrun:run` prints the message line. If you invoke `mvn compile`, Maven still passes through `validate` so this goal also runs, followed by goals bound to subsequent phases. If you invoke `mvn clean` alone, Maven does not traverse the default lifecycle `validate`, so the goal above is not invoked solely by the clean command.

If `<executions>` is not declared and the goal has no default lifecycle binding, **listing a plugin in `<plugins>` does not automatically make the goal run**. Declaring a version in `<pluginManagement>` only manages configuration/version for where it is used; it does not automatically bind a new goal to the lifecycle.

### 5.3. A Goal with a Default Phase Still Needs to Be Bound via the Appropriate Mechanism

Many Maven goals have a default phase documented in the plugin documentation. For example, the `compiler:compile` goal has default phase `compile`; the `compiler:testCompile` goal has default phase `test-compile`. If you create an `<execution>` with `<goals>` and omit `<phase>`, Maven can use the goal's default phase. If the goal has no default phase, an execution omitting `<phase>` may not run when invoking the lifecycle.

Do not interpret “goal has a default phase” as meaning simply placing the plugin in the POM will always make the goal run. Check the packaging default bindings, `<executions>`, and effective POM to know what actually happens.

### 5.4. Multiple Goals in the Same Phase

A phase can have multiple goals:

~~~text
package
  ├── jar:jar             (default goal for packaging=jar)
  └── jar:test-jar        (goal added by plugin configuration)
~~~

Usually, goals bound by default from packaging run before additional goals configured in the POM; among executions declared in the POM, order and inheritance mechanisms have an impact, so consult the Maven documentation for your version and check the actual log.

**Do not equate the number of goals with the number of phases:** a phase can have 0, 1, or multiple goals, and a single goal can be configured to run in multiple executions/phases.

## 6. Complete Java 17 Experiment

The sample project below lets you observe both **phases** and **goals** via build output. You need JDK 17+ with a compatible Maven 3.x, or a Maven Wrapper prepared by the project. Plugins/dependencies may be downloaded from the Maven repository on the first run.

Structure:

~~~text
lifecycle-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── dev/
    │           └── example/
    │               ├── Calculator.java
    │               └── App.java
    └── test/
        └── java/
            └── dev/
                └── example/
                    └── CalculatorTest.java
~~~

### 6.1. Complete POM

Create `pom.xml` at the project root:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>lifecycle-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                <version>3.14.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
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
                        <id>announce-validate</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo message="VALIDATE: checked project configuration"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

In this POM:

- `packaging=jar` uses the default goal mappings of a JAR project.
- Compiler Plugin handles compilation and takes the Java target from `maven.compiler.release=17`.
- `junit-jupiter` is a dependency with `scope=test` for writing tests; Surefire 3.5.2 is the plugin that runs unit tests when reaching the `test` phase.
- JAR Plugin creates the artifact at the `package` phase.
- Antrun Plugin additionally binds `antrun:run` to the `validate` phase and prints an easily recognizable marker.

**Note:** `<scope>test</scope>` is a dependency scope on the classpath; it is **not** the `test` phase name and is not a way to tell Maven to run tests. Sharing the word “test” across these mechanisms does not make them identical.

### 6.2. Two Application Classes

Create `src/main/java/dev/example/Calculator.java`:

~~~java
package dev.example;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }
}
~~~

Create `src/main/java/dev/example/App.java`:

~~~java
package dev.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Result: " + Calculator.add(7, 5));
    }
}
~~~

Both classes use basic Java APIs and require no frameworks. Run them using `java -cp target/classes dev.example.App` after passing through the `compile` phase.

### 6.3. JUnit 5 Test

Create `src/test/java/dev/example/CalculatorTest.java`:

~~~java
package dev.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(12, Calculator.add(7, 5));
    }
}
~~~

This class is placed in `src/test/java`; the test method has the `@Test` annotation, matching Surefire's JUnit Jupiter discovery mechanism. With one passing test as above, the Surefire report is expected to show **1 test, 0 failures, 0 errors, 0 skipped**, unless the actual configuration adds other tests or changes discovery rules.

### 6.4. Run and Observe Phase by Phase

Open a terminal in the `lifecycle-demo` directory.

**Stage 1 — validate only:**

~~~bash
mvn -B -ntp validate
~~~

In the log there will be an invocation of `maven-antrun-plugin:run` associated with execution `announce-validate`, along with a marker containing:

~~~text
VALIDATE: checked project configuration
~~~

This is a **log identification snippet**, not a guarantee of the exact full stdout (Maven also prints metadata, plugin download progress, `BUILD SUCCESS`, etc.). Because the `compile` phase has not been reached, do not use this run to conclude that `Calculator.class` has been compiled.

**Stage 2 — up to compile:**

~~~bash
mvn -B -ntp compile
java -cp target/classes dev.example.App
~~~

Maven runs the phases from `validate` to `compile`, including the Antrun marker at `validate` and `compiler:compile` at `compile`. If the final Java command runs successfully, the exact stdout is:

~~~text
Result: 12
~~~

**Stage 3 — up to test:**

~~~bash
mvn -B -ntp test
~~~

Maven traverses `test-compile` and then `test`. You can recognize the `compiler:testCompile` and `surefire:test` goals; the `CalculatorTest.addsTwoNumbers` test is executed. This command **does not request the `package` phase**, so do not use it as proof that a new JAR has been packaged.

**Stage 4 — up to package:**

~~~bash
mvn -B -ntp package
jar tf target/lifecycle-demo-1.0.0.jar
~~~

Maven runs up to `package`, including unit tests at the `test` phase beforehand, then uses `jar:jar` to create the JAR. The `jar tf` command should list entries such as:

~~~text
dev/example/Calculator.class
dev/example/App.class
~~~

The example JAR **does not have `Main-Class` configured in its manifest**, so `java -jar target/lifecycle-demo-1.0.0.jar` is not a guaranteed way to run it. Use `java -cp target/classes dev.example.App` or configure the manifest if an executable JAR is actually needed.

**Stage 5 — clean and verify:**

~~~bash
mvn -B -ntp clean verify
java -cp target/classes dev.example.App
~~~

`clean` deletes old build outputs (by default in `target/`). The default lifecycle's `verify` runs phases up to and including `verify`, so it must recompile and retest. In the example, no dedicated quality goal is declared at `verify`; tests actually run at `test`. The `java` command continues to print `Result: 12`.

**Stage 6 — install into the local repository:**

~~~bash
mvn -B -ntp install
~~~

`install` traverses the default lifecycle phases up to `install`, creating/installing the artifact into the local Maven repository, typically at:

~~~text
~/.m2/repository/dev/example/lifecycle-demo/1.0.0/
    lifecycle-demo-1.0.0.pom
    lifecycle-demo-1.0.0.jar
~~~

The exact path may differ if using `settings.xml` or `-Dmaven.repo.local`. `install` is **not synonymous with** `deploy` to a remote repository.

**Stage 7 — deploy (only after preparing a real repository):**

`mvn deploy` goes through the `deploy` phase and attempts to upload the artifact to a remote repository. The POM example above **has no repository address/credentials configured**; therefore do not expect `mvn deploy` to succeed in the default environment. You need `distributionManagement` or a suitable deploy mechanism and authentication permissions. Do not use `deploy` just to check compile/test during initial learning.

## 7. Comparing Phase Commands with Direct Goal Invocations

This is the part that causes the most confusion.

| Command | Request Type | Scope Requested from Maven |
| --- | --- | --- |
| `mvn validate` | Default phase | All phases from the start to `validate`; runs bound goals |
| `mvn compile` | Default phase | `validate` → ... → `compile` |
| `mvn compiler:compile` | Direct goal | Invokes the Compiler Plugin's `compile` goal, **without requesting the preceding phase chain** |
| `mvn test` | Default phase | `validate` → ... → `test`; includes test-compile and bound test goals |
| `mvn surefire:test` | Direct goal | Invokes the Surefire goal, does not automatically run all phases up to `test` |
| `mvn package` | Default phase | `validate` → ... → `package` |
| `mvn jar:jar` | Direct goal | Invokes the JAR goal, may use existing build outputs; does not automatically compile/test |
| `mvn verify` | Default phase | Up to `verify`, including `package` and preceding integration test phases |
| `mvn install` | Default phase | Up to `install`, including `verify` |
| `mvn deploy` | Default phase | Up to `deploy`, including `install` |
| `mvn clean` | Clean phase | `pre-clean` → `clean` |
| `mvn clean:clean` | Direct goal | Runs the Clean Plugin's clean goal, does not automatically run `pre-clean` |
| `mvn site` | Site phase | `pre-site` → `site`; does not automatically package JAR |
| `mvn clean package` | Two phases from two lifecycles | Cleans first, then runs default up to `package` |

Example of an error from misunderstanding:

~~~bash
mvn jar:jar
~~~

If `target/classes` remains from an old build, the goal may package **stale classes**; if classes are missing or configuration is unsuitable, the goal may produce an empty JAR or fail. This command does not guarantee running the compiler and unit tests. To create a JAR from current sources through the Maven lifecycle, use:

~~~bash
mvn clean package
~~~

Similarly, `mvn surefire:test` before running `test-compile` may have no updated test classes to run. `mvn test` is the standard choice because Maven automatically traverses the preparation steps in order.

**Remember:** invoking a phase means **Maven follows the schedule**, whereas directly invoking a goal means **Maven performs the specified task**. Direct goals sometimes declare their own data/dependency requirements, but that does not make them equivalent to a phase.

## 8. Why Is Calling `mvn verify` Usually Safer Than `mvn integration-test`?

The default lifecycle contains three phases related to integration testing:

~~~text
pre-integration-test
integration-test
post-integration-test
verify
~~~

This group is designed so plugins can **initialize resources** (server/database), **run integration tests**, **clean up the environment**, and then **evaluate the results**.

If you only invoke:

~~~bash
mvn integration-test
~~~

Maven stops at `integration-test` and may **not yet run `post-integration-test` or `verify`**. When using the Maven Failsafe Plugin under its common design, the `failsafe:integration-test` goal records results for the `failsafe:verify` goal to check afterward. Thus stopping early risks failing to clean up the environment properly or failing to report test failures as you expect.

In a project with integration tests configured, the commonly used choice is:

~~~bash
mvn clean verify
~~~

However, do not infer that `verify` **automatically** runs integration tests: the appropriate plugin/goals must be declared, such as Maven Failsafe Plugin bound to `integration-test` and `verify`. Maven Surefire normally runs unit tests at `test`, while Failsafe targets integration tests when configured.

## 9. How to Read Logs to See Lifecycle, Phase, and Goal

In the `mvn package` log of the example above, you will typically encounter sections similar to:

~~~text
--- maven-antrun-plugin:3.1.0:run (announce-validate) @ lifecycle-demo ---
...
--- maven-compiler-plugin:3.14.0:compile (default-compile) @ lifecycle-demo ---
...
--- maven-compiler-plugin:3.14.0:testCompile (default-testCompile) @ lifecycle-demo ---
...
--- maven-surefire-plugin:3.5.2:test (default-test) @ lifecycle-demo ---
...
--- maven-jar-plugin:3.4.2:jar (default-jar) @ lifecycle-demo ---
...
BUILD SUCCESS
~~~

This is an **abbreviated illustrative goal log**, not the full expected stdout. Maven also runs resource-processing goals and may print dependency download info, warnings, and test details depending on the environment.

Anatomy of a line:

~~~text
maven-compiler-plugin:3.14.0:compile (default-compile) @ lifecycle-demo
~~~

- `maven-compiler-plugin`: the plugin doing the work.
- `3.14.0`: plugin version.
- `compile`: the **goal** inside the plugin.
- `default-compile`: the **execution id** (identifier for the goal invocation), not the phase name.
- `lifecycle-demo`: the current Maven artifact/module.

Log lines record **goal/execution** names, not necessarily printing a separate header for each phase. To know which phase a goal ran in, cross-reference default bindings, `<execution><phase>` configuration, and goal documentation. Do not conclude that Maven “skipped a phase” simply because the log lacks that phase's name.

### 9.1. Observing the Effective Plan

Useful commands:

~~~bash
mvn -version
mvn -B -ntp help:effective-pom
mvn -B -ntp help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
mvn -B -ntp validate
mvn -B -ntp test
mvn -B -ntp package
~~~

`help:effective-pom` shows the POM configuration after inheritance and profile activation (the output can be very long). `help:describe` provides descriptions of goals and plugin configuration if the Help Plugin can be resolved. Plugins bound to the lifecycle via packaging can have default executions even if you do not write an explicit `<execution>` in the POM.

When investigating a strange build, inspect in order:

1. Which **phase** or **goal** did the user invoke?
2. What `packaging` does the project have?
3. Are there `<executions>` or parent POMs/profiles binding additional goals?
4. Which plugin version is running? Which goals and execution IDs appear?
5. At which phase does the error occur, and were the goal's inputs produced beforehand?

## 10. Plugin, pluginManagement, and execution: Three Configuration Levels

Example:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

`pluginManagement` manages plugin versions/configuration for where they are used or where default packaging already uses them. It **does not create a new execution on its own** just because the plugin is listed there.

Inside `<build><plugins>`, plugin-level `<configuration>` is typically shared configuration for the plugin. `<executions><execution>` elements are used to bind goals and/or configure a specific run.

Example of two different runs of the same goal in two phases:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.1.0</version>
    <executions>
        <execution>
            <id>mark-validate</id>
            <phase>validate</phase>
            <goals><goal>run</goal></goals>
            <configuration>
                <target><echo message="Entering validate"/></target>
            </configuration>
        </execution>
        <execution>
            <id>mark-verify</id>
            <phase>verify</phase>
            <goals><goal>run</goal></goals>
            <configuration>
                <target><echo message="Entering verify"/></target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a snippet placed inside `<build><plugins>`, a standalone illustration **not to be merged into the POM in section 6** if you only want the basic lab. When running `mvn verify`, the first execution occurs at `validate`, and the second at `verify`. When running `mvn test`, only the `mark-validate` execution runs because Maven stops before `verify`.

If multiple executions share the same id in a parent/child relationship, configurations may be merged/overridden according to Maven rules. Using clear IDs and checking the effective POM helps avoid unintended lifecycle changes.

## 11. Things the Lifecycle Does Not Guarantee on Its Own

| Common Misconception | Reality to Verify |
| --- | --- |
| “`mvn test` runs every kind of test.” | Surefire runs discovered unit tests; integration tests may require Failsafe/dedicated goals. |
| “`mvn verify` definitely checks every quality standard.” | Only checks that actually have bound goals/plugins and existing tests will run. |
| “`mvn package` always creates an executable JAR.” | Regular JARs may lack `Main-Class`, bundled dependencies, and runtime configuration. |
| “`mvn install` deploys the application to a server.” | `install` writes the artifact into the build machine's **local Maven repository**. |
| “`mvn deploy` deploys a running application.” | In Maven core, `deploy` is normally **publishing the artifact to a repository**, not deploying an application to a server. |
| “`mvn clean` deletes all caches and dependencies.” | Clean Plugin by default cleans build outputs, not `~/.m2/repository`. |
| “Declaring a plugin in the POM means it runs on every build.” | Requires a default binding or appropriate `<executions>`; direct goal invocation is a separate case. |
| “Calling `compiler:compile` traverses `validate`.” | Directly invoked goals do not automatically run the entire preceding lifecycle. |
| “Each phase has exactly one goal.” | A phase can have 0, 1, or multiple goals. |
| “`<scope>test</scope>` is the `test` phase.” | Dependency scope is a classpath rule, independent of phase names. |

A multi-module project also has a **reactor**: Maven determines module build order based on dependency relationships and runs goals/phases within the scope of each required module. Do not imagine that every module always runs the `compile` phase at the same time before moving to the `test` phase. When reading logs, pay attention to `@ module-name` to see which module a goal is executing on.

## 12. Errors and Troubleshooting Methods

### 12.1. Running `mvn compiler:compile` Results in Missing Resources or Generated Code

**Cause:** calling the compiler goal directly, while the project needs `process-resources` or `generate-sources` beforehand.

**Fix:** run the `mvn compile` phase so Maven traverses the preparation phases; check that the `generate-sources` plugin is bound to the right phase.

### 12.2. `mvn test` Finds No Tests Yet Reports Success

**Cause:** missing test sources, test names/classes not matching discovery rules, missing test engine, or Surefire not properly configured.

**Fix:** check `src/test/java`, test names, annotations, JUnit dependencies, and Surefire plugin version; read reports under `target/surefire-reports`. Do not treat “BUILD SUCCESS” with zero tests as proof that real testing took place.

### 12.3. `mvn package` Creates a JAR, but `java -jar` Reports Missing Main-Class

**Cause:** `jar:jar` only creates a standard archive and does not automatically infer a main class or how to bundle dependencies.

**Fix:** configure manifest `Main-Class` or an appropriate packaging plugin; for the plain Java example in section 6, run `java -cp target/classes dev.example.App`.

### 12.4. Plugin Is Declared but Does Not Run

**Cause:** plugin is only declared in `<plugins>` without goals/executions, the goal has no default phase, the execution is bound to a phase after the target phase, or the plugin is inside an inactive profile.

**Fix:** inspect `<executions>`, `<phase>`, `<goals>`, and `help:effective-pom`; check actual goal logs. If it is only placed in `pluginManagement`, do not treat that as an instruction to run the plugin.

### 12.5. Goal Runs Twice or in the Wrong Order

**Cause:** the goal is already bound by default by packaging and then added again in `<executions>`, or both parent and child declare executions.

**Fix:** read the goal/execution ID list in the log, effective POM, and packaging bindings. Remove redundant duplicate executions or separate IDs/configurations clearly; do not arbitrarily change phases without understanding the goal's inputs/outputs.

### 12.6. `mvn integration-test` Finishes but the Environment Is Not Cleaned Up

**Cause:** you stopped before `post-integration-test`.

**Fix:** configure the full workflow and run `mvn verify` to traverse the post-test phases, with Failsafe/result-checking plugins properly set up.

### 12.7. `mvn install` Succeeds on Machine A, Machine B Still Lacks the Dependency

**Cause:** `install` only writes to Machine A's local repository, not publishing the artifact to a shared repository.

**Fix:** use a remote repository and `deploy` when the project genuinely needs to share binaries; or build the modules in the same reactor if they belong to one project.

### 12.8. `mvn deploy` Reports Missing Repository Information

**Cause:** missing `distributionManagement` or appropriate deploy configuration, or missing authentication permissions.

**Fix:** verify the repository URL, repository id, `settings.xml`, and access permissions. Do not put passwords/tokens directly in the POM or Git.

### 12.9. Build Uses a Different Maven Version Resulting in Different Default Goals

**Cause:** different Maven versions, default plugins, parent POMs, or profiles.

**Fix:** use the project's Maven Wrapper, declare key plugin versions in the POM/pluginManagement, and compare logs/effective POMs. `mvn -version` or `./mvnw -version` is the initial evidence.

## 13. Choosing the Right Command for Your Goal

| You Want To | Typically Suitable Command | Why |
| --- | --- | --- |
| Check basic configuration along with goals bound to `validate` | `mvn validate` | Stops early without requesting compile/test |
| Compile main Java sources | `mvn compile` | Runs required preparation phases in the lifecycle as well |
| Compile and run unit tests | `mvn test` | Traverses `test-compile` and `test` |
| Create a JAR/WAR through the standard workflow | `mvn package` | Includes phases before packaging |
| Clean outputs, then build and run configured verifications | `mvn clean verify` | Executes both the clean lifecycle and default up to verify |
| Share an artifact with other projects on the **same machine** | `mvn install` | Installs the artifact into the local repository |
| Publish an artifact to a shared repository | `mvn deploy` | Requires remote configuration and permissions |
| Generate documentation site | `mvn site` | Uses the site lifecycle; separate from app packaging |
| Try a single goal for diagnostics | `mvn plugin:goal` | Does not automatically request preceding phases |
| Use the repository's exact Maven version | `./mvnw clean verify` (Unix) or `.\mvnw.cmd clean verify` (Windows) | Maven Wrapper selects the Maven version declared by the project; JDK still needs to match |

If project documentation says to run `mvn clean install`, understand that this command includes cleaning outputs, compiling, testing, packaging, verifying, and installing the artifact into the local repository. There is no need to repeatedly invoke `mvn compile`, `mvn test`, `mvn package` beforehand just to reach phases already along the path to `install`.

## 14. Reasoning Practice: Predict the Log Before Running

With the POM in section 6, evaluate the following statements:

1. `mvn validate` will run the `announce-validate` marker? **Yes**, because the Antrun goal is bound to the `validate` phase.
2. Does `mvn compile` run the `announce-validate` marker? **Yes**, because `validate` precedes `compile` in the default lifecycle.
3. Does `mvn clean` run the `announce-validate` marker? **No**, because `clean` belongs to a different lifecycle.
4. Does `mvn test` create a new JAR at `package`? **Not necessarily**, because it stops at `test` before `package`.
5. Does `mvn package` run `CalculatorTest`? **Yes**, if Surefire and the test class are properly configured, because `test` precedes `package`.
6. Does `mvn jar:jar` automatically run `CalculatorTest`? **No**, that is a direct JAR goal invocation.
7. Does `mvn verify` automatically deploy the artifact to a shared repository? **No**, `deploy` comes after `verify`.
8. Does `mvn install` install the artifact into the local repository? **Yes**, with the lifecycle and Install Plugin properly configured/functioning.
9. Does a `packaging=pom` project create a JAR by default at `package` like `packaging=jar`? **No**, mappings depend on packaging.
10. Are invoking `mvn compiler:compile` and `mvn compile` equivalent in all cases? **No**; one is a direct goal, and the other is a phase traversing preceding steps.
11. Can a `verify` phase with no bound goals pass through successfully? **Yes**, phase success alone does not prove a specific check suite exists.
12. Is `mvn clean verify` equivalent to `mvn verify clean` in terms of order? **They should not be treated as equivalent**; tasks on the command line execute in the requested order, and cleaning at the end may delete the outputs just created.

**Extension exercise:** In the example POM, change Antrun's `<phase>validate</phase>` to `<phase>verify</phase>`, then run `mvn test` and `mvn verify` in turn. Observe which command prints the marker. Then revert the configuration. This exercise proves that the phase determines **when** a goal executes.

## 15. Checklist to Avoid Confusing Lifecycle, Phase, and Goal

- [ ] Know whether the command is invoking a **phase** or a **plugin goal**.
- [ ] Know whether the phase belongs to the `default`, `clean`, or `site` lifecycle.
- [ ] Understand that Maven runs through **preceding phases** when invoking a target phase.
- [ ] Know which `<packaging>` the project uses and what the default goals at `compile`, `test`, and `package` are.
- [ ] Know which phases the custom goals added in `<executions>` run in.
- [ ] Do not assume a phase always has a goal, and do not assume a phase has only one goal.
- [ ] Do not confuse `mvn test` with `mvn surefire:test` or `mvn package` with `mvn jar:jar`.
- [ ] Verify the actual number of tests run, JAR output, and target repository.
- [ ] For integration tests, use a workflow with appropriate teardown and verify phases.
- [ ] Read the plugin/version/goal/execution id in logs and the effective POM when suspecting a binding issue.
- [ ] Pin key plugin versions and use Maven Wrapper when consistent results across environments are needed.

## 16. Official Documentation

1. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — definitions of lifecycle, phase, goal, default/clean/site, and packaging bindings.
2. [Apache Maven — Running Maven](https://maven.apache.org/run.html) — syntax `mvn [options] [goals] [phases]` and common commands.
3. [Apache Maven Core — Lifecycles Reference](https://maven.apache.org/ref/3-LATEST/maven-core/lifecycles.html) — phase ordering of each lifecycle.
4. [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html) — configuring plugins, goals, and executions/phases.
5. [Apache Maven — Guide to Configuring Default Mojo Executions](https://maven.apache.org/guides/mini/guide-default-execution-ids.html) — default executions and plugin/execution-level configuration.
6. [Maven Compiler Plugin — compiler:compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html) — compile goal and default phase.
7. [Maven Antrun Plugin 3.1.0 — Usage](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/usage.html) — example of binding `antrun:run` in the lifecycle.
