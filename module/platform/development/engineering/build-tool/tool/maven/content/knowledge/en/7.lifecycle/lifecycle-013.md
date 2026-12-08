# Distinguishing `mvn clean verify` From Invoking a Single Plugin Goal Directly

## 1. Problem: Both Are Maven Commands, Yet Execution Scopes Differ

When working with Maven, you encounter two groups of commands:

```bash
mvn clean verify
mvn compiler:compile
```

Both are orchestrated by Maven, yet their meanings differ:

- **`mvn clean verify`** invokes **lifecycle phases**: runs the `clean` phase belonging to the clean lifecycle, then runs the default lifecycle up to the `verify` phase. Maven executes preceding phases in order along with the **plugin goals** bound to each phase.
- **`mvn compiler:compile`** invokes **a goal directly** from Maven Compiler Plugin. This command requests the plugin's `compile` goal, not automatically meaning running the entire default lifecycle up to the `compile` phase.

This distinction explains why one command can build cleanly, run tests, create a JAR, and run quality checks, while another command only attempts to compile sources or perform a specialized task.

## 2. Three Concepts: Lifecycle, Phase, and Plugin Goal

| Concept | Example | Meaning |
| --- | --- | --- |
| **Lifecycle** | `clean`, `default`, `site` | Ordered sequence of phases defined by Maven |
| **Phase** | `compile`, `test`, `package`, `verify` | Work milestone in a lifecycle; invoking a phase traverses phases preceding it in the same lifecycle |
| **Plugin goal** | `compiler:compile`, `surefire:test`, `jar:jar` | A concrete action implemented by a plugin |

A phase can have **zero, one, or multiple goals** bound. If a phase has no goals, it remains a milestone in the lifecycle order yet generates no task at that phase. The project's packaging (for example `jar` or `war`) and `<executions>` configuration in the POM determine the bindings.

Example for a standard `jar`-packaged Maven project:

| Phase in default Lifecycle | Commonly Bound Goal |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `process-test-resources` | `resources:testResources` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |

Plugin goals are what perform actual tasks; the lifecycle decides **when and in what order** those tasks run.

## 3. What Does `mvn clean verify` Perform?

Maven has three built-in lifecycles: `clean`, `default`, and `site`. `mvn clean verify` requests two phases from two different lifecycles in **a single invocation**.

### Step 1: Run the clean Lifecycle Up to the `clean` Phase

The clean lifecycle consists of `pre-clean`, `clean`, and `post-clean`. When requesting `clean`, Maven passes through `pre-clean` and `clean`, where the default goal is usually `clean:clean` at the `clean` phase.

Clean Plugin normally cleans `target` for projects in build scope. It does not delete sources in `src/main/java` or the POM. If the plugin is configured for additional cleanup, carefully check target file scope; this lesson covers standard behavior.

**Note:** invoking the `clean` phase does not automatically continue to the `post-clean` phase, because that phase **follows `clean`** in the same lifecycle.

### Step 2: Run the default Lifecycle Up to the `verify` Phase

Maven continues with the default lifecycle, sequentially passing through phases before or equal to `verify`:

```text
validate
  ↓
initialize
  ↓
generate-sources / process-sources
  ↓
generate-resources / process-resources
  ↓
compile
  ↓
generate-test-sources / process-test-sources
  ↓
generate-test-resources / process-test-resources
  ↓
test-compile
  ↓
test
  ↓
prepare-package / package
  ↓
pre-integration-test → integration-test → post-integration-test
  ↓
verify
```

This diagram omits several intermediate phases; the full phase list is in Maven's documentation. At each phase, Maven runs the goals **actually bound** by packaging and project config. Not every phase automatically has work.

In a normal JAR project, the observable steps are:

1. Maven processes main resources and compiles main Java.
2. Maven processes test resources, compiles tests, and typically runs unit tests via Surefire.
3. Maven packages the JAR from main classes/resources.
4. Maven runs additional checks in phases up to `verify` **if the project configured** those goals.

This has two important consequences:

