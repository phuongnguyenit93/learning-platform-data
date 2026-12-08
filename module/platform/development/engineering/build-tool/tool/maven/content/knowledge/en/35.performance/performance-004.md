# Parallel Builds with `-T` and Their Relationship to the Maven Reactor Graph

**`mvn -T` lets Maven 3 build multiple independent modules simultaneously without violating inter-module dependency order.** The Maven Reactor constructs a graph of all projects in the build, determines which modules must finish before others, and only schedules ready modules for concurrent execution. A high thread count cannot turn a sequential dependency chain into parallel work; real performance depends on **graph width**, the **critical path**, plugin thread safety, CPU/RAM/I/O load, test forks, and shared resources.

This lesson belongs to the **Performance** track and focuses specifically on the relationship **between `-T` and the Reactor dependency graph**. We will:

1. Understand `-T 4`, `-T 1C`, and `-T 1.5C` syntax and how it differs from parallelizing test methods.
2. Read a Reactor graph, distinguishing edges created by `dependencies`/`parent`/plugins/extensions from `<modules>` listing order.
3. Build a Maven 3.9.x, Java 17 example with **5 child modules** forming two independent branches that converge at a CLI module; POMs, Java sources, and JUnit tests are all runnable.
4. Compare `mvn -T 1` and `mvn -T 2`, observe build order, and run the Java app with deterministic stdout.
5. Handle `@threadSafe` plugins, Surefire forks, shared ports/filesystem paths, fail-fast/fail-at-end, `-pl/-am/-amd/-rf`, practical benchmarking, and CI risks.

**Version scope:** Content and syntax come from Apache's **Parallel builds in Maven 3** and **Guide to Working with Multiple Modules (Maven 3)**. Maven 4 has its own guides and mechanisms; do not assume every scheduler or CLI detail of Maven 3 applies unchanged to Maven 4.

## 1. The `-T` Option: Number of Threads Dedicated to the Reactor

Valid commands in Maven 3.x:

```bash
mvn -B -T 1 clean verify
mvn -B -T 2 clean verify
mvn -B -T 4 clean verify
mvn -B -T 1C clean verify
mvn -B -T 1.5C clean verify
```

Meaning:

| Syntax | Interpretation | When Appropriate |
| --- | --- | --- |
| No `-T` | Maven reactor uses the default sequential builder | Baseline, diagnosing races, non-thread-safe plugins |
| `-T 1` | Requests at most one module-build thread | Baseline similar to sequential; still explicitly sets threaded mode |
| `-T 2` | Up to two module build tasks run concurrently if graph allows | Starting point on 2-vCPU/low-RAM CI runners |
| `-T 4` | Up to four module build tasks run concurrently when ready | Reactor has enough independent branches |
| `-T 1C` | Factor of one build thread per CPU core visible to Maven | Consider based on actual CPU and memory |
| `-T 1.5C` | Factor of 1.5 threads per CPU core visible to Maven | Can help with I/O-bound tasks, but easily oversubscribes |

Apache's documentation explicitly lists examples such as `mvn -T 4 clean install`, `mvn -T 1C clean install`, and `mvn -T 1.5C clean install`. The `C` suffix scales **by the number of CPU cores Maven/Java detects**, not a hardcoded "single fixed core" notation; inside containers/CI, cgroup limits, CPU quotas, and `availableProcessors` affect the effective thread count.

**`-T` is a Maven build session option**, not a Java compiler flag. Do not place `-T` in `maven-compiler-plugin`, and do not expect it to parallelize a single `javac` invocation or JUnit methods within one module.

### 1.1. When Does `-T` Provide No Benefit?

- The project has only **one module**: there are no other reactor projects to run concurrently.
- The project has multiple modules arranged in a single long dependency chain: most of the time only one module is ready.
- One single module dominates build duration, such as a heavy integration test at the end of the chain.
- CPU/RAM, disk I/O, network repository, or test containers are already saturated.
- Plugins lack thread safety, tasks share resources, or tests turn flaky under concurrency.
- Increasing threads beyond the **number of ready modules** only increases contention and context switching without generating parallel work.

A bad example: `-T 16` on a reactor with `core -> service -> app` will not run 16 modules concurrently; while only one node is ready, 15 worker threads sit idle with no eligible module.

## 2. What Is the Reactor and How Does It Build the Dependency Graph?

The Maven **Reactor** collects all projects/modules in a multi-module build, sorts them into a valid order, and executes the requested lifecycle. In parallel builds, modules **can only run after all required predecessors have completed according to the scheduler**.

An illustrative directed acyclic graph (DAG):

```text
                 parent (pom)
                    |
          +---------+----------+
          |                    |
       core                  catalog
          |                    |
       billing               audit
          |                    |
          +---------+----------+
                    |
                   cli
```

Dependency edge direction:

```text
core    -> billing -> cli
catalog -> audit   -> cli
parent  -> children via internal parent POM
```

Across the two main branches, `core` does not depend on `catalog`, and `billing` does not depend on `audit`, so they **can** run concurrently once their inputs are ready. `cli` depends on both `billing` and `audit`, so it cannot run until **both** have succeeded. The parent POM lives in the reactor and the children reference it; Maven orders the parent before the children because of that parent relationship.

### 2.1. Which Relationships Drive Reactor Sorting?

According to Apache Maven's official multi-module guide, the following **instantiated references** affect ordering:

1. A Maven module declares a real `<dependency>` on another module in the same reactor.
2. A project uses a plugin built by another module in the reactor.
3. A plugin declares a dependency on a module built in the reactor.
4. A project uses a build extension provided by another reactor module.
5. A child declares `<parent>` pointing to a parent project also in the reactor.
6. The order in `<modules>` breaks ties when no other relationship dictates precedence.

**Not every artifact name mentioned in a POM creates an edge.** `dependencyManagement` and `pluginManagement` only manage versions and configuration; **they do not alter reactor sort order** without an actual usage or dependency. This is crucial when auditing graphs.

### 2.2. Aggregation vs. Inheritance

For example:

```xml
<modules>
    <module>cli</module>
    <module>audit</module>
    <module>billing</module>
    <module>catalog</module>
    <module>core</module>
</modules>
```

