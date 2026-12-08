# Thread Safety and Considerations When Maven Goals Run in a Parallel Reactor

## 1. The Problem: `mvn verify` Succeeds, Yet `mvn -T 2 verify` Fails Intermittently

A Maven project has three modules: `common`, `alpha`, and `beta`. Both `alpha` and `beta` depend on `common`, yet do not depend on each other. The sequential command:

~~~bash
mvn -B -ntp clean verify
~~~

succeeds. When sped up with:

~~~bash
mvn -B -ntp -T 2 clean verify
~~~

the build occasionally fails with `AccessDeniedException`, overwritten reports, corrupted files, tests unable to bind a port, or one module's artifact containing another module's content.

Jumping straight to "Maven parallel mode is broken" is rarely accurate. You must separate **Reactor scheduling** from the **thread safety of Maven goals (Mojos)**, library dependencies used by a goal, shared global state, and resources external to the Maven process.

Lesson objectives:

1. Understand `-T`, the Reactor dependency graph, and the conditions under which two modules run concurrently.
2. Understand the true meaning of `@Mojo(threadSafe = true)` and the "not marked as thread-safe" warning.
3. Distinguish a thread-safe *Mojo implementation* from **the entire build pipeline** being safe under parallel execution.
4. Design goals writing output to **module-specific build directories**, avoiding shared mutable statics, singletons, files, or ports.
5. Run a Maven 3.9+/Java 17/JUnit 5 lab with genuinely independent modules and an optional custom Maven Mojo.
6. Diagnose failures appearing only under `-T`, decide how to serialize or cap concurrency, stress-test, and verify outputs.

**Core principle:** `threadSafe=true` is a claim that a goal can be invoked concurrently; **it provides no locks, does not isolate files automatically, does not make unsafe libraries safe, and does not guarantee a deterministic build**.

## 2. At What Level Does Maven Parallel Reactor Operate?

The Reactor collects Maven projects in a multi-module build, computes the dependency graph, and schedules the build. Maven 3 can run independent modules concurrently when `-T` is used.

Example:

~~~text
                 reactor-root (packaging=pom)
                            |
                      common (jar)
                       /       \
                      v         v
                alpha (jar)   beta (jar)
~~~

`alpha` and `beta` depend on `common`. Therefore Maven must finish the required work on `common` before letting consumers proceed; afterward `alpha` and `beta` can run concurrently when worker threads are available.

That **does not** mean Maven automatically runs **two goals inside the same module** concurrently in arbitrary order. Lifecycle phases/goals for a single project still follow required ordering, while **goals of two different projects** may be invoked at the same time.

### 2.1. `-T` Is the Reactor Worker Count, Not a Java Compiler Flag

~~~bash
mvn -T 2 clean verify
mvn -T 4 clean verify
mvn -T 1C clean verify
mvn -T 1.5C clean verify
~~~

- `-T 2`: up to two build threads per CLI setting.
- `-T 4`: four threads for the parallel Reactor.
- `-T 1C`: approximately one build thread per CPU core detected by Maven.
- `-T 1.5C`: multiplies core count by 1.5, potentially creating more workers than cores.

If you specify many threads yet have only one module or a linear dependency chain, actual concurrency remains low. `-T 8` cannot conjure eight independent modules out of a single-branch graph.

Run sequentially as a baseline:

~~~bash
mvn -B -ntp clean verify
~~~

You can pass `-T 1` for a single-worker parallel build, though **removing `-T` completely** gives the clearest baseline against standard sequential execution.

### 2.2. `<modules>` Does Not Replace `<dependencies>`

~~~xml
<modules>
    <module>common</module>
    <module>alpha</module>
    <module>beta</module>
</modules>
~~~

This list tells Maven which projects are aggregated. For `alpha` or `beta` to use classes from `common`, the consumer POM must declare an actual dependency on `common` with the right GAV.

If a dependency edge is omitted, the Reactor may run a module before required classes are ready; adding threads exposes a missing configuration that was already latent even when sequential builds "passed by luck" via local cache.

## 3. Three Levels of Independence to Keep Separate

| Level | Unit Considered | Example |
| --- | --- | --- |
| Reactor parallelism | Maven module | `alpha` and `beta` build simultaneously |
| Plugin/Mojo thread safety | Goal invocations inside the same Maven process | `audit:report` in `alpha` and `beta` do not contend over state |
| Test parallelism | JUnit tests/forks/threads | Surefire runs tests concurrently per its own config |

Running `mvn -T 2 verify` **does not automatically enable JUnit parallel execution within a single module**. However, if two modules both have Surefire executions, two test suites can execute simultaneously under two module build threads, usually in two forked JVMs.

This is why a unit test suite that "passes sequentially" can fail under `-T` even though `surefire:test` itself is marked thread-safe: **your tests** may contend over the same TCP port, database schema, or temporary file.

Conversely, enabling parallel JUnit inside one module does not turn on multi-module Reactor parallelism. Both knobs must be designed and tested independently.

## 4. What Is a Mojo and What Does `@Mojo(threadSafe=true)` Mean?

A Maven plugin can provide multiple **goals**. Each goal is typically implemented by a **Mojo class** extending `org.apache.maven.plugin.AbstractMojo` with an `execute()` method.

With Maven Plugin Tools Java Annotations:

~~~java
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.LifecyclePhase;

@Mojo(
    name = "module-report",
    defaultPhase = LifecyclePhase.PROCESS_CLASSES,
    threadSafe = true
)
public final class ModuleReportMojo extends AbstractMojo {
    // Full runnable details in section 12.
}
~~~

This is an **illustrative fragment**, not a standalone Java file. When Maven Plugin Plugin generates the plugin descriptor, `threadSafe` appears in the **goal's** metadata, such as `<threadSafe>true</threadSafe>` in `META-INF/maven/plugin.xml`.

By API definition, the annotation states the plugin author asserts the goal **safely supports concurrent invocation in parallel builds**. It is not a directive saying "run this goal in parallel," not Java `synchronized`, not a file-locking mechanism, and not an automated check proving the implementation is bug-free.

### 4.1. `@Mojo(threadSafe=false)` Does Not Guarantee Maven Blocks the Goal

The annotation default is `false`. In Maven 3 parallel builds, if the execution plan includes goals not marked safe, Maven typically **prints a warning and continues the build**. Therefore never expect Maven 3 to automatically serialize every unsafe goal.

The message usually reads along the lines of:

~~~text
Your build is requesting parallel execution,
but this project contains plugin goals
not marked as thread-safe to support parallel execution.
~~~

**This is a warning, not necessarily a build error.** An unannotated goal might happen to work in the current setup, yet carries no guarantee from the plugin author. Conversely, an annotated goal with a buggy implementation can still race.

