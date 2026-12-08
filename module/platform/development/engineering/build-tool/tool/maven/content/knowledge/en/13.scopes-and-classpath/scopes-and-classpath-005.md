# Maven `test` scope and separating test-only dependencies

## 1. Goal: bring test libraries only where testing is needed

In a Java project, some libraries directly participate in application functionality, such as Commons Lang, a JDBC driver, or an HTTP client. Other libraries are only needed to **compile and run test code**: JUnit Jupiter, AssertJ, Mockito, and test data generators. Maven supports separating them through **dependency scope**.

When declaring a dependency with `<scope>test</scope>`, you tell Maven that this library serves **test code**, not normal application code. That helps ensure:

- Main code cannot accidentally rely on JUnit/Mockito APIs during compilation.
- Test-only libraries do not automatically become runtime dependencies of the published artifact under standard Maven mechanisms.
- Tests have all the tools to verify main code, while default packaging omits test code and test libraries from the application JAR.
- Maintainers can see the boundary between **production code** and **test code** directly from the POM and directory layout.

**Core point:** scope does not mean Maven "never downloads" the dependency. Maven still downloads test libraries when compiling or running tests; it **only restricts classpaths and dependency propagation** according to lifecycle phases and artifact consumption.

```text
pom.xml
  |
  +-- commons-lang3    [compile, default]
  +-- junit-jupiter    [test]
  +-- assertj-core     [test]
  |
  +--------------------+-----------------------+
  |                    |                       |
  v                    v                       v
main compile         test compile           test execution
  |                    |                       |
src/main/java      src/test/java         JUnit/Surefire
  |                    |                       |
commons-lang3     main classes + test   main + test classes
                  dependencies           + test dependencies
  |
  v
package jar (default)
  -> main classes/resources
  -> does not bundle JUnit, AssertJ, or test classes
```

This diagram is a conceptual model of Maven with standard `jar` packaging, not an internal diagram for every plugin. Plugins such as Shade/Assembly or specialized test-JAR configurations can alter outputs; inspect the actual configuration.

## 2. Which classpaths does Maven have?

**Classpath** is the set of directories and JARs visible to the compiler or JVM during a specific operation. Maven manages these sets instead of making you assemble them by hand.

| Context | Typically contains | Used when |
| --- | --- | --- |
| Main compile classpath | Code/libraries needed to compile main code, including applicable `compile` and `provided` scopes | `mvn compile` |
| Main runtime classpath | Main code and libraries in `compile` and `runtime` scopes | Running the application via a dependency-aware tool |
| Test compile classpath | Main code, test code, and dependencies for compiling tests, including `test` | `mvn test-compile` |
| Test runtime classpath | Compiled main classes, test code, and dependencies needed to run tests, including `test` | `mvn test` when test plugins are configured |
| Plugin classpath | Maven plugins and each plugin's own dependencies | When Maven runs compiler, Surefire, Failsafe, etc. |

For quick recall:

- `src/main/java` → production code, compiled into `target/classes`.
- `src/test/java` → test code, compiled into `target/test-classes`.
- `src/main/resources` → resources used by the application, usually copied into `target/classes`.
- `src/test/resources` → resources solely for tests, usually copied into `target/test-classes`.
- `target/*.jar` built by the Jar Plugin by default contains **main classes/resources**, not the contents of `target/test-classes`.

**Do not confuse "the test classpath sees main code" with "main code sees test code."** Tests need to use production classes to verify them, whereas production code should never import APIs located only in the test directory.

## 3. Declaring `test` scope in pom.xml

A test-only dependency:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

This XML snippet must reside inside `<project><dependencies>...</dependencies></project>` of a POM or another valid dependency section depending on intent. Meaning of each element:

- `groupId`: artifact publisher group.
- `artifactId`: artifact name.
- `version`: specific version, which may be managed in `dependencyManagement` instead of being written here.
- `scope`: here `test`, restricting the artifact to compiling/running test code and governing dependency propagation.

If `scope` is omitted, the default is `compile`, **not `test`**. Leaving JUnit in `compile` typically burdens consumers of your library with unnecessary dependencies.