`<modules>` merely **aggregates** modules and is not a "build `cli` first" instruction. Project-to-project dependencies govern the final order. A child declares `<parent>` to **inherit** POM configuration; simply residing under the root's `<modules>` does not automatically make a child inherit from the root.

In the complete example below, we intentionally list modules nearly in **reverse** order of execution to prove the Reactor sorts by the dependency graph rather than blindly copying `<modules>`.

### 2.3. Independent Modules Do Not Have a Fixed Execution Order

Across two `-T 2` runs, the scheduler might start `core` before `catalog` or vice versa, with module logs interleaved. What matters is **never processing `billing` as if `core` were ready before `core` completes**; likewise `audit` waits for `catalog`, and `cli` waits for both branches.

Do not conclude from interleaved log lines that Maven violated the dependency graph. Modules print log messages at varying points during scheduling, repository access, or test subprocess execution; inspect the **reactor summary and task completion**, not just the order of INFO lines.

## 3. Graph Width, Critical Path, and Speedup Limits

`-T` performance depends on DAG structure. Three useful concepts:

- **Work:** sum of CPU/elapsed durations of every node when executed sequentially under equivalent conditions.
- **Critical path:** the dependency chain with the greatest total duration. Even with infinite threads, the build cannot finish before the critical path completes.
- **Graph width / ready set:** how many modules are simultaneously unblocked by predecessors at a given time. If the width is 2, setting `-T 8` will not keep 8 modules busy.

**Hypothetical mathematical illustration, not a real benchmark:**

| Module | Hypothetical Duration | Reactor Dependencies |
| --- | ---: | --- |
| parent | 1 s | None |
| core | 4 s | parent |
| catalog | 3 s | parent |
| billing | 6 s | core |
| audit | 3 s | catalog |
| cli | 2 s | billing and audit |

Run sequentially, ideal total duration is `1+4+3+6+3+2 = 19 s`. After `parent`, the two branches take `core + billing = 10 s` and `catalog + audit = 6 s`. The critical path is `parent -> core -> billing -> cli`, totaling `1+4+6+2 = 13 s`. With unlimited resources, zero overhead, and these exact durations, wall time **cannot be shorter than 13 s**. Maximum ideal speedup is roughly `19/13 ≈ 1.46x`, **not 4x** just because `-T 4` was specified.

In reality, plugin startup, disk/network I/O, CPU contention, GC, Surefire forks, scheduling overhead, and caching shift durations. On a tiny lab project, a parallel build **can be slower** than a sequential build; fixed speedups are never guaranteed.

### 3.1. Graph Optimization Is Not "More Modules Is Always Better"

Splitting one large module into dozens of tiny modules solely to add graph nodes can increase compilation overhead, module metadata/dependency management, and build complexity. Good design **splits along real functional and dependency boundaries**, keeping shared modules lean so downstream branches can build in parallel without inventing fake dependencies or cycles.

Never delete a real dependency just to "unblock" the scheduler; doing so can make the build consume stale artifacts from the local repository and produce incorrect results.

## 4. Maven 3.9.x + Java 17 Lab: Two-Branch Converging Reactor

This project is **runnable from source** with no Docker, database, or external services. It has **1 parent POM + 5 child modules**, two test modules with **4 JUnit test methods total**, and a CLI runnable via the Maven Exec Plugin.

### 4.1. File Structure

```text
parallel-reactor-lab/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/main/java/vn/example/core/Money.java
├── catalog/
│   ├── pom.xml
│   └── src/main/java/vn/example/catalog/TextLabel.java
├── billing/
│   ├── pom.xml
│   ├── src/main/java/vn/example/billing/Invoice.java
│   └── src/test/java/vn/example/billing/InvoiceTest.java
├── audit/
│   ├── pom.xml
│   ├── src/main/java/vn/example/audit/AuditEvent.java
│   └── src/test/java/vn/example/audit/AuditEventTest.java
└── cli/
    ├── pom.xml
    └── src/main/java/vn/example/cli/App.java
```

Edges created by **actual child `<dependencies>`**:

- `billing` uses APIs from `core`.
- `audit` uses APIs from `catalog`.
- `cli` uses APIs from both `billing` and `audit`.
- `core` and `catalog` do not depend on each other.
- All children share the same parent Maven POM.

This is a clear demonstration for `-T 2`: after processing the parent, both branches can run concurrently, and only then is `cli` built.

### 4.2. Root `pom.xml`: Aggregation and Plugin Versions

File `parallel-reactor-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>parallel-reactor-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>cli</module>
        <module>audit</module>
        <module>billing</module>
        <module>catalog</module>
        <module>core</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.0</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.3.2</version>
                </plugin>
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
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-install-plugin</artifactId>
                    <version>3.2.0</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

**Notice three points:**

1. `<modules>` intentionally lists `cli` before `core`. Maven still sorts `core` before `billing` and `billing` before `cli` because of declared dependencies.
2. `dependencyManagement` for JUnit **only manages version/scope when a child uses it**; it does not add JUnit to `core`/`catalog` or create a Reactor edge to external JUnit.
3. `pluginManagement` pins versions for plugins used by the default `jar` lifecycle; it **does not create a Maven module dependency edge**. `maven.compiler.release` is read by the Compiler Plugin to compile for Java 17.

The root `packaging=pom` has no `src/main/java` and is not a Java program. It exists to aggregate the reactor and share configuration via inheritance.

### 4.3. `core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>parallel-reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>core</artifactId>
    <packaging>jar</packaging>
</project>
```

### 4.4. `catalog/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>parallel-reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>catalog</artifactId>
    <packaging>jar</packaging>
