# Maven Learning Roadmap: From a Single Project to a Multi-Module System

## 1. Goals and the Big Picture

This guide provides a hands-on learning path from start to finish: creating a small Java project with Apache Maven, understanding how Maven compiles, tests, and packages, and then splitting the project into modules with explicit dependency relationships. The examples use **JDK 17 or higher, Maven 3.9.x, plain Java, and JUnit 5** to keep the focus on Maven fundamentals; no Spring Boot or application server is required.

By the end of this roadmap, you should be able to answer: what `pom.xml` describes; how `mvn test` differs from `mvn package`; how dependencies differ from plugins; why a multi-module project needs `<modules>`, `<parent>`, and `<dependency>`; and how to build only the required module while still building its required dependencies.

A **Maven module** here is a subproject with its own `pom.xml`. It is not synonymous with the Java Platform Module System (`module-info.java`), nor is it automatically an independently deployable service/microservice.

## 2. Learning in Stages with Verifiable Outputs

| Stage | Learn and practice | Signs you have mastered it |
| --- | --- | --- |
| 0. Setup | Install JDK, Maven; read `src/main` and `src/test` layout | `java -version` and `mvn -v` show Maven running with the right JDK |
| 1. Single project | Create `pom.xml`, a `main` class, build a JAR | `mvn package` succeeds; the program runs |
| 2. Build lifecycle | Practice `compile`, `test`, `package`, `verify`, `install` | Can explain which tasks run first and what `target/` contains |
| 3. Libraries & testing | Declare JUnit dependency, write tests, pin plugins | A valid test passes, a failing test makes the build fail |
| 4. Mastering the POM | Understand coordinates, scopes, properties, plugins, effective POM | Know how to diagnose missing dependencies or wrong versions |
| 5. Split into two modules | Move shared logic to `core`, keep entry point in `app` | Reactor builds `core` before `app`; app still prints the same output |
| 6. Managing the whole build | Parent/aggregator, `dependencyManagement`, `-pl`/`-am` flags | Building from root or targeting `app` alone both succeed |
| 7. Controlled scaling | Split further modules when clear boundaries exist; check CI and dependency graph | No circular dependencies; reproducible builds |

Complete the deliverable for each stage before moving to the next. Do not split into many modules before you can understand and test a single JAR cleanly.

## 3. Stages 0–1: Setting Up a Single Java Project

### 3.1. Verify the Environment

Open a terminal and run:

~~~bash
java -version
javac -version
mvn -v
~~~

`mvn -v` must report the Java version and Java home matching the JDK you intend to use. This command is more reliable than checking `java -version` alone, because Maven may launch with a different JDK via `JAVA_HOME`. When starting out, pick one consistent JDK 17+.

Create the directory structure:

~~~text
maven-journey/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── vn/
                └── example/
                    └── app/
                        └── Main.java
~~~

This is Maven's default layout: production code in `src/main/java`, test code later in `src/test/java`, resources in `src/main/resources` and `src/test/resources`.

### 3.2. Minimal POM with Explicit Plugin Versions

