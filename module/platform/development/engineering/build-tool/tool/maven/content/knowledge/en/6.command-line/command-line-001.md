# `mvn` Command Syntax: Phases, Plugin Goals, and Options

## 1. Reading a Maven Command Correctly Before Running It

A Maven command typically answers three questions at the same time: **what to run** (a phase or plugin goal), **which project to run it on** (the POM, selected project/module), and **under what conditions** (CLI options, properties, profiles, offline mode, etc.).

General Maven CLI syntax, presented for readability:

~~~text
mvn [options] [phase | plugin-prefix:goal | plugin-coordinates:goal] ...
~~~

The `[...]` brackets in the diagram denote "optional", **not characters to type literally**. A single invocation can specify multiple phases/goals in sequence, interspersed with appropriate options. In practice, place options before targets so the command is easy to read:

~~~bash
mvn -B --no-transfer-progress clean verify
mvn -DskipTests package
mvn -f subproject/pom.xml test
mvn -pl :app -am verify
mvn dependency:tree
~~~

In the commands above:

- `mvn` is the CLI program installed on your machine. If the project includes Maven Wrapper, run `./mvnw` on Linux/macOS or `.\mvnw.cmd` in PowerShell, and pass the **same style of Maven arguments** after it.
- `clean` and `verify` are **phases** of two different lifecycles; they are process milestones.
- `dependency:tree` is a **plugin goal**: it invokes the `tree` goal of the Maven Dependency Plugin.
- `-DskipTests`, `-B`, `-f`, `-pl`, and `-am` are **options** that change how Maven executes the work; they are not phases or goals.

This lab uses Maven **3.9.x** syntax with JDK **17 or newer**. Later Maven versions may add or change options, so when you need to verify the exact CLI on your machine, run `mvn --help` and `mvn --version`.

## 2. Why Must You Distinguish Between a Phase and a Plugin Goal?

Maven has a **build lifecycle** as the standard path for the build process. Each lifecycle contains multiple **phases**; Maven binds specific **plugin goals** to phases to perform the actual work.

~~~text
A build request
       |
       +--> lifecycle: clean
       |          |
       |          +--> phase: clean ------> plugin goal: clean:clean
       |
       +--> lifecycle: default
                  |
                  +--> phase: compile ---> plugin goal: compiler:compile
                  +--> phase: test ------> plugin goal: surefire:test
                  +--> phase: package ---> plugin goal: jar:jar (with packaging=jar)
~~~

This diagram omits intermediate phases such as `process-resources`, `test-compile`, and `process-test-resources`. The key facts to remember:

1. A **lifecycle** defines the order of phases. Maven's three built-in lifecycles are `default`, `clean`, and `site`.
2. A **phase** is a milestone, such as `compile`, `test`, or `package`. Running `mvn package` instructs Maven to run the phases of `default` in sequence **up to and including** `package`.
3. A **plugin** is a unit that provides build tasks. A **goal** is a specific task of a plugin; for example, `maven-compiler-plugin` has the `compile` goal.
4. A phase can have **0, 1, or more** bound goals. The `packaging` type and POM configuration determine many of these bindings.
5. A goal can also be invoked **directly** via the CLI. In that case, do not assume the entire lifecycle has run up to a particular phase; a goal may have its own lifecycle requirements or forks as declared by the plugin itself.

Key distinction: `mvn compile` invokes a **phase**; `mvn compiler:compile` invokes a **goal**. The outcomes of the two commands might look similar on a very small project, but they are **not equivalent** in execution flow. `mvn compile` runs through the preceding phases, including resource processing; invoking the compile goal directly only requests that goal (aside from lifecycle requirements declared by the goal).

### 2.1. Commonly Used Phases

