# Selecting the Right Modules to Build and Understanding Reduced Verification Scope in Maven

## 1. Why Is a Fast Build Not Necessarily Sufficient Verification?

In the **Performance** track, multi-module Maven lets developers compile and test only the slice they need instead of always building the entire repository. That is a major advantage in large projects, yet you must distinguish:

- **Successful build for a single module:** only the phases and plugin goals of the selected module ran and passed.
- **Successful build for a module and its upstream dependencies:** checks the upstream set recognized by the Maven reactor, but leaves downstream consumers untested.
- **Successful build for a module and its downstream dependents:** expands scope to modules depending on the changed code, yet still does not guarantee unrelated modules or runtime integrations were tested.
- **Full reactor success:** every module collected by the root aggregator executed configured phases/goals, though unconfigured external end-to-end or security checks still do not run automatically.

Example:

```text
root (pom)
├── math-core ──> pricing-service ──> store-cli
└── analytics  (no dependency edge to the modules above)
```

Arrow direction: the consumer on the right **depends on** the provider on the left.

If you build only `store-cli` and its upstream dependencies, `analytics` tests do not run. If you test only `math-core`, an API or behavioral change in `math-core` can break `pricing-service` and `store-cli` unnoticed.

**Core message:** Maven `-pl`, `-am`, and `-amd` are **build-scope selectors**. Every partial green build must explicitly state **what was and was not verified**; never claim a subset represents the whole.

Objectives of this lesson:
1. Understand how the Maven reactor collects, sorts, and builds modules.
2. Use `-pl`, `-am`, `-amd`, `-rf`, `-N`, and `-f` with their exact semantics.
3. Build a Java 17 Maven project with 4 Java modules and 8 JUnit tests.
4. Prove firsthand that a partial build can PASS while another module FAILS.
5. Prove firsthand that testing only `core` can miss a downstream regression.
6. Design a CI policy pairing fast feedback with a full-verification gate without sacrificing safety for speed.

The examples use Maven **3.9.x**, Java **17**, Surefire **3.5.2**, and JUnit Jupiter **5.11.4**. Versions are pinned for consistency, not as claims of being the latest releases.

## 2. Aggregator, Parent, and Maven Reactor

In Maven, a root POM can declare modules:

```xml
<packaging>pom</packaging>
<modules>
    <module>math-core</module>
    <module>pricing-service</module>
    <module>store-cli</module>
</modules>
```

When Maven runs from the root, the **reactor**:
- **Collects** modules listed by the aggregator, including nested levels.
- **Sorts** them according to actual dependency, parent, plugin, and extension relationships.
- **Builds** the selected subset per CLI flags.

Aggregation (`<modules>`) and inheritance (`<parent>`) are **two distinct concepts**: a child can inherit from a parent without being aggregated by the current aggregator, or be aggregated without inheriting from the root as its parent.

### 2.1. `<modules>` Order Does Not Override the Dependency Graph

The Maven reactor sorts by:
- Project dependencies of module A on module B within the same reactor.
- Plugin declarations when a plugin is itself built inside the reactor.
- Plugin dependencies, build extensions, and parent relationships within the reactor.
- `<modules>` order only when no other relationship requires precedence.

Thus, even if the root POM lists `store-cli` before `math-core`, Maven still builds `math-core` before `pricing-service` and `store-cli` once dependencies are declared.

**Do not confuse:** merely declaring a version in `dependencyManagement` or `pluginManagement` **does not create an instantiated dependency edge** for reactor sorting. Modules must declare the actual dependency or plugin to establish a real build/runtime edge.

### 2.2. The Maven Graph Is Not the Entire System Architecture

An HTTP client module calling a service by URL, contract tests sharing a JSON file, database migrations, or message consumers without direct Maven dependencies can still break when code changes. The Reactor **cannot infer the entire runtime graph**. This is why `-amd` helps, yet cannot replace full, integration, or contract tests.

## 3. CLI Options Table

| Short | Long | Meaning | Caveat |
| --- | --- | --- | --- |
| `-pl` | `--projects` | Select specific modules in the reactor | Does not pull upstream/downstream automatically |
| `-am` | `--also-make` | Also build required upstream reactor dependencies for the selection | Does not build downstream consumers |
| `-amd` | `--also-make-dependents` | Also build reactor projects that depend on the selection | Other upstream branches may still need building |
| `-rf` | `--resume-from` | Resume from a module in reactor order | Does not recompute dependency closure |
| `-N` | `--non-recursive` | Build only the current POM without descending into modules | Root-only PASS is not a full PASS |
| `-f` | `--file` | Specify the starting POM | Child POMs do not collect siblings automatically |
| `-ff` | `--fail-fast` | Stop early on failure (default) | Later modules may not run |
| `-fae` | `--fail-at-end` | Continue independent modules, fail at the end | Dependents of failed modules may still be `SKIPPED` |
| `-fn` | `--fail-never` | Keep exit code 0 even when modules fail | **Never use in required CI gates** |
| `-T` | `--threads` | Build independent modules in parallel | Does not alter test selection; needs thread-safe plugins |