</project>
```

These two modules depend only on the parent and **not on each other**, making them candidates to run in parallel after the parent.

### 4.5. `billing/pom.xml`: Depends on `core`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>parallel-reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>billing</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Here `core` is a **real** dependency; Maven must wait until `core` has been built sufficiently for `billing` to resolve it. JUnit is an external test dependency and not an internal Reactor node.

### 4.6. `audit/pom.xml`: Depends on `catalog`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>parallel-reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>audit</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>catalog</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

`audit` can start after `catalog` without waiting for `billing` when threads and resources permit. It also declares test-scoped JUnit with the version managed by the root's `dependencyManagement`.

### 4.7. `cli/pom.xml`: Requires Both `billing` and `audit`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>vn.example</groupId>
        <artifactId>parallel-reactor-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>billing</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>vn.example</groupId>
            <artifactId>audit</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.7.0</version>
                <configuration>
                    <mainClass>vn.example.cli.App</mainClass>
                    <classpathScope>runtime</classpathScope>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

The Exec Maven Plugin is configured only in `cli` so that after `install`, you can invoke `mvn -pl :cli exec:java`. **Do not invoke `exec:java` directly from the root across every module**, because `core`, `catalog`, `billing`, and `audit` do not contain `vn.example.cli.App` and do not need that goal.

### 4.8. `core`: `Money.java`

File `core/src/main/java/vn/example/core/Money.java`:

```java
package vn.example.core;

/**
 * Simple money calculations in integer cents.
 */
public final class Money {
    private Money() {
    }

    public static long subtotal(long unitPriceCents, int quantity) {
        if (unitPriceCents < 0 || quantity < 0) {
            throw new IllegalArgumentException(
                    "price and quantity must be nonnegative");
        }
        return Math.multiplyExact(unitPriceCents, (long) quantity);
    }
}
```

Uses integer cents to avoid floating-point rounding. `Math.multiplyExact` guards against `long` overflow by throwing an exception.

### 4.9. `catalog`: `TextLabel.java`

File `catalog/src/main/java/vn/example/catalog/TextLabel.java`:

```java
package vn.example.catalog;

import java.util.Locale;

public final class TextLabel {
    private TextLabel() {
    }

    public static String normalize(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("label must not be blank");
        }
        return value.strip().toUpperCase(Locale.ROOT);
    }
}
```

`strip`/`isBlank`/`Locale.ROOT` provide consistent output in Java 17. This class never references `Money`, reinforcing the two independent branches.

### 4.10. `billing`: `Invoice.java`

File `billing/src/main/java/vn/example/billing/Invoice.java`:

```java
package vn.example.billing;

import vn.example.core.Money;

public final class Invoice {
    private Invoice() {
    }

    public static long total(long unitPriceCents, int quantity) {
        return Money.subtotal(unitPriceCents, quantity);
    }
}
```

Because `Invoice` actually calls `Money`, `billing`'s POM declares a genuine dependency on `core`, not an artificial edge just to tweak sort order.

### 4.11. `audit`: `AuditEvent.java`

File `audit/src/main/java/vn/example/audit/AuditEvent.java`:

```java
package vn.example.audit;

import vn.example.catalog.TextLabel;

public final class AuditEvent {
    private AuditEvent() {
    }

    public static String code(String label) {
        return TextLabel.normalize(label);
    }
}
```

This class genuinely uses `catalog` and has no knowledge of `billing`.

### 4.12. `cli`: `App.java` and Stdout

File `cli/src/main/java/vn/example/cli/App.java`:

```java
package vn.example.cli;

import vn.example.billing.Invoice;
import vn.example.audit.AuditEvent;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("totalCents=" + Invoice.total(150, 2));
        System.out.println("audit=" + AuditEvent.code(" sale "));
    }
}
```

**Exact stdout from the Java program**:

```text
totalCents=300
audit=SALE
```

`cli` needs both the `billing` and `audit` branches to compile and run. If the Reactor built `cli` before `billing` or `audit`, it would fail with missing classes. Maven sorts by the dependency graph, so a full reactor invocation avoids that problem.

### 4.13. `billing`: `InvoiceTest.java`

File `billing/src/test/java/vn/example/billing/InvoiceTest.java`:

```java
package vn.example.billing;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class InvoiceTest {

    @Test
    void computesTotal() {
        assertEquals(300L, Invoice.total(150, 2));
    }

    @Test
    void rejectsNegativePrice() {
        assertThrows(IllegalArgumentException.class,
                () -> Invoice.total(-1, 2));
    }
}
```

JUnit Jupiter in `billing`'s test scope. These are **two test methods**, not new Maven modules.

### 4.14. `audit`: `AuditEventTest.java`

File `audit/src/test/java/vn/example/audit/AuditEventTest.java`:

```java
package vn.example.audit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AuditEventTest {

    @Test
    void normalizesAuditCode() {
        assertEquals("SALE", AuditEvent.code(" sale "));
    }

    @Test
    void rejectsBlankAuditCode() {
        assertThrows(IllegalArgumentException.class,
                () -> AuditEvent.code(" "));
    }
}
```

There are **two test methods** in `audit`. Across both test classes = **four JUnit test methods** in the example. `core` and `catalog` have no tests; Surefire does not fail a build merely because a module has no test class by default (provided `failIfNoTests` policy is not enabled).

## 5. Running Sequentially and in Parallel to Verify the Graph

### 5.1. Check Java/Maven First

```bash
java -version
mvn --version
```

Use **Maven 3.9.x and JDK 17+**. Under Java 17, the Java sources in section 4 compile cleanly. On the first run, Maven needs repository access to resolve JUnit, Surefire, Compiler, and Exec plugins. Plugin versions are pinned in the POM; no external services are used.

### 5.2. Sequential Baseline

From the `parallel-reactor-lab` root:

```bash
mvn -B -T 1 clean verify
```

The Reactor must build the parent and all five child modules. Observe the Reactor Build Order: `core` precedes `billing`, `catalog` precedes `audit`, and both `billing` and `audit` precede `cli`, even though `<modules>` in the root lists `cli` first.

After tests complete, Maven is expected to produce:

```text
billing/target/surefire-reports/TEST-vn.example.billing.InvoiceTest.xml
audit/target/surefire-reports/TEST-vn.example.audit.AuditEventTest.xml
cli/target/cli-1.0.0.jar
```

Surefire report filenames may vary slightly depending on plugin and test provider; inspect the XML reports to verify **4 executed tests** with zero failures or errors when the code is intact.

### 5.3. Parallel Build with Two Threads

```bash
mvn -B -T 2 clean verify
```

According to the graph:

- `parent` is processed before the children that depend on it;
- `core` and `catalog` can run concurrently;
- once `core` finishes, `billing` can start even if `catalog` has not finished yet, depending on thread availability;
- once `catalog` finishes, `audit` can start;
- `cli` starts only after both `billing` and `audit` satisfy Reactor requirements.

**These are ordering constraints, not a fixed schedule.** Logs may interleave. Depending on machine speed, downloads, and JVM startup, there is no guarantee each pair of modules starts at the exact same millisecond. Maven still preserves dependency ordering and never builds two instances of the same module in parallel.

### 5.4. Trying `-T 4` and `-T 1C`

```bash
mvn -B -T 4 clean verify
mvn -B -T 1C clean verify
```

Neither is necessarily faster than `-T 2` on this lab because after `parent`, the graph only has **two independent branches**, and `cli` is a convergence node. Higher thread counts cannot beat the critical path. Moreover, Maven startup and test fork overhead on a small project can dominate total time.

There is no standard timing output for these commands; **measure on your real machine** rather than inventing "-T 4 is 50% faster."

### 5.5. Running the CLI After Install

So the Exec Plugin can resolve sibling module dependencies when selecting only `:cli` in a separate Maven invocation, install all modules into the local repository first:

```bash
mvn -B -T 2 clean install
mvn -q -pl :cli exec:java
```

The second command selects only the `cli` project; `exec:java` reads `mainClass` from `cli/pom.xml` with the `runtime` classpath, resolving `billing`/`audit` (and transitive `core`/`catalog`) from the installed artifacts. **Exact stdout of `App` itself**, excluding Maven logs:

```text
totalCents=300
audit=SALE
```

If you run `mvn -pl :cli exec:java` **before installing** sibling artifacts, CLI may fail to resolve reactor dependencies from the local repo. In that case, run a full reactor build/install or use appropriate project selection rather than copying JARs onto a manual classpath.

### 5.6. What About Running the Java Class Directly?

The plain JAR `cli-1.0.0.jar` does not bundle runtime dependencies and has no `Main-Class` manifest entry by default. A command like:

```bash
java -cp cli/target/cli-1.0.0.jar vn.example.cli.App
```

will fail due to missing `Invoice`, `AuditEvent`, and transitive classes on the runtime classpath. That is **not a Reactor bug**, but a packaging/runtime classpath issue. `mvn -pl :cli exec:java` after `install` works because the plugin constructs the runtime classpath from the Maven dependency model.

## 6. `-T` Parallelizes Modules, Not Methods or Tests by Default

There are **three distinct layers of concurrency**:

| Layer | Controller | Unit of Parallel Execution |
| --- | --- | --- |
| Reactor modules | Maven CLI `-T N` | Maven projects not blocked by dependencies |
| Test JVM forks | Maven Surefire/Failsafe `forkCount`/`reuseForks` | Test JVM processes within a module |
| Test methods/classes | JUnit Platform config, Surefire/TestNG per provider | Test classes or methods inside one JVM/process |

`-T 2` **does not automatically enable** JUnit Jupiter parallel execution, nor does it mean each module runs only one Java thread. Each module may launch a forked JVM for Surefire, compiler JVMs/services, or external tools. Total CPU/RAM concurrency can exceed the value of `-T`.

### 6.1. `forkCount` and `-T` Must Be Budgeted Together

Suppose a module configures Surefire:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>2</forkCount>
        <reuseForks>true</reuseForks>
    </configuration>
</plugin>
```