- `mvn clean verify` **normally already created the JAR** at the `package` phase before finishing at `verify`.
- **Integration tests or specialized quality checks do not exist by default** merely because the command contains `verify`. Those tasks require configured plugins/goals/executions; for example, Failsafe typically uses the `integration-test` and `verify` phases.

`verify` sits **before** `install` and `deploy`. Therefore `mvn clean verify` does not automatically install the artifact into the local repository via `install:install` or push the artifact to a remote repository via `deploy:deploy`.

### Why Use `clean`?

`mvn verify` does not automatically delete outputs from a previous build. `mvn clean verify` helps clear stale classes/JARs/reports to test building from a clean state. It is especially useful when generators, compilers, tests, or packaging accidentally rely on leftover files in `target`. However, fully repeatable builds also depend on JDK, dependency/plugin versions, inputs, and environment.

## 4. How Is Directly Invoking a Plugin Goal Different?

Syntax:

```text
mvn <plugin-prefix>:<goal>
```

Examples:

```bash
mvn compiler:compile
mvn surefire:test
mvn jar:jar
mvn dependency:tree
mvn clean:clean
```

Maven resolves the plugin prefix to a specific plugin, downloads the plugin if needed, and executes the corresponding goal. A goal may require dependency resolution or internal operations, yet **a direct goal invocation does not normally ask Maven to run all preceding phases**.

Therefore:

- `mvn compiler:compile` asks Compiler Plugin to compile main code under current conditions; it **does not guarantee** having run generators at `generate-sources` or resource processing beforehand.
- `mvn surefire:test` asks Surefire to run already-prepared tests; it **does not automatically mean** compiling main and test sources from scratch.
- `mvn jar:jar` asks JAR Plugin to package from existing outputs; it **does not guarantee** classes/resources in `target/classes` were regenerated from fresh sources.
- `mvn dependency:tree` inspects the dependency graph; it is not a sequential build to `test` or `package`.
- `mvn clean:clean` directly invokes Clean Plugin's goal. In simple projects it may clean `target` just like the main work of the `clean` phase, yet it **is not synonymous with the full clean lifecycle** when goals are bound to `pre-clean` or related phases.

**Technical exception:** some plugin goals can *fork a lifecycle* or execute special requirements. Therefore avoid claiming no goal can ever trigger anything outside itself. When in doubt, check goal documentation and the effective POM. The rule for planning builds remains: use a **phase** when wanting to traverse the lifecycle; use a **goal** when needing a specific task.

## 5. Comparing Common Commands

| Command | Cleans Old Outputs? | Runs Preceding Default Phases Before Endpoint? | Primary Intent |
| --- | --- | --- | --- |
| `mvn clean verify` | Yes, normally | Yes, default up to `verify` | Clean build + verification per configuration |
| `mvn verify` | Does not auto-clean | Yes, default up to `verify` | Build/verify using existing outputs |
| `mvn clean package` | Yes, normally | Yes, default up to `package` | Clean build and package |
| `mvn test` | Does not auto-clean | Yes, default up to `test` | Build enough to run unit tests |
| `mvn compiler:compile` | No | Does not auto-run full lifecycle | Invoke main code compile goal |
| `mvn clean compiler:compile` | Yes, because `clean` phase called | Does not auto-run default lifecycle | Clean outputs then directly call compiler goal |
| `mvn surefire:test` | No | Does not auto-run full lifecycle | Directly invoke test runner |
| `mvn jar:jar` | No | Does not auto-run full lifecycle | Package JAR from inputs/outputs the goal uses |
| `mvn clean:clean` | This goal cleans per config | Does not auto-run full clean lifecycle | Only invoke Clean Plugin goal |
| `mvn dependency:tree` | No | No | Analyze dependency graph |

“Yes, normally” for clean in the table means the clean phase/goal was requested; exact deletion depends on Clean Plugin config. Goals may have their own prerequisites and behaviors, yet **should not be inferred** as equivalent to the full lifecycle.

### Is `clean:clean` the Same as `clean`?