Never silence the warning by adding `threadSafe=true` without auditing libraries, static state, shared resources, and running concurrency tests.

### 4.2. `aggregator=true` Is Something Else

~~~java
@Mojo(
    name = "aggregate-report",
    aggregator = true,
    threadSafe = false
)
~~~

`aggregator` describes **operating over the full project set/aggregation**, whereas `threadSafe` describes concurrency safety. An aggregator goal does not automatically become a global mutex, nor does it guarantee "runs only once even if bound in every child."

When authoring an aggregator goal, examine **how the goal is invoked, its bound phase, root project selection, execution strategy**, and Maven major version. If an aggregating goal reads reports from every module, ensure producer modules have finished before aggregation, or place aggregation in a separate step after the Reactor.

## 5. What State Must a Safe Mojo Inspect?

To evaluate thread safety, do not look only at the Mojo class. Inspect every state touched by `execute()` and its dependencies:

1. Mutable `static` fields in the Mojo or helper classes.
2. Singletons supplied via Plexus/JSR-330 dependency injection.
3. Unsynchronized collections, caches, builders, and formatters.
4. `System.setProperty`, default locale/timezone, or JVM-wide state.
5. Shared working directory, shared output file paths, or the root `target/`.
6. Files written via `FileWriter`, `Files.writeString`, or non-atomic streams.
7. Temporary directories using fixed names (`/tmp/report`, `build/output.json`).
8. Logs and global counters.
9. Mutated Maven session/repository metadata or project models.
10. External systems: TCP ports, database schemas, Docker containers, remote endpoints, credentials, test fixtures.
11. Child processes spawned by `ProcessBuilder`, shell scripts, and non-thread-safe tools.
12. Plugin libraries holding their own classloader/caches, especially shared mutable singletons.
13. Build outputs and attached artifacts pointing to the same path across multiple modules.
14. Read/write file ordering across goals in different phases.

**Real boundary:** A goal is not safe just because it "runs quickly" or "has no `static` fields in the Mojo class"; third-party helpers or external state can still race.

## 6. Common Mistake: Writing Every Module to the Same File

A problematic implementation:

~~~java
// ANTI-PATTERN: do not use when running a parallel reactor.
Path report = Path.of("reports", "report.txt");
Files.writeString(report, content);
~~~

If each `execute()` happened to get a different working directory, it might accidentally create separate files; but when a plugin fixes `rootDirectory/reports/report.txt`, or the Maven launcher/CI uses a shared working directory, `alpha` and `beta` overwrite the exact same path.

Possible failures:
- `FileAlreadyExistsException`.
- `AccessDeniedException` on Windows.
- Truncated or partial reports.
- `alpha`'s report overwritten by `beta`.
- "Last writer wins" while CI still reports `BUILD SUCCESS`.
- Highly flaky behavior driven by thread scheduling.

**Solution:** use `${project.build.directory}` injected by Maven for the **current module**, and write files beneath it.

~~~java
// FRAGMENT: buildDirectory is injected per module POM.
Path report = buildDirectory.toPath()
        .resolve("thread-audit")
        .resolve("report.txt");
~~~

Module `alpha` uses `alpha/target/thread-audit/report.txt`, while `beta` uses `beta/target/thread-audit/report.txt`. Per-module outputs **eliminate one class of file contention**, though they do not automatically prove every other dependency is thread-safe.

## 7. Maven 3.9+/Java 17 Lab: A Project with Two Genuinely Parallel Modules

Create the demonstration project:

~~~text
parallel-reactor-lab/
├── pom.xml
├── common/
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/example/parallel/common/MathTwice.java
│       └── test/java/com/example/parallel/common/MathTwiceTest.java
├── alpha/
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/example/parallel/alpha/AlphaApp.java
│       └── test/java/com/example/parallel/alpha/AlphaAppTest.java
└── beta/
    ├── pom.xml
    └── src/
        ├── main/java/com/example/parallel/beta/BetaApp.java
        └── test/java/com/example/parallel/beta/BetaAppTest.java
~~~

`common` is upstream of `alpha` and `beta`. The two consumers are independent, so Maven Reactor can build them concurrently. Java sources write no shared files or ports; this initial lab proves parallel builds work cleanly before introducing a custom Mojo.

**Prerequisites:** Maven 3.9+, JDK 17+, and access to download Maven plugins/JUnit from artifact repositories. POMs pin Java 17–compatible versions.

## 8. Complete Root `pom.xml`

Create `parallel-reactor-lab/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.parallel</groupId>
    <artifactId>parallel-lab-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>common</module>
        <module>alpha</module>
        <module>beta</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.parallel</groupId>
                <artifactId>common</artifactId>
                <version>1.0.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.16.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.6.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.5.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

**Notes:**
- Root `packaging=pom` acts as parent and aggregator and produces no application JAR.
- `common` is listed first, though Reactor ordering is still governed by real dependencies.
- `dependencyManagement` manages the `common` version; it **does not automatically add the dependency** to `alpha`/`beta`.
- JUnit Jupiter `test` scope is inherited by children from the parent.
- Plugin versions are pinned explicitly. Maven Compiler Plugin 3.16.0, Surefire 3.6.1, and JAR Plugin 3.5.1 are current releases at the time of writing; enterprises should use approved versions after running a test matrix.
- `maven.compiler.release=17` pins the Java language/API/classfile baseline; it does not control thread counts.
- No custom plugin is present in this POM; custom plugin goals are added in the extension section below.

## 9. `common/pom.xml` and Java Source

Library POM `common`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.parallel</groupId>
        <artifactId>parallel-lab-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>common</artifactId>
    <packaging>jar</packaging>
</project>
~~~

Create `common/src/main/java/com/example/parallel/common/MathTwice.java`:

~~~java
package com.example.parallel.common;

public final class MathTwice {

    private MathTwice() {
    }

    public static int twice(int value) {
        return Math.multiplyExact(value, 2);
    }
}
~~~

`Math.multiplyExact` detects integer overflow, fitting unit-testing purposes. The class **has no static mutable state**; `MathTwice.twice` is pure computation and writes no shared files or ports.

Create `common/src/test/java/com/example/parallel/common/MathTwiceTest.java`:

~~~java
package com.example.parallel.common;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MathTwiceTest {

    @Test
    void doubles() {
        assertEquals(6, MathTwice.twice(3));
    }

    @Test
    void detectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> MathTwice.twice(Integer.MAX_VALUE));
    }
}
~~~

There are **2 test methods** in `common`. `detectsOverflow` needs a multiplicand overflowing `int`; `Integer.MAX_VALUE * 2` is safely caught by `Math.multiplyExact`.

## 10. `alpha/pom.xml` and Java Source

Create `alpha/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.parallel</groupId>
        <artifactId>parallel-lab-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>alpha</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example.parallel</groupId>
            <artifactId>common</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