| Command | Meaning | Visible Evidence |
| --- | --- | --- |
| `mvn validate` | Validates project structure/configuration up to the `validate` phase | Maven parses the POM and executes bound goals |
| `mvn compile` | Compiles main source code | `target/classes` contains `.class` files |
| `mvn test` | Compiles/runs unit tests if properly configured | `target/test-classes`, `target/surefire-reports` |
| `mvn package` | Runs up to the packaging phase, usually running tests beforehand | `target/<artifactId>-<version>.jar` for `packaging=jar` |
| `mvn verify` | Runs up to `verify`, including configured check steps | Configured build/check reports |
| `mvn install` | After `verify`, installs the artifact into the local repository | Artifact is stored in `~/.m2/repository` |
| `mvn deploy` | Publishes the artifact to the configured remote repository | Requires corresponding repository and permissions |
| `mvn clean` | Runs up to the `clean` phase of the `clean` lifecycle | Default build outputs in `target/` are removed |

`install` is not synonymous with installing an application into the operating system; it installs the **Maven artifact into the local repository** so other projects can reference it. `deploy` involves a remote artifact repository and may require configuration and authentication; do not run `deploy` casually when you only want a learning build.

**Phase ordering cannot be shortened by choosing a name near the end.** When you type:

~~~bash
mvn verify
~~~

Maven still runs through `validate`, `compile`, `test`, `package`, and the related phases before `verify`. You do not need to type `mvn compile test package verify`; a single `mvn verify` is enough to request execution up to that point.

### 2.2. Why Is `clean` Often Paired with `package`?

The command:

~~~bash
mvn clean package
~~~

consists of two independent targets in order: run `clean` from the clean lifecycle, then run up to `package` from the default lifecycle. Because `clean` removes old results, you can confidently conclude that the JAR file produced afterward belongs to the current build.

In a default `jar` project, `mvn package` **does not necessarily clean outputs from the previous run**. If you just edited a file and only ran `mvn compile`, a JAR from an earlier `package` run can still remain in `target/`. That is why when verifying a pipeline step by step, `mvn clean compile`, `mvn clean test`, and `mvn clean package` are commonly used.

### 2.3. Multiple Phases/Goals on One Line

Maven executes the listed targets **in order**. For example, from Maven's documentation:

~~~bash
mvn clean dependency:copy-dependencies package
~~~

This means: clean the build, invoke the `copy-dependencies` goal of the Dependency Plugin, and then execute the default lifecycle up to `package`. The middle goal may require dependencies and have its own behavior; this example is used to **illustrate command parsing**, not as a mandatory command for every project.

If a command lists multiple phases from the same lifecycle, such as `mvn test package`, do not assume each phase only runs once. To build up to `package`, **just use `mvn package`**; Maven automatically runs the preceding phases.

## 3. Writing Plugin Goals: From Short Form to Full Coordinates

### 3.1. The Common `prefix:goal` Form

A plugin can provide multiple goals. Commonly used short names:

~~~bash
mvn help:effective-pom
mvn help:active-profiles
mvn dependency:tree
mvn compiler:compile
~~~

Each command asks Maven to resolve the **plugin prefix** (e.g., `help` → Maven Help Plugin) and run the corresponding goal. Because plugin resolution is involved, which plugin version gets chosen also depends on the POM, plugin management, repositories, and version/prefix resolution rules.

Meaning of each example:

- `help:effective-pom`: prints the effective POM after inheritance, profiles, and related configuration are applied; useful when you do not know where a POM value comes from.
- `help:active-profiles`: shows which profiles are active in the selected project.
- `dependency:tree`: displays the resolved dependency tree.
- `compiler:compile`: calls the Compiler Plugin's compile goal directly; it does **not** represent the entire testing/packaging workflow.

`mvn test` and `mvn surefire:test` are also not synonymous: calling the Surefire goal directly may not produce compiled test/main code from a clean state. Use `mvn test` when your goal is to run the **standard testing workflow**.

### 3.2. Full Plugin Coordinates Form

When you want to specify an exact plugin, Maven supports the form:

~~~text
mvn groupId:artifactId:version:goal
~~~

For example, using a specific version of the Help Plugin:

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
~~~