- `clean` is a **phase** of the clean lifecycle; Maven runs phases preceding it and bound goals.
- `clean:clean` is a **goal** of Clean Plugin, invoked directly.
- In projects with default bindings, the cleanup behavior may appear identical; if logic is bound at `pre-clean`, calling only `clean:clean` may skip that logic.

### Is `compiler:compile` the Same as `compile`?

- `compile` is a **phase** of the default lifecycle, so it traverses `generate-sources`, `process-resources`, and preceding phases.
- `compiler:compile` is a **goal**, only performing Compiler Plugin's task with available inputs/config.
- If a project generates Java sources at `generate-sources`, `mvn compile` can succeed while `mvn compiler:compile` from a clean build may fail reporting missing generated classes because the generator did not run.

### Is `surefire:test` the Same as `test`?

- `test` is a **phase**, going through compiling main/test code and resource-processing phases.
- `surefire:test` is a **goal**, normally using already-existing test classes. If tests have not been compiled, it may fail to run as expected or error per configuration.
- To trust that tests reflect the latest source code, normally run `mvn test` or `mvn clean test`.

## 6. Java 17 Hands-On Example: From Clean Build to Tests and JAR

Create a project with three files:

```text
lifecycle-demo/
├── pom.xml
└── src/
    ├── main/java/demo/App.java
    └── test/java/demo/AppTest.java
```

**File `pom.xml`:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>lifecycle-demo</artifactId>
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
        </plugins>
    </build>
</project>
```

**File `src/main/java/demo/App.java`:**

```java
package demo;

public final class App {
    private App() {
    }