### 3.1. `-pl` Selects by Path or Project Coordinates

From the reactor root:

```bash
mvn -pl store-cli verify
mvn -pl :store-cli verify
mvn -pl dev.course:store-cli verify
mvn -pl :math-core,:analytics verify
```

- `store-cli` is the module's **relative path**.
- `:store-cli` matches `artifactId=store-cli`.
- `dev.course:store-cli` matches `groupId:artifactId`.
- Commas select multiple projects.

Selecting by path and by `artifactId` are not always identical: a directory name may differ from its `artifactId`. If Maven reports a project is not in the reactor, verify the root aggregator, module path, `groupId`, and `artifactId`.

### 3.2. `-am`: Expanding Upstream (Dependencies)

```bash
mvn -pl :store-cli -am clean verify
```

On this lesson's graph:
- `math-core` is selected because `pricing-service` needs it.
- `pricing-service` is selected because `store-cli` needs it.
- `store-cli` is the requested module.
- `analytics` remains **unselected** because it is independent.

The parent POM may also appear in the build set due to the parent relationship; when counting Java tests, count Java modules rather than every project in the reactor summary.

`-am` **does not rebuild external dependencies** from remote repositories; it only adds upstream projects **present in the reactor**, while external artifacts resolve normally from configured repositories.

### 3.3. `-amd`: Expanding Downstream (Consumers)

```bash
mvn -pl :math-core -amd clean verify
```

On the sample graph, this builds `math-core`, `pricing-service`, and `store-cli` because the latter two depend directly or transitively on `math-core`. `analytics` is excluded.

This is the right direction when modifying a shared library: building downstream modules can catch regressions invisible to the library's own unit tests.

**Remember:** downstream modules might also depend on other upstream modules outside the selected subset; in larger projects, consider combining `-am` or running the full reactor so internal artifacts resolve from current source.

### 3.4. Combining `-am` and `-amd`

```bash
mvn -pl :math-core -amd -am clean verify
```

The intent is to select the target module, modules that depend on it, and all dependencies they need. **Always verify the actual set in Reactor Build Order/Summary**; never assume this combination equals building the entire repository.

### 3.5. `-rf`, `-N`, and `-f` Do Not Replace `-am`

```bash
mvn -rf :pricing-service verify
mvn -N verify
mvn -f path/to/reactor-scope-lab/pom.xml -pl :store-cli -am verify
```

- `-rf` resumes **along reactor order** from a project without automatically rebuilding earlier upstream modules.
- `-N` processes only the current POM; at a `packaging=pom` root, child tests do not run.
- `-f` sets the starting POM. Maven 3.9.x started from a child POM does not build sibling modules just because they share a parent; point to the root POM for the full reactor.

## 4. Scope Matrix in the Sample Project

The table lists only the 4 Java modules; Maven may also include the root parent depending on relationships.

| Command | Java Modules Checked | Java Modules Left Unverified |
| --- | --- | --- |
| `mvn clean verify` | `math-core`, `pricing-service`, `store-cli`, `analytics` | None |
| `mvn -pl :store-cli verify` | `store-cli` (requires upstream artifacts already resolvable) | `math-core`, `pricing-service`, `analytics` |
| `mvn -pl :store-cli -am verify` | `math-core`, `pricing-service`, `store-cli` | `analytics` |
| `mvn -pl :math-core verify` | `math-core` | `pricing-service`, `store-cli`, `analytics` |
| `mvn -pl :math-core -amd verify` | `math-core`, `pricing-service`, `store-cli` | `analytics` |
| `mvn -pl :pricing-service -am verify` | `math-core`, `pricing-service` | `store-cli`, `analytics` |
| `mvn -pl :pricing-service -amd verify` | `pricing-service`, `store-cli` | `math-core`, `analytics` |
| `mvn -pl :analytics verify` | `analytics` | `math-core`, `pricing-service`, `store-cli` |
| `mvn -N verify` | Parent POM only | All four Java modules |