This form explicitly specifies `groupId`, `artifactId`, `version`, and `goal`, reducing ambiguity when inspecting or testing plugins. The version written in the command is the **plugin version**, not the application artifact version. Usually, in long-term projects, you should manage plugin versions in `pom.xml` or a parent POM, and use the short form once explicitly configured.

### 3.3. Viewing a Goal's Documentation Directly from the CLI

Example:

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
~~~

This command uses the `describe` goal of the Help Plugin to look up information about another goal. The `-Dplugin`, `-Dgoal`, and `-Ddetail` arguments are **user properties passed to the Help plugin**; they do not turn the keyword `compile` into an executed phase.

Not all plugins share the same goals; do not guess `plugin:goal` names casually. When unsure, check plugin documentation or `help:describe`.

## 4. The `-D` Option: Passing a Property to Maven

Common syntax:

~~~text
-Dname=value
-Dname
~~~

The second form omits an explicit value and is typically interpreted as `true` for supported boolean parameters. In the Maven CLI, `-D` declares a **user property**; how that property affects the build depends on whether plugins and the POM read it.

The most practical example for projects with unit tests:

~~~bash
mvn -DskipTests package
mvn -DskipTests=true package
mvn -Dmaven.test.skip=true package
~~~

Commands to **distinguish**:

| Option | Common Meaning |
| --- | --- |
| `-DskipTests` | Surefire/Failsafe skips test **execution**; test sources are usually still compiled |
| `-Dmaven.test.skip=true` | Compiler/Surefire/Failsafe supports skipping both test **compilation and execution** |
| Neither property passed | Tests run normally if the project has tests and the plugin is properly configured/detected |

Do not use `-DskipTests` to hide failures when verifying quality or completing testing labs. `BUILD SUCCESS` after a command that skips tests **does not prove** that tests passed.

Another property can select a specific test via Surefire:

~~~bash
mvn -Dtest=GreetingTest test
~~~

This example runs only the `GreetingTest` class according to Surefire's conventions and discovery rules, if that class exists. If the test name is wrong, the command may fail because the requested test is not found.

**Distinguish Maven properties from application JVM system properties:** `mvn -Ddemo.name=Lan package` only sets a property for the Maven process. Running `java -cp ... App` afterward starts a **separate JVM process**; the property is not automatically passed to the new JVM. To supply it to the Java program when running directly, run `java -Ddemo.name=Lan -cp ... App`. The lab in section 8 proves this with runnable code.

**Shell environment note:** if a value contains spaces or special characters, quoting rules differ across PowerShell, Bash, and CMD. Check your shell's quoting syntax and avoid putting passwords/tokens on the command line, where they can be exposed in shell history, logs, or process lists.

## 5. Commonly Used CLI Option Groups

The options in the following tables apply to Maven 3.9.x. You do not need to memorize all of them; understand their purpose and limits.

### 5.1. Command Inspection and Log Control

| Option | Example | Meaning |
| --- | --- | --- |
| `-h`, `--help` | `mvn --help` | View help for Maven CLI options |
| `-v`, `--version` | `mvn -v` | View Maven, JVM, and environment versions; does not run a build |
| `-V`, `--show-version` | `mvn -V test` | Print version info **and continue** the build |
| `-q`, `--quiet` | `mvn -q test` | Reduce log output, mostly showing errors |
| `-X`, `--debug` | `mvn -X test` | Debug details for troubleshooting errors |
| `-e`, `--errors` | `mvn -e test` | Print full error stack traces |
| `-B`, `--batch-mode` | `mvn -B verify` | Run in non-interactive mode, suitable for CI |
| `-ntp`, `--no-transfer-progress` | `mvn -ntp test` | Do not print upload/download progress |
| `-l`, `--log-file` | `mvn -l build.log test` | Write build output to a log file |

`-X` output or CI logs can contain internal repository URLs, file paths, properties, or sensitive data depending on the project. **Review logs before sharing**, and keep `build.log` out of committed source code when not needed.

When you want a readable command in a CI pipeline:

~~~bash
mvn -B -ntp clean verify
~~~

`-B` and `-ntp` only change execution interaction and logging for presentation; they do not make tests pass automatically and do not add extra phases.

### 5.2. Selecting Configuration, Repositories, and Profiles

| Option | Example | Meaning |
| --- | --- | --- |
| `-f`, `--file` | `mvn -f examples/app/pom.xml test` | Select another POM, or a directory containing `pom.xml` |
| `-P`, `--activate-profiles` | `mvn -Pdev verify` | Activate declared matching profiles; multiple profiles can be comma-separated |
| `-s`, `--settings` | `mvn -s /path/to/settings.xml test` | Use user settings at the specified path |
| `-gs`, `--global-settings` | `mvn -gs /path/to/global-settings.xml validate` | Override the global settings file when needed |
| `-o`, `--offline` | `mvn -o test` | Do not access remote repositories during that run |
| `-U`, `--update-snapshots` | `mvn -U package` | Recheck SNAPSHOT updates and certain missing release situations per Maven rules |
| `-nsu`, `--no-snapshot-updates` | `mvn -nsu test` | Suppress SNAPSHOT update checks |

`-f` is useful in a monorepo with multiple Maven projects: it selects **the POM controlling the command**, without moving file contents or modifying dependencies automatically. If you select a parent POM in a multi-module project, Maven may activate the entire reactor declared by that parent POM.

`-Pdev` **does not create** a profile named `dev` on its own. The profile must already be declared/available via the POM or appropriate settings. `-P` is a configuration selection mechanism; activating a profile can change dependencies, plugins, properties, or any POM elements allowed in profiles.

`-o` is useful for builds when the cache already holds all required plugins and dependencies, but will fail if a needed artifact is missing from the local repository. `-U` **is not equivalent to** clearing the cache and does not necessarily force re-downloading every existing release. Use it when you actually need to update artifacts according to repository policy.

### 5.3. Selecting Reactor Modules

Used when the root POM defines `<modules>` and Maven recognizes a **multi-module reactor**.

| Option | Example | Control |
| --- | --- | --- |
| `-pl`, `--projects` | `mvn -pl :app test` | Select only the listed projects in the reactor |
| `-am`, `--also-make` | `mvn -pl :app -am verify` | Also build projects in the reactor required by the selected project(s) |
| `-amd`, `--also-make-dependents` | `mvn -pl :core -amd test` | Also build projects in the reactor that depend on the selected project(s) |
| `-rf`, `--resume-from` | `mvn -rf :app package` | Resume the reactor from the specified project |
| `-N`, `--non-recursive` | `mvn -N validate` | Process only the current project, do not recurse into child projects |
| `-T`, `--threads` | `mvn -T 1C verify` | Set thread count for multi-project builds, here about one thread per CPU core |
| `-fae`, `--fail-at-end` | `mvn -fae verify` | Continue building unaffected projects and report failure at the end |
| `-ff`, `--fail-fast` | `mvn -ff verify` | Stop the reactor early when a project fails |
| `-fn`, `--fail-never` | `mvn -fn verify` | Do not return a failure status even if projects fail; **avoid using in verification CI** |

`:app` selects by `artifactId` when it uniquely identifies a project in the reactor; other forms include relative paths like `app` or `groupId:artifactId`. `-pl` selects modules, while `-am`/`-amd` determine which related modules to add along the dependency graph. **`-am` does not automatically add a missing dependency to a POM.**

`-rf` is useful after a build fails and you fix the cause; however, starting from a clean checkout, resuming solely from `app` can fail if the `core` artifact is not yet in the local repository. Ensure prerequisites are already built or use a reactor command with `-am` as appropriate.

`-T` only helps when the reactor structure has independent work that can run in parallel and the plugins used are thread-safe. If you hit hard-to-reproduce errors during a parallel build, try a sequential build to compare; do not enable parallelism merely thinking more threads is always better.

## 6. Combining Parts in a Single Command

Breaking down a typical command:

~~~bash
mvn -B -ntp -Pci -DskipTests=false -pl :app -am clean verify
~~~

Reading by group:

| Component | Role |
| --- | --- |
| `mvn` | Invoke Maven CLI |
| `-B -ntp` | Batch mode and logs without transfer progress |
| `-Pci` | Activate the profile named `ci` **if defined by the project** |
| `-DskipTests=false` | Set a property read by supporting plugins; do not intentionally skip tests |
| `-pl :app` | Select the `app` project of the reactor |
| `-am` | Include projects in the reactor that `app` depends on |
| `clean verify` | Clean first, then execute the default lifecycle up to `verify` |

Do not copy this command into a project that has no `ci` profile or no `app` module. Instead of memorizing the entire string, compose it incrementally: choose the **desired target** first (`verify`), then add options that genuinely serve your purpose.

Examples for everyday tasks:

~~~bash
mvn -v
mvn clean compile
mvn test
mvn -Dtest=GreetingTest test
mvn clean package
mvn -B -ntp clean verify
mvn dependency:tree
mvn help:effective-pom
~~~

Each command above stands on its own; you do not have to run them in the listed order. For code that requires quality verification, `verify` is generally chosen as a more comprehensive build milestone than `compile`.

## 7. Two Common Misconceptions When Reading Commands

### 7.1. `-D` Is Not the Same as Application JVM Arguments

A command line can run **Maven** or run a **Java program**:

~~~bash
mvn -Ddemo.name=Lan package
java -Ddemo.name=Lan -cp target/cli-demo-1.0.0.jar vn.example.mavencli.App
~~~

Even though both use the `-D` syntax, the target receiving the property in the first command is **Maven**, whereas in the second command it is the **JVM running `App`**. They are two separate processes.

If you pass `-Ddemo.name=Lan` to the Maven command, do not expect a Java program run afterward in a new JVM to automatically read `Lan`. Some plugins can be configured to forward properties to a test JVM, but that is **plugin/configuration behavior**, not a universal rule for every program.

### 7.2. Calling a Goal Does Not Mean the Whole Lifecycle Ran

Compare:

~~~bash
mvn compile
mvn compiler:compile
~~~

The first command runs the default lifecycle up to `compile`, including preceding phases and their bound goals. The second command directly invokes `compiler:compile`, a specific task of the Compiler Plugin. If the project has code generation or resource processing that must run in an earlier phase, the two invocations can produce different results.

Similarly, `mvn dependency:tree` is a command to inspect the dependency graph, not a request for Maven to run unit tests and package the artifact. Match your target to your intent.

## 8. Lab A: A Java 17 Project with Code, Tests, and a Complete POM

Create a small project named `cli-demo`. This standalone example lets you observe `mvn` with phases, goals, `-D`, profiles, and artifact files.

Directory tree:

~~~text
cli-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/mavencli/
    │   ├── App.java
    │   └── Greeting.java
    └── test/java/vn/example/mavencli/
        └── GreetingTest.java
~~~

### 8.1. Project POM: `cli-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>cli-demo</artifactId>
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
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>dev</id>
            <properties>
                <demo.profile>development</demo.profile>
            </properties>
        </profile>
    </profiles>
</project>
~~~

`<packaging>jar</packaging>` binds default goals to several phases, such as the Compiler Plugin at compile and the JAR Plugin at package. `<profiles>` defines a profile named `dev` for testing CLI options; it is not active automatically without an activation condition or `-Pdev`. Plugin and test library versions are explicitly declared to reduce differences across machines.

### 8.2. Application Code

File `src/main/java/vn/example/mavencli/Greeting.java`:

~~~java
package vn.example.mavencli;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        return "Hello, " + name + "!";
    }
}
~~~

File `src/main/java/vn/example/mavencli/App.java`:

~~~java
package vn.example.mavencli;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String name = System.getProperty("demo.name", "Maven");
        System.out.println(Greeting.message(name));
    }
}
~~~