    public static String message() {
        return "Lifecycle ready";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**File `src/test/java/demo/AppTest.java`:**

```java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void messageIsStable() {
        assertEquals("Lifecycle ready", App.message());
    }
}
```

Requires JDK 17+, compatible Maven, and repository access when needing to download plugins/dependencies on the first run.

### 6.1. Running the Full Lifecycle

In the `lifecycle-demo/` directory containing `pom.xml`:

```bash
mvn clean verify
java -cp target/lifecycle-demo-1.0.0.jar demo.App
```

**Exact stdout** line from the Java program:

```text
Lifecycle ready
```

After a successful build, key files normally include:

```text
target/
├── classes/demo/App.class
├── test-classes/demo/AppTest.class
├── surefire-reports/...
└── lifecycle-demo-1.0.0.jar
```

Expected order in Maven logs: Clean Plugin deletes old outputs; Resources Plugin processes resources; Compiler Plugin compiles main and tests; Surefire runs unit tests; JAR Plugin packages; Maven reaches the verify phase and finishes if no extra goals exist or runs configured verify goals.

With the POM above, **there is no separate integration test plugin**. Reaching `verify` does not mean integration tests were automatically generated or run. If a JUnit assertion fails, by default the build halts before completing successfully, because unit tests are part of the phase chain preceding `verify`.

### 6.2. Comparing With Individual Goals

After `mvn clean verify` succeeds, try:

```bash
mvn compiler:compile
mvn surefire:test
mvn jar:jar
```

The goals can use outputs already present in `target` and thus appear “equivalent” to a full build in a simple project. Yet that **does not prove** they automatically ran all preceding phases.

Try creating a clean state and invoking a goal directly:

```bash
mvn clean
mvn compiler:compile
```

Here the compiler goal is invoked and may create `target/classes/demo/App.class`, yet it does not automatically run `test-compile`, `surefire:test`, and `jar:jar`. Hence there is no basis to conclude unit tests ran or a fresh JAR artifact was created.

If you only run:

```bash
mvn clean
mvn jar:jar
```

JAR Plugin may create output based on whatever classes/resources exist or exhibit config-dependent behavior, yet **does not automatically guarantee** running compilation on fresh sources. Inspect the actual artifact; do not assume a JAR is functionally valid merely because the `.jar` creation command did not error.

## 7. The Stale Data Problem: Why a Goal Can Mislead

Suppose on Monday you ran `mvn clean verify` and have `target/classes` and `target/test-classes`. On Tuesday you edit a Java class or unit test, then only run `mvn surefire:test`.

In typical scenarios, Surefire uses test classes compiled on Monday. A PASS test result then **may be testing stale bytecode**, not reflecting the new source changes. Similarly `jar:jar` can package old classes if not recompiled.

Proper practices:

- To build and run unit tests against current sources: `mvn test`; if suspecting leftover outputs, `mvn clean test`.
- To build cleanly and verify additional configured goals up to verify: `mvn clean verify`.
- To analyze dependencies without packaging: `mvn dependency:tree`.
- To view inherited Maven configuration: `mvn help:effective-pom`.
- To run a specialized plugin task: invoke the goal directly, while checking beforehand what inputs/prerequisites the goal needs.

Do not abuse invoking `compiler:compile`, `surefire:test`, and `jar:jar` in a manual sequence to mimic the lifecycle: it easily misses `generate-sources`, resource processing, checks, and custom executions. The Maven lifecycle is designed to manage order for you.

## 8. Binding Additional Plugin Goals to the Lifecycle

Suppose a project needs a goal generating code from a schema before compilation. A generator plugin can be bound to the `generate-sources` phase using `<executions>`. Example **illustrating binding syntax** (not a plugin/goal you can run standalone):

```xml
<plugin>
    <groupId>example.tools</groupId>
    <artifactId>example-codegen-maven-plugin</artifactId>
    <version>1.2.3</version>
    <executions>
        <execution>
            <id>generate-model</id>
            <phase>generate-sources</phase>
            <goals>
                <goal>generate</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

In a real project you must use **real** coordinates, goals, and configuration of the chosen generator. Syntactically this binds the `generate` goal to the `generate-sources` phase, so `mvn compile` or `mvn verify` passes through that phase and creates sources before compilation.

If you only run `mvn compiler:compile`, the binding at `generate-sources` normally does not run. This is a critical difference when hooking code generation, schema validation, static analysis, and testing into the lifecycle.

A real plugin example for integration tests is Maven Failsafe Plugin: when properly configured, `failsafe:integration-test` is normally bound to `integration-test` and `failsafe:verify` to `verify`. Then `mvn verify` lets pre/post integration-test steps execute in order. Calling `mvn failsafe:integration-test` directly may skip setup/teardown or desired result verification; per Maven documentation, do not pick the `integration-test` phase as a target instead of `verify` when needing the complete sequence.

## 9. Invoking Multiple Phases and Goals in One Invocation

Maven commands can mix phases with goals:

```bash
mvn clean dependency:tree package
```

In the order above, Maven runs the clean lifecycle up to `clean`, invokes the `dependency:tree` goal directly, then runs the default lifecycle up to `package`. The `dependency:tree` goal does not turn into a phase nor make `package` disappear.

Another example:

```bash
mvn clean compiler:compile
```

Maven runs the `clean` phase, then invokes the **`compiler:compile` goal directly**. The second part does not mean running the default lifecycle up to the `compile` phase; hence it may skip generator goals or resource processing bound in earlier phases.

If a project already binds the compiler goal to the lifecycle, manually adding `compiler:compile` **after `mvn compile`** can request the compiler goal a second time; avoid pointless duplicate invocations. Maven may optimize/skip recompiling based on current state, yet that is no excuse to craft purposeless goal chains.

## 10. Limitations of `mvn clean verify`

**`verify` is not synonymous with “every kind of test ran”.** What executes depends on POM, plugins, packaging, profiles, and skip flags. For standard Maven JARs, unit tests normally run via Surefire; integration tests require additional configuration.

**`clean` does not guarantee an absolutely reproducible build.** Even after deleting `target`, the same `-SNAPSHOT` version may resolve to a different artifact; different JDKs, plugin versions, environment variables, system locales, or repository mirrors can still affect it.

**`verify` does not install or publish artifacts.** `install` follows `verify` and installs into the local repository; `deploy` follows `install` and deploys to a configured remote repository. Running `mvn clean verify` alone is not yet equivalent to publishing.

**Build targets can be altered by skip flags.** For example, `-DskipTests` normally skips running unit tests in Surefire, while `-Dmaven.test.skip=true` can skip both test compilation and test execution. Re-check effective config before treating a PASS build as testing proof.

**Direct goals also have configurations.** Plugins may be managed via `<pluginManagement>` or declared in `<build><plugins>`; if versions are unpinned, Maven may pick versions resolved under current configuration. For CI, pin key plugin versions to reduce surprises.

## 11. When to Choose a Phase vs. When to Choose a Goal?

| Purpose | Typically Suitable Command | Reason |
| --- | --- | --- |
| Clean build, run unit tests, package, and additional checks | `mvn clean verify` | Lifecycle guarantees defined phase order |
| Fast build up to unit tests, no packaging needed | `mvn test` | Stops at `test` phase |
| Build JAR/WAR per configuration | `mvn package` or `mvn clean package` | Traverses steps before `package` |
| Inspect dependency graph | `mvn dependency:tree` | Goal is analysis, not building an artifact |
| View effective POM | `mvn help:effective-pom` | Goal is inspecting configuration |
| Test a specialized goal when prerequisites are ready | `mvn plugin:goal` | Deliberately invokes plugin's operation |
| Put artifact into local repository | `mvn install` | Covers default lifecycle up to `install` |
| Publish to configured remote repository | `mvn deploy` | Covers default lifecycle up to `deploy` |

Before using a standalone plugin goal, ask: does the goal require generated sources, compiled classes, compiled test classes, or a created package? If yes, invoke the appropriate phase beforehand or bind the goal to the lifecycle.

## 12. Common Misconceptions

**“`verify` just runs a single goal named verify.”** False. `verify` is a phase of the default lifecycle; it pulls in preceding phases, while which goals run at each phase depends on bindings.

**“`clean verify` means two plugin goals.”** False. `clean` and `verify` in this command are two phase names. `clean:clean`, `compiler:compile`, `surefire:test`, and `jar:jar` are plugin goal notations.

**“`compiler:compile` is always equivalent to `mvn compile`.”** False. In a simple project both commands may produce main classes; yet invoking the `compile` phase ensures traversing preceding phases and bound goals, whereas invoking a goal directly does not do so by default.

**“`surefire:test` PASSING guarantees fresh sources were compiled.”** False. This goal may run against already-existing test classes. To ensure building/testing from fresh outputs, choose `mvn clean test` or `mvn clean verify` as needed.

**“`jar:jar` always creates a fresh production JAR from fresh sources.”** False. JAR Plugin packages based on existing inputs; it does not automatically replace the compile/test workflow.

**“`mvn clean verify` runs integration tests in every project.”** False. Integration tests only run if suitable tools and bindings exist, such as Failsafe.

**“`mvn verify` cleans just like `mvn clean verify`.”** False. `verify` belongs only to the default lifecycle; clean is a separate lifecycle and must be invoked when wanting to clean outputs per configuration.

## 13. Checklist Before Running Maven Commands in CI

- [ ] Know which POM is selected and what packaging the project uses.
- [ ] Know whether the target is a lifecycle phase or a direct plugin goal.
- [ ] Check whether `clean` is needed to avoid stale outputs.
- [ ] Verify code generation, resources, compile, and tests have executions/bindings in the right phases.
- [ ] If integration tests are desired, verify Failsafe or corresponding runners are configured.
- [ ] Pin key plugin versions and control dependency versions/profiles.
- [ ] Do not replace a full build with a single goal merely because it appears fast after an earlier build.
- [ ] Decide whether `install` or `deploy` is genuinely needed or `verify` suffices.

**Remember:** *a phase tells Maven **how far** to go in the lifecycle; a plugin goal tells Maven **what specific task** to run.* `mvn clean verify` traverses two lifecycles and all bindings up to `verify`; `mvn compiler:compile` requests only one concrete goal under current conditions. Understanding this boundary helps pick the right command for local work, CI, and artifact publishing.

## Official Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Running Apache Maven](https://maven.apache.org/run.html)
- [Apache Maven — Plugin Prefix Resolution](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html)
- [Maven Compiler Plugin — compiler:compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Maven Surefire Plugin — surefire:test](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/)