A project can have multiple test dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.assertj</groupId>
        <artifactId>assertj-core</artifactId>
        <version>3.26.3</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

In the listing above, Commons Lang defaults to `compile` because main code needs it. JUnit provides the test API/engine and AssertJ provides fluent assertions, so both are needed only for tests.

### Scope comparison table

| Scope | Main compile | Normal main runtime | Test compile/runtime | Typical purpose |
| --- | --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Yes | APIs directly imported by production code |
| `provided` | Yes | Not placed on Maven's default runtime dependency classpath | Yes | APIs supplied by container/host |
| `runtime` | Not directly | Yes | Yes | Implementations/drivers needed only when running |
| `test` | No | No | Yes | JUnit, AssertJ, Mockito, test fixtures |
| `system` | Close to `provided`, via local file | Not managed by Maven for distribution | Depends on classpath | Not recommended |
| `import` | Not a regular classpath scope | No | No | Imports a `pom`-type BOM inside `dependencyManagement` |

The table reflects Maven's standard dependency handling, without claiming every custom packager/plugin builds identical classpaths. In particular, a servlet container runtime can supply `provided` libraries, whereas `scope=test` is never a way to configure container APIs for a production application.

## 4. Runnable example: Java 17, Commons Lang, JUnit Jupiter, and AssertJ

To observe the boundary, let's build a small Java app where **main code imports only the `compile` library**, while **test code imports JUnit and AssertJ**.

Structure:

```text
test-scope-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/example/
    │       ├── NameFormatter.java
    │       └── App.java
    └── test/
        └── java/dev/example/
            └── NameFormatterTest.java
```

### 4.1. Complete POM

Create `pom.xml` in `test-scope-demo`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>test-scope-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- Main code uses Commons Lang -->
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>

        <!-- Only test code needs JUnit -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>

        <!-- Only test code needs AssertJ -->
        <dependency>
            <groupId>org.assertj</groupId>
            <artifactId>assertj-core</artifactId>
            <version>3.26.3</version>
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

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Here `dependencies` (libraries the project needs) **differ from** `build/plugins` (Maven tools used to compile, test, and run the example). The Surefire Plugin is the test runner; it does not replace declaring JUnit Jupiter in `dependencies`. Maven and plugins resolve separate dependencies for plugins, and those artifacts do not automatically appear on the application classpath.

### 4.2. Main code does not import testing frameworks

Create `src/main/java/dev/example/NameFormatter.java`:

```java
package dev.example;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class NameFormatter {
    private NameFormatter() {
    }

    public static String displayName(String input) {
        if (StringUtils.isBlank(input)) {
            return "Khách";
        }
        String normalized = input.strip().toLowerCase(Locale.ROOT);
        return StringUtils.capitalize(normalized);
    }
}
```

Create `src/main/java/dev/example/App.java`:

```java
package dev.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(
                "Xin chào, " + NameFormatter.displayName("  mAVeN  ") + "!");
    }
}
```

Main code uses only Java 17 APIs and `org.apache.commons.lang3.StringUtils` from Commons Lang. Neither `org.junit.jupiter.api.*` nor `org.assertj.core.api.*` is imported in main classes. This keeps application logic decoupled from test tooling.

### 4.3. Test code uses test dependencies

Create `src/test/java/dev/example/NameFormatterTest.java`:

```java
package dev.example;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class NameFormatterTest {
    @Test
    void normalizesDisplayName() {
        assertThat(NameFormatter.displayName("  mAVeN  "))
                .isEqualTo("Maven");
    }

    @Test
    void usesFallbackForBlankInput() {
        assertThat(NameFormatter.displayName("   "))
                .isEqualTo("Khách");
    }

    @Test
    void usesFallbackForNullInput() {
        assertThat(NameFormatter.displayName(null))
                .isEqualTo("Khách");
    }
}
```

In this file, `@Test` comes from JUnit Jupiter and `assertThat` comes from AssertJ. Both have `scope=test`, so Maven lets test code use them during `test-compile` without making main code depend on them.