Contents of `maven-journey/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
        </plugins>
    </build>
</project>
~~~

Meaning of the key parts:

- `groupId:artifactId:version` are the coordinates identifying an artifact, e.g., `vn.example:app:1.0.0`. `groupId` typically indicates the organization; `artifactId` names the product; `version` is the product version.
- `packaging=jar` tells Maven how to package and binds default plugins to the build lifecycle.
- `maven.compiler.release=17` tells the compiler to emit bytecode and permit only Java 17 or earlier APIs when running on a compatible JDK; this does not automatically install JDK 17.
- `project.build.sourceEncoding` standardizes UTF-8 source compilation.
- `maven-compiler-plugin` compiles Java, while `maven-surefire-plugin` runs unit tests. Pinning versions avoids behavior changes across defaults of different Maven releases. The example versions are specific releases, not claims that they are always the latest.

### 3.3. Create the Application Entry Point

Contents of `src/main/java/vn/example/app/Main.java`:

~~~java
package vn.example.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Order A001: 250000 VND");
    }
}
~~~

From the `maven-journey` directory, run:

~~~bash
mvn clean package
java -cp target/app-1.0.0.jar vn.example.app.Main
~~~

Output of the Java program after Maven builds successfully:

~~~text
Order A001: 250000 VND
~~~

Maven creates `target/classes` containing `.class` files and `target/app-1.0.0.jar` containing the packaged code. `java -cp ... Main` works because the example has no external runtime libraries. A standard Maven JAR does not automatically include `Main-Class` in its manifest and does not automatically bundle dependencies; therefore, **`java -jar` will not always work**.

## 4. Stage 2: Understand the Maven Lifecycle Before Adding Complexity

Maven has **lifecycles**, each composed of **phases**. When requesting a phase, Maven runs preceding phases in the same lifecycle and invokes the **plugin goals** bound to them.

| Command | Practical meaning |
| --- | --- |
| `mvn validate` | Checks project configuration at the validate phase |
| `mvn compile` | Compiles application code into `target/classes` |
| `mvn test` | Compiles tests and runs unit tests in the default lifecycle |
| `mvn package` | Runs through test and packages the artifact per `packaging` |
| `mvn verify` | Runs through package and runs checks bound up to verify |
| `mvn install` | Runs preceding phases, then installs the artifact into the local Maven repository |
| `mvn clean` | Runs the `clean` lifecycle to remove build products, normally `target/` |
| `mvn clean verify` | Combines the clean lifecycle with building/checking up to verify |

Note: `install` puts the artifact into the **local** repository (normally `~/.m2/repository`); it does not publish to Maven Central or an enterprise repository. Publishing to a remote repository is a separate step, typically involving the `deploy` phase and repository configuration.

A **dependency** is a library or artifact the project needs to compile, test, or run. A **plugin** executes build work such as compilation, testing, and packaging. Do not confuse `<dependencies>` with `<build><plugins>`.

Try observing the difference: run `mvn clean compile` and inspect `target/classes`; then run `mvn package` to see the JAR file appear. If a test fails during the `test` phase, `package` will normally not complete.

## 5. Stages 3–4: Dependencies, Tests, and Reading the POM

Maven typically fetches dependencies from configured repositories, caches them in the local repository, and places them on the classpath based on `scope`. Basic scopes:

| Scope | Effect to remember |
| --- | --- |
| `compile` (default) | Used for compilation, testing, and runtime; can propagate to dependent projects |
| `provided` | Needed for compiling/testing, but expected to be provided by the runtime environment; not a standard runtime dependency |
| `runtime` | Not needed when compiling application code, but required at runtime and testing |
| `test` | Only for compiling/running tests; not a runtime dependency of the main artifact |

For example, once you understand the single project, add JUnit 5 to the POM inside `<project>`, at the same level as `<build>`:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

You can extract a small calculation into a pure method, place tests under `src/test/java`, and run `mvn test`. A test must be able to **genuinely fail** when results are wrong; a green build that skips or fails to discover tests provides little value.

When encountering dependency issues, check `groupId`, `artifactId`, `version`, `scope`, and transitive dependencies. Common inspection tools:

~~~bash
mvn help:effective-pom
mvn dependency:tree
~~~

`help:effective-pom` displays the POM after applying inheritance, defaults, and active profiles; `dependency:tree` shows the dependency tree resolved by Maven. On the first run, Maven may download plugins and libraries over the network. In important projects, choose dependency/plugin versions deliberately and use Maven Wrapper if the team wants a unified Maven version.

## 6. Stage 5: When Should You Split into Multiple Modules?

Suppose the application later needs to compute order totals across multiple entry points (CLI, API, batch). We split:

- `core`: pure Java pricing rules, tested independently, with no dependency on application entry points.
- `app`: the `main` class calling `core` and deciding how to display output.
- `shop-parent`: root POM orchestrating the build and centralizing configuration.

This boundary is worth splitting because pricing logic has a distinct responsibility and can be reused. Simply having multiple Java packages **does not require** creating multiple Maven modules.

Starting from the initial single project, move `Main.java` into `app/src/main/java/vn/example/app/`, update it to call the calculation in `core`, turn the root `pom.xml` into a parent POM, and create two child POMs. Resulting layout:

~~~text
maven-journey/
├── pom.xml                            # shop-parent, packaging pom
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/vn/example/core/PriceCalculator.java
│       └── test/java/vn/example/core/PriceCalculatorTest.java
└── app/
    ├── pom.xml
    └── src/main/java/vn/example/app/Main.java
~~~

The three relationships below are **distinct** and must be kept separate in your mind:

| Relationship | Where declared | What happens |
| --- | --- | --- |
| **Aggregation** | `<modules>` in root POM | Groups projects into one reactor build; does not automatically put another module's code onto the classpath |
| **Inheritance** | `<parent>` in child POM | Inherits allowed project info/configuration from the parent POM |
| **Dependency** | `<dependencies>` in the consuming POM | Declares requiring another artifact on the classpath, from which the reactor determines build order |

A single POM can be both a **parent** and an **aggregator**, as in the example below; in practice, the two roles can also live in separate POMs.

### 6.1. Root POM: `maven-journey/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>shop-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.version}</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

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
~~~