This is a **module-level Surefire configuration snippet**, not present in the lab's default runnable POM. If multiple Maven modules are in the `test` phase simultaneously, each module can spawn test fork(s), pushing total JVM processes and heap usage far above an intuitive "-T only uses 2 threads."

When test classes share DBs, ports, or files, concurrency causes collisions. Apache Surefire docs discuss `forkCount`, `reuseForks`, and `${surefire.forkNumber}` for per-fork working directories or ports where appropriate. Consult the plugin docs for exact `forkNumber` behavior across modules and forks rather than hardcoding port offsets blindly.

### 6.2. Why Is `forkCount=0` Especially Risky?

Surefire documentation warns against combining parallel Maven reactor builds with non-forked test execution (`forkCount=0` in many configurations) because concurrent Maven builder threads inside the same process can collide on **JVM system properties** and global test state. Shared settings such as `basedir`, system properties, locale/timezone, or logging configurations are prone to races.

Instead of turning on `-T 8` and eliminating forks to "save RAM," evaluate isolation, JVM counts, and test runner setup. If tests genuinely must run inside the Maven JVM, keep the build sequential or redesign the test lifecycle carefully.

### 6.3. JUnit Jupiter Parallelism Is Not Enabled Simply by Surefire Parallel Settings

In JUnit 5/6, parallel test execution is controlled via **JUnit Platform configuration**; Surefire's `parallel` properties from JUnit 4/TestNG are not equivalent drop-in settings across every JUnit Platform version. Most projects start with JUnit 5 tests running sequentially within a module, while still gaining **concurrency across modules** when `-T` is enabled.

When you need to parallelize unit tests inside a single module, consult **JUnit Jupiter Parallel Execution** docs and make tests thread-safe first rather than expecting `-T` to do it.

## 7. Plugin Thread Safety: `@threadSafe` Cannot Be Ignored

Maven Core supports parallel reactor builds, yet an individual plugin/goal (**Mojo**) might touch global state or external tools unsafely when invoked concurrently across modules. The Maven plugin descriptor carries a **`threadSafe`** flag per goal; when a parallel session includes goals **not marked thread-safe**, Maven 3 prints a warning.

The warning typically conveys:

```text
Your build is requesting parallel execution, but this project
contains plugin(s) that have goals not marked as thread-safe.
```

This is a **message description**, not output captured from the lab. If you see this warning, **do not ignore it merely because the build succeeded once**. Check the plugin/goal name, plugin version, and documentation. Upgrade to a confirmed thread-safe version, run sequential and parallel builds repeatedly, and inspect outputs; if needed, move unsafe goals to a sequential stage.

### 7.1. `@threadSafe` Is Only Part of Real-World Safety

Even a plugin marked `threadSafe` can still fail due to unisolated **external systems**:

- Two modules point to the same `../target/generated.xml` and write concurrently.
- A plugin holds an unsynchronized static mutable field or singleton.
- Two test JVMs both bind port `8080`.
- Integration tests share one database schema and wipe each other's data.
- Multiple modules share one Docker container name or working directory.
- Test runners write to `/tmp/result.txt` with the same filename.
- A third-party library/plugin cache file is written unsafely.
- A generator writes files into a shared folder instead of each module's `${project.build.directory}`.