**Commands without `-am` require caution regarding the local repository.** If an earlier build installed an older internal version, Maven may compile and test consumers against that stale artifact instead of current upstream source. If the local cache is clean with no internal artifact, Maven fails during dependency resolution. Neither case proves current upstream source was verified.

## 5. Complete Java 17 Maven Project Structure

Create in a fresh lab directory:

```text
reactor-scope-lab/
├── pom.xml
├── math-core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/course/math/Calculator.java
│       └── test/java/dev/course/math/CalculatorTest.java
├── pricing-service/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/course/pricing/PriceService.java
│       └── test/java/dev/course/pricing/PriceServiceTest.java
├── store-cli/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/course/cli/App.java
│       └── test/java/dev/course/cli/AppTest.java
└── analytics/
    ├── pom.xml
    └── src/
        ├── main/java/dev/course/analytics/Stats.java
        └── test/java/dev/course/analytics/StatsTest.java
```

The lab contains **4 Java modules x 2 unit tests = 8 unit tests**. It uses no network service or real DB; the first Maven run may download plugins and JUnit from repositories.

### 5.1. Root `pom.xml`

Create `reactor-scope-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.course</groupId>
    <artifactId>reactor-scope-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <!-- Consumer intentionally listed before provider -->
    <modules>
        <module>store-cli</module>
        <module>analytics</module>
        <module>pricing-service</module>
        <module>math-core</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <!-- All 4 children need JUnit for unit tests -->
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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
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
```

Root serves as **aggregator and parent**. Children inherit the Java version, JUnit test dependency, and Compiler/Surefire/JAR plugins. Root `packaging=pom` has no unit tests of its own and is not an executable JAR.

### 5.2. `math-core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.course</groupId>
        <artifactId>reactor-scope-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>
    <artifactId>math-core</artifactId>
    <packaging>jar</packaging>
</project>
```

### 5.3. `pricing-service/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.course</groupId>
        <artifactId>reactor-scope-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>
    <artifactId>pricing-service</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>dev.course</groupId>
            <artifactId>math-core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

An actual dependency on `math-core` creates the graph edge. A version merely placed in `dependencyManagement` is not equivalent to an explicit dependency declaration like this.

### 5.4. `store-cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.course</groupId>
        <artifactId>reactor-scope-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>
    <artifactId>store-cli</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>dev.course</groupId>
            <artifactId>pricing-service</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

`store-cli` depends on `pricing-service`; `pricing-service` depends on `math-core`. Maven builds upstream modules before consumers whenever they are in the reactor together.

### 5.5. `analytics/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.course</groupId>
        <artifactId>reactor-scope-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>
    <artifactId>analytics</artifactId>
    <packaging>jar</packaging>
</project>
```

`analytics` inherits root configuration but has **no project dependency** on the `math-core -> pricing-service -> store-cli` chain, so graph-based module selection on that chain does not automatically pull in `analytics`.

## 6. Java Sources and Unit Tests

### 6.1. `math-core/Calculator.java`

```java
package dev.course.math;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static int multiply(int left, int right) {
        return left * right;
    }
}
```

File at `math-core/src/main/java/dev/course/math/Calculator.java`.

### 6.2. `math-core/CalculatorTest.java`

```java
package dev.course.math;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(7, Calculator.add(3, 4));
    }

    @Test
    void multipliesTwoNumbers() {
        assertEquals(12, Calculator.multiply(3, 4));
    }
}
```

File at `math-core/src/test/java/dev/course/math/CalculatorTest.java`. It has **2 unit tests**, which do not cover every input downstream consumers might pass.

### 6.3. `pricing-service/PriceService.java`

```java
package dev.course.pricing;

import dev.course.math.Calculator;

public final class PriceService {
    private PriceService() {
    }

    public static int total(int unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException(
                    "Price and quantity must be non-negative");
        }
        return Calculator.multiply(unitPrice, quantity);
    }
}
```

File at `pricing-service/src/main/java/dev/course/pricing/PriceService.java`.

### 6.4. `pricing-service/PriceServiceTest.java`

```java
package dev.course.pricing;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceServiceTest {
    @Test
    void totalsForStoreOrder() {
        assertEquals(36, PriceService.total(12, 3));
    }

    @Test
    void rejectsNegativeQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> PriceService.total(10, -1));
    }
}
```

File at `pricing-service/src/test/java/dev/course/pricing/PriceServiceTest.java`. It has **2 unit tests**; one exercises the consumer flow with `12 x 3`.

### 6.5. `store-cli/App.java`

```java
package dev.course.cli;