`packaging=pom` fits a parent/aggregator: the root POM itself is not an application JAR library. The two `<module>` entries are **relative paths to directories containing child POMs**, not artifact coordinates. The Maven reactor reads them and determines build order from actual dependency relationships.

`dependencyManagement` **manages versions/rules when dependencies are declared**, rather than automatically adding JUnit to all modules. `<build><plugins>` in the parent POM here is inherited by child POMs; this differs from `pluginManagement`, which manages plugin versions/configurations without automatically enabling every plugin. Plugins already bound to the default lifecycle can still pick up managed configuration.

### 6.2. Library POM: `core/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example</groupId>
        <artifactId>shop-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Because `core`'s POM sits one directory level below, Maven looks for the parent POM at `../pom.xml` by default via `parent.relativePath`. `groupId` and `version` are inherited, so they do not need to be repeated in `core`. The JUnit version is also populated from `dependencyManagement` in the parent, yet **only `core` uses JUnit because `core` itself declared that dependency**.

Contents of `core/src/main/java/vn/example/core/PriceCalculator.java`:

~~~java
package vn.example.core;

public final class PriceCalculator {
    private PriceCalculator() {
    }

    public static long total(long unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException("Inputs must be non-negative");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }
}
~~~

`Math.multiplyExact` throws `ArithmeticException` if multiplication overflows `long`; this example prevents negative inputs, though it is not yet a full currency model. For real monetary calculations, explicitly define the smallest unit, rounding, taxes/discounts, and quantity bounds.

Contents of `core/src/test/java/vn/example/core/PriceCalculatorTest.java`:

~~~java
package vn.example.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PriceCalculatorTest {
    @Test
    void calculatesTotal() {
        assertEquals(250_000L, PriceCalculator.total(125_000L, 2));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> PriceCalculator.total(100L, -1));
    }
}
~~~

The two tests check one valid output and one invalid input case. The tests use JUnit 5 and are run by Surefire during the `test` phase; if you change an expected value to an incorrect one, the build must fail.

### 6.3. Application POM: `app/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example</groupId>
        <artifactId>shop-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
~~~

The `app → core` relationship arises from `<dependency>`, not merely because both directories appear in `<modules>`. `${project.version}` here equals `1.0.0` because `app` inherits its version from the parent POM; this is a simple way to keep the example on the same reactor version.

Contents of `app/src/main/java/vn/example/app/Main.java`:

~~~java
package vn.example.app;

import vn.example.core.PriceCalculator;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        long amount = PriceCalculator.total(125_000L, 2);
        System.out.println("Order A001: " + amount + " VND");
    }
}
~~~

Pay attention to the code direction: `Main` only knows `core`'s public API; `core` knows nothing about `Main` and has no reverse dependency on `app`.

### 6.4. Build, Test, and Run the Multi-Module Product

From the `maven-journey` root directory:

~~~bash
mvn clean verify
~~~

When successful, the reactor typically displays an order corresponding to `shop-parent`, `core`, `app` and a `SUCCESS` summary; the exact order is derived from inter-project relationships. Because `app` depends on `core`, the reactor must build `core` before `app`, even if you swap the two names in `<modules>`.

Check the artifacts:

~~~text
core/target/core-1.0.0.jar
app/target/app-1.0.0.jar
~~~

To run plain Java with **two separate JARs**, both must be placed on the classpath. On Windows PowerShell or CMD (separator is a semicolon):

~~~bash
java -cp "app/target/app-1.0.0.jar;core/target/core-1.0.0.jar" vn.example.app.Main
~~~

On Linux/macOS (separator is a colon):

~~~bash
java -cp "app/target/app-1.0.0.jar:core/target/core-1.0.0.jar" vn.example.app.Main
~~~

Expected output on both systems:

~~~text
Order A001: 250000 VND
~~~

These are **plain JARs**. If you need a self-contained JAR bundling all libraries or runnable via `java -jar`, you must configure the manifest and appropriate packaging (such as the Shade Plugin where suitable); Maven does not automatically create an executable/fat JAR just because `<modules>` are used.

## 7. Stage 6: Selecting the Right Slice of the Reactor to Build

At the root directory, Maven supports building a subset of the reactor:

~~~bash
mvn -pl :core test
mvn -pl :app -am package
mvn -pl :core -amd test
mvn -rf :app package
~~~

Reading each command:

- `-pl :core` (or `--projects :core`): selects artifactId `core`.
- `-pl :app -am` (or `--also-make`): selects `app` plus any projects in the reactor that `app` requires; commonly used for incremental builds.
- `-pl :core -amd` (or `--also-make-dependents`): selects `core` plus any projects in the reactor that depend on it; well suited for evaluating the impact of library changes.
- `-rf :app` (or `--resume-from`): resumes the reactor from `app` after a stopped build; **does not automatically rebuild all preceding dependencies**.

These flags affect **which projects are built in the reactor**; they do not modify dependency relationships. Try testing from a clean checkout: running `mvn -pl :app package` **without `-am`** may fail to find `core` if that artifact is not yet in a local/remote repository. Use `-am` or build the full reactor from root so Maven includes `core` in that reactor run.

How to inspect configuration and the dependency tree after splitting:

~~~bash
mvn -pl :app help:effective-pom
mvn -pl :app -am dependency:tree
~~~

`dependency:tree` lists dependency relationships; you should see `app` using `vn.example:core:1.0.0`. `effective-pom` lets you verify whether `app` received the Java/plugin versions from its parent and managed dependency versions. On CI, run at least one full-reactor build to ensure all modules integrate cleanly.

## 8. Stage 7: Scaling from Two Modules to a Maintainable System

Only split out additional modules when there is a **clear design reason**: distinct responsibilities, a sufficiently stable communication API, reuse needs, or different testing/release cadences. For example, you might evolve into `domain` (business rules), `persistence` (storage), `cli` (CLI entry point), `api` (HTTP entry point) if genuinely needed; do not pre-create every module just in anticipation of a large future project.

Principles worth keeping as the system grows:

1. **Unidirectional dependency flow.** Business core logic must not import entry points; never create a cycle `core → app → core`. The Maven reactor cannot resolve circular dependencies.
2. **Place shared configuration in the parent.** Centralize Java release, encoding, test/plugin versions; you can use `pluginManagement` to manage plugins that modules explicitly declare or invoke via lifecycle bindings. Avoid repeating versions arbitrarily in every module.
3. **Distinguish "managing" from "using."** `dependencyManagement` governs how versions are chosen; `dependencies` actually adds the dependency. If using a BOM, import its POM inside `dependencyManagement` with `type=pom` and `scope=import`, once you understand why the BOM is needed.
4. **Keep tests close to the code they own.** Unit tests for `core` belong in `core`; integration tests spanning multiple modules need appropriate isolated environments and configuration. Do not rely solely on Maven reporting `BUILD SUCCESS` without checking how many tests actually ran.
5. **Pin tools for reproducibility.** Lock plugin versions, supported JDK, and Maven version for CI/teams; use Maven Wrapper when appropriate. Consider checking `dependency:tree` periodically to spot conflicting transitive dependencies.
6. **Control granularity.** Each module adds POMs, dependencies, and build scope to maintain. Many modules help when real boundaries exist, not merely to create more directories.