`App` reads the property from the **JVM in which the application is running**; when the property is absent, it defaults to `Maven`.

File `src/test/java/vn/example/mavencli/GreetingTest.java`:

~~~java
package vn.example.mavencli;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void saysHello() {
        assertEquals("Hello, Maven!", Greeting.message("Maven"));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeting.message(" "));
    }
}
~~~

This is a complete Java 17+ program with two JUnit 5 unit tests, requiring no runtime library beyond the JDK for the application. Note that test code is not packaged into the main JAR under the standard configuration.

### 8.3. Trying the Phases

From the `cli-demo` directory, run sequentially and inspect the output:

~~~bash
mvn -v
mvn clean compile
mvn clean test
mvn clean package
~~~

After each command with `clean`:

| Command | Typical File/Output |
| --- | --- |
| `mvn clean compile` | `target/classes/vn/example/mavencli/App.class` and `Greeting.class` |
| `mvn clean test` | In addition to main classes, `target/test-classes/.../GreetingTest.class` and `target/surefire-reports/`; 2 tests pass |
| `mvn clean package` | Outputs above plus `target/cli-demo-1.0.0.jar` |

Command to run the program from the JAR:

~~~bash
java -cp target/cli-demo-1.0.0.jar vn.example.mavencli.App
~~~

**Exact** output:

~~~text
Hello, Maven!
~~~

The JAR here does not declare a `Main-Class` in its manifest, so it cannot be launched directly with `java -jar`. When using `java -cp`, specify the class containing `main`.

### 8.4. Trying a Plugin Goal

Run:

~~~bash
mvn help:effective-pom
mvn dependency:tree
~~~

The first goal displays the effective POM, letting you inspect plugin, profile, and dependency configurations. The second displays the dependency tree, where you will see JUnit as a `test`-scope dependency along with its transitive dependencies.

These goals are useful for diagnostics and project exploration. They do **not** replace `mvn clean verify` for proving that tests and packaging work.

### 8.5. Trying `-D` Properties

Select a single test from the CLI:

~~~bash
mvn -Dtest=GreetingTest test
~~~

Because `GreetingTest` has two `@Test` methods, with no other filters configured, the report typically shows two tests executed.

Try skipping test execution:

~~~bash
mvn -DskipTests package
~~~

Read the log to confirm Surefire skipped running tests (do not call this "tests PASS"). Then restore the standard verification build:

~~~bash
mvn clean verify
~~~

Verify the difference between Maven and Java properties:

~~~bash
mvn -Ddemo.name=Lan package
java -cp target/cli-demo-1.0.0.jar vn.example.mavencli.App
java -Ddemo.name=Lan -cp target/cli-demo-1.0.0.jar vn.example.mavencli.App
~~~

Because neither the POM nor the sample code configures any goal to forward `demo.name` from Maven to a separately launched Java program, the two Java invocations produce respectively:

~~~text
Hello, Maven!
Hello, Lan!
~~~

This is the output of the **two sequential Java runs**, not the full Maven log.

### 8.6. Trying `-P` Profiles

The sample POM includes a `dev` profile, so you can run:

~~~bash
mvn -Pdev help:active-profiles
mvn -Pdev help:effective-pom
~~~

Observe that the `dev` profile is activated and the `demo.profile` property is declared with value `development` in the effective POM. If you run `mvn help:active-profiles` **without `-Pdev`**, this profile is not enabled by the sample configuration itself (unless the environment has another activation mechanism).

Use `-P` to select an **existing** configuration; do not assume typing `-Pproduction` will automatically create a production configuration in a project that has not declared that profile.

### 8.7. Trying POM Selection with `-f`

From the **parent directory of `cli-demo`**:

~~~bash
mvn -f cli-demo/pom.xml clean verify
~~~

The command selects the POM at `cli-demo/pom.xml`, even without `cd`-ing into the subdirectory. If run inside `cli-demo`, the equivalent command for the controlled POM is:

~~~bash
mvn -f pom.xml clean verify
~~~