**Thread-safe code does not guarantee isolated tests.** Eliminate shared mutable singletons and verify actual side effects.

### 7.2. Better Remedies Than Disabling `-T` Globally

- Keep plugin outputs scoped under each module's **`${project.build.directory}`**.
- Use isolated temporary directories, such as JUnit `@TempDir` for filesystem tests.
- For integration tests, allocate dynamic ports or dedicated port ranges and isolated service instances.
- Give each module its own schema/database, or serialize integration stages that must share a DB.
- Apply **resource locks** or test-framework isolation where needed.
- Pin plugin versions and verify documented goal thread safety.
- Avoid mutating JVM/global system properties in concurrently running tests.
- When a goal must produce one aggregated artifact, move it to an **aggregator/final reporting stage** after modules complete instead of letting modules overwrite one file.

When safety cannot be guaranteed, sequential **`mvn -B clean verify` is the right engineering choice**; speed is never worth corrupted artifacts.

## 8. `-pl`, `-am`, `-amd`, and `-rf` Change Which Subgraph Is Built

Increasing `-T` and narrowing the **set of Reactor nodes** are two orthogonal ways to save time:

- `-pl` / `--projects`: select only the specified modules.
- `-am` / `--also-make`: add **required upstream reactor dependencies** of the selected modules.
- `-amd` / `--also-make-dependents`: add **downstream modules that depend on** the selected modules.
- `-rf` / `--resume-from`: resume building the reactor from a module after a failure or at a chosen point.
- `-N` / `--non-recursive`: build only the current POM/module without descending into modules; not useful for measuring parallel reactors.
- `-T`: sets the maximum number of modules scheduled in parallel **within the selected set**; it does not choose which modules run.

### 8.1. Building CLI and Its Dependencies

```bash
mvn -B -T 2 -pl :cli -am clean verify
```

Selects `cli` and pulls in its required reactor dependencies: `billing` and `audit`, which in turn require `core`/`catalog` and the root parent. Thus, in this lab, the build covers most/all of the graph needed for CLI. Never run `mvn -pl :cli clean verify` on a fresh checkout and rely on stale JARs in the local repo as a "workaround."

### 8.2. Building `core` and Downstream Dependents

```bash
mvn -B -T 2 -pl :core -amd verify
```

This selects `core` and downstream dependents such as `billing` and `cli`, **but `cli` also depends on the `audit` branch, which is not upstream of `core`**. If `audit`/`catalog` artifacts are not already in the repository and are excluded from selection, dependency resolution may fail. This shows why `-amd` is not equivalent to `-am` or "everything needed to build the whole project."

When you need to verify every module from clean source, run the full reactor `mvn -T 2 clean verify` or select targets with `-am` appropriately.

### 8.3. Resuming After a Module Failure

```bash
mvn -B -T 2 -rf :billing verify
```

`-rf` resumes along the build's Reactor order/scope and does not automatically rebuild upstream modules that succeeded earlier. If an earlier multi-module session did not reach `install`, a new resume run may fail to find upstream artifacts in the local repo, especially if the workspace was cleaned.

Hence, for clean CI jobs, **a full reactor `clean verify` is usually more reliable**. Use resume only when upstream artifacts are known to be present and up to date. Resume does not fix broken dependency graphs and should not be blindly copy-pasted across different working directories or settings.

## 9. Build Failures and `-ff` / `-fae` / `-fn` Under `-T`

The Maven Reactor offers three failure policies:

| Flag | Meaning | Use in CI |
| --- | --- | --- |
| `-ff` / `--fail-fast` | Stop scheduling further work soon after a module fails (default) | Good for fast failure feedback |
| `-fae` / `--fail-at-end` | Continue independent modules that can still build, fail at the end | Useful to collect multiple independent errors in one run |
| `-fn` / `--fail-never` | Continue despite failures and may return exit code 0 | **Never use as a release gate** |

Example:

```bash
mvn -B -T 2 -fae clean verify
```

If `billing` fails, `cli` (which depends on `billing`) lacks a valid artifact and gets skipped or cannot build successfully; **`audit`** and other independent modules can still proceed. The final Reactor Summary may show `SUCCESS`, `FAILURE`, and `SKIPPED` accordingly. `-fae` does not fake dependency success so dependents can build.

With `-ff` while several modules are already active, in-flight tasks may still print logs or finish cleanup; do not assume every JVM terminates instantaneously at the first error line.

`-fn` is dangerous: exit code may be 0 despite module failures, causing CI to report a false green. Never combine `-fn` with deployment or release gates.

## 10. Choosing Thread Count Based on CPU, RAM, and Workload

Never apply a single `-T` number to every repository. Consider three workload profiles:

1. **CPU-bound:** `javac`, static analysis, bytecode transforms; pushing threads beyond effective vCPUs causes contention.
2. **Memory-bound:** multiple Surefire fork JVMs, compiler workers, or heap-hungry plugins. High `-T` easily causes OOM even before CPU hits 100%.
3. **I/O/network-bound:** dependency downloads, file generation, container startup, remote metadata. Modest concurrency hides latency, while excessive threads cause lock contention or HTTP 429 errors from artifact repositories.

**Practical rule:** start sequentially, then test `-T 2`, `-T 1C`, and at most enough threads to cover graph branches. Monitor elapsed time, CPU load, RSS/heap, test fork count, I/O wait, network, flaky test frequency, and output correctness. Only increase when measurements prove a net gain.

### 10.1. Benchmarking on Linux/macOS

```bash
time mvn -B -T 1 clean verify
time mvn -B -T 2 clean verify
time mvn -B -T 4 clean verify
```

Do not judge from a single run. Run multiple iterations under **identical source, JDK, profiles, settings, and a warmed dependency cache**, avoiding comparing a download-heavy run against a cached run. Measure median/p95 in CI on large repos. While benchmarking, avoid background jobs that alter CPU/I/O and ensure no two Maven processes **write to the same target directory concurrently**.

### 10.2. Benchmarking on Windows PowerShell