import dev.course.pricing.PriceService;

public final class App {
    private App() {
    }

    public static String message() {
        return "TOTAL=" + PriceService.total(12, 3);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

File at `store-cli/src/main/java/dev/course/cli/App.java`. With the full classpath, **exact stdout**:

```text
TOTAL=36
```

### 6.6. `store-cli/AppTest.java`

```java
package dev.course.cli;

import dev.course.pricing.PriceService;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void producesOrderSummary() {
        assertEquals("TOTAL=36", App.message());
    }

    @Test
    void pricesZeroQuantity() {
        assertEquals(0, PriceService.total(50, 0));
    }
}
```

File at `store-cli/src/test/java/dev/course/cli/AppTest.java`.

### 6.7. `analytics/Stats.java`

```java
package dev.course.analytics;

public final class Stats {
    private Stats() {
    }

    public static double average(int left, int right) {
        return ((double) left + right) / 2.0;
    }
}
```

File at `analytics/src/main/java/dev/course/analytics/Stats.java`.

### 6.8. `analytics/StatsTest.java`

```java
package dev.course.analytics;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StatsTest {
    @Test
    void computesAverage() {
        assertEquals(3.5, Stats.average(3, 4));
    }

    @Test
    void handlesZeroes() {
        assertEquals(0.0, Stats.average(0, 0));
    }
}
```

File at `analytics/src/test/java/dev/course/analytics/StatsTest.java`.

**Test count summary:** `CalculatorTest` 2 + `PriceServiceTest` 2 + `AppTest` 2 + `StatsTest` 2 = **8**. Tests require no database or external service, fitting a reactor-scope lab cleanly.

## 7. Standard Baseline: Full Build from Root

From `reactor-scope-lab`:

```bash
mvn -version
mvn -B -ntp clean verify
```

When JDK/Maven/plugins resolve normally:
- Maven collects root + four children.
- `math-core` builds before `pricing-service`; `pricing-service` builds before `store-cli`.
- `analytics` has no dependency edge to that chain; its relative position is unconstrained.
- Surefire runs **2 tests in each Java module**, totaling **8 tests**.
- Maven builds 4 ordinary JARs and prints the Reactor Summary.

Abbreviated illustrative log, **not a full raw log**:

```text
math-core       Tests run: 2, Failures: 0
pricing-service Tests run: 2, Failures: 0
store-cli       Tests run: 2, Failures: 0
analytics       Tests run: 2, Failures: 0
BUILD SUCCESS
```

To run Java `main` from root on Linux/macOS:

```bash
java -cp "store-cli/target/classes:pricing-service/target/classes:math-core/target/classes" dev.course.cli.App
```

On Windows PowerShell/cmd, the classpath separator is a semicolon:

```powershell
java -cp "store-cli/target/classes;pricing-service/target/classes;math-core/target/classes" dev.course.cli.App
```

Output:

```text
TOTAL=36
```

Do not assume `java -jar store-cli/target/store-cli-1.0.0-SNAPSHOT.jar` works, because the POM configures neither a `Main-Class` manifest entry nor a fat JAR. The `java -cp ...` command above matches the lab setup.

## 8. Partial Build for the Application Module

```bash
mvn -B -ntp -pl :store-cli -am clean verify
```

Java modules executed:
- `math-core`: 2 unit tests.
- `pricing-service`: 2 unit tests.
- `store-cli`: 2 unit tests.
- `analytics`: **NOT SELECTED**.

Result in a healthy lab: **6 tests** PASS, Maven `BUILD SUCCESS`. This is **partial verification**. The absence of a fresh `analytics` report must never be interpreted as `analytics` having passed.

Compare against:

```bash
mvn -B -ntp -pl :store-cli clean verify
```

The command **without `-am`** expects `pricing-service` and `math-core` dependency artifacts to be resolvable from local/remote repositories. Two outcomes are possible:
1. No artifacts exist: Maven FAILS during dependency resolution before tests ever run.
2. Old artifacts exist: Maven can consume stale binaries and PASS while **not testing current upstream source**.

When editing multiple modules in the same Git tree, `-am` is generally much more trustworthy for verifying the selected module.

## 9. Experiment 1: Partial PASS While an Independent Module FAILS

Apply this only inside the lab project. Temporarily edit one assertion in `analytics/StatsTest.java`:

From:

```java
assertEquals(3.5, Stats.average(3, 4));
```

to:

```java
assertEquals(9.9, Stats.average(3, 4));
```

It still compiles, yet `Stats.average(3, 4)` returns 3.5 so the `computesAverage` unit test FAILS.

### 9.1. Running the Subset Without `analytics`

```bash
mvn -B -ntp -pl :store-cli -am clean verify
```

Expected:
- 6 tests across `math-core`, `pricing-service`, and `store-cli` PASS.
- `analytics` is not selected, so the **failing test never runs**.
- Maven prints `BUILD SUCCESS` **for the selected subset**, not for the whole project.

### 9.2. Running the Full Reactor

```bash
mvn -B -ntp clean verify
```

Now the `analytics` test FAILS and Maven reports `BUILD FAILURE` when it reaches that module. Whether other modules run depends on reactor order and fail-fast policy.

**Restore the valid assertion**:

```java
assertEquals(3.5, Stats.average(3, 4));
```

Never commit an intentional mutation. Takeaway: never turn a green build achieved by **omitting a module** into a claim that "the entire project passed."

## 10. Experiment 2: `core` Passes While a Consumer Regresses

An upstream bug can slip past the upstream module's own unit tests.

In the lab, `CalculatorTest` only tests `3 x 4`. Temporarily mutate `Calculator.multiply` to:

```java
public static int multiply(int left, int right) {
    int result = left * right;
    return left > 10 ? result - 1 : result;
}
```

This is a **fault-injection mutation**, not valid business logic.

- Core test `multiply(3, 4)` still returns 12 -> PASS.
- `PricingService` test `total(12, 3)` now returns 35 instead of 36 -> FAIL.
- `Store CLI` message is also affected, returning `TOTAL=35`.

### 10.1. Building Only `core`

```bash
mvn -B -ntp -pl :math-core -am clean verify
```

Maven can report `BUILD SUCCESS` because `math-core` tests do not exercise `12 x 3`. Yet that **does not verify consumers**.

### 10.2. Running Downstream Dependents

```bash
mvn -B -ntp -pl :math-core -amd clean verify
```

On the sample graph, Maven adds `pricing-service` and `store-cli`. `PriceServiceTest` catches `35 != 36` and FAILS; if Maven stops fail-fast, `AppTest` may not run yet.

On complex reactors you can use:

```bash
mvn -B -ntp -pl :math-core -amd -am clean verify
```

to include both downstream dependents and any required upstream dependencies. Inspect Reactor Build Order/Summary instead of assuming full coverage.

**Restore `Calculator.multiply`**:

```java
public static int multiply(int left, int right) {
    return left * right;
}
```

Then run:

```bash
mvn -B -ntp clean verify
```

Expect 8 tests to PASS. This mutation proves **`-am` and `-amd` answer two different questions**: building dependencies needed by the selected module versus testing consumers that depend on a modified module.

## 11. `-rf` and Failure Modes: Do Not Misunderstand Resume

When a module fails, Maven may suggest:

```bash
mvn -rf :pricing-service verify
```

Meaning: resume from `pricing-service` **in reactor order**. It does not rebuild earlier upstream sources before the resume point, nor is it an algorithm selecting downstream regression tests.

For instance, if `math-core` was built in a failed reactor run without running `install` to the local repo, running `-rf :pricing-service` can:
- Fail because the `math-core` SNAPSHOT artifact cannot be found.
- Resolve an older cached `math-core` artifact from the local repository.
- Miss upstream source edits made after the earlier run.

When verifying fresh source, it is generally safer to run:

```bash
mvn -B -ntp -pl :pricing-service -am clean verify
```

Or if changes affect `store-cli`:

```bash
mvn -B -ntp -pl :pricing-service -amd -am clean verify
```

Or the full reactor when release-level confidence is needed.

### 11.1. `-fae`, `-ff`, and `-fn`

- `-ff` (default): fail fast; remaining modules may be `SKIPPED`.
- `-fae`: continue buildable modules and fail at the end, helpful for collecting multiple errors at once.
- `-fn`: fail never; Maven can return exit code 0 even when modules fail; **never use in required CI jobs**, as it masks test failures.

If you want to upload reports on a red build, use CI artifact steps configured to run on failure rather than enabling fail-never.

## 12. Tests and Quality Gates Narrow Along with Module Selection

Maven phases run on the **selected projects**. If a module is omitted, none of its plugin executions run.

| Verification Type | Full Reactor | `-pl`/`-am`/`-amd` Partial |
| --- | --- | --- |
| Java compiler | All selected Java projects in reactor | Selected subset |
| Surefire | Unit tests in all built modules | Unit tests only in selected modules |
| Failsafe | Integration tests if configured | ITs only in configured selected modules |
| Checkstyle/PMD/SpotBugs | Static analysis/gates if enabled | Only selected modules with matching goals |
| JaCoCo | Coverage across instrumented/tested modules | Coverage of subset only |
| Aggregate reports | Covers all configured inputs | May miss unbuilt modules |
| Reactor Summary | Status of projects in this invocation | Not the status of every module in the repository |

**The lab POM configures only Surefire, not Failsafe, JaCoCo, or Checkstyle.** Calling `verify` in the lab runs only the actually bound goals rather than magically triggering every quality gate.

If a coverage dashboard receives JaCoCo data only from `math-core`/`pricing-service`/`store-cli`, never present it as **coverage including `analytics`**. Unexecuted modules must be marked **NOT RUN / NOT VERIFIED**, never assumed to have zero failures.

### 12.1. Limits of the Maven Dependency Graph

These couplings may create no `-amd` edge:
- HTTP/REST calls between two services with no POM dependency on each other.
- Kafka/event payloads or queue schemas shared via files.
- Shared database migrations.
- Reflection, `ServiceLoader`, or modules referenced by string names.
- Frontend calling backend over an API contract.
- Shared CI scripts, parent POMs, BOMs, toolchains, or resource generators.

Therefore, after changing shared infrastructure or public contracts, a narrow reactor is often insufficient; run explicit contract, E2E, or full builds.

## 13. Reading Reactor Summary to Report Honestly

After a selective build, record:

1. Exact Maven command verbatim, including `-pl/-am/-amd/-rf/-N`.
2. Starting POM/root and Maven/JDK/tool versions.
3. Reactor Build Order (collected and selected modules).
4. Reactor Summary (`SUCCESS`, `FAILURE`, `SKIPPED`).
5. Test report counts and Maven goals actually executed.
6. Modules **not selected**.
7. Quality/integration gates that did not run or are unconfigured.
8. CI job exit code, rather than looking solely at a green badge.

An illustrative report:

```text
Mode: PARTIAL_REACTOR
Command: mvn -B -ntp -pl :store-cli -am clean verify
Verified Java modules: math-core, pricing-service, store-cli
Not selected: analytics
Surefire tests: 6 passed (lab)
Failsafe IT: not configured in lab
Full repository verification: NOT CLAIMED
Maven result: BUILD SUCCESS
```

This is a **team-recommended report format**, not verbatim Maven output. Crucial distinction: a **NOT SELECTED** module differs from a module **SKIPPED after failure**, and both differ from **PASS**.

## 14. CI Strategy: Fast on PRs, Complete Before Release

A practical policy can use two tiers.

**Fast feedback on pull requests:**
- Identify which modules contain changes.
- Run `-pl ... -am` to build internal dependencies under active development.
- If a shared core module changed, add downstream `-amd` when appropriate.
- Explicitly report which modules did not run.
- Whenever path mapping or impact is uncertain, run the full reactor.
- Never use `skipTests` or `fail-never` to force a green status.

**Full verification on `main`/release or pre-merge per policy:**
- Run root `mvn -B -ntp clean verify`.
- Run configured integration, contract, end-to-end, and security gates.
- Changes to parent POM, `dependencyManagement`, `pluginManagement`, BOM, wrapper/JDK/toolchain, APIs/schemas, or CI scripts should typically trigger a full build.
- Use metadata and reports to confirm every required module was genuinely verified.
- Never deploy if required full gates fail.

### 14.1. Illustrative Two-Tier GitHub Actions Workflow

The following sample demonstrates scope **without auto-detecting changed modules**. The `fast` job always selects `store-cli` + upstream; the `full` job runs on pushes to `main`. If your organization requires full verification **before merge**, extend `full` to `pull_request` and mark it a required check.

```yaml
name: Maven module-scope verification

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  fast:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Fast feedback for store-cli
        run: mvn -B -ntp -pl :store-cli -am clean verify
      - name: Save reports from selected modules
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: partial-surefire
          path: '**/target/surefire-reports/'
          if-no-files-found: warn
          retention-days: 7

  full:
    if: github.event_name == 'push'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Verify entire reactor
        run: mvn -B -ntp clean verify
      - name: Save all generated reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: full-surefire
          path: '**/target/surefire-reports/'
          if-no-files-found: warn
          retention-days: 7
```

**Why do these two jobs differ?** `fast` catches regressions quickly in the `store-cli` chain; only `full` tests `analytics`. `upload-artifact` preserves XML files when Maven FAILS, **without altering exit codes or creating JUnit reports for modules that never ran**.

In production projects, pin actions per policy and govern retention and secrets; never expose release credentials to untrusted PR jobs.

### 14.2. Automatic Changed-Module Selection Must Fail Closed

When scripting module selection from Git diffs:

- Map modified paths accurately to Maven modules rather than guessing by filename.
- Shared files (root POM, BOM, `.mvn`, wrapper, toolchains, plugin configs, generated schemas) can affect the entire reactor.
- Expand upstream/downstream along the true dependency graph.
- Maintain an explicit contract/test ownership map for cross-service edges outside Maven.
- Whenever affected modules cannot be determined with certainty, **fall back to a full build** rather than "running the minimum to stay fast."
- Show reviewers both selected and unselected modules; never mark omitted modules PASS.

A PR changing a parent plugin version can change every module's behavior even without editing a single Java file. That clearly requires full verification.

## 15. Optimizing Performance While Measuring Accurately

You can compare three commands:

```bash
mvn -B -ntp clean verify
mvn -B -ntp -pl :store-cli -am clean verify
mvn -B -ntp -pl :math-core -amd clean verify
```

Record elapsed time, CPU, memory, cache state, and the actual counts of tests and modules run. Never claim "saves X%" without measuring on the real project.

A comparison is meaningful when:
- JDK/Maven/plugin versions and build configs match.
- Runner class is identical or normalized for hardware.
- Cold vs. warm caches are distinguished instead of comparing completely different environments.
- `clean` is used when measurements require fresh build outputs.
- The exact omitted verification scope is recorded.

Other options such as `-T 1C` (parallel reactor), compiler incrementality, or build caching can reduce duration **without dropping modules**, provided plugins are thread-safe and test resources are isolated. Never assume parallel builds are automatically faster or more stable.

## 16. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `-pl :store-cli` cannot find `pricing-service` | Upstream SNAPSHOT not installed | Run from root with `-am` |
| `-pl store-cli` cannot find module | Path differs from `artifactId` or wrong cwd | Verify path or use `:artifactId` |
| Maven says module is not in reactor | Starting POM does not aggregate module | Run from root or `-f root/pom.xml` |
| `-am` does not run consumers | `-am` only pulls upstream | Use `-amd` for downstream |
| `-amd` misses HTTP consumer | No Maven dependency edge exists | Add explicit integration/contract tests |
| Partial PASS yet `analytics` fails | `analytics` was omitted | Run full build and report exact scope |
| Core unit tests PASS, pricing regression FAILS | Consumer case uncovered in core | Run downstream tests |
| `-rf` uses stale dependency | Skipped earlier upstream modules | Use `-pl ... -am` or full build |
| `-N verify` produces no Surefire reports | Only `packaging=pom` parent ran | Remove `-N` |
| `-f child/pom.xml` does not build siblings | Maven 3 starting POM is not an aggregator | Use root reactor |
| Test reports remain from earlier run | Uncleaned workspace/`target` | Check build ID/timestamps, clean per policy |
| Low/skewed aggregate coverage | Partial coverage subset | Do not label as full coverage |
| Module `SKIPPED` in Summary | Early failure or upstream failure | Never count `SKIPPED` as `PASS` |
| CI pipeline passes despite module failure | `-fn` or shell swallowed exit code | Preserve Maven's exit code |
| `dependencyManagement` does not change sorting | No instantiated dependency exists | Declare an actual dependency |
| Module version mismatch | Internal GAV out of sync in reactor | Inspect effective POM and versions |
| Graph selector misses runtime module | Coupling outside Maven graph | Run full/contract/E2E tests |
| Tests pass in IDE without Maven reports | IDE test runner differs from Surefire | Run Maven goals in IDE |
| Parallel reactor is flaky | Tests/plugins share mutable state | Cap `-T`, isolate resources |

Configuration verification commands:

```bash
mvn -version
mvn help:effective-pom
mvn -B -ntp -pl :store-cli -am validate
mvn -B -ntp clean verify
```

When running the dependency goal:

```bash
mvn -pl :store-cli -am dependency:tree
```

Output depends on selected modules/goals and external artifact resolution. It is not a full map of runtime HTTP, event, or database relationships.

## 17. Self-Practice Exercises

1. List the three phases of the Maven reactor: collect, sort, build.
2. How does an aggregator with `<modules>` differ from parent inheritance?
3. Why does `math-core` build before `store-cli` even though it appears later in the root `<modules>` list?
4. Why does `dependencyManagement` not create a module dependency edge automatically?
5. Distinguish `-pl store-cli`, `-pl :store-cli`, and `-pl dev.course:store-cli`.
6. Run `-pl :store-cli -am verify`, and list the Java modules and test counts executed.
7. Is `analytics` verified in question 6?
8. Run `-pl :math-core -amd verify`, and list the dependents.
9. Why does `-am` not automatically test downstream consumers?
10. Why does `-amd` not detect a cross-service HTTP dependency if the POM lacks an edge?
11. Does `-rf :pricing-service` automatically rebuild `math-core` from fresh source?
12. Why is `-N verify` very fast yet does not verify child tests?
13. Create the 5 POMs and 8 Java files and run the full reactor; verify **8 unit tests**.
14. Run the Java `App` with the proper cross-platform classpath and verify stdout `TOTAL=36`.
15. Intentionally break the `analytics` test; why can the `store-cli` partial build still PASS?
16. When running the full build with the `analytics` mutation, which module causes `FAILURE`?
17. Restore `analytics`, then inject the bug in `Calculator.multiply` for `left > 10`.
18. Why do `math-core` tests still PASS while `PriceServiceTest` FAILS?
19. Use `-amd` to catch the downstream regression.
20. Why should test mutations be reverted before committing?
21. With Maven reactor `-fae`, which modules can still run after a failure?
22. Why should `-fn` never be used in a required CI gate?
23. If JaCoCo reports exist only for selected modules, can that be called project-wide coverage?
24. If an E2E test lives in an independent module, will `-am` run it automatically?
25. When modifying parent POM, BOM, or plugin versions, what scope should CI run?
26. Clearly define `PASS`, `NOT SELECTED`, `SKIPPED`, and `NOT CONFIGURED`.
27. Explain the `fast` and `full` jobs in the sample workflow; when is `full` needed before merge?
28. List three kinds of runtime coupling invisible to the Maven dependency graph.
29. When timing builds, which cache/JDK/test conditions must stay aligned?
30. Why is a green partial reactor alone insufficient for release approval?

## 18. Scope Selection Checklist

- [ ] Identified Maven version and root aggregator.
- [ ] Know which modules are collected by the reactor.
- [ ] Selected exact paths or coordinates for `-pl`.
- [ ] Understood upstream vs. downstream per real dependencies.
- [ ] Used `-am` when source-built internal dependencies are needed.
- [ ] Used `-amd`/contract tests when core changes impact consumers.
- [ ] Avoided silently relying on stale cached SNAPSHOT artifacts.
- [ ] Neither mistook `-rf` for closure nor `-N` for a full build.
- [ ] Never used `-fn` or `skipTests` to force a fake green CI run.
- [ ] Inspected Reactor Build Order and Summary after building.
- [ ] Recorded test counts for both selected and omitted modules.
- [ ] Never marked `NOT SELECTED` or `SKIPPED` modules as `PASS`.
- [ ] Verified Failsafe/quality/coverage goals actually bind and run if required by policy.
- [ ] Maintained separate mapping/tests for cross-service runtime dependencies.
- [ ] Triggered full builds on shared config, BOM, parent POM, wrapper, or toolchain edits.
- [ ] Verified full reactor and release gates actually run before publishing/deploying.
- [ ] Measured performance with real data rather than extrapolating solely from module counts.

## 19. Summary

**Maven selective reactor builds accelerate feedback while narrowing quality evidence.**

- `-pl` selects modules.
- `-am` adds **upstream** reactor dependencies.
- `-amd` adds **downstream** reactor dependents.
- `-rf` resumes along build order; `-N` builds only the current POM; `-f` changes the starting POM.
- Full root `mvn clean verify` tests a wider scope, though external integration and security checks still require explicit configuration.

The Java 17 lab demonstrates that the full reactor runs **8 unit tests**, whereas `-pl :store-cli -am verify` runs only **6 tests** and omits `analytics`. An injected bug in `math-core` slips past `core`'s own tests yet is caught by `PriceServiceTest` when testing downstream with `-amd`. A healthy `App` prints:

```text
TOTAL=36
```

**A `BUILD SUCCESS` result is meaningful only alongside the exact modules, goals, and tests that actually ran.** Use partial builds for rapid inner-loop feedback; keep full, contract, and release gates in place where system-wide correctness must be assured.

## 20. Official Documentation

- [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — CLI Reference](https://maven.apache.org/ref/current/maven-embedder/cli.html)
- [Apache Maven — Multiple Subprojects in Maven 4 (for contrasting differences)](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [Apache Maven Surefire — Test Inclusion/Exclusion](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Surefire — Overview](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Failsafe — Overview](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven — Configuring Build Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