Use a valid path relative to your current terminal location. `-f` does not search for an arbitrary POM outside the path you specify.

## 9. Lab B: Reading Reactor Options in a Multi-Module Project

Suppose you have a multi-module Maven project whose root POM defines `core` and `app`, and `app/pom.xml` has an actual dependency on the `core` artifact:

~~~text
shop/
├── pom.xml             # aggregator <modules>core, app</modules>
├── core/pom.xml        # artifactId: core
└── app/pom.xml         # artifactId: app, dependency -> core
~~~

This is a **relationship diagram**, not a complete set of sources/POMs to copy and build immediately. Simply listing two directories in `<modules>` does not automatically create a dependency from `app` to `core`.

From the `shop` root:

~~~bash
mvn clean verify
mvn -pl :core test
mvn -pl :app -am package
mvn -pl :core -amd test
mvn -N validate
~~~

How to read them:

- `mvn clean verify`: builds the entire reactor from the root POM; Maven determines project order from actual dependency relationships.
- `-pl :core`: selects only `core` for testing; other modules are not automatically selected.
- `-pl :app -am`: selects `app` and the projects it needs in the reactor, such as `core`. This is the usual choice from a clean checkout.
- `-pl :core -amd`: selects `core` and the projects in the reactor that depend on `core`, such as `app`, to observe the impact of library changes.
- `-N`: when run at the root POM, does not recurse into modules; suitable for operations that only need to run on the parent.

When a reactor build fails at `app`, the command:

~~~bash
mvn -rf :app verify
~~~

can resume from `app`. However, if the `core` artifact is not yet available or was modified without being built, resuming this way may fail due to a missing dependency. Assess the state of required modules, and consider `mvn -pl :app -am verify` or a full build.

On large systems, `-T 1C` can speed up independent parts, but it does not alter dependency constraints and can expose plugins that are not thread-safe. When investigating parallel build failures, try removing `-T` first.

## 10. Analyzing Logs and Finding Root Causes When a Maven Command Fails

Do not just look at `BUILD FAILURE`. A repeatable reading workflow:

1. **Identify the command and target:** Did you invoke a phase or a plugin goal? Were `-pl`, `-P`, `-D`, `-o`, or `-f` used?
2. **Identify the project/module:** For a reactor, check the `Reactor Summary` and the last module with an error.
3. **Identify the first failing plugin goal/phase:** For example, `compiler:compile` for Java source errors, `surefire:test` for unit tests, or `dependency:tree` for unresolved dependencies.
4. **Read the root message before long stack traces:** For example, "invalid target release", "Could not resolve artifact", or the test name and expected vs. actual values.
5. **Use `-e` or `-X` when normal logs are insufficient:** Capture only the relevant diagnostic information, and do not share full debug logs if they contain private configuration.

Common scenarios:

| Symptom | Re-read syntax and what to check? |
| --- | --- |
| `Unknown lifecycle phase` | Misspelled phase name or an option/value placed in the target position; check `mvn --help` |
| `No plugin found for prefix ...` | Wrong plugin prefix, plugin undeclared/unresolvable, or repository issue; try full plugin coordinates |
| `The requested profile ... could not be activated` | `-P...` points to a non-existent/unavailable profile; check `help:active-profiles` and POM/settings |
| `Could not find the selected project in the reactor` | `-pl` specifies the wrong `artifactId`, `groupId:artifactId`, or path; run from the proper root POM |
| `Could not resolve dependencies` with `-pl :app` | Upstream `core` may not be built/installed yet; use `-am` matching the dependency relationship |
| `release version 17 not supported` | Maven is running on a JDK that does not support release 17; check `mvn -v` and `JAVA_HOME` |
| Plugin/dependency cannot download with `-o` | Cache does not contain all required artifacts; drop offline mode when environment allows trusted repository access |
| Tests fail yet build still says `SUCCESS` | Look for `-DskipTests`, `-Dmaven.test.skip`, Surefire config, and the number of tests actually run |
| `-q` makes the log too sparse | Remove `-q` or add `-e` to see errors with context |
| Build fails yet CI reports success | Check whether `-fn` is used or a script swallows the exit code; never use `-fn` for verification |
| `mvn -f ...` targets the wrong module | Check the POM path relative to the terminal directory, then inspect `effective-pom` |
| `-T` causes unstable results | Compare with a sequential build, check plugin compatibility and shared resources |

