# Relationship Between Compiling, Testing, Packaging, and Publishing in Maven

## 1. The Big Picture: From Source Code to a Shared Artifact

A Java project cannot be distributed merely by having source code that runs on a developer's machine. Maven transforms source code, resources, dependencies, and rules in `pom.xml` into an **artifact** (a build product, typically a JAR/WAR) through an ordered sequence of stages. Each stage uses outputs or checks conditions from earlier stages:

- **Compile:** turns `.java` into `.class` bytecode, catching syntax/type errors in the main source code.
- **Test:** compiles and runs tests to catch incorrect behavior; unit tests normally run before packaging.
- **Package:** bundles compiled classes and resources into a JAR, WAR, or other format per `<packaging>`.
- **Verify:** executes configured final checks, which may include integration tests, quality gates, and package validation.
- **Install into local repository (`install`):** places the artifact into the local Maven repository so other projects on the same machine can reference it by Maven coordinates.
- **Publish (`deploy`):** pushes the artifact and related metadata to a **remote artifact repository** for other machines or CI/CD systems to consume.

This is an **ordered dependency chain**, not six independent tasks that must be invoked manually. When you ask Maven to run a phase in the default lifecycle, Maven executes preceding phases in strict order and runs only the plugin goals bound to each phase. If any goal returns an error, execution normally stops before reaching later phases.

```text
pom.xml + src/main/java + src/main/resources
                   |
                compile           -> target/classes
                   |
       test-compile -> test       -> Surefire results
                   |
                package           -> target/*.jar or *.war
                   |
                verify            -> final checks / Failsafe if configured
                   |
                install           -> ~/.m2/repository (current machine)
                   |
                deploy            -> remote artifact repository (shared)
                   |
           Separate deployment workflow can deliver the artifact to runtime environments
```

**Important distinction:** Maven `deploy` by default **publishes the artifact to a repository**, which is not the same as deploying an application to a live server serving users. Runtime deployment usually belongs to a separate deployment tool/command (or an explicitly configured plugin).

## 2. Lifecycle Determines Order; Plugins Do the Work

Maven has multiple lifecycles, notably `default`, `clean`, and `site`. The sequence discussed here belongs to the **default lifecycle**. Common phases in order:

| Phase | What happens | Output / meaning |
| --- | --- | --- |
| `validate` | Validates project configuration at the Maven level | Confirms prerequisites to start the build |
| `process-resources` | Processes/copies main resources (if a corresponding goal exists) | Resources placed into `target/classes` |
| `compile` | Compiles main source code | `.class` files |
| `process-test-resources` and `test-compile` | Prepares test resources and compiles test code | `target/test-classes` |
| `test` | Runs configured unit tests | Test results, e.g., `target/surefire-reports` |
| `package` | Builds package per packaging type | `target/<artifactId>-<version>.jar` with `jar` packaging |
| `pre-integration-test`, `integration-test`, `post-integration-test` | Sets up, runs, and tears down the integration test environment when goals are bound | Integration test results across integrated components |
| `verify` | Verifies results/package using configured goals | A quality checkpoint before sharing |
| `install` | Installs the artifact into the local repository | Projects on the same machine can resolve the artifact |
| `deploy` | Pushes the artifact to a configured remote repository | Artifact ready for other users/CI |

The table omits intermediate phases such as `generate-sources` and `prepare-package`; Maven still steps through them in lifecycle order. A phase does not necessarily do work on its own if no plugin goal is bound to it.

For `jar` projects, Maven typically uses default bindings: `maven-compiler-plugin:compile` at `compile`, `maven-compiler-plugin:testCompile` at `test-compile`, `maven-surefire-plugin:test` at `test`, `maven-jar-plugin:jar` at `package`, plus goals from the Install/Deploy plugins at their respective phases. `war`, `pom`, or other packaging types have different bindings; therefore, you cannot assume every `package` command produces a JAR.

**Phase vs. goal:** `mvn package` requests running all phases up to `package`; whereas `mvn compiler:compile` invokes a single goal directly and does not carry the same guarantees about the full build chain. Similarly, `mvn clean package` runs the `clean` phase from its separate lifecycle first and then builds up to `package`; `mvn package` alone does not automatically wipe old build outputs.

## 3. Which Command Includes Which Steps?

| Command | Major steps executed | When to use |
| --- | --- | --- |
| `mvn compile` | Prepares resources, compiles main code | Quick compilation error check; does not run unit tests |
| `mvn test` | All steps up to `test`: compiles main code, test code, and runs unit tests | Frequent feedback loop while editing code |
| `mvn package` | Steps up to `package`, including `test` by default | Need a JAR/WAR to test locally or hand over |
| `mvn verify` | Steps up to `verify`, including `package`; additional checks if configured | Verification gate before sharing an artifact |
| `mvn install` | All steps up to `install`, including `verify` | Let another project on the same machine consume the artifact |
| `mvn deploy` | All steps up to `deploy`, including `install` | Publish the artifact to a remote repository |
| `mvn clean verify` | Cleans `target`, then builds and checks up to `verify` | Clean-state verification in CI |

