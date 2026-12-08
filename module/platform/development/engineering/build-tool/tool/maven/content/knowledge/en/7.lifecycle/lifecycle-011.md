# Sequential Execution of Phases When Invoking a Later Phase in Maven

## 1. Core Principle of the Maven Build Lifecycle

When running `mvn package`, Maven **does not run only the `package` phase**. Maven passes through the phases preceding it within the same **default lifecycle**, in a predefined order, up through `package`. Similarly, `mvn verify` runs phases from `validate` to `verify`; `mvn install` continues to `install`; `mvn deploy` goes to `deploy`.

Abbreviated example:

```text
validate
   |
   v
compile
   |
   v
test
   |
   v
package
   |
   v
verify
   |
   v
install
   |
   v
deploy
```

These are the **main milestones** of the default lifecycle, not the full phase list. Between them sit many intermediate phases such as `generate-sources`, `process-resources`, `test-compile`, `prepare-package`, and `integration-test`. Maven passes through **all phases preceding the target phase in the same lifecycle**; at each phase, it executes the plugin goals bound to that phase, if any.

Practical rule:

- To **compile main code**, invoke `mvn compile`.
- To **run unit tests**, invoke `mvn test`; Maven already executes the phases needed to prepare and compile code.
- To **create a JAR/WAR**, invoke `mvn package`; no need to type `compile` and `test` again.
- To **check the build up to verify**, invoke `mvn verify`; it includes `package` and preceding phases.
- To **install the artifact into the local Maven repository**, invoke `mvn install`; it already includes `verify` and preceding phases.
- To **push the artifact to a remote repository**, invoke `mvn deploy` once permissions and distribution targets are configured; this is a publishing operation with external effects.

This keeps CI/CD scripts concise and preserves standard ordering. Running a later phase can **do more work than the phase name alone suggests**, so pick the desired stopping point carefully.

## 2. Lifecycle, Phase, and Plugin Goal Are Three Different Concepts

To understand the sequential principle, distinguish:

| Concept | Definition | Example |
| --- | --- | --- |
| **Lifecycle** | High-level workflow consisting of an ordered list of phases | `default`, `clean`, `site` |
| **Phase** | A milestone in a lifecycle; may contain 0, 1, or multiple goals | `compile`, `test`, `package`, `verify` |
| **Plugin goal** | Specific task implemented by a Maven plugin | `compiler:compile`, `surefire:test`, `jar:jar` |

**A phase is not the name of an independent program.** For example, for a project with `<packaging>jar</packaging>`, Maven typically has these default bindings:

```text
process-resources  -> resources:resources
compile            -> compiler:compile
process-test-resources -> resources:testResources
test-compile       -> compiler:testCompile
test               -> surefire:test
package            -> jar:jar
install            -> install:install
deploy             -> deploy:deploy
```

These are typical goals, **not a mandatory table identical for all packaging types**. A `war` project has a goal creating a WAR at `package`; a `pom` project may not need to compile Java or create a JAR. Plugins declared in the POM can also add goals to phases.

**Key point:** “Maven runs through all preceding phases” does not mean “every phase produces visible work in the log”. A phase with no bound goals can pass without executing a specific task; therefore do not count log lines to infer that Maven “skipped” a phase.

## 3. Maven Has Three Built-in Lifecycles and Each Has Its Own Order

Maven normally has three built-in lifecycles:

1. **`default`**: compile, test, package, verify, install, and deploy the artifact.
2. **`clean`**: clean outputs generated from the previous build.
3. **`site`**: generate and publish the project's documentation site.

### `default`: common milestones

```text
validate -> compile -> test -> package -> verify -> install -> deploy
```

When invoking a later phase, Maven executes preceding phases belonging to the **default lifecycle**.

### `clean`: independent order

```text
pre-clean -> clean -> post-clean
```

`mvn clean` only goes up to the `clean` phase of the clean lifecycle; it **does not automatically run** `compile`, `test`, or `package` in the default lifecycle. Only `mvn post-clean` traverses all three phases of the clean lifecycle.

### `site`: independent order

```text
pre-site -> site -> post-site -> site-deploy
```

`mvn site` builds the site per its separate lifecycle and **does not by default run `test` or `package`**. `mvn site-deploy` can publish documentation to a configured destination.