```powershell
$serial = Measure-Command {
    mvn.cmd -B -T 1 clean verify | Out-Host
}
$parallel = Measure-Command {
    mvn.cmd -B -T 2 clean verify | Out-Host
}
"serial_seconds=" + $serial.TotalSeconds
"parallel_seconds=" + $parallel.TotalSeconds
```

Note: PowerShell `Measure-Command` measures wall-clock time; `Out-Host`/redirection adds its own overhead, so keep measurement identical across both commands. Results depend on the host machine; this lesson does not invent fake benchmark numbers as actual output.

### 10.3. Defining Measured Speedup

```text
speedup = elapsed_serial / elapsed_parallel
efficiency = speedup / number_of_build_threads
```

If `elapsed_parallel` exceeds `elapsed_serial`, speedup is below 1—not a failure of the Maven scheduler, but data showing the current graph, workload, or resources do not benefit from that `-T` value.

Do not measure only total CPU time and declare the build "faster"; users care about **wall time** until Reactor Summary completes with valid outputs.

## 11. Reading Maven Logs Under `-T`

Logs typically include:

- A line confirming Maven is using the multi-threaded builder and its thread count.
- `Reactor Build Order`, which is a **valid topological order**, not an exact start/completion schedule for each module.
- Plugin log segments **interleaved** across concurrently executing modules.
- `Reactor Summary` at the end showing each module's status (succeeded/failed/skipped) and total build elapsed time.

Do not rely on printed `INFO` line order to deduce the graph, especially when Surefire JVM forks and plugin logs flush asynchronously. To verify graph edges, **inspect effective module POMs and `dependency:tree`**; to diagnose races, compare `-T 1` and `-T 2` on identical source and audit shared outputs/resources.

### 11.1. Aggregator Plugins and Global Tasks

Some goals are **aggregators** (collecting data across the whole reactor or producing one combined report artifact). They may coordinate or serialize differently from per-module goals, and invoking them in a phase across multiple modules can reduce concurrency or corrupt outputs. Structure reporting cleanly:

```text
Stage 1: -T 2 clean verify    # per-module compile/test/package
Stage 2: reporting goal      # aggregate/coverage/report with the right plugin
Stage 3: deployment approval # if release policy applies
```

Do not blindly apply Stage 2 to every plugin; read each goal's documentation on `aggregator`, `threadSafe`, phase binding, and output path. For example, JaCoCo `report-aggregate` or a reactor-wide code generator is not automatically parallel-safe simply because Maven accepts `-T`.

## 12. Shared Resources: Common Cause of Flaky Parallel Builds

Even when the Reactor orders POM dependencies correctly, two independent modules can still contend over resources **outside the Maven dependency graph**.

| Shared Resource | Common Failure | Remedy |
| --- | --- | --- |
| Fixed TCP port `8080` | `BindException: Address already in use` | Dynamic ports or per-module/fork ports |
| Shared `test` database schema | Unique constraint/cleanup deletes sibling data | Isolated schema/DB or sequential IT stage |
| File `/tmp/report.json` | Overwritten/truncated/corrupt output | `@TempDir`, module-scoped file path |
| Shared Docker container name | Container name conflict/stale service | Unique namespace/job ID |
| Shared generated-sources dir outside modules | Plugin A deletes Plugin B's files | Output under each module's `${project.build.directory}` |
| System properties in non-forked tests | Races altering `user.dir`/`basedir` | Fork test JVMs; avoid arbitrary global mutations |
| Remote service rate limits | HTTP 429/timeouts | Limit concurrency, use mocks/service quotas |
| Shared Maven local repo across CI jobs | Lock contention/corruption from non-Maven tools | CI isolation/caching policy; never share `target` |
| Timestamp/random resource generators | Non-reproducible build outputs | Stable inputs/`outputTimestamp` and deterministic generators |
| Hardcoded test fixtures | Intermittent assertion failures by timing | Isolated fixtures, idempotent setup/teardown |

**Adding `-T` creates no new edges for shared DBs, ports, or files.** Maven knows only what is declared in the reactor/POM. If two tests have an implicit dependency through an external resource, that is a test or pipeline design bug requiring explicit resource isolation or deliberate serialization.

### 12.1. Verifying Stability, Not Just One `BUILD SUCCESS`

Before enabling parallel builds in CI, a repo should:

1. Run sequential `mvn -B clean verify` as a baseline.
2. Run `mvn -B -T 2 clean verify` repeatedly on a clean target.
3. Compare test counts, failures, errors, and skipped tests in Surefire/Failsafe XMLs.
4. Verify artifacts come from current sources without stale leftovers.
5. Stress-test suites involving ports or databases in isolated environments.
6. If a race appears, test `-T 1` to separate concurrency issues from deterministic bugs.
7. Check plugin warnings and upgrade when thread-safe releases are available.
8. Roll out to production/release pipelines only after both quality and performance are proven.

## 13. Java 17 Example: Confirming Zero Data Races in Business Code

All demo classes in section 4 use **stateless** methods and write no files or system properties. Thus, the business logic itself introduces no shared mutable state across modules; the build still relies on plugins and the test toolchain, but the illustrative workload contains no external resource conflicts.

You can run the Java main repeatedly after `install`:

```bash
mvn -q -pl :cli exec:java
mvn -q -pl :cli exec:java
```

Both runs are expected to print:

```text
totalCents=300
audit=SALE
```

**Identical program stdout does not prove JAR files are byte-identical** across builds. For reproducible build verification, compare hashes of the built artifacts with `sha256sum`/`Get-FileHash` or Maven Artifact Plugin against a preserved reference. This lesson covers performance + Reactor; do not mistake matching stdout for supply-chain verification.

### 13.1. Script to Verify Artifact Presence Across Multiple Modules

Linux/macOS after `mvn clean verify`:

```bash
for module in core catalog billing audit cli; do
    test -s "$module/target/$module-1.0.0.jar"
done
test -s "billing/target/surefire-reports/TEST-vn.example.billing.InvoiceTest.xml"
test -s "audit/target/surefire-reports/TEST-vn.example.audit.AuditEventTest.xml"
```

The snippet uses POSIX shell variable `$module`. You can add XML parsing to assert `tests=2` per module, though **do not treat XML presence alone as proof tests passed** if the build exited non-zero.

Windows PowerShell:

```powershell
foreach ($module in @("core", "catalog", "billing", "audit", "cli")) {
    $file = "$module\target\$module-1.0.0.jar"
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Missing JAR: $file"
    }
}
"All five module JARs exist."
```

These JARs contain Maven metadata inside; the source does not build a fat executable JAR. To run the CLI via the Maven-managed runtime classpath, keep using `mvn -pl :cli exec:java` after `install` as shown in section 5.

## 14. Tuning in CI: Never Let `-T` Exceed Runner Resources

An "8 CPU" CI runner may share CPU quota across multiple jobs; meanwhile each parallel Maven module spawns Java compilation, Surefire processes, and heap allocations. Hence, effective thread count depends on **quotas and test configuration**, not host marketing labels or logical core count alone.

### 14.1. Minimal CI Configuration

Example **shell fragment** for a Linux job with checked-out source and Maven/JDK 17 already provisioned:

```bash
#!/usr/bin/env sh
set -eu

java -version
mvn --version

mvn -B --no-transfer-progress -T 2 clean verify
```

The script does not install JDK/Maven, authenticate to repositories, or launch external parallel jobs. For projects with Maven Wrapper, use `./mvnw -B --no-transfer-progress -T 2 clean verify` to pin the Maven distribution. Maven Wrapper **does not install the JDK**, so the runner must still supply the toolchain.

### 14.2. When CI Runs Multiple Concurrent Jobs

Suppose CI runs **3 Maven jobs concurrently**, each using `-T 4`, and each module has `forkCount=2`. Active JVM processes and CPU competitors can climb dramatically even though each job says "4 threads." Manage limits at **both the CI job level and the Maven thread level**, accounting for Surefire/Failsafe forks and Docker/DB services.

Do not blindly assert "3 x 4 x 2 = 24 CPU cores required"; forks represent competing processes whose actual CPU draw depends on the workload. Measure peak memory, OOMKills, GC pauses, and total pipeline elapsed time rather than inspecting one job in isolation.

### 14.3. When Should Stages Be Split?

- **Fast unit build:** `-T 2 clean verify` with stateless unit tests.
- **Integration tests with shared resources:** run sequentially or allocate isolated resources per module.
- **Aggregator reporting:** run after modules per goal/plugin semantics.
- **Release/signing/deploy:** run only when artifact completeness and policy checks pass; do not enable `-T` blindly if plugin/signing workflows have not been verified safe.

Splitting stages does not mean all integration tests must be sequential; they can still run in parallel if properly isolated. Just never turn on `-T` for "faster CI" and then blame data races on Maven Core.

## 15. Comparing `-T` with JUnit Parallelism and CI Matrices

Suppose a single `integration-tests` module has 500 test methods. `-T 8` adds concurrency only if **other independent Maven modules** are running at the same time; it **does not** distribute those 500 methods across 8 threads inside one module. To speed up a single-module suite, use:

- JUnit Jupiter parallel configuration (when tests are thread-safe).
- Surefire/Failsafe fork/parallel capabilities per provider and plugin version.
- Splitting test suites logically across modules or a CI matrix, without creating fake dependencies.
- Test sharding/tooling with a clear result-collection contract.

A CI matrix runs multiple Maven commands in **independent** processes or containers. That concurrency lives outside the Reactor; if jobs share a workspace/`target`, local ports, DB schema, or writable local repository, they can race. Do not confuse it with `-T` inside a single Maven process.

### 15.1. Maven Daemon (`mvnd`) Is Not `-T` Syntax

The Apache Maven wiki mentions **mvnd** as an alternative approach with a persistent daemon and its own logging/scheduler behavior. If your organization uses `mvnd`, evaluate its concurrency flags and support matrix independently; **do not assume `mvn -T 2` and every `mvnd` command behave identically in output, logging, or performance**.

In this lesson, all primary commands target standard **Apache Maven 3.x CLI**.

## 16. Common Mistakes

| Mistake | Why It Is Wrong | Correct Practice |
| --- | --- | --- |
| Setting `-T 16` on a single Java module | No parallel reactor nodes ready | Use compiler/test-level tuning or keep serial |
| Assuming `<modules>` list order is fixed | Reactor sorts by instantiated edges | Declare real dependencies; inspect Reactor Build Order |
| Putting an artifact in `dependencyManagement` expecting an edge | `dependencyManagement` does not instantiate a dependency | Declare actual child `<dependencies>` |
| Expecting `cli` to build before `core` because root lists `cli` first | POM list order yields to the dependency graph | Declare proper module dependencies; Maven sorts |
| Assuming `-T` runs JUnit methods concurrently | Module concurrency differs from test parallelism | Configure JUnit/Surefire at the proper layer |
| Enabling `-T` with non-forked tests sharing properties | Global JVM state races easily | Fork tests, isolate, or run sequentially |
| Ignoring "plugin not thread-safe" warnings | Plugins can race even if one build passes | Upgrade plugins, audit goal `threadSafe`, stress test |
| Two modules writing to shared `target/report.xml` | Scheduler cannot see implicit file dependencies | Point outputs to module-local paths |
| Integration tests binding the same port 8080 | Parallel modules collide on the port | Use dynamic or per-module ports |
| Copying JARs to local repo instead of declaring dependencies | Hides the graph and breaks reproducibility | Declare module dependencies in the POM |
| Thinking `-pl :core -amd` builds the full graph | Downstream modules may need another upstream branch | Use full reactor or `-pl :cli -am` |
| Running `-rf` after a fresh clean missing upstream JARs | Resume does not rebuild all upstream modules | Run a clean full reactor if unsure |
| Using `-fn` in CI | Can exit 0 despite module failures | Use `-ff` or `-fae`, check exit codes |
| Scaling threads by logical CPUs without checking RAM | OOM, test fork/GC contention | Benchmark within actual resource quotas |
| Comparing cold-cache serial vs. warm-cache parallel | Downloads skew the comparison unfairly | Warm cache or control downloads equally |
| Publishing after a single parallel PASS | Races/flaky tests may appear intermittently | Repeat runs and maintain a serial baseline |
| Sharing caches between builds using the same `target` | Two Maven processes overwrite outputs | Isolate workspaces/outputs and caches per policy |
| Splitting modules artificially just for "more nodes" | Increases complexity and startup overhead | Split along genuine domain boundaries |