The three tests are self-contained, making no network calls or external resource accesses. They test name normalization, blank-string handling, and `null` handling. `StringUtils.isBlank(null)` returns `true`, so the example does not cause a `NullPointerException` on `null`.

### 4.4. Build, test, and run the program

Prerequisites: Maven 3.9.x or compatible, JDK 17+, terminal in `test-scope-demo`.

```bash
mvn -version
mvn clean verify
mvn -q -Dexec.mainClass=dev.example.App exec:java
```

- `mvn -version` shows the actual Maven/JDK in use.
- `mvn clean verify` runs main compilation, testing, the three JUnit tests, JAR packaging, and configured verification steps.
- `exec:java` runs `App.main` with the runtime classpath resolved by Maven, which includes Commons Lang; `scope=test` libraries are generally absent from this default runtime classpath.

**The exact stdout printed by the Java program is:**

```text
Xin chào, Maven!
```

On a successful run, Surefire reports **3 tests** passing (log formatting varies by version). You can verify:

```text
target/classes/dev/example/NameFormatter.class
target/classes/dev/example/App.class
target/test-classes/dev/example/NameFormatterTest.class
target/surefire-reports/
target/test-scope-demo-1.0.0-SNAPSHOT.jar
```

On first use of these dependencies/plugins, Maven must download the corresponding artifacts into the local repository; that requires valid connectivity/repository configuration. `mvn -q` may still print environment warnings; the stdout line in the example is solely what `App` produces.

**Why not run `java -cp target/classes dev.example.App` right away?** Because when invoking the JVM directly, a `target/classes` classpath lacks external Commons Lang. A `NoClassDefFoundError` can occur due to missing `StringUtils`. `exec:java` illustrates Maven placing the right runtime dependencies on the classpath; failing with a manually incomplete classpath does not mean Maven's scoping is wrong.

## 5. Observing the separation across phases

Compare the following commands:

```bash
mvn clean compile
mvn test-compile
mvn test
mvn package
```

### When running only `compile`

Maven compiles classes in `src/main/java` into `target/classes`. Main code imports must resolve against Java APIs and dependencies on the **main compile classpath**. JUnit/AssertJ at `test` scope do not help main code compile.

To see the boundary, **here is an intentionally invalid snippet** if placed inside `src/main/java`:

```java
// INVALID example when JUnit is only declared in test scope:
import org.junit.jupiter.api.Test;

public class WrongMainClass {
    @Test
    void shouldNotLiveInMainSource() {
    }
}
```

This is not a standalone program to run; the code is commented as a counterexample. Even with proper package/path, the Java compiler will fail to find `org.junit.jupiter.api.Test` during main compilation because JUnit is not on the compile classpath. Move the test into `src/test/java` rather than promoting JUnit to `compile` scope just to silence the error.

### When running `test-compile`

Maven compiles `src/test/java` into `target/test-classes`. At this stage it needs main classes, `commons-lang3`, JUnit, and AssertJ. Test classes compile cleanly because the test classpath includes `test` scope.

### When running `test`

Maven passes through the prior steps, then the Surefire Plugin discovers matching tests and executes them. The test runtime classpath normally includes `target/test-classes`, `target/classes`, and project dependencies needed for testing. Relevant JUnit providers/engines are resolved appropriately by Surefire/JUnit Platform.

### When running `package`

The Jar Plugin packages **main code** classes and resources into a regular JAR. `NameFormatterTest.class` or JUnit/AssertJ JARs are not packed inside the main JAR under the sample configuration. The `package` command **still runs tests before packaging** in the default lifecycle unless configured to skip or modify phases.

## 6. Inspecting JAR contents and the dependency tree

Do not just look at the POM and assume scopes are right; inspect both the dependency graph and the produced artifact.

```bash
mvn dependency:tree
jar tf target/test-scope-demo-1.0.0-SNAPSHOT.jar
```

In `dependency:tree`, you will see direct dependencies with their scopes, typically looking like:

```text
dev.example:test-scope-demo:jar:1.0.0-SNAPSHOT
+- org.apache.commons:commons-lang3:jar:3.17.0:compile
+- org.junit.jupiter:junit-jupiter:jar:5.11.4:test
\\- org.assertj:assertj-core:jar:3.26.3:test
```

**This is an illustrative condensed view of the tree**, not the complete log: JUnit Jupiter and AssertJ pull transitive dependencies that Maven prints per actual metadata. Branch characters and display order may also differ.

When reading the JAR with `jar tf` (included with the JDK), you should find:

```text
dev/example/App.class
dev/example/NameFormatter.class
META-INF/MANIFEST.MF
```

Usually there are also `META-INF/maven/...` or other metadata depending on plugins. With the exercise POM, you **should not find** `dev/example/NameFormatterTest.class`, `org/junit/jupiter/api/Test.class`, or `org/assertj/core/api/Assertions.class` inside the main JAR.

This illustrates two separate facts:

1. **Test sources** are excluded from the main JAR by default layout/packaging.
2. **Dependency JARs** are not automatically embedded into the main JAR by the Jar Plugin. Even `compile`-scoped Commons Lang remains outside the JAR; the running program needs an appropriate classpath or a specialized packaging plugin.

Therefore, "not seeing JUnit in the JAR" **is not by itself proof** that JUnit has `test` scope: in a regular Maven JAR, `compile`-scoped Commons Lang is not embedded either. Combine checking scopes in the dependency tree with inspecting the actual classpath.

## 7. Transitive dependencies of test libraries

When declaring:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

Maven may need additional transitive artifacts, such as JUnit Jupiter API/Engine or related JUnit Platform pieces, depending on that version's POM metadata. Likewise, AssertJ may pull supporting technical dependencies beneath it.

**Rule:** dependencies serving a test library can appear on the **test classpath** of the project running tests, without automatically becoming required dependencies for consumers of the production artifact.

If another project declares your JAR with `compile` scope, it normally **does not receive JUnit/AssertJ from dependencies marked `scope=test` in your POM**. This is a major difference between `test` and `compile` in dependency transitivity.

```text
Consumer project
  |
  +-- test-scope-demo (compile)
        |
        +-- commons-lang3 (compile; can propagate)
        +-- junit-jupiter (test; does not propagate via compile path)
        +-- assertj-core  (test; does not propagate via compile path)
```

Do not claim an artifact cannot appear in a consumer merely because this branch has `test` scope: the consumer might declare the same library directly or receive it through **another branch**. When in doubt, run `mvn dependency:tree` in the consumer project itself.

### `optional` does not replace `test` scope

`<optional>true</optional>` is normally used to tell **consumers** not to pull a transitive dependency automatically; the declaring library itself can still use that dependency in main code. By contrast, `scope=test` specifies that the dependency is needed for the **test stage**. The two concepts address different needs and `optional` should not be used in place of `test`.

## 8. JUnit, AssertJ, Mockito: separating responsibilities

Testing-related libraries play distinct roles:

| Tool | Role | Commonly used scope |
| --- | --- | --- |
| JUnit Jupiter API/Engine | Declare and execute tests on the JUnit Platform | `test` |
| AssertJ | Readable assertions (`assertThat`) | `test` |
| Mockito | Create mocks/stubs and verify interactions | `test` |
| Testcontainers | Provision temporary integration environments (e.g., database containers) | `test` |
| Maven Surefire Plugin | Run unit tests in the `test` phase | Declared under `build/plugins` |
| Maven Failsafe Plugin | Run integration tests in configured goals/phases | Declared under `build/plugins` |

**Do not confuse Maven plugins with test dependencies.** JUnit is a dependency that test code imports; Surefire is a Maven plugin orchestrating test execution. Having Surefire alone without a matching JUnit engine/provider does not guarantee JUnit Jupiter tests are discovered and run.

Similarly, adding Mockito to `<dependencies>` with `scope=test` **does not write tests by itself**; you must have test code using Mockito APIs and an appropriate test runner.