**There is no single “clean → default → site” chain running automatically on every command.** Maven only executes the lifecycles/phases/goals requested on the command line (and bindings defined by plugins/builds).

## 4. Complete Ordered List of the default Lifecycle in Maven 3

The table below helps show the intermediate phases that abbreviated diagrams often omit. This is the standard order of the **Maven 3 default lifecycle**; many phases only perform work when the project/plugin binds corresponding goals.

| Order | Phase | Main Function |
| ---: | --- | --- |
| 1 | `validate` | Validate POM and info required for the build |
| 2 | `initialize` | Initialize build state, properties, needed directories |
| 3 | `generate-sources` | Generate source code if generators exist |
| 4 | `process-sources` | Process sources before compile if configured |
| 5 | `generate-resources` | Generate resources |
| 6 | `process-resources` | Copy/process main resources |
| 7 | `compile` | Compile main sources |
| 8 | `process-classes` | Further process compiled classes if any |
| 9 | `generate-test-sources` | Generate test source code |
| 10 | `process-test-sources` | Process test source code |
| 11 | `generate-test-resources` | Generate test resources |
| 12 | `process-test-resources` | Copy/process test resources |
| 13 | `test-compile` | Compile test source code |
| 14 | `process-test-classes` | Further process compiled test classes |
| 15 | `test` | Execute unit tests via appropriate plugin |
| 16 | `prepare-package` | Prepare for packaging if configured |
| 17 | `package` | Package artifact such as JAR/WAR |
| 18 | `pre-integration-test` | Set up integration test environment |
| 19 | `integration-test` | Run integration test operations when plugins are bound |
| 20 | `post-integration-test` | Tear down integration test environment |
| 21 | `verify` | Verify results and quality criteria |
| 22 | `install` | Place artifact into local Maven repository |
| 23 | `deploy` | Push artifact to configured remote repository |

Descriptions indicate each phase's purpose, **not a guarantee that Maven has matching work to run** in every project. For example, a plain Java JAR project without an integration-test plugin passes through integration-test phases without automatically running any integration tests.

Maven 4 introduces before/after phase mechanisms and some orchestration changes; the table above is for Maven 3 and the common lifecycle model in current Maven projects. Always check the Maven version your project uses when analyzing detailed logs.

## 5. Taking a Phase as the Endpoint: What Gets Executed?

For a standard JAR project, consider separate commands:

| Command | Default Phases Traversed | Typically Expected Result |
| --- | --- | --- |
| `mvn validate` | From `validate` to `validate` | Validates project model; not yet compiled |
| `mvn compile` | `validate` → ... → `compile` | Compiles main code into `target/classes` |
| `mvn test` | `validate` → ... → `test` | Compiles main + test code and runs unit tests |
| `mvn package` | `validate` → ... → `package` | Runs preceding steps and creates JAR/WAR |
| `mvn verify` | `validate` → ... → `verify` | Produces artifact and runs checks bound up to `verify` |
| `mvn install` | `validate` → ... → `install` | Installs artifact into local repository |
| `mvn deploy` | `validate` → ... → `deploy` | Deploys artifact to remote repository if configuration is valid |

The notation `...` includes **all intermediate phases** from the table in section 4. Commands in the table are understood as **separate runs**, not a single command with seven arguments.

Example:

```bash
mvn -B -ntp package
```

Maven does not jump directly to JAR Plugin; it goes through resource processing, source compilation, test compilation, testing, and the phases defined before `package`. At phases with bound goals, plugins execute those goals. If a goal fails, Maven normally halts the build before reaching later phases.

```bash
mvn -B -ntp verify
```

This command continues through phases after `package`, including `pre-integration-test`, `integration-test`, `post-integration-test`, and `verify`. It **does not guarantee integration tests will run**: appropriate plugins and configuration must exist. When needing comprehensive checks in CI, `verify` is usually a suitable endpoint.

## 6. Two Easily Confused Questions About Phase Order

### “If running `mvn package`, do I need to invoke `mvn compile` first?”

**No.** `compile` precedes `package` in the default lifecycle. Maven passes through `compile` in the very same `mvn package` invocation.

For example, **all you need is**:

```bash
mvn -B -ntp package
```

You do not have to run:

```bash
mvn compile
mvn test
mvn package
```

The three commands above are **three build runs**. The final run still traverses phases from the start up to `package`. Maven/plugins may use incremental mechanisms or reuse outputs so actual work is not necessarily identical, yet that is not a way to shortcut the lifecycle.

### “If running `mvn verify`, does it skip `package`?”

**No.** `package` precedes `verify`. Maven must pass through `package` and intermediate phases before reaching `verify`. With `jar`, it normally produces the artifact at `package` before running bound post-packaging checks.

**Note:** If running multiple phases on **the same command line**, Maven processes the specified tasks in order, and each phase request can cause preceding phases to be re-evaluated. Therefore do not type `mvn compile test package` to “enforce order more strictly”. When only wanting to reach a phase in the same lifecycle, pick **the final phase to reach**: `mvn package`, `mvn verify`, or `mvn install`.

## 7. Complete Example: From Java 17 to JAR with One Target Phase

Create a sample project. The example contains Java 17 code and a JUnit 5 unit test so learners can clearly observe `compile`, `test`, and `package` in a single invocation.

File structure:

```text
lifecycle-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/lifecycle/App.java
    └── test/
        └── java/
            └── com/example/lifecycle/AppTest.java
```

### `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`junit-jupiter` provides JUnit 5 to write/run tests; `scope=test` keeps it out of application runtime dependencies. `maven-compiler-plugin` compiles Java with `release=17`; `maven-surefire-plugin` runs unit tests at the `test` phase. Versions are pinned so the example is easy to reproduce; in practice network access is still needed to download dependencies/plugins on the first build.

### `src/main/java/com/example/lifecycle/App.java`

```java
package com.example.lifecycle;

public final class App {
    private App() {
    }

    public static String message(String name) {
        return "Hello, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println(message("Maven lifecycle"));
    }
}
```

### `src/test/java/com/example/lifecycle/AppTest.java`

```java
package com.example.lifecycle;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void createsExpectedMessage() {
        assertEquals("Hello, Maven lifecycle!", App.message("Maven lifecycle"));
    }
}
```

Both Java files have matching names, packages, and directories. The illustrative test requires no test tools beyond Maven and JUnit 5 declared in the POM.

### Approach 1: Invoke `mvn package`

Point a terminal to the directory containing `pom.xml` and use JDK 17+:

```bash
mvn -version
mvn -B -ntp clean package
```

This requests **two lifecycles**: `clean` clears old outputs first, then the default lifecycle runs from `validate` to `package`. In a successful build with `jar`, learners will see goals compiling main code, compiling tests, running tests, and creating the JAR. Expected results after the build:

```text
target/classes/com/example/lifecycle/App.class
target/test-classes/com/example/lifecycle/AppTest.class
target/lifecycle-demo-1.0.0.jar
target/surefire-reports/
```

These paths are standard outputs of the plugins in the example; exact logs, runtimes, and detailed report files vary by version/environment.

Run the compiled code:

```bash
java -cp target/classes com.example.lifecycle.App
```

**Exact stdout of the `java` command:**

```text
Hello, Maven lifecycle!
```

Do not confuse program stdout with the many `[INFO]` lines from Maven in the preceding build command. The POM does not configure `Main-Class` in the manifest, so `java -jar target/lifecycle-demo-1.0.0.jar` is not an appropriate invocation for this sample JAR.

### Approach 2: Specify a Later Phase

```bash
mvn -B -ntp clean verify
```

Maven still traverses `compile`, `test`, and `package` before reaching `verify`. With the sample POM having no integration test plugin or extra checks configured at `verify`, do not expect new integration tests to appear. Even so, the sequential phase rule remains unchanged.

### Approach 3: Install Artifact into the Local Repository (When Actually Needed)

```bash
mvn -B -ntp install
```

The default lifecycle runs up to `install`, including `verify`. The artifact can be installed into Maven's local repository (typically `~/.m2/repository/com/example/lifecycle-demo/1.0.0/`) for other Maven projects on the same machine to reference. This example does not need `deploy` and sets no remote repository target.

## 8. Why Do Logs Show Only a Few Goals Despite Many Phases?