### 16.1. Debugging Workflow When a Build Fails Only Under `-T`

1. Record exact Maven/JDK versions, `-T`, modules, and active profiles.
2. Reproduce sequentially with `mvn -B clean verify`.
3. Test `mvn -B -T 2 clean verify` and note which modules fail or get skipped.
4. Inspect warnings about plugin goals not marked `threadSafe`.
5. Check declared inter-module dependencies: is a required edge missing?
6. Identify shared files, ports, databases, containers, or system properties.
7. Inspect Surefire/Failsafe `forkCount` and test parallel settings.
8. Switch to module-specific temp paths, ports, and DB schemas.
9. Compare serial vs. parallel test reports, artifacts, and logs on the same commit.
10. Reduce concurrency or isolate integration/reporting stages if unsafe.
11. Run repeated iterations to confirm flaky races are gone.
12. Apply `-T` to CI/release only after both correctness and performance are verified.

## 17. Practice Exercises and Answers

**Exercise 1.** Six modules form a chain `a -> b -> c -> d -> e -> f`. Does running `-T 8` build 8 modules simultaneously?

**Answer:** No. Each module must wait for its immediate predecessor; graph width along the dependency chain is one ready node most of the time.

**Exercise 2.** Root lists `cli` before `core`, yet `cli` transitively depends on `core`. Which module must build first?

**Answer:** `core` before `billing` before `cli`. Declared inter-module dependencies take precedence in reactor sorting over `<modules>` listing order.

**Exercise 3.** `core` and `catalog` have no mutual dependencies. Does `-T 2` guarantee they start at the exact same instant?

**Answer:** No. They are **eligible** to run concurrently, while actual scheduling depends on the ready set, parent build, worker availability, I/O, and JVM startup.

**Exercise 4.** Does `-T 4` make `@Test` methods in `InvoiceTest` run in parallel?

**Answer:** No. `-T` parallelizes Maven modules; test-level parallelism is controlled by Surefire/JUnit/TestNG per provider.

**Exercise 5.** Parent `dependencyManagement` declares `core`'s version, while child `billing` does not declare a dependency on `core`. Does the Reactor automatically add a `core -> billing` edge?

**Answer:** No. `dependencyManagement` only manages configuration; it does not create an instantiated project dependency.

**Exercise 6.** Running `mvn -pl :core -amd verify` in a clean repo where `cli` needs `audit`. Why might it fail?

**Answer:** `-amd` selects downstream dependents, and does not automatically pull in the `audit`/`catalog` branch needed by `cli` if those artifacts are missing from the local repo.

**Exercise 7.** Two test modules both bind `localhost:8080` and fail only under `-T 2`. Did the Maven Reactor sort incorrectly?

**Answer:** Not necessarily. They may be independent in the POM yet collide on an external port; use port/service isolation or separate stages.

**Exercise 8.** A plugin goal is not marked `threadSafe`, yet `-T 2` passes once. Is it safe for release?

**Answer:** Not yet. Review plugin docs/version, shared state, repeated stress tests, and output correctness.

**Exercise 9.** Does `-T 1C` on an 8-vCPU runner guarantee 8 modules run concurrently?

**Answer:** No. It sets concurrency from the CPUs Maven detects, while ready modules and resource limits govern actual concurrency.

**Exercise 10.** Does `-fae` allow `cli` to build successfully even if `billing` fails?

**Answer:** No. Dependents of a failed module cannot succeed validly; unrelated modules may proceed and the final build still fails.

**Exercise 11.** Two Maven builds print identical `totalCents=300` stdout; does that prove the output JARs are byte-identical?

**Answer:** No. To verify reproducibility, compare bytes/digests/attached artifacts from identical inputs.

**Exercise 12.** Adding threads increased elapsed build time. What should you do?

**Answer:** Measure CPU, RAM, disk I/O, test forks, reactor width, and critical path; reduce `-T` or optimize bottlenecked dependencies/tests instead of adding more threads.

## 18. Checklist Before Enabling `-T` on a Real Project

- [ ] Confirmed Maven 3.x usage and understood `-T N` / `-T nC` syntax.
- [ ] Inspected full Reactor modules, declared dependencies, and parent/plugin/extension edges.
- [ ] Not relying on `dependencyManagement` or `<modules>` order as dependency edges.
- [ ] Identified graph width and critical path; understand why threads cannot exceed graph constraints.
- [ ] Established a `mvn -B clean verify` baseline and consistent elapsed-time measurement.
- [ ] Started from `-T 2`; use `-T 1C` only when CPU/RAM/I/O and test forks fit comfortably.
- [ ] Not confusing `-T` with Surefire/JUnit method parallelism.
- [ ] Checked `@threadSafe` warnings and plugin versions/goal descriptors.
- [ ] Verified test/resource isolation: ports, DBs, files, containers, JVM properties.
- [ ] Verified multi-module POM dependencies; CLI never relies on stale artifacts to "fill gaps."
- [ ] Used `-pl/-am/-amd/-rf` within proper scope so CI never skips required modules.
- [ ] Defined `-ff`/`-fae` policy clearly; never use `-fn` to mask build failures.
- [ ] Benchmarked multiple runs with identical source/JDK/settings/cache policy, recording median and failure rate.
- [ ] Compared parallel build test reports and artifacts against the serial baseline.
- [ ] Verified `-T` compatibility for release, signing, and aggregate reporting.
- [ ] Sized CI accounting for concurrent jobs, Maven threads, Surefire forks, and memory.
- [ ] Kept serial builds where safety is unverified; prioritized correctness and reproducibility over speed.
- [ ] Verified the demo run prints `totalCents=300` and `audit=SALE` with all four unit tests passing.

## 19. Official Documentation

- [Apache Maven — Parallel builds in Maven 3](https://cwiki.apache.org/confluence/display/MAVEN/Parallel+builds+in+Maven+3)
- [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — CLI Options Reference](https://maven.apache.org/ref/3.9.9/maven-embedder/cli.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Surefire — Fork Options and Parallel Test Execution](https://maven.apache.org/surefire/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html)
- [Apache Maven Surefire — Test Goal Parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html)
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)
- [JUnit 5 — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution)