Unit test tools normally do not belong in runtime artifacts. Exceptions can exist in a product built specifically to provide test tooling to others; in such cases artifact architecture and scope must be intentionally designed, not guessed from general rules.

## 9. Surefire and Failsafe: two test kinds, same classpath principle

**Maven Surefire Plugin** normally executes unit tests in the `test` phase. **Maven Failsafe Plugin** is normally configured to execute integration tests in the `integration-test` phase and verify results in `verify`.

Common commands:

```bash
mvn test
mvn verify
```

In the example POM above, Surefire is declared, whereas Failsafe **is not**. Thus merely calling `mvn verify` **does not automatically run a Failsafe integration test suite**. To run integration tests with Failsafe, you need to add the plugin/executions and prepare any required resources.

Example **Failsafe plugin configuration snippet**, placed inside `<build><plugins>` of a POM (not a standalone POM file):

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

When properly configured, Maven binds Failsafe goals to the corresponding phases. Tests named `*IT.java` or `*ITCase.java` are typically discovered by Failsafe by convention, while Surefire typically matches `*Test.java`, `Test*.java`, or `*Tests.java`.

**`test` scope on dependencies remains useful for integration tests**, because integration test code is not an application runtime dependency either. However, using the test classpath does not mean every integration test can run with just a unit-test JVM: databases, containers, services, or system configurations may need proper lifecycle setup and teardown.

### Why does Failsafe have a `verify` goal?

Failsafe is designed not to abort a critical teardown sequence by failing too early at the `integration-test` step; the `verify` goal evaluates integration test results after those steps finish. That is why you should invoke `mvn verify` rather than treating an isolated `integration-test` goal run as verifying overall build quality.

## 10. What does "skipping tests" actually change?

Teams often need to distinguish **not running tests**, **not compiling tests**, and **not resolving test dependencies**. They are not a single option.

| Option | Common effect | What not to infer |
| --- | --- | --- |
| `mvn -DskipTests package` | Tells Surefire to skip test **execution**; normally still compiles test code | Does not mean test sources and test dependencies are skipped |
| `mvn -Dmaven.test.skip=true package` | Skips both compiling and running tests in compatible Compiler/Surefire/Failsafe setups | Does not guarantee the artifact has been quality-verified |
| `mvn -Dtest=NameFormatterTest test` | Runs tests matching the name/pattern via Surefire | Does not automatically select Failsafe integration tests |
| `mvn -DskipITs verify` | Skips integration tests when Failsafe is configured accordingly | Not equivalent to skipping all unit tests |

Example commands to observe the behavior:

```bash
mvn clean test
mvn -DskipTests clean package
mvn -Dmaven.test.skip=true clean package
mvn -Dtest=NameFormatterTest test
```

In main CI pipelines, do not default to skipping tests just to produce `BUILD SUCCESS`. A build that did not run tests does not prove tests pass.

**Note:** Maven plugins handle properties individually. The skip options above describe behavior of the standard Maven Compiler/Surefire/Failsafe plugins in common setups, not necessarily every custom testing plugin.

## 11. Separating test resources and test data

Beyond JARs, Maven also separates resources:

```text
src/main/resources/config.properties
    -> target/classes/config.properties

src/test/resources/fixture.json
    -> target/test-classes/fixture.json
```

Fixture data should live in `src/test/resources` so tests can find it, e.g. via `NameFormatterTest.class.getResourceAsStream("/fixture.json")`. Main code in `src/main/java` should not rely on fixtures that exist only on the test classpath.

When the Jar Plugin packages the main JAR by default, resources in `target/test-classes` **are not placed inside the JAR**. Do not store real passwords/tokens in test fixtures; even when excluded from runtime artifacts, they could still be committed to the repository or printed in CI logs.

### Sharing test fixtures across modules

If multiple modules need the same test data or test helpers, consider:

1. A **`test-support` module** publishing a regular JAR artifact declared by other modules with `<scope>test</scope>`.
2. Using `test-jar` configured in plugins and build workflows to attach/publish with the appropriate classifier/type; use only when necessary and when you understand its distribution/dependency limitations.