When running `mvn package` in a `jar` project, lines similar to these may appear:

```text
[INFO] --- maven-resources-plugin:...:resources (...) @ lifecycle-demo ---
[INFO] --- maven-compiler-plugin:...:compile (...) @ lifecycle-demo ---
[INFO] --- maven-resources-plugin:...:testResources (...) @ lifecycle-demo ---
[INFO] --- maven-compiler-plugin:...:testCompile (...) @ lifecycle-demo ---
[INFO] --- maven-surefire-plugin:...:test (...) @ lifecycle-demo ---
[INFO] --- maven-jar-plugin:...:jar (...) @ lifecycle-demo ---
[INFO] BUILD SUCCESS
```

**This snippet is an illustrative log diagram**; `...` intentionally stands in for variable version/execution parts and is not verbatim output of a recorded run. Which plugins actually appear also depends on Maven/POM/packaging.

Explanation:
- Goal `resources:resources` is bound to `process-resources`.
- Goal `compiler:compile` is bound to `compile`.
- Goal `resources:testResources` is bound to `process-test-resources`.
- Goal `compiler:testCompile` is bound to `test-compile`.
- Goal `surefire:test` is bound to `test`.
- Goal `jar:jar` is bound to `package`.

Not seeing separate lines for `initialize`, `generate-resources`, `process-classes`, or `prepare-package` **does not mean phase order was broken**. They may have no bound goals and thus produce no visible execution lines.

If `surefire:test` fails due to a broken test, Maven normally halts before `jar:jar`. Hence never conclude “calling `mvn package` always produces a JAR”; that is the **target** provided prior steps complete successfully.

## 9. Packaging Determines Default Goals in Phases

Two projects both invoking `mvn package` can perform different work because of `<packaging>` and plugin configurations:

| Packaging | Typical Output at `package` | What to Remember |
| --- | --- | --- |
| `jar` | Creates JAR via JAR Plugin | Compiles Java/tests with standard bindings |
| `war` | Creates WAR via WAR Plugin | Has web-application-specific packaging |
| `pom` | Usually no JAR/WAR artifact packaged at `package` | Often used for parent/aggregator; `install/deploy` still apply |
| Other packaging types | Depends on corresponding extension/plugin | Do not infer artifact name purely from phase order |

**Lifecycle phase order** is the orchestration framework; **plugin goals bound to phases** determine specific work. This framework makes Maven extensible without forcing each project to assemble a list of build steps from scratch.

Example of adding a goal to a phase through the POM:

```xml
<build>
    <plugins>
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
                            <echo message="POM validation phase reached"/>
                        </target>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is **an illustrative configuration snippet to insert into `<project>` in the POM**, not a standalone POM file, and a second `<build>` element must not be inserted into a POM that already has `<build>`. In Maven 3, when validly configured, `antrun:run` binds to `validate`; thus calling `mvn package` also passes through `validate` and runs this goal before goals bound to later phases. The example serves instructional purposes and does not require using Antrun in real projects.

**Multiple goals in the same phase** run in the order Maven determines from packaging bindings and POM configuration: default goals bound by packaging normally run before additional goals declared in the POM for that phase. Between **different phases**, Maven preserves lifecycle order.

## 10. When Does `clean` Run, and Why Is `clean package` Often Useful?

`clean` belongs to the **clean lifecycle**; `package` belongs to the **default lifecycle**. The command:

```bash
mvn clean package
```

is interpreted as:

```text
clean lifecycle:   pre-clean -> clean
default lifecycle: validate -> ... -> package
```

Afterward Maven can regenerate `target/classes` and the artifact. `clean` normally deletes old build outputs, useful when testing changes that might be masked by stale build data from a previous run.

Conversely:

```bash
mvn package
```

does not automatically clean `target/`. This often makes builds faster if tools can reuse existing outputs, yet can also make clean-environment verification incomplete.

`mvn clean verify` is usually suitable when needing a fresh build and checks up to `verify`. Avoid inserting `clean` into every minor step unnecessarily because it forces regenerating outputs.

**Regarding syntax:** `mvn clean package` places phases on the same command line, running clean first and then package. It does not mean `clean` is a phase preceding `compile` in the **default lifecycle**.

## 11. Does Directly Invoking a Plugin Goal Differ From Invoking a Phase?

Yes. Compare:

```bash
mvn compile
```

The command above requests the `compile` **phase**, so Maven executes preceding phases in the default lifecycle and all appropriately bound goals.

```bash
mvn compiler:compile
```

This command requests the `compile` **goal** of Maven Compiler Plugin. Invoking a goal directly **is not equivalent to requesting running the full default lifecycle up to `compile`**. Steps like resource processing or pre-compile code generation may not run in the sequence the application needs, unless the directly invoked goal triggers them via its own mechanism.

Another example:

```bash
mvn clean dependency:tree package
```

`clean` and `package` are phases of their respective lifecycles; `dependency:tree` is a goal requested directly in between. Maven processes tasks in invocation order: clean outputs, run the dependency-tree goal, then run the default lifecycle up to `package`.

**Rule for choosing commands:** When the goal is a standard build outcome like compile/test/package/verify, invoke a **phase**. Only invoke a goal directly when needing the exact task provided by that plugin and clearly understanding its input preconditions.

## 12. Things Phase Order Does NOT Guarantee

1. **Does not guarantee build success.** A test may fail, a dependency download may fail, or a plugin may report an error; Maven stops per its failure policy before the final phase.
2. **Does not guarantee every phase prints logs.** Many phases have no default bound goals.
3. **Does not guarantee integration tests run when invoking `verify`.** Requires plugins (e.g., Failsafe) and matching configuration/executions. With Maven 3, do not just invoke `integration-test` directly if the project has teardown at `post-integration-test`; invoking `verify` lets post-integration-test phases execute.
4. **Does not automatically run `clean` before building.** `clean` is a separate lifecycle.
5. **Does not automatically deploy to a remote repository unless the relevant phase is invoked and configured.** `install` writes to the local repo; `deploy` is the step publishing to a remote repo.
6. **Does not make all plugins run in parallel.** Phase order is sequential within a project's lifecycle. In multi-module builds or parallel execution options, projects/threads may interleave in logs; do not infer from overall log line order that Maven reversed phase order within a project.
7. **Does not rule out incremental optimization.** If code has not changed, plugins may report nothing needs recompiling; Maven still traverses the phase chain.
8. **Does not skip tests by default.** Calling `package`/`verify` still reaches the `test` phase. Test skipping can be enabled, yet that alters plugin behavior rather than removing phase ordering logic.
9. **Is not identical across all Maven versions.** The complete order examples here describe Maven 3; Maven 4 introduces changes in before/after phases and build mechanics. When precise diagnosis is needed, consult documentation for the exact Maven version of the project.

## 13. Is Skipping Tests Skipping a Goal or Removing a Phase from the Lifecycle?

In projects using Surefire, a common option is:

```bash
mvn -DskipTests package
```

`-DskipTests` normally tells Surefire **not to run tests**, yet Maven still traverses the `test` phase and may continue compiling test code depending on configuration/plugins. The `-Dmaven.test.skip=true` option also affects the test compilation step for plugins supporting this property.

Therefore:

- **The `test` phase remains in the lifecycle order**.
- **The goal/plugin may decide to skip running tests** according to its option.
- The project can still have other goals bound to the same phase or earlier ones.
- Skipping tests should only be done deliberately while understanding the impact on quality verification.

If a build fails due to unit tests, never blindly add `-DskipTests` just to make `mvn package` succeed. Fix the test failure or clearly distinguish a build run that has not been fully tested.

## 14. Practice Exercise: Observing Order Command by Command

Using the `lifecycle-demo` project from section 7:

1. **Validate only**:
   
   ```bash
   mvn -B -ntp validate
   ```

   Maven reads the POM and runs up to `validate`; do not expect a new `target/lifecycle-demo-1.0.0.jar` from this command alone.

2. **Compile only up to target point**:
   
   ```bash
   mvn -B -ntp clean compile
   ```

   Clean runs first; phases from `validate` to `compile` follow. Check `target/classes/com/example/lifecycle/App.class`.

3. **Run unit tests**:
   
   ```bash
   mvn -B -ntp clean test
   ```

   Maven proceeds to `test` and Surefire runs `AppTest`. Check `target/surefire-reports/`; do not expect a new JAR since `package` was not called.

4. **Package**:
   
   ```bash
   mvn -B -ntp clean package
   ```

   This run goes through `test` and then `package`. Check `target/lifecycle-demo-1.0.0.jar`.

5. **Check up to verify**:
   
   ```bash
   mvn -B -ntp clean verify
   ```

   This run includes `package` and subsequent phases up to `verify`. With the current POM having no dedicated integration-test configuration, verify via logs and generated files.

6. **Cross-check logs**: find lines corresponding to `compiler:compile`, `compiler:testCompile`, `surefire:test`, and `jar:jar` (when applicable). Observe how goal counts/names depend on target and POM.

The commands in steps 1–5 are **independent runs for learning**. In daily work, just run a single command with the final phase needed, such as `mvn -B -ntp clean verify`, instead of running all five sequentially.

## 15. Common Errors and Resolutions

| Symptom | Cause or Misconception | Resolution |
| --- | --- | --- |
| `mvn package` runs tests even when only wanting a JAR | `test` precedes `package` | This is proper lifecycle behavior; choose an appropriate test strategy/target |
| `mvn verify` shows no integration tests | Failsafe/integration-test goals not bound to relevant phases | Check plugin configuration and reports; do not infer solely from phase name |
| `initialize` phase missing from log | Phase has no bound goals so no dedicated line appears | Check bindings/plugins; distinguish “passing through phase” from “running goal” |
| `mvn compile` creates no JAR | `package` follows `compile` | Call `mvn package` when an artifact is needed |
| `mvn package` does not delete old `target/` | `clean` belongs to a different lifecycle | Run `mvn clean package` when a clean build is required |
| `mvn install` installs locally yet does not publish to server | `install` is local repository, `deploy` is remote | Use `deploy` only with valid permissions and target config |
| `mvn compiler:compile` does not run the full chain | Invoking a plugin goal directly | Use `mvn compile` when wanting the lifecycle up to compile |
| Build stops before `package` | Goal at `compile`/`test` or earlier failed | Inspect first error and fix it, rather than arbitrarily skipping tests |
| Multi-module logs interleave during parallel builds | Multiple modules/threads logging simultaneously | Check per module, packaging, and command; do not conclude internal order is wrong |
| `mvn integration-test` leaves containers/test environment up | Teardown phase at `post-integration-test` has not run | In Maven 3, typically call `mvn verify` for integration test suites with setup/teardown |
| `mvn deploy` reports missing repository or write permission | Requires proper `distributionManagement`/settings | Inspect deploy configuration; do not re-run against the wrong remote target |

## 16. Quick Checklist for Reading a Maven Command

When encountering a Maven command in documentation or CI, ask yourself:

- **Is the argument a phase or a goal?** `package` is a phase; `jar:jar` is a goal.
- **Which lifecycle does the target phase belong to?** `clean` differs from `default`; `site` is its own lifecycle.
- **Which phases will Maven pass through before the target?** Check the order in section 4.
- **Which goals are bound to those phases?** Depends on packaging, POM, and plugins.
- **Does it end at the right phase?** Use `package` for a JAR; use `verify` for post-packaging checks.
- **Is it invoking redundant phases?** Within the same lifecycle, usually only the final phase is needed.
- **Are failures, tests, and environment accounted for?** If an earlier phase fails, later phases cannot complete.
- **Does it have local or external effects?** `install` affects the local repository; `deploy` affects a remote repository.
- **If logs differ from predictions, what is special about the Maven version and POM?** Plugin bindings, packaging, profiles, reactor mode, and version can all explain it.

**Knowledge takeaway:** When invoking a later phase, Maven executes the phases preceding it **in the same lifecycle in a predefined order**. Phases determine *milestone order*; plugin goals determine *actual work executed*. Selecting the final phase to reach suffices for Maven to carry out the corresponding preparation, testing, and packaging steps per project configuration.

## Official References

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Running Apache Maven](https://maven.apache.org/run.html)
- [Apache Maven 3 — Lifecycles Reference](https://maven.apache.org/ref/3-LATEST/maven-core/lifecycles.html)
- [Apache Maven — Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven — What's New in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html)