## 9. Common Errors and How to Identify Root Causes

| Symptom | Check first |
| --- | --- |
| `invalid target release: 17` or Java release error | Which JDK `mvn -v` runs on; whether `JAVA_HOME` and `maven.compiler.release` are compatible |
| `package ... does not exist` when `app` imports `core` | Whether `core` is declared in `app/dependencies`, coordinates and Java package match, and the reactor is built with `-am` |
| `Could not find artifact vn.example:core` | Targeting `app` alone when `core` hasn't been built/installed; run from root with `-am` or build the whole reactor |
| Parent POM not found | Wrong `<parent>` coordinates/version; wrong `../pom.xml` location or `relativePath` |
| JUnit tests do not run | Test naming/path follows convention; `junit-jupiter` in `test` scope; Surefire version supports JUnit Platform |
| `NoClassDefFoundError` when running the app | Are dependencies on the runtime classpath? Standard JARs do not bundle dependencies |
| `no main manifest attribute` with `java -jar` | Manifest entry point not configured; review application packaging strategy |
| Unexpected dependency version | Use `help:effective-pom` and `dependency:tree` to inspect inheritance, dependency management, and transitive tree |
| Reactor reports cyclic reference | Modules have circular dependencies; fix dependency direction—cannot be fixed merely by reordering `<modules>` |

To diagnose, read the **first meaningful error message** and which module just failed in `Reactor Summary`. Do not fix dependency errors by randomly dropping JARs into folders, and do not skip all tests just to get a green build.

## 10. End-of-Roadmap Exercises and Self-Check Criteria

**Exercise A — keep a single project working:** From the initial layout, write the POM and `Main` class yourself, run `mvn clean package`, then `java -cp ... Main`. Explain what coordinates the artifact has and why Maven places it under `target/`.

**Exercise B — see tests protect behavior:** Create a totaling function using safe multiplication, and add JUnit tests for valid and invalid inputs. Intentionally change one assertion in the test to observe the `test` phase fail the build, then restore the test.

**Exercise C — split modules without changing behavior:** Move the calculation function into `core`, the application into `app`, and configure the parent as in Section 6. Both JARs must be created, `core`'s tests must PASS, and `Main`'s output must remain `Order A001: 250000 VND`.

**Exercise D — understand relationships:** Temporarily remove the `core` dependency from `app/pom.xml` and run the build to observe the compile error; then restore the dependency. Compare that with merely keeping `core` in `<modules>`. From this, explain why aggregation does not replace dependency.

**Exercise E — selective build:** Try `mvn -pl :app -am package` from root; then explain why `-am` matters when `core` is not yet in a repository. Inspect `help:effective-pom` and `dependency:tree` to prove plugins and dependencies are resolved correctly.

You have mastered the roadmap when you can **create and run both** the single-module and two-module setups yourself; read parent/child POMs; explain reactor ordering; distinguish inheritance, aggregation, and dependency; and pinpoint what to check when a Maven build command fails. Starting from a working system and only then increasing module count is the most verifiable way to learn.

## 11. Official Maven Documentation for Further Reference

- [Maven in 5 Minutes](https://maven.apache.org/guides/getting-started/maven-in-five-minutes.html): single Maven project, basic lifecycle, and structure.
- [POM Reference](https://maven.apache.org/pom.html): POM structure, inheritance, aggregation, and dependency management.
- [Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor mechanics and `-pl`, `-am`, `-amd`, `-rf` flags in Maven 3.
- [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism): scopes, transitive dependencies, and dependency management.
- [Compiler Plugin — Setting the Release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): meaning of the `maven.compiler.release` configuration.