Do not assume files in module A's `src/test/java` automatically appear in module B. To share them, there must be an explicit artifact or test-source sharing mechanism.

## 12. `dependencyManagement` and BOMs do not add test libraries automatically

In multi-module projects, centralize test framework versions so different modules do not end up using different JUnit versions.

Example **snippet in a parent POM**:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.11.4</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

In a child module, once the effective POM imports the BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The BOM supplies the version of the matching JUnit artifact, yet **does not automatically add `junit-jupiter`** to the module just by importing the BOM. The module must still declare the dependencies it actually needs. `import` here is a special scope applicable only inside `dependencyManagement` for `pom`-type artifacts, not an alternative to `test`.

If a module places `junit-jupiter` only in `dependencyManagement` without declaring it in `dependencies`, tests importing JUnit will fail to compile because the library was never added to the classpath. This is a common mistake when migrating a project to a parent POM or BOM.

## 13. Inspecting classpaths and verifying separation

Combine multiple pieces of evidence instead of inspecting only a single JAR file.

### 13.1. Viewing the effective POM and scopes

```bash
mvn help:effective-pom
mvn dependency:tree
```

`help:effective-pom` shows the model after inheritance/profiles/dependencyManagement. `dependency:tree` shows the actual graph with scopes and transitive dependencies. Both commands are useful when a library appears in tests yet is missing at runtime, or when JUnit accidentally gets `compile` scope.

### 13.2. Running individual phases and comparing

```bash
mvn clean compile
mvn test-compile
mvn test
```

After `compile`, main classes appear in `target/classes`. After `test-compile`, test classes appear in `target/test-classes`. When running `test`, Surefire supplies test code and eligible libraries to the test execution environment.

Do not treat `mvn test` passing as proof that all runtime dependencies of the application were packed into the JAR, because Maven normally supplies those JARs via a separate classpath. Verify the actual application distribution mode.

### 13.3. If you want to inspect the runtime classpath

Use the Maven Dependency Plugin or a properly configured application-running goal, rather than concatenating all JARs in the local repository onto the classpath. From the exercise:

```bash
mvn -q -Dexec.mainClass=dev.example.App exec:java
```

The Exec Maven Plugin defaults to using the runtime classpath and runs with Commons Lang. This command does not require putting AssertJ or JUnit into runtime; if the plugin configuration is changed to use the test classpath, the effective scope coverage changes.

If you attempt to run a test class directly with `java -cp target/test-classes ...`, you will also miss the test framework and main classes on the classpath; that is not how Maven Surefire is meant to be used.

## 14. Common mistakes and fixes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `package org.junit.jupiter.api does not exist` in `src/main/java` | JUnit imported in main code while scope is `test` | Move test logic to `src/test/java`; do not widen scope just to hide the error |
| `package org.assertj.core.api does not exist` when compiling tests | AssertJ undeclared or placed in wrong scope/POM | Check dependency, repository, and `mvn test-compile` |
| Tests do not run despite test classes existing | Surefire/engine or test naming convention mismatch | Check filename, test engine, plugin version, and reports |
| `mvn test` passes yet `java -cp target/classes ...` fails | Running JVM without runtime dependency JARs | Run with proper runtime classpath, e.g., `exec:java` |
| Test framework leaks into consumer dependencies | JUnit declared with `compile` scope, or pulled via another branch | Switch back to `test` if test-only; inspect consumer's dependency tree |
| `mvn -DskipTests package` still compiles tests | `skipTests` normally skips only test execution | Understand difference from `maven.test.skip`; do not use as proof tests pass |
| BOM has JUnit yet tests fail to compile | `dependencyManagement` does not add dependencies automatically | Add `junit-jupiter` to `dependencies` with `scope=test` |
| Failsafe does not run ITs on `verify` | Failsafe executions unconfigured or test names do not match | Add plugin/executions to POM and use proper test naming |
| Test data appears inside production artifact | Resources or packaging plugin misconfigured | Put fixtures in `src/test/resources`, inspect with `jar tf` |
| Tests pass in IDE yet fail in CI | IDE adds extra JARs, different JDK/test engine than Maven, or missing dependency | Prefer clean CLI builds, pin versions, inspect effective POM |
| Consumer cannot see another module's test helpers | `src/test/java` is not automatically published | Create a `test-support` module or an appropriate test JAR |
| Dependency tree contains JUnit even though this POM omits it | Another branch pulls JUnit under some scope | Inspect graph with `dependency:tree` instead of guessing |