The child omits `common`'s version because parent `dependencyManagement` sets `1.0.0`. This is still an **actual dependency**. Deleting it removes the classes from the compile classpath.

Create `alpha/src/main/java/com/example/parallel/alpha/AlphaApp.java`:

~~~java
package com.example.parallel.alpha;

import com.example.parallel.common.MathTwice;

public final class AlphaApp {

    private AlphaApp() {
    }

    public static String message() {
        return "ALPHA=" + MathTwice.twice(3);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Create `alpha/src/test/java/com/example/parallel/alpha/AlphaAppTest.java`:

~~~java
package com.example.parallel.alpha;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AlphaAppTest {

    @Test
    void usesSharedLibrary() {
        assertEquals("ALPHA=6", AlphaApp.message());
    }
}
~~~

In `alpha`, there is **1 JUnit test method** and no shared files or ports are written.

## 11. `beta/pom.xml` and Java Source

Create `beta/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.parallel</groupId>
        <artifactId>parallel-lab-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>beta</artifactId>

    <dependencies>
        <dependency>
            <groupId>com.example.parallel</groupId>
            <artifactId>common</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

Create `beta/src/main/java/com/example/parallel/beta/BetaApp.java`:

~~~java
package com.example.parallel.beta;

import com.example.parallel.common.MathTwice;

public final class BetaApp {

    private BetaApp() {
    }

    public static String message() {
        return "BETA=" + MathTwice.twice(4);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Create `beta/src/test/java/com/example/parallel/beta/BetaAppTest.java`:

~~~java
package com.example.parallel.beta;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class BetaAppTest {

    @Test
    void usesSharedLibrary() {
        assertEquals("BETA=8", BetaApp.message());
    }
}
~~~

In `beta`, there is **1 test method**. Across the Reactor: `common` 2, `alpha` 1, `beta` 1, totaling **4 JUnit test methods**. Root `pom` has no source or tests.

## 12. Building Sequentially and in Parallel, and Verifying Results

Inside `parallel-reactor-lab/`:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
mvn -B -ntp -T 2 clean verify
~~~

When all dependencies/plugins resolve and tests pass, both commands return `BUILD SUCCESS`. Under `-T 2`, Maven can process `alpha` and `beta` concurrently after `common`; **there is no guarantee `alpha` logs or finishes before `beta`**.

You can run the apps from `target/classes`, including `common` on the runtime classpath.

POSIX/Linux/macOS:

~~~bash
java -cp "alpha/target/classes:common/target/classes" com.example.parallel.alpha.AlphaApp
java -cp "beta/target/classes:common/target/classes" com.example.parallel.beta.BetaApp
~~~

Windows PowerShell:

~~~powershell
java -cp "alpha/target/classes;common/target/classes" com.example.parallel.alpha.AlphaApp
java -cp "beta/target/classes;common/target/classes" com.example.parallel.beta.BetaApp
~~~

**Exact stdout**, in the order of the two sequential runs above:

~~~text
ALPHA=6
BETA=8
~~~

This is the stdout of **two Java main programs**, not Maven logs. Module JARs have no `Main-Class` or fat-JAR setup; do not run `java -jar alpha/target/alpha-1.0.0.jar` expecting it to launch.

### 12.1. Observing the Reactor Summary and Warnings

In parallel mode, logs can interleave:

~~~text
... common ...
... alpha ...
... beta ...
BUILD SUCCESS
~~~

This illustrates the concept, not fixed stdout. Maven displays the Reactor Summary at the end, yet **the order in which modules print log lines while running is not a contract**.

Do not assert exact string equality over the **entire Maven console log** when `-T` is enabled. Assert artifact contents, JUnit XMLs, per-module output files, and exit codes.

## 13. Authoring a Custom Maven Plugin: A Complete Thread-Safe Goal

The lab above uses Maven core plugins to exercise Reactor parallelism. Now create **a separate plugin project** to see `@Mojo(threadSafe=true)` used properly.

In a sibling directory next to `parallel-reactor-lab`:

~~~text
workspace/
├── parallel-reactor-lab/        (POM + common/alpha/beta above)
└── parallel-audit-maven-plugin/
    ├── pom.xml
    └── src/main/java/com/example/tools/ModuleReportMojo.java
~~~

The plugin project is kept separate from the Reactor lab so that when the goal is added to the root POM, the plugin is already installed in the local Maven repository and avoids unresolved-plugin-artifact issues.

### 13.1. `parallel-audit-maven-plugin/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.tools</groupId>
    <artifactId>parallel-audit-maven-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>3.9.9</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>3.16.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-plugin-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <goalPrefix>parallel-audit</goalPrefix>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`maven-plugin` packaging with Maven Plugin Plugin generates `META-INF/maven/plugin.xml` so Maven knows goals and metadata. `maven-plugin-api` and `maven-plugin-annotations` use `provided` since the plugin runtime/Maven tooling manages those APIs rather than bundling them as app dependencies.

Maven Plugin Plugin 3.16.0 and annotations 3.16.0 are pinned to the same version. Maven Plugin API 3.9.9 matches the Maven 3.9.x range in the example. On Maven 4, verify plugin API/tooling requirements separately; **do not assume Maven 3.x plugins fit every Maven 4–specific API**.

### 13.2. Complete `ModuleReportMojo.java`

Create `parallel-audit-maven-plugin/src/main/java/com/example/tools/ModuleReportMojo.java`:

~~~java
package com.example.tools;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugins.annotations.LifecyclePhase;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;

@Mojo(
        name = "module-report",
        defaultPhase = LifecyclePhase.PROCESS_CLASSES,
        threadSafe = true
)
public final class ModuleReportMojo extends AbstractMojo {

    @Parameter(
            defaultValue = "${project.build.directory}",
            readonly = true,
            required = true
    )
    private File buildDirectory;

    @Parameter(
            defaultValue = "${project.groupId}",
            readonly = true,
            required = true
    )
    private String groupId;

    @Parameter(
            defaultValue = "${project.artifactId}",
            readonly = true,
            required = true
    )
    private String artifactId;

    @Override
    public void execute() throws MojoExecutionException {
        Path directory = buildDirectory.toPath()
                .resolve("thread-audit");
        Path output = directory.resolve("module.txt");

        String content = "module="
                + groupId
                + ":"
                + artifactId
                + "\n";

        try {
            Files.createDirectories(directory);
            Files.writeString(
                    output,
                    content,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE
            );
        } catch (IOException error) {
            throw new MojoExecutionException(
                    "Cannot write module-specific report: "
                            + output,
                    error
            );
        }

        getLog().info("Module report: " + output);
    }
}
~~~

**Why is this a sound thread-safe design for the lab?**
- `buildDirectory` is injected per **project/Mojo execution**, with no static mutable state.
- Each module creates its file under **its own `${project.build.directory}`**, typically `<module>/target/thread-audit/module.txt`.
- `content` is a local variable inside `execute()`, never shared across invocations.
- Does not mutate POM/project model or `System` global state.
- Does not access shared TCP ports/databases/servers.
- Uses no mutable singleton.
- Logs may interleave, yet log output itself is not used as a shared result.
- `Files.writeString` **is not automatically atomic across concurrent writers**. It works safely here because valid invocations **never write to the same path**.

If two different executions inside the **same module** are configured to point to the same output, or two concurrent Maven processes build **the exact same checkout**, the "one path per module" assumption breaks down. `threadSafe=true` cannot cover arbitrary misconfigurations.

### 13.3. Compiling and Installing the Plugin First

In `workspace/`:

~~~bash
mvn -B -ntp -f parallel-audit-maven-plugin/pom.xml clean install
~~~

This builds the plugin and installs its artifact into the **local Maven repository**. Do not run `mvn -f parallel-reactor-lab/pom.xml` with the plugin binding before the plugin can actually resolve.

### 13.4. Binding the Custom Goal in the Reactor Lab

In root `parallel-reactor-lab/pom.xml`, inside `<build>`, **add `<plugins>` as a sibling next to `<pluginManagement>`** per the fragment below:

~~~xml
<plugins>
    <plugin>
        <groupId>com.example.tools</groupId>
        <artifactId>parallel-audit-maven-plugin</artifactId>
        <version>1.0.0</version>
        <executions>
            <execution>
                <id>make-module-report</id>
                <phase>process-classes</phase>
                <goals>
                    <goal>module-report</goal>
                </goals>
            </execution>
        </executions>
    </plugin>
</plugins>
~~~

**Do not create a second `<build>` element in the same `pom.xml`.** This plugin execution is inherited by child modules per Maven model inheritance. The root `pom` project may also run the goal bound to that phase; the plugin uses the root project's own `target` directory, so it still does not collide with child outputs.

`<defaultPhase>` in the annotation tells Maven the goal's default lifecycle phase; **the execution fragment also binds the phase explicitly** for easy auditing.

### 13.5. Running the Same Goal Across Parallel Modules

From `parallel-reactor-lab/`:

~~~bash
mvn -B -ntp -T 2 clean verify
~~~

Expected outputs (the root POM report may also be generated):

~~~text
parallel-reactor-lab/target/thread-audit/module.txt
parallel-reactor-lab/common/target/thread-audit/module.txt
parallel-reactor-lab/alpha/target/thread-audit/module.txt
parallel-reactor-lab/beta/target/thread-audit/module.txt
~~~

**Exact content** of `alpha/target/thread-audit/module.txt`:

~~~text
module=com.example.parallel:alpha
~~~

**Exact content** of `beta/target/thread-audit/module.txt`:

~~~text
module=com.example.parallel:beta
~~~

Both files have distinct content and non-overlapping locations. This is **output-based verification**, not inferred from Maven log ordering.

### 13.6. Why Not Use `Thread.sleep` to Prove Safety?

Adding `Thread.sleep(1000)` to a goal can make two log entries appear to "overlap," yet it **proves neither data safety nor absence of races**. Real tests must verify outputs, failure modes, module ordering, concurrency stress, and repeatability. Timing is not proof of thread safety.

## 14. The Plugin Descriptor Is Where Maven Reads the `threadSafe` Flag

Source annotations are compiled by Maven Plugin Tools into the plugin descriptor. After `mvn ... install` on the plugin, inspect the JAR:

~~~bash
jar tf parallel-audit-maven-plugin/target/parallel-audit-maven-plugin-1.0.0.jar
~~~

The entry list must include:

~~~text
META-INF/maven/plugin.xml
~~~

On POSIX with `unzip`:

~~~bash
unzip -p parallel-audit-maven-plugin/target/parallel-audit-maven-plugin-1.0.0.jar META-INF/maven/plugin.xml
~~~

Inside the XML for `module-report`, look for:

~~~xml
<threadSafe>true</threadSafe>
~~~

`@Mojo(threadSafe=true)` in source **is not enough** if Maven Plugin Plugin has not generated/packaged the updated descriptor or the consumer resolves an older artifact version from a repository. Do not inspect source alone; inspect the **actual plugin JAR Maven runs**, the goal descriptor, and Maven logs.

If Maven still warns after you update the annotation:
1. Check that Maven uses the exact plugin GAV/version.
2. Rebuild/reinstall the plugin through the proper workflow.
3. Inspect `plugin.xml` inside the published JAR.
4. Check whether the warning refers to **another goal** in the same plugin.
5. Check whether plugin dependencies have unaudited issues.
6. Avoid overwriting an immutable release artifact under the same version; publish a new version when distributing to a team repo.

## 15. Why Are Static Mutable Fields Dangerous?

An unsafe code pattern:

~~~java
// ANTI-PATTERN: fragment, not a full Mojo.
private static final StringBuilder EVENTS =
        new StringBuilder();

public void execute() {
    EVENTS.append(artifactId).append('\n');
}
~~~

Even though the field is `final`, **the `StringBuilder` object itself is mutable and not thread-safe**. If Mojo executions share the same classloader/object, two invocations can append interleaved characters and corrupt data.

Another anti-pattern:

~~~java
// ANTI-PATTERN: ++ is not atomic.
private static int goalCount = 0;

public void execute() {
    goalCount++;
}
~~~

Under concurrent threads, the final value can be lower than the execution count. `AtomicInteger` fixes the specific in-memory increment race, yet **does not solve** multiple modules writing to the same file and provides no coordination across two independent Maven processes.

### 15.1. Not Every `static final` Is Dangerous

~~~java
private static final String FILE_NAME = "module.txt";
~~~

An immutable `String` constant is safe to share. The issue is **mutability and invariants**, not the `static` keyword itself.

Avoid putting mutable `SimpleDateFormat`, `NumberFormat`, or `DateFormat` instances into shared static globals. When formatting data, prefer immutable `java.time.format.DateTimeFormatter` or per-call local instances.

## 16. Singletons and Dependency Injection: State Shared Outside the Mojo

Even when all Mojo fields are local per execution, a plugin can inject a service:

~~~java
// Fragment: service might be a singleton.
@Component
private ReportRepository reportRepository;
~~~

If `ReportRepository` holds an internal `HashMap`, cached writer, or global active-project field, calls from `alpha` and `beta` can race.

Audit:
- Plexus `components.xml` roles/scopes such as singletons.
- `@Named`, `@Singleton`, and injected services in your DI framework.
- Libraries using static caches or uncleaned thread-local state.
- Shared Maven session/project model mutations.
- Services calling `System.setProperty` as global configuration.
- External CLI tools invoked concurrently using the same output directory.

`ConcurrentHashMap` makes individual container operations thread-safe, yet **does not make a `get`-then-`put` invariant atomic**. You may need `compute`, locking, or per-module state separation.

Best practice is **stateless services or immutable data**, passing explicit module context into every operation.

## 17. Output Paths and Filesystem Isolation Are the First Line of Defense

In a custom goal, typically choose:

~~~text
${project.build.directory}/generated-sources/...
${project.build.directory}/reports/...
${project.build.directory}/thread-audit/module.txt
~~~

Instead of:

~~~text
${session.executionRootDirectory}/output.txt
${user.home}/.cache/my-plugin/last-result.json
/tmp/shared-report.txt
target/report.txt under a fixed workspace root
~~~

Shared paths **are not always wrong**, yet require proper synchronization, transactions, or versioning, and you must know every concurrent writer and reader.

### 17.1. Safe File Writing Strategy

When output is module-specific, `Files.createDirectories` + `Files.writeString` suffices for the lab. In production systems with complex reader/writer interactions:
1. Write to a temporary file on the **same filesystem** as the destination.
2. Flush/close before publishing.
3. Atomic move/replace where the filesystem supports `ATOMIC_MOVE`, with a controlled fallback.
4. When multiple writers legitimately target one destination, use file locks/coordination or a single-writer design.
5. Log stage + checksums/provenance to detect corrupted outputs.
6. Never swallow `IOException` and continue to `BUILD SUCCESS`.

`StandardCopyOption.ATOMIC_MOVE` may **not be supported** on all filesystems or remote mounts. Nor is it magic that prevents two invocations from colliding over the same temp filename.

### 17.2. Never Modify Another Module's Outputs

A goal in `alpha` writing to `../beta/target/generated-sources` breaks project boundaries. Under `-T`, `beta` might be compiling or cleaning that exact directory. Proper design: if `alpha` publishes artifacts for `beta`, declare a dependency/module relationship and share artifacts through the Reactor/repository rather than writing secretly into each other's build directories.

## 18. In-JVM Locks Differ from Locks Across Multiple Maven Processes

`synchronized` or `ReentrantLock` only coordinates threads **sharing the same lock object inside a single JVM**.

If CI runs concurrently:

~~~bash
mvn -T 2 verify
~~~

in **two separate processes** pointing at **the same workspace**, a `static synchronized` in a Mojo **does not stop the other process** from accessing the same path. Building across two containers or hosts is even more complex.

Solutions by scenario:
- Separate workspace/build directory per CI job.
- Never run two concurrent builds on the same output tree.
- Cross-process file locks where needed and supported by the filesystem.
- Transactional database/remote coordination for shared services.
- Move shared outputs into a single-writer aggregation step.
- Never treat a plugin-local Java mutex as a distributed lock.

Even when your plugin is thread-safe inside a single process, users or CI can still corrupt outputs by launching two Maven invocations on the same checkout.

## 19. Unit Tests and Integration Tests Under `-T`

Surefire Plugin has its own forking behavior and test-execution settings. With Reactor parallelism:
- `alpha` has its own Surefire execution.
- `beta` has its own Surefire execution.
- Both suites can run concurrently even while JUnit inside each suite runs sequentially.

A test using:

~~~java
// ANTI-PATTERN for parallel module tests:
ServerSocket server = new ServerSocket(8080);
~~~

can fail with `BindException: Address already in use` when test suites across two modules claim port 8080 simultaneously.

When testing HTTP services:
1. Use **port `0`** so the OS assigns an available port where supported.
2. Query the actual bound port from the server instance for the client to connect.
3. Close the server in `try/finally` or a lifecycle hook.
4. Do not use shared fixed temp filenames.
5. Do not reuse database schema/table state across concurrently running modules.
6. Use Testcontainers, isolated service names, and network isolation where possible.
7. If an external environment cannot be isolated, serialize those tests rather than disabling assertions.

### 19.1. JUnit `@TempDir` Isolates Temp Files Within a Suite

JUnit Jupiter provides `@TempDir` for isolated temporary directories scoped to each test or class:

~~~java
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class TempReportTest {
    @TempDir
    Path tempDir;

    @Test
    void writesOnlyWithinOwnTempDir() throws Exception {
        java.nio.file.Path result =
                tempDir.resolve("report.txt");

        java.nio.file.Files.writeString(
                result, "ok\n");

        org.junit.jupiter.api.Assertions.assertEquals(
                "ok\n",
                java.nio.file.Files.readString(result));
    }
}
~~~

**This is an independent illustrative test class**, not part of the 4 methods in sections 7–12; to run it, add it to module test sources using the existing Java 17/JUnit 5 setup. The test writes no root/shared temp file and binds no fixed port.

When testing Maven plugin context or real reactors, plain Java JUnit tests are insufficient; use plugin integration tests or Invoker integration runs under `mvn -T`.

## 20. Thread-Safe Mojo Does Not Imply Thread-Safe Libraries or Native Tools

A Mojo might invoke an external code generator:

~~~text
Mojo.execute()
  -> ProcessBuilder("generator", "--out", "/tmp/result")
  -> generator writes shared config/cache
~~~

Even if the Mojo creates thread-safe Java objects, the **generator** may use global mutable files or process-wide config. Running two invocations simultaneously can produce corrupted files or conflicts.

Audit:
- Whether tool CLI args point to module-specific inputs/outputs.
- Whether the tool uses shared caches with proper file locks.
- Whether native binaries hold static/global state across threads/processes.
- Whether Maven plugin dependencies have versions proven thread-safe.
- Whether code generation yields deterministic, reproducible outputs.
- Whether runner filesystem/OS locking semantics behave as expected.

If an external tool lacks a safe concurrent mode, move the goal to a sequential phase/job or give each invocation its own working directory.

## 21. Annotation Processors: A Subtle Source of Contention

If two modules use the same annotation processor, even though each `javac` runs in its own tool invocation, the processor might:
- Write files under a shared `generated/` path.
- Use static counters/caches under a shared classloader.
- Emit colliding class/resource names improperly.
- Write shared `META-INF/services` outputs outside the module.
- Read/write a global configuration file.

Inside compiler context, `Filer` normally manages generated sources/resources for the active compilation. Processors **should never arbitrarily write outside configured outputs**. If a shared resource is needed, design explicit aggregation in a dedicated module.

Do not "solve" it by banning `-T` forever if generators can be isolated per module and verified. However, if a processor/library cannot guarantee safe concurrent execution, revert to sequential builds until updated safely.

## 22. Aggregator Goals, Reports, and Execution Timing

A goal aggregating test coverage, Checkstyle, or reports across modules needs complete data. In a parallel Reactor, modules finish at different times.

Mistake:

~~~text
alpha: generate partial report ----+
                                    +--> aggregator reads shared file too early
beta:  generate partial report -----+
~~~

If an aggregator goal reads `target/site/aggregate.xml` before `beta` finishes generating its report, the result omits a module yet may still succeed.

Options:
- Run per-module checks inside the parallel Reactor.
- After all modules pass, run **a single aggregation command/job** from the root in an appropriate phase.
- Design aggregator goals using the true Maven project set/dependency graph rather than relying on log order.
- Never let a goal both aggregate reports and delete/overwrite per-module outputs of another goal.
- Write per-module report paths and merge with completeness checks.

**`aggregator=true` does not automatically enforce a barrier after every module's outputs.** Verify the exact plugin version semantics and actual bindings.

## 23. How Should the `not marked as thread-safe` Warning Be Handled?

When Maven logs that a plugin goal lacks `threadSafe=true` metadata:

1. Record the plugin GAV **and the specific goal**.
2. Check the plugin/goal documentation and changelog for that version.
3. Inspect `META-INF/maven/plugin.xml` inside the plugin JAR.
4. Check whether the plugin uses static mutable state, singletons, shared paths, or unsafe libraries.
5. Run a **serial baseline** to see if failures occur only under parallelism.
6. If a newer audited version exists, upgrade and re-test.
7. For in-house plugins, fix the implementation and concurrency tests before setting `threadSafe=true`.
8. If unfixable, run that goal in a **sequential stage** or reduce concurrency for builds requiring it.
9. Never treat the absence of a warning as absolute proof; a misannotated plugin can still race.
10. Do not treat the warning as a hard failure if Maven continues and outputs are valid, though release/CI policies may enforce stricter checks separately.

Maven 3 parallel build docs explicitly state these messages are **warnings**. Historical docs list older plugin versions as unsafe, but **never apply an old plugin table to a new release**: verify the exact version you run.

## 24. Ways to Enforce Local Serialization Without Turning Off the Whole CI Pipeline

| Condition | Approach |
| --- | --- |
| One plugin goal is not thread-safe and cannot be replaced | Separate into a sequential Maven invocation/stage |
| Tests share a DB schema/port | Provision isolated environments or serialize integration tests |
| Aggregation requires all module reports | Run after the per-module phase in a single-writer job |
| Modules already have dependency edges | Let Reactor honor the graph; do not fake ordering |
| Unsure if a plugin is safe | Use sequential `mvn clean verify` as baseline |
| CI needs speedup yet has heavy modules | Optimize module graph, caching, or tune `-T` after measuring |
| Custom plugin uses a global cache | Refactor to stateless/per-module cache or proper synchronization |
| Multiple CI processes share a workspace | Enforce workspace isolation or distributed coordination |
| Non-cacheable goal has side effects | Separate from cacheable/parallel pure builds if needed |

**There is no universal Maven flag to "serialize one arbitrary Mojo while running every other goal freely in parallel" across all Maven 3 versions and plugins.** When in doubt, splitting stages is the easiest approach to verify. If implementing locking, carefully consider lock scope and deadlock risks.

### 24.1. Caution with `-pl` and `-am`

~~~bash
mvn -B -ntp -pl :alpha -am verify
~~~

`-pl` selects the module and `-am` includes upstream reactor dependencies like `common`. This narrows the graph for a build target; **it is not a plugin thread-safety guarantee**. If you also pass `-T 2`, remaining independent modules inside the selected reactor can still run concurrently.

`-amd` selects dependents, unlike `-am`; using the wrong flags can change the module set and accidentally mask a race.

## 25. CI Example: Keeping a Safety Gate Before Enabling `-T`

Example GitHub Actions workflow for `parallel-reactor-lab` at repo root:

~~~yaml
name: Maven parallel reactor safety

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  serial-baseline:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Verify serial build
        run: mvn -B -ntp clean verify

  parallel-verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
      - name: Verify parallel build
        run: mvn -B -ntp -T 2 clean verify
~~~

Both jobs have separate workspaces per the hosted-runner model, so they do not overwrite the same `target` directory. `cache: maven` mainly reduces dependency download time; **it provides no race prevention** and does not enable Maven build-output caching.

This is an **illustrative workflow** for a Maven 3.9+/JDK 17 project. In production:
- Pin actions to approved immutable SHAs when supply-chain policy requires it.
- Pin Maven Wrapper/distribution and plugin versions.
- If using self-hosted runners, never let two jobs share one workspace.
- Store JUnit reports and checksums per job to avoid artifact-name collisions.
- Never inject release secrets into untrusted PR jobs.
- When first enabling `-T`, keep a serial lane for comparison.
- If the project has test suites sharing a DB/port, isolation or a serialized integration stage is mandatory.

### 25.1. Do Not Confuse GitHub Job Parallelism with Maven `-T`

In the workflow above, **two CI jobs run on separate runners**, whereas inside `parallel-verify`, Maven `-T 2` runs parallel Reactor threads. Those are **two separate concurrency layers**.

Adding parallel JUnit execution and a high `forkCount` multiplies total concurrency further. This impacts CPU, RAM, and ports, requiring capacity planning.

## 26. Workflow for Diagnosing Failures That Occur Only Under `-T`

When flaky failures appear:

**Step 1 — keep commit, JDK, Maven, and dependency versions fixed.**

~~~bash
mvn -version
java -version
~~~

**Step 2 — run the serial baseline.**

~~~bash
mvn -B -ntp clean verify
~~~

**Step 3 — test parallel mode with a small fixed thread count.**

~~~bash
mvn -B -ntp -T 2 clean verify
~~~

**Step 4 — classify the error message:**
- `not marked as thread-safe`: plugin metadata/warning.
- `FileAlreadyExistsException`, `AccessDeniedException`: path collision/file locking.
- `BindException: Address already in use`: shared port.
- `NoSuchFileException`: file deleted/moved while another goal was running.
- `ClassNotFoundException`: missing reactor dependency or broken classpath.
- `NoClassDefFoundError`: runtime/plugin dependency/classloader or stale build output.
- Corrupted report content with no exception: last-writer-wins/data race.
- Random test assertion failures: shared test state, race, flaky timing.
- Timeout/deadlock: locks, DB pool exhaustion, CPU starvation, external service.

**Step 5 — pinpoint the specific project/goal.** Read Maven logs for GAV/module, `executionId`, plugin goal, phase, and related lines. Parallel logs interleave, so do not assume adjacent lines come from the same module.

**Step 6 — check actual output directories** and shared resources. Do modules have distinct `target` dirs, or is a plugin pointing at root/`/tmp`?

**Step 7 — verify plugin descriptors and versions.** Do not rely on old source annotations as proof.

**Step 8 — fix isolation or serialize risky goals.** Do not add sleeps or blind retries to mask races.

**Step 9 — re-run multiple times and inspect artifact contents.** A single pass does not prove safety.

**Step 10 — preserve results/limits in CI** and monitor for regressions when upgrading plugins/JDK.

## 27. Stress Testing and Reproducibility

Races depend on timing. One `-T 2` pass is not enough:

~~~bash
mvn -B -ntp -T 2 clean verify
mvn -B -ntp -T 4 clean verify
mvn -B -ntp -T 1C clean verify
~~~

These are **three separate trials**; there is no guarantee they catch every race. For repeated stress runs, use a CI script with proper error handling, capturing logs and exit codes per trial, without randomly wiping the global cache.

To run 5 trials in PowerShell:

~~~powershell
1..5 | ForEach-Object {
    Write-Output "parallel trial $_"
    mvn -B -ntp -T 2 clean verify
    if ($LASTEXITCODE -ne 0) {
        throw "Parallel trial failed at iteration $_"
    }
}
~~~

Run this script **only in an authorized lab/workspace**, never on production release CI. It stops on the first failure and does not treat interleaved logs as proof.

Compare:
- JUnit XML test counts and failures.
- Exact contents of per-module report files.
- GAV/project names inside reports.
- JAR checksums when builds use reproducible configuration.
- Absence of unauthorized files at shared output paths.
- Resource/port cleanup after each trial.

### 27.1. When to Use `-X`?

`mvn -X` adds execution/goal/plugin details, yet produces huge logs that may expose internal details or credentials. Never print secrets or upload full debug logs publicly. Start with normal logs and output assertions; enable debug logging only when needed over secure channels.

## 28. Thread Safety and Performance: More Threads Are Not Always Faster

A parallel build can be **slower** than a sequential one if:
- The project graph has too few independent modules.
- Test suites consume too much CPU/RAM/GC simultaneously.
- Downloads and filesystem I/O are bottlenecks.
- Tools hold global locks that serialize every worker anyway.
- A CI container has 2 CPUs yet `-T 1C` sees a higher host core count than its quota.
- Database/port/service capacity is saturated.
- Test JVM forks and Maven Reactor workers multiply total concurrency too far.
- An aggregator stage waits on all modules, adding fixed wall time.
- Windows antivirus/file-locking behavior increases contention.

Do not cite a fixed speedup number. Measure on the same commit with warmed dependencies:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp -T 2 clean verify
~~~

Run multiple trials, take the median, and examine per-module timings. Never compare a first-time dependency-downloading build against a warmed build and credit the difference to `-T`.

**Optimal thread count** depends on the graph, CPU quotas, RAM, tests, I/O, and plugin safety. Raising thread count at all costs is not an engineering goal.

## 29. Notes Specific to Maven 4 and Future Releases

This lesson focuses on Maven 3.9+ and **Maven 3's Reactor `-T` mechanism**. Maven 4 changes project model/root discovery, the build engine, and plugin APIs; verify the exact Maven version, Plugin Tools version, descriptor semantics, and build plan in use.

Do not assume a pull request or proposal for Maven to automatically serialize non-thread-safe Mojos **has been released and enabled** across every Maven 3/4 version. Actual Maven 3 releases typically warn and proceed.

When upgrading Maven major versions:
1. Check `mvn -version`.
2. Check `plugin.xml` and plugin metadata.
3. Run serial and `-T` tests on the exact release.
4. Check plugin dependencies/API classloaders and forked builds.
5. Compare output checksums and report contents.
6. Base CI policy on **verified behavior**, not unreleased PRs.

## 30. Error Table and Resolution Guide

| Symptom | Possible Cause | Proper Fix |
| --- | --- | --- |
| `not marked as thread-safe` | Goal lacks descriptor flag or uses older version | Inspect goal metadata/upgrade/audit |
| No warning yet corrupted output | Goal marked `true` while implementation races | Audit shared resources and stress-test |
| `alpha` report has `beta` content | Shared path or mutable global buffer | Module-specific directory and stateless Mojo |
| `FileAlreadyExistsException` under root `target` | Multiple modules creating same file | Per-module output; atomic write if needed |
| `AccessDeniedException` on Windows | Shared file open/delete across goals | Isolate paths, close streams, lock properly |
| `BindException: Address already in use` | Two test suites bind the same fixed port | Port `0`, dynamic allocation, or serialize |
| Interleaved Maven logs hard to read | Threads running concurrently | Include module/goal context in logs |
| Surefire tests fail randomly | Tests share state/DB/schema | `@TempDir`, isolated fixtures, per-job services |
| `ConcurrentModificationException` | Unprotected shared mutable collection | Immutable data, concurrent collection, or proper lock |
| `NoSuchMethodError` after fast build | Stale classes/plugin libs/dependency mismatch | Clean baseline, dependency tree, versions |
| Upgraded plugin version still warns | Another goal in descriptor or stale artifact | Inspect the actual plugin JAR |
| Root build passes, `-T` fails module ordering | Missing dependency edge or shared generated files | Declare dependencies, isolate outputs |
| `-T 1C` exhausts machine RAM | Too many Maven workers/test forks | Lower `-T`, `forkCount`, or CI CPU limits |
| Sequential passes, parallel passes intermittently | Non-deterministic race | Repeat stress tests, verify output checksums |
| Duplicate release uploads | Multiple module goals push same artifact/GAV | Single publisher/aggregation, release policy |
| Java `synchronized` fails across two CI jobs | Two Maven processes do not share lock objects | Workspace isolation, external coordination |
| `-pl` module subset makes race vanish | Subset merely hides contention | Find missing upstream/shared state; do not mark fixed |
| Aggregated report missing `beta` | Read before `beta` finished | Separate post-Reactor aggregation stage |
| Plugin marked `threadSafe` yet native tool fails | External helper is not reentrant | Per-module process dirs, serialize tool |
| IDE builds differ from CLI | IDE compiler/test runner differs from Maven | Test with Maven CLI and matching JDK/POM |
| `mvn -fn` reports success despite errors | Fail-never is untrustworthy as a gate | Never use `-fn` in required CI checks |

## 31. Self-Check Questions

**Question 1.** What does `mvn -T 2 clean verify` allow?

**Answer:** Maven Reactor can execute independent modules according to the dependency graph using up to the specified number of build threads; it does not run goals inside a single module out of lifecycle order.

**Question 2.** Does `@Mojo(threadSafe=true)` provide a Java lock?

**Answer:** No. It publishes a concurrency-safety claim for the goal; the author must actually design and test the implementation.

**Question 3.** Are goals without `threadSafe=true` always blocked in Maven 3?

**Answer:** No. Maven typically emits a warning and continues in parallel without guaranteeing serialization.

**Question 4.** Is `aggregator=true` a mutex for the whole Reactor?

**Answer:** No. It is metadata about aggregation semantics, not a global lock or barrier across all module outputs.

**Question 5.** Is `static final StringBuilder` thread-safe?

**Answer:** No, because `final` only fixes the reference; `StringBuilder` itself remains mutable.

**Question 6.** Why is per-module `project.build.directory` important?

**Answer:** It separates each Maven project's output path, preventing two goals from writing to the same file.

**Question 7.** Is `Files.writeString` automatically atomic?

**Answer:** No. You need single-writer/path isolation and an appropriate file-publishing strategy.

**Question 8.** Does Maven `-T` automatically turn on JUnit parallel mode inside a Surefire execution?

**Answer:** No. However, two Surefire goals from two modules can execute at the same time.

**Question 9.** Why can a port-8080 test fail in a parallel Reactor?

**Answer:** Two tests or services in different modules can contend for the same TCP port.

**Question 10.** What problem does `@TempDir` solve?

**Answer:** Provides an isolated temporary directory scoped per JUnit test/class so tests do not overwrite fixed filenames.

**Question 11.** Does Java `synchronized` protect two Maven processes running in the same workspace?

**Answer:** No. In-JVM locks do not synchronize across separate OS processes.

**Question 12.** Is a Mojo with no `static` fields guaranteed thread-safe?

**Answer:** Not yet. It may touch singletons, shared files, databases, or unsafe native tools.

**Question 13.** If Maven warns on Plugin A, can you fix it by changing Plugin B's version?

**Answer:** No. Inspect the exact plugin/goal descriptor and actual dependencies.

**Question 14.** Is `-pl :alpha -am` a thread-safety flag?

**Answer:** No. It selects required reactor projects without protecting shared state.

**Question 15.** When can modules `alpha` and `beta` (both depending on `common`) run in parallel?

**Answer:** After upstream `common` satisfies dependency requirements and the Reactor scheduler dispatches both independent modules when threads are free.

**Question 16.** Why are interleaved log lines not a build failure?

**Answer:** Console output from concurrent threads interleaves; evaluate exceptions, outputs, test results, and the Maven exit code instead.

**Question 17.** What if increasing `-T` makes the test suite slower?

**Answer:** Measure CPU/RAM/I/O, `forkCount`, and external service capacity, then lower thread counts or cap concurrency.

**Question 18.** Why does the plugin descriptor matter?

**Answer:** Maven reads goal metadata from `META-INF/maven/plugin.xml` in the JAR being executed, not directly from source annotations in the developer's repository.

**Question 19.** Should you mark `threadSafe=true` just to silence a warning?

**Answer:** No. Audit, isolate state/paths, and parallel-test first.

**Question 20.** If an aggregator report misses a module, what is a potential fix?

**Answer:** Use proper lifecycle/ordering or move aggregation into a step that runs after all per-module reports finish.

## 32. Plugin Review Checklist Before Enabling Parallel Reactor Builds

1. Record exact Maven, JDK, and plugin versions.
2. Map the dependency graph and how many modules can run concurrently.
3. Verify the actual `-T` CLI argument in CI.
4. Do not confuse Reactor parallelism with JUnit parallelism.
5. Record plugin GAV, goal name, `executionId`, and lifecycle phase.
6. Check `@Mojo(threadSafe=...)` and `plugin.xml` inside the real artifact.
7. Never treat `threadSafe=true` as a mutex.
8. Audit all static mutable fields, including in library classes.
9. Audit injected components/singletons and their thread-safety contracts.
10. Avoid global `System.setProperty` and locale/timezone mutations.
11. Keep all default output paths inside `${project.build.directory}`.
12. Never use one fixed shared temp file across modules.
13. Never write to or delete another module's output directory.
14. Do not misuse a shared root `target/`.
15. Write files with a single writer per path, close streams, and handle I/O exceptions.
16. Use atomic moves where suitable without assuming every filesystem supports them.
17. Have a file-lock/transaction strategy if shared writes are truly required.
18. Remember a Java mutex does not protect two separate Maven processes.
19. Give every CI job its own isolated workspace.
20. Never hardcode a fixed port or shared database schema in concurrent tests.
21. Use `@TempDir` and isolated test fixtures.
22. Audit native tools and annotation processors for shared global state.
23. Investigate Maven plugin thread-safety warnings instead of ignoring them blindly.
24. Never bump the annotation merely to silence warnings.
25. Put risky goals in a controlled sequential stage.
26. For aggregators, verify all reports exist before merging.
27. Never use `-fn` or `-DskipTests` for a fake green CI.
28. Compare a serial baseline against parallel builds on identical inputs.
29. Check test counts, failures, and per-module outputs.
30. Stress-test `-T 2`/`-T 4` across multiple fail-fast trials.
31. Re-verify toolchain/dependency versions when upgrading Maven.
32. Pin plugin versions and test upgrades.
33. Measure speedup with data rather than assuming every project gets faster.
34. Account for RAM/CPU quotas and test forks alongside Maven threads.
35. Release/publish/side-effect goals require separate serialization/approval policies.
36. Keep logs safe; never leak credentials under `-X`.
37. Keep a rollback path to sequential `mvn clean verify`.
38. Never treat one race-free trial as absolute proof of safety.
39. Prefer module-specific outputs and stateless design in custom Mojos.
40. Re-verify the entire reactor on clean CI after changing plugins.

## 33. Official Documentation and Further Reading

- [Apache Maven — Parallel Builds in Maven 3](https://cwiki.apache.org/confluence/display/MAVEN/Parallel+builds+in+Maven+3)
- [Apache Maven — Working with Multiple Modules (Reactor)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Maven CLI `-T`, `-pl`, `-am`](https://maven.apache.org/ref/3-LATEST/maven-embedder/cli.html)
- [Apache Maven — Mojo API Specification: threadSafe](https://maven.apache.org/developers/mojo-api-specification.html)
- [Apache Maven Plugin Tools — `@Mojo` Java Annotation API](https://maven.apache.org/plugin-tools/maven-plugin-annotations/apidocs/org/apache/maven/plugins/annotations/Mojo.html)
- [Apache Maven Plugin Plugin — Using Java Annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html)
- [Apache Maven Plugin Tools — Plugin Descriptors](https://maven.apache.org/plugin-tools/)
- [Apache Maven — Guide to Maven Classloading](https://maven.apache.org/guides/mini/guide-maven-classloading.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Compiler Plugin 3.16.0](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Apache Maven Surefire Plugin 3.6.1](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [JUnit 5 User Guide](https://docs.junit.org/5.11.4/user-guide/)
- [GitHub Actions — setup-java](https://github.com/actions/setup-java)