For example, **there is no need** to run `mvn compile`, `mvn test`, `mvn package`, and then `mvn verify` sequentially: running `mvn verify` alone already includes all preceding phases. Repeating these commands can cause code to be compiled and tested multiple times unnecessarily.

The ordering also establishes blocking conditions: compilation errors prevent tests from running; failing unit tests normally block packaging; failing checks at `verify` block `install` and `deploy`. This holds for a standard lifecycle run; if test-skipping flags or custom plugin configurations are used, those guarantees change.

## 4. Java 17 Example: Seeing the Output of Each Step

Create the project layout:

```text
maven-phases-demo/
├── pom.xml
└── src/
    ├── main/java/dev/example/PriceCalculator.java
    └── test/java/dev/example/PriceCalculatorTest.java
```

Contents of `pom.xml` (a complete `jar` project using Java 17 and JUnit Jupiter):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>maven-phases-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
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
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Main source `src/main/java/dev/example/PriceCalculator.java`:

```java
package dev.example;

public final class PriceCalculator {
    private PriceCalculator() {}

    public static int total(int unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException("Giá và số lượng phải không âm");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }

    public static void main(String[] args) {
        System.out.println(total(120, 3));
    }
}
```

Test source `src/test/java/dev/example/PriceCalculatorTest.java`:

```java
package dev.example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceCalculatorTest {
    @Test
    void multipliesUnitPriceAndQuantity() {
        assertEquals(360, PriceCalculator.total(120, 3));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> PriceCalculator.total(120, -1));
    }
}
```

In the directory containing `pom.xml`, with JDK 17+ and Maven installed:

```bash
mvn --version
mvn clean compile
java -cp target/classes dev.example.PriceCalculator
mvn test
mvn package
java -cp target/maven-phases-demo-1.0.0-SNAPSHOT.jar dev.example.PriceCalculator
mvn verify
```

Both commands running `PriceCalculator` print exactly:

```text
360
```

Explanation of results:

1. After `mvn clean compile`, `PriceCalculator.class` resides in `target/classes/dev/example/`. The program runs using this classpath, but no JAR has been created yet.
2. After `mvn test`, Maven compiles tests into `target/test-classes`; Surefire discovers `PriceCalculatorTest`, runs two tests, and saves reports under `target/surefire-reports`.
3. After `mvn package`, the JAR resides at `target/maven-phases-demo-1.0.0-SNAPSHOT.jar`. `java -cp ... dev.example.PriceCalculator` runs because the main class is inside the JAR and the example needs no external runtime libraries. With the default JAR configuration here, **`Main-Class` is not present in the manifest by default**: `java -jar ...` will not run this way without configuring an entry point.
4. After `mvn verify`, the artifact is still that same JAR, but Maven has passed through the `verify` phase. In this basic example, no integration tests or static analysis are bound to `verify`; the command does not automatically create undeclared quality gates.

To observe the dependency order yourself, try changing the expected value `360` in the test to `999` and running `mvn clean package`. The unit test will fail and execution will stop before packaging; `clean` prevents mistaking a leftover old JAR for the result of a failing build. Restore `360` and run `mvn clean verify` to see the build succeed.

## 5. Where Do Unit Tests and Integration Tests Fit?

**Surefire** normally runs unit tests at the `test` phase. With default test names like `PriceCalculatorTest`, tests execute before packaging. Because unit tests mainly verify isolated logic, they do not necessarily require a JAR or a deployed environment.

**Failsafe** is designed for integration tests, typically using classes named `*IT.java`, `IT*.java`, or `*ITCase.java`. Failsafe **is not automatically bound to every JAR project**: you must configure its `integration-test` and `verify` goals. Below is a `<plugin>` element you can add to `<build><plugins>` in the POM above:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This combination runs integration tests in `integration-test`, performs cleanup tasks bound to `post-integration-test`, and then lets Failsafe evaluate the outcome at `verify`. When integration tests are configured, invoke **`mvn verify`**; calling `mvn integration-test` alone can skip teardown and result verification. If supporting systems must be started/stopped, configure appropriate goals in `pre-integration-test` and `post-integration-test`; Maven does not automatically spin up databases or external services.

This split explains why `mvn package` and `mvn verify` are not always equivalent: `package` may build the artifact after unit tests pass, while `verify` must also pass actual checks bound to post-packaging phases.

## 6. From Local JAR to an Artifact Others Can Consume

After `mvn install`, Maven installs the artifact (and POM) into the local repository, typically at:

```text
~/.m2/repository/dev/example/maven-phases-demo/1.0.0-SNAPSHOT/
```

The coordinates for another project to depend on the artifact are `groupId:artifactId:version`, here `dev.example:maven-phases-demo:1.0.0-SNAPSHOT`. `install` works well for local development or certain multi-module workflows, but **other machines cannot automatically see your local repository**.

`mvn deploy` runs through preceding phases and then uses the Maven Deploy Plugin to publish the artifact and POM to a remote repository (such as Nexus or Artifactory). Typically:

- `pom.xml` declares `<distributionManagement>` with `<repository>` for releases and/or `<snapshotRepository>` for `-SNAPSHOT` builds; `<id>` identifies the repository server.
- `~/.m2/settings.xml` or an equivalent CI configuration contains a `<server>` entry with the matching `id` to provide authentication credentials. Never commit passwords or tokens to `pom.xml` or source repositories.
- The remote repository needs write permissions, working network connectivity, and compatible version policies. `deploy` can fail due to missing target config, mismatched `id`, missing permissions, or an already existing release version.

**Distinguishing three destinations:** `target/` holds build products inside the workspace; `~/.m2/repository/` is the local repository managed by `install`; the remote repository is where `deploy` publishes products for multiple systems to retrieve. Delivering the artifact from the repository to staging/production is the next application deployment step, usually handled by CI/CD or operations tooling.

## 7. Ordering This Chain in Development and CI/CD

A sensible split by purpose:

| Scenario | Command / practice | Quality gate |
| --- | --- | --- |
| Editing Java code | `mvn test` | Main and test code compile, unit tests pass |
| Need an artifact for local testing | `mvn clean package` | Unit tests pass before creating a new package |
| Pull request / CI check | `mvn -B -ntp clean verify` | All checks configured up to `verify` pass |
| Developing a dependent project on the same machine | `mvn install` | Artifact exists in local repository after earlier steps |
| Publishing a releasable build | `mvn -B -ntp clean deploy` with configured repository and credentials | Build and verify succeed before Maven publishes |
| Running the release in target environment | Pull published artifact and deploy via separate mechanism | Post-deployment operational checks |

`-B` enables batch mode and `-ntp` suppresses download progress bars, useful in CI logs. For releases, assign explicit versions, protect credentials, trace published artifacts, and enforce a policy against reusing the same release version for different contents. The `deploy` command can **rebuild** the code during that invocation; do not assume the artifact verified in one job is byte-for-byte what gets published unless the pipeline controls inputs and outputs.

## 8. Common Misconceptions and Pitfalls

1. **"`mvn compile` finished, so we're ready to package."** Compiling only produces bytecode; it does not prove unit tests pass and does not build a JAR/WAR. To distribute a package, run `package` or a later phase.
2. **"`mvn package` does not run tests."** In a standard JAR configuration, the `test` phase runs before `package` and Surefire runs discovered tests. If tests are skipped via flags or configuration, this changes.
3. **"`mvn verify` definitely includes full unit, integration, security, and coverage tests."** Maven only runs bound goals. Without configuring Failsafe, quality checks, or coverage tools, `verify` does not synthesize those checks on its own.
4. **"`mvn install` published the library for the whole team."** Install writes to the local repository of the current machine. Sharing via a remote artifact management system requires `deploy`.
5. **"`mvn deploy` deploys the application to production."** Deploy Plugin publishes artifacts to a repository; runtime deployment is a separate job.
6. **"Running `mvn integration-test` is enough."** It can stop before `post-integration-test` and `verify`; with Failsafe, run `mvn verify`.
7. **"A green build with tests disabled is just as trustworthy."** `-DskipTests` skips running tests (though it still compiles them), while `-Dmaven.test.skip=true` can skip even test compilation. Only use these with clear justification, and never treat the result as passing the test gate.
8. **"Seeing a JAR in `target/` means the latest build succeeded."** An older JAR can remain after a failed build. Run `clean` when you need proof the output came from the current build.
9. **"Any JAR runs with `java -jar`."** Standard library JARs do not declare a `Main-Class`; you need manifest configuration and, if external dependencies exist, proper packaging or classpath handling.

## 9. Self-Check Questions

- When running `mvn package`, a unit test fails: will Maven still publish/produce the JAR in a normal run? **No**; the sequence halts before `package`.
- After `mvn install`, teammates on another machine still cannot fetch the library: what needs to change? **Publish via `deploy` to a remote repository** and configure read access on the consumer side.
- A project succeeds on `mvn verify` yet has no integration tests: is that a contradiction? **No**; real integration tests require configuring test classes and Failsafe (or an equivalent tool).
- If you need both package validation and blocking broken releases before publishing, which gate sits before deploy? **`verify`**, with meaningful checks declared; `mvn deploy` automatically passes through this gate in the same lifecycle.

Official documentation for further reference:
- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/)