When an error occurs, pinpoint whether it belongs to **main code**, **test code**, **test plugin**, **repository**, or **runtime classpath**, and fix the right layer. Do not fix it by switching all libraries to `compile`; doing so defeats scope isolation.

## 15. Design and review workflow for test dependencies

A short checklist before merging POM changes:

1. **Classify the library**: does code in `src/main/java` import it? If yes, evaluate `compile`/`provided`/`runtime` based on real needs; if only `src/test/java` uses it, prefer `test`.
2. **Pin versions intentionally**: set directly in the POM or manage via `dependencyManagement`/BOM. Do not rely on arbitrary local versions.
3. **Pin key plugins**: Maven Compiler/Surefire/Failsafe as needed; verify JUnit Platform engine and test naming.
4. **Test from a clean build**: `mvn clean verify`; verify the test count is right and not skipped via skip settings.
5. **Inspect the dependency tree**: detect transitive dependencies, version conflicts, and libraries that do not belong at runtime.
6. **Inspect the packaged artifact**: `jar tf ...`; avoid shipping test fixtures or test classes inside the main JAR.
7. **Test how the app actually runs**: Maven exec/plugin, container, or production classpath, to ensure runtime libraries are complete.
8. **Track security and licensing**: test tools rarely ship at runtime, yet are still third-party software affecting CI, supply chain, and reproducibility.

When publishing a shared library, inspect the published POM: consumers should not be forced to pull JUnit/AssertJ into production just because you used them for testing.

## 16. Practice exercises and check questions

1. Using the example POM, list the scopes of Commons Lang, JUnit Jupiter, and AssertJ. Explain why the two test dependencies do not appear in main code.
2. Run `mvn clean verify`. Verify exactly 3 tests ran; locate `target/test-classes` and `target/surefire-reports`.
3. Use `mvn dependency:tree` to inspect transitive test dependencies. Why are they present in the test environment yet not automatically propagated to consumers of the production artifact?
4. Run `jar tf target/test-scope-demo-1.0.0-SNAPSHOT.jar`: are `NameFormatterTest.class`, JUnit API, or AssertJ API present? Why does that alone not prove Commons Lang's scope?
5. On a test branch, intentionally import `org.junit.jupiter.api.Test` in `src/main/java`. Predict the error and explain why you should not fix it by removing `<scope>test</scope>`.
6. Run `mvn -DskipTests clean package` and observe test execution and `test-compile`. Distinguish build success from passing tests.
7. In a parent POM, add the JUnit BOM to `dependencyManagement`, then declare `junit-jupiter` with `test` scope in a module. Why doesn't the BOM create the dependency automatically if the module omits the declaration?
8. If writing an integration test using a JDBC driver and Testcontainers, classify the dependencies needed at main runtime, test runtime, and Failsafe; note that you do not need a live database environment to explain the classification.
9. One module has test helpers that three other modules need to share. Propose a `test-support` architecture rather than assuming modules can directly see each other's `src/test/java` directories.
10. Write short answers to two questions: "Does `test` scope mean the library is never downloaded?" and "Does `mvn package` always skip running tests?" Both answers are **no**.

## 17. Summary and references

**Summary:** `scope=test` states that a dependency is for compiling and executing tests, not a regular runtime dependency of the application. That scope protects the boundary between `src/main` and `src/test`, prevents propagating JUnit/AssertJ to consumers, and keeps the dependency graph manageable. However, classpaths, test runners, and packaging are three distinct layers: verify with `mvn clean verify`, `mvn dependency:tree`, and `jar tf`, rather than judging by dependency name alone.

Official documentation:

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-standard-directory-layout.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html)
- [Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