**Be careful when running automated commands:** Never use `-fn` in CI jobs meant to block failures. In shell scripts, check the Maven process exit code; the "Build failure" text in logs and the **exit code** are two different signals if options interfere. Do not trigger `deploy` or plugins with release/destructive effects when your goal is only learning build commands.

## 11. Practice Exercises: Predict First, Then Observe

**Exercise 1 — Classify arguments.** Given `mvn -B -DskipTests=false clean package`, identify the executable, options, property, and phases. Then explain why `package` still runs through `compile` and `test` in the default lifecycle.

**Exercise 2 — Distinguish phase and goal.** On `cli-demo`, run `mvn clean compile` and inspect `target/classes`; next, run `mvn help:effective-pom`. Write two sentences explaining why the first command traverses a lifecycle while the second is a specialized goal.

**Exercise 3 — Tests and properties.** Run `mvn -Dtest=GreetingTest test` and confirm two tests PASS; then run `mvn -DskipTests package` and observe the log confirming tests were skipped; finally run `mvn clean verify` to restore complete verification evidence.

**Exercise 4 — Real profiles.** Use `-Pdev` on the sample project to observe the activated profile and the `demo.profile` property in the effective POM. Remove `-Pdev` and compare. Do not invent other profile names without declaring them.

**Exercise 5 — Shell and JVM.** Build the JAR, then run Java with and without `-Ddemo.name=Lan`. Explain why the property on the Java command directly affects `System.getProperty` in a separate JVM.

**Exercise 6 — Reactor commands.** Using the `shop` illustration with `app → core`, verbally explain the difference between `-pl :app`, `-pl :app -am`, `-pl :core -amd`, and `-rf :app`. Specify which command fits a fresh checkout that does not yet have the `core` artifact.

**Exercise 7 — Debug a broken command.** Given a failing `mvn -Pdev -pl :missing -o package`, inspect the profile, module, and offline cache one by one. Change only one condition at a time to isolate the cause instead of adding guesses.

## 12. Checklist for Mastering Maven CLI Syntax

You can consider this lesson complete when you can independently:

- Look at `mvn clean verify` and explain the **two lifecycles**, **execution order**, and phases up to `verify`.
- Look at `mvn compiler:compile` and explain why calling a goal directly **differs** from requesting the `compile` phase.
- Look at `mvn help:effective-pom` or `mvn dependency:tree` and recognize them as **plugin goals**, not phases.
- Pass a property with `-D`, activate an existing profile with `-P`, and select a POM with `-f`.
- Intentionally use `-pl` with `-am`/`-amd` in a reactor, and understand the limitations of `-rf`.
- Know when to use `-B`, `-ntp`, `-e`, `-X`, `-o`, and `-U` without hiding test failures or mistaking quiet logs for a passing build.
- Accurately read test counts, generated JAR files, failing modules, and Maven's exit code.

The ultimate goal is to **choose the shortest command that accurately expresses the task and explain every flag in it**. Maven options are only valuable when you understand which inputs, execution behavior, or build scope they modify.

## 13. Official Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): lifecycles, phases, bindings, and examples mixing phases and goals.
- [Apache Maven — Maven CLI Options Reference](https://maven.apache.org/ref/3.9.9/maven-embedder/cli.html): list of Maven 3.9 CLI flags.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor, `-pl`, `-am`, `-amd`, `-rf`, and module ordering.
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html): declaring and activating profiles.
- [Apache Maven — Guide to Configuring Maven](https://maven.apache.org/configure): `.mvn/maven.config`, `.mvn/jvm.config`, and related configuration.
