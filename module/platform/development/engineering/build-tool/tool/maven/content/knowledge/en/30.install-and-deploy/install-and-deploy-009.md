# Maven Reactor: Deferring `install` or `deploy` Until the End of the Reactor When Appropriate

## 1. Why defer installing or publishing artifacts?

In Maven, a multi-module project can consist of core libraries, applications consuming those libraries, internal plugins, and quality-check modules. If each module is installed into the local repository or uploaded to a remote repository immediately upon passing its corresponding phase, **an earlier module may already be written before a later module fails**.

Suppose a reactor runs sequentially:

~~~text
reactor-deferred-publish (parent POM)
    |
    +-- core-lib        --> SUCCESS
    |
    +-- cli-app         --> SUCCESS (depends on core-lib)
    |
    +-- quality-check   --> FAILURE (an intentional test failure)
~~~

Without deferral:

~~~text
core-lib:      install or deploy immediately --> artifact already written
cli-app:       install or deploy immediately --> artifact already written
quality-check: test FAILS                    --> reactor BUILD FAILURE
~~~

As a result, the repository may contain **a partial set of artifacts from an incomplete build**. This is especially dangerous when the repository serves as a dependency source for others or a release system.

Maven provides two plugin configuration options:

- `maven-install-plugin`: the `installAtEnd` parameter.
- `maven-deploy-plugin`: the `deployAtEnd` parameter.

Setting `true` makes the plugin **queue installation/upload operations and execute them later**, instead of processing each module immediately during its own phase. This reduces the risk of partial publication caused by **another module failing before the batch begins**. However, one must understand accurately: **there is no atomic transaction or rollback guarantee**, especially if an error occurs mid-way through the install/upload batch itself.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish `package`, `verify`, `install`, and `deploy` phases.
2. Understand how the Maven local repository differs from a remote repository.
3. Know the meaning, default values, and behavior of `installAtEnd` and `deployAtEnd`.
4. Use Maven Install Plugin **3.1.4** and Deploy Plugin **3.1.4** in a Maven 3.9.x / Java 17 POM.
5. Analyze the exact impact when a late reactor module fails.
6. Compare `true`/`false` using a reactor example with a dependent module and an independent check module.
7. Use an isolated local repository to observe `install` without touching real project artifacts.
8. Test deploying **only to a local file-based repository** in a practice environment, without publishing to an organization server.
9. Understand why at-end **does not replace staging/promotion/rollback** in a repository manager.
10. Avoid pitfalls with `-pl`, `-am`, `-rf`, `-fn`, `-T`, mixed plugin configurations, and modules not bound to deploy.
11. Verify actual logs/artifacts/repository state rather than looking only at `BUILD SUCCESS` or filenames in `target`.
12. Choose when to enable deferred install/deploy based on development, CI, and release needs.

**Version scope:** Sample POMs use Maven **3.9.x**, Java **17**, Install Plugin **3.1.4**, Deploy Plugin **3.1.4**, Compiler Plugin **3.14.1**, Surefire **3.5.4**, JAR Plugin **3.4.2**, and JUnit Jupiter **5.11.4**. Versions are pinned so examples reproduce reliably, not claimed to be the latest releases.

---

## 2. Maven lifecycle: `install` and `deploy` are two separate actions

The simplified Maven default lifecycle follows this order:

~~~text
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
~~~

| Command | Core result |
| --- | --- |
| `mvn package` | Compiles/tests/packages the main artifact per lifecycle |
| `mvn verify` | Runs up to the `verify` phase, including bound checks |
| `mvn install` | Runs through `verify`, then writes project POM/artifacts to the **local Maven repository** |
| `mvn deploy` | Runs through `install`, then publishes project POM/artifacts to the configured **remote repository** |

### 2.1. `install` is not `deploy`

`maven-install-plugin:install` normally places artifacts into the local repository, located by default at:

~~~text
~/.m2/repository
~~~

This is the default path, not mandatory: Maven settings or `-Dmaven.repo.local` can change it. A `target/core-lib-1.0.0-SNAPSHOT.jar` file is not automatically present in the local repository; `package` creates the file, `install` installs it.

`maven-deploy-plugin:deploy` sends artifacts to a **remote Maven repository**, such as an internal repository manager. Target URL and access permissions can come from `distributionManagement`, Maven settings (credentials by `server id`), or `altDeploymentRepository`. It does not mean “deploying an application to a server to run” in the sense of direct Kubernetes/container deployment.

### 2.2. Invoking `deploy` also runs `install`

Because the `deploy` phase comes after `install` in the same default lifecycle:

~~~bash
mvn clean deploy
~~~

normally executes `install` goals before `deploy` goals. Therefore, if the goal is **not writing any substandard artifact to either local or remote repositories**, you must evaluate **both** `installAtEnd` and `deployAtEnd`, not just one.

### 2.3. What gets installed/deployed?

A `jar`-packaged module normally has a POM and main JAR. If plugins such as Source, Javadoc, Assembly, or Shade **attach** additional artifacts during the lifecycle, Install/Deploy Plugin can process them as well depending on configuration.

For example:

~~~text
core-lib-1.0.0-SNAPSHOT.pom
core-lib-1.0.0-SNAPSHOT.jar
core-lib-1.0.0-SNAPSHOT-sources.jar
~~~

This example applies when a project actually generates/attaches a sources JAR; the practice project below **does not** configure the Source Plugin, so do not expect a sources JAR to appear on its own.

---

## 3. Install Plugin: `installAtEnd`

Configuration parameter:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-install-plugin</artifactId>
    <version>3.1.4</version>
    <configuration>
        <installAtEnd>true</installAtEnd>
    </configuration>
</plugin>
~~~

The `install:install` goal is bound by default to the `install` phase for appropriate packaging types.

Per Install Plugin 3.1.4 documentation:

- `installAtEnd` was introduced in plugin version **2.5**.
- Data type: `boolean`.
- Default value: **`false`**.
- User property: **`installAtEnd`**.
- When enabled, the plugin defers installing projects in a multi-module build. If the build fails before deferred installation begins, no new batch of reactor artifacts is installed via that mechanism.
- The documentation also marks this feature as **experimental**; verify actual behavior for your plugin version and project build topology.

### 3.1. Disabled: `false`

~~~text
root       --> installs POM immediately
core-lib   --> installs POM/JAR immediately
cli-app    --> installs POM/JAR immediately
quality    --> test FAILURE
~~~

In the sequential sample reactor, `root`/`core`/`cli` artifacts may already reside in the local repo. Those files came from modules that successfully reached the `install` phase, even though **the overall reactor failed**.

### 3.2. Enabled: `true`

~~~text
root       --> queues install
core-lib   --> queues install
cli-app    --> queues install
quality    --> test FAILURE before install
               |
               v
     deferred install is not executed
~~~

When the last module fails **before the batch starts**, the Install Plugin does not install that invocation's reactor artifacts. Built JARs in `target` may still exist; they **do not mean** artifacts were installed into the local repository.

### 3.3. `installAtEnd` does not remove pre-existing artifacts

If the local repository already held `core-lib:1.0.0-SNAPSHOT` from an earlier build, a failed deferred install **does not delete the old file**. To verify experimentally, use a **fresh, dedicated local repository** for each case. Do not delete your entire `~/.m2` just to observe the effect.

### 3.4. Not a database transaction

Even when every module builds cleanly and deferred install begins, filesystem errors, permissions, a full disk, or metadata write errors midway through the batch can still leave some artifacts written. `installAtEnd=true` reduces risk from module build failures **before the batch**, yet has no mechanism guaranteeing automatic rollback of the entire local repository if an error occurs mid-batch.

---

## 4. Deploy Plugin: `deployAtEnd`

Configuration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-deploy-plugin</artifactId>
    <version>3.1.4</version>
    <configuration>
        <deployAtEnd>true</deployAtEnd>
    </configuration>
</plugin>
~~~

The `deploy:deploy` goal is bound by default to the `deploy` phase in the appropriate default lifecycle.

Per Deploy Plugin 3.1.4 documentation:

- `deployAtEnd` has existed since plugin **2.8**.
- Data type: `boolean`.
- Default value: **`false`**.
- User property: **`deployAtEnd`**.
- When enabled, the plugin defers reactor uploads instead of publishing each module immediately when it reaches the `deploy` phase.

### 4.1. Most visible benefit

Without deferred deploy:

~~~text
core-lib  -> uploaded
cli-app   -> uploaded
quality   -> test FAILS
reactor   -> BUILD FAILURE
remote    -> received partial artifacts
~~~

With deferred deploy (failure occurs before upload batch):

~~~text
core-lib  -> queued
cli-app   -> queued
quality   -> test FAILS
reactor   -> BUILD FAILURE
remote    -> received no new deferred artifacts
~~~

This is the risk that `deployAtEnd=true` aims to mitigate.

### 4.2. Important warning: non-atomic, no rollback

**Never claim `deployAtEnd` is an “all-or-nothing transaction” under all circumstances.** Once the upload batch begins:

- Some artifact uploads may succeed before a network/repository error occurs.
- Some repositories may have received all artifacts while others have not.
- Metadata/checksum states may require reconciliation.
- There is no automatic rollback of already-successful uploads.
- If another plugin/config has `deployAtEnd=false`, those immediate uploads cannot be “retracted” by another plugin's deferred batch.

Newer Deploy Plugin docs also warn that the batch may flush at the **last module having a deploy execution**, not necessarily the absolute last module in the reactor. If subsequent modules run after it yet **do not participate in deploy execution** (e.g., an integration-test aggregator), they can still fail after artifacts are already published. Therefore, do not blindly rely on the word “end” when designing very complex reactors.

**Technical conclusion:** deferred deploy is a **mechanism to reduce the probability of partial publication from build failures**, not a release transaction. For strict releases, use a repository manager supporting staging, validation, and **policy-driven promotion**; you also need pre-publish testing and an incident procedure when a batch upload fails.

### 4.3. Deploy cannot run without a destination

Simply adding `deployAtEnd=true` supplies neither repository URLs nor credentials. For actual deployment, appropriate `distributionManagement` or `altDeploymentRepository` is needed. This lesson illustrates using **only a local file-based repository**; absolutely no company server credentials are required.

---

## 5. Comparing immediate vs. deferred

| Scenario | `installAtEnd=false` | `installAtEnd=true` | `deployAtEnd=false` | `deployAtEnd=true` |
| --- | --- | --- | --- | --- |
| All modules succeed | Installs as each module reaches phase | Batch installs late | Uploads as each module reaches phase | Batch uploads late |
| Last module fails test before batch | Earlier modules may be installed | Deferred batch does not install | Earlier modules may be uploaded | Deferred batch does not upload |
| Write/push error mid-batch | Prior writes may exist | Prior writes in batch may exist | Prior uploads may exist | Prior uploads in batch may exist |
| Pre-existing artifact from old build | May still exist | May still exist | May still exist remotely | May still exist remotely |
| Suitability for multi-module CI/release | Must assess partial risk | Often useful to reduce partial installs | Partial publication risk | Often useful, yet insufficient to replace staging |

Do not apply the deploy columns to `mvn install`: that command never reaches the `deploy` phase. Similarly, `mvn verify` reaches neither `install` nor `deploy`.

### 5.1. At-end does not alter the dependency graph

`core-lib` must be built before `cli-app` because `cli-app` declares a Maven dependency on `core-lib`. The reactor can resolve dependencies between modules in the same invocation from workspace/reactor artifacts, so **you do not have to install `core-lib` into the local repo first before `cli-app` can compile** in a valid full reactor build.

If you run only a child module without pulling required dependencies into the reactor, Maven may have to resolve `core-lib` from a local/remote repository; in that case deferred install will not fix a missing dependency. Understand `-pl`/`-am`.

---

## 6. Runnable example: three modules and a test failure in the last module

Create the following structure:

~~~text
reactor-deferred-publish/
├── pom.xml
├── core-lib/
│   ├── pom.xml
│   └── src/main/java/vn/example/core/MathOps.java
├── cli-app/
│   ├── pom.xml
│   └── src/main/java/vn/example/cli/Main.java
└── quality-check/
    ├── pom.xml
    └── src/
        ├── main/java/vn/example/quality/QualityGate.java
        └── test/java/vn/example/quality/QualityGateTest.java
~~~

Create exactly **8 files**: 4 POMs and 4 Java files.

Graph:

~~~text
reactor-deferred-publish (parent + aggregator)
     |
     +-- core-lib --------------> cli-app
     |
     +-- quality-check (independent; declared last)
~~~

Root `<modules>` lists `core-lib`, `cli-app`, `quality-check`. In a **sequential** reactor with no other relationships, the check module runs after core/cli. If parallel `-T` is enabled, do not assume the completion order matches the sequential example.

The `quality-check` module has 2 JUnit 5 tests; one test fails when given the Maven property:

~~~bash
-Ddemo.fail.final=true
~~~

This lets you trigger a **late failure in the `test` phase** without editing Java source or POMs.

### 6.1. Prerequisites

- JDK 17+.
- Maven 3.9.x.
- Network/repository access able to resolve JUnit and Maven plugins on the first build.
- Terminal positioned at the `reactor-deferred-publish` root.
- Do not use real remote repositories or production credentials in this exercise.

---

## 7. Complete root POM

File `reactor-deferred-publish/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.reactor</groupId>
    <artifactId>reactor-deferred-publish</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>core-lib</module>
        <module>cli-app</module>
        <module>quality-check</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.fail.final>false</demo.fail.final>
        <installAtEnd>true</installAtEnd>
        <deployAtEnd>true</deployAtEnd>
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
                <configuration>
                    <systemPropertyVariables>
                        <demo.fail.final>${demo.fail.final}</demo.fail.final>
                    </systemPropertyVariables>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.4</version>
                <configuration>
                    <installAtEnd>${installAtEnd}</installAtEnd>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.4</version>
                <configuration>
                    <deployAtEnd>${deployAtEnd}</deployAtEnd>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 7.1. Explaining key details

- Root `packaging=pom` is only a parent/aggregator; it produces no Java JAR for the root.
- Child POMs declare `<parent>` pointing to root, so they inherit `groupId`/version/properties/plugins.
- `core-lib` contains a Java class; `cli-app` declares an actual Maven dependency on `core-lib`.
- `quality-check` is an independent module placed last in the module list to easily observe late failure in a sequential build.
- `demo.fail.final=false` is the default; Maven CLI `-Ddemo.fail.final=true` alters the value Surefire passes into the test JVM.
- `installAtEnd` and `deployAtEnd` are Maven properties defaulting to `true`. Plugin configs use `${installAtEnd}` and `${deployAtEnd}` so you can **toggle values from the CLI during practice** without editing the POM.
- Install/Deploy Plugins are placed in `build/plugins` (inherited by children), **not only** in `pluginManagement`. Thus the plugin config applies in each module's default lifecycle.
- No need to rebind install/deploy goals as custom executions: those goals are already bound to phases by appropriate packaging/lifecycle.

If you replace plugin configs with literal `<installAtEnd>true</installAtEnd>`, passing `-DinstallAtEnd=false` may **not override the literal** the way you expect. The sample POM intentionally uses property interpolation so experiments can switch modes from the CLI.

---

## 8. `core-lib`: library module

### 8.1. `core-lib/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-deferred-publish</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>

    <artifactId>core-lib</artifactId>
    <packaging>jar</packaging>
</project>
~~~

### 8.2. `core-lib/src/main/java/vn/example/core/MathOps.java`

~~~java
package vn.example.core;

public final class MathOps {
    private MathOps() {
    }

    public static int multiply(int left, int right) {
        return Math.multiplyExact(left, right);
    }
}
~~~

This is a compilable Java 17 class needing no external libraries. Package, file, and class names must match paths.

---

## 9. `cli-app`: module depending on `core-lib`

### 9.1. `cli-app/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-deferred-publish</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>

    <artifactId>cli-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example.reactor</groupId>
            <artifactId>core-lib</artifactId>
            <version>1.0.0-SNAPSHOT</version>
        </dependency>
    </dependencies>
</project>
~~~

### 9.2. `cli-app/src/main/java/vn/example/cli/Main.java`

~~~java
package vn.example.cli;

import vn.example.core.MathOps;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("answer=" + MathOps.multiply(6, 7));
    }
}
~~~

The main class prints exact output:

~~~text
answer=42
~~~

The project configures no executable manifest for the `cli-app` JAR; therefore **do not run `java -jar cli-app.jar` expecting the app to locate `core-lib` automatically**. The lesson runs it with an explicit classpath in section 12.

### 9.3. Why does CLI still build when `installAtEnd=true`?

In a full reactor invocation, Maven knows `core-lib` and `cli-app` share the reactor. Once `core-lib` has compiled/packaged successfully, Maven can take artifacts/classes from the reactor to serve `cli-app`, instead of requiring `core-lib` to be installed into the local Maven repository beforehand.

**Do not confuse `install` with dependency resolution inside a reactor.** Deferred install does not mean `cli-app` loses its dependency if reactor selection is right. However, if you select only `cli-app` without building `core-lib` and without a `core-lib` artifact in a repository, the build will fail with an unresolved dependency; in that case use `-pl :cli-app -am`.

---

## 10. `quality-check`: independent module and late-failing test

### 10.1. `quality-check/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-deferred-publish</artifactId>
        <version>1.0.0-SNAPSHOT</version>
    </parent>

    <artifactId>quality-check</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

### 10.2. `quality-check/src/main/java/vn/example/quality/QualityGate.java`

~~~java
package vn.example.quality;

public final class QualityGate {
    private QualityGate() {
    }

    public static String status() {
        return "READY";
    }
}
~~~

### 10.3. `quality-check/src/test/java/vn/example/quality/QualityGateTest.java`

~~~java
package vn.example.quality;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;

class QualityGateTest {
    @Test
    void statusIsStable() {
        assertEquals("READY", QualityGate.status());
    }

    @Test
    void failOnlyWhenRequested() {
        assertFalse(
                Boolean.getBoolean("demo.fail.final"),
                "Intentional late failure to demonstrate install/deploy deferral"
        );
    }
}
~~~

Two tests:

- `statusIsStable`: always PASSES as long as the class stays intact.
- `failOnlyWhenRequested`: PASSES with default `demo.fail.final=false`; FAILS when CLI passes `-Ddemo.fail.final=true`.

Root Surefire configuration passes the Maven property into the test JVM via `systemPropertyVariables`. The `quality-check` module sits at the end of the reactor in a sequential build, so when this test fails, **earlier modules have already reached `install`/`deploy` if not deferred**.

The lesson uses **2 JUnit tests total**, not 2 tests per module. Core and CLI have no unit tests of their own; they still must compile/package cleanly.

---

## 11. Baseline: `verify` only, no `install`/`deploy` yet

At the project root:

~~~bash
java -version
mvn -version
mvn clean verify
~~~

With valid Maven/JDK, sources, and dependencies, expect:

~~~text
reactor-deferred-publish ... SUCCESS
core-lib .................. SUCCESS
cli-app ................... SUCCESS
quality-check ............. SUCCESS

BUILD SUCCESS
~~~

In `quality-check`'s Surefire report, expect:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
~~~

Maven may generate additional files in `target`. Main files:

~~~text
core-lib/target/core-lib-1.0.0-SNAPSHOT.jar
cli-app/target/cli-app-1.0.0-SNAPSHOT.jar
quality-check/target/quality-check-1.0.0-SNAPSHOT.jar
quality-check/target/surefire-reports/TEST-vn.example.quality.QualityGateTest.xml
~~~

**Note:** `mvn verify` stops before `install`/`deploy`, so its output alone cannot prove deferred install/deploy is working.

### 11.1. Exact Java stdout

Linux/macOS uses `:` in Java classpaths:

~~~bash
java -cp "cli-app/target/classes:core-lib/target/classes" vn.example.cli.Main
~~~

Windows CMD or PowerShell uses `;`:

~~~bat
java -cp "cli-app\target\classes;core-lib\target\classes" vn.example.cli.Main
~~~

Stdout:

~~~text
answer=42
~~~

This is the command running the program **after sources have compiled cleanly**, not stdout automatically produced by `mvn verify`.

---

## 12. Immediate install experiment: `installAtEnd=false`

To avoid polluting your `~/.m2/repository`, the lesson uses a **dedicated Maven local repository** never used previously. At the project root, run:

~~~bash
mvn -Dmaven.repo.local=.m2-immediate "-DinstallAtEnd=false" "-Ddemo.fail.final=true" clean install
~~~

Note: because the POM sets `<installAtEnd>${installAtEnd}</installAtEnd>`, the CLI property `installAtEnd=false` overrides the plugin config value for this invocation.

In a sequential reactor, expect:

~~~text
reactor-deferred-publish ... SUCCESS
core-lib .................. SUCCESS
cli-app ................... SUCCESS
quality-check ............. FAILURE

BUILD FAILURE
~~~

Key takeaway: even though the overall reactor FAILED when the `quality-check` test failed, the `root`/`core-lib`/`cli-app` modules **may already have been installed** as each module passed the `install` phase. This demonstrates the risk of installing artifacts from a build that failed reactor-wide quality checks.

### 12.1. Checking the right local repo

Logical paths, given `-Dmaven.repo.local=.m2-immediate`:

~~~text
.m2-immediate/vn/example/reactor/
  reactor-deferred-publish/1.0.0-SNAPSHOT/
  core-lib/1.0.0-SNAPSHOT/
  cli-app/1.0.0-SNAPSHOT/
~~~

Maven typically creates metadata and artifact files in these directories. Do not hardcode expectations that every metadata/checksum file list will be identical across every OS/plugin version.

You can inspect with a file browser or suitable read-only commands, e.g., in Bash:

~~~bash
find .m2-immediate/vn/example/reactor -type f
~~~

**Do not bulk-delete** `~/.m2` to test. The `.m2-immediate` directory is dedicated to this demo; if you ran the same command earlier, it may hold artifacts from the prior run. Only compare states using a fresh repository or inspect timestamps/logs tied to the invocation.

### 12.2. Failure occurred in the final test

Report:

~~~text
quality-check/target/surefire-reports/
  TEST-vn.example.quality.QualityGateTest.xml
~~~

Expected to show 2 tests, 1 failure, 0 errors. The failure is intentional, not a Java source or plugin bug. Since `quality-check` FAILED before `package`/`install`, this module does not complete installation.

---

## 13. Deferred install experiment: `installAtEnd=true`

Use another repository, free of demo artifacts:

~~~bash
mvn -Dmaven.repo.local=.m2-deferred "-DinstallAtEnd=true" "-Ddemo.fail.final=true" clean install
~~~

The root POM already defaults `installAtEnd=true`, yet passing it explicitly on the CLI makes comparison clear.

Expected reactor output:

~~~text
reactor-deferred-publish ... SUCCESS
core-lib .................. SUCCESS
cli-app ................... SUCCESS
quality-check ............. FAILURE

BUILD FAILURE
~~~

**Difference:** `root`/`core`/`cli` have not been flushed to the local repo because the last module failed **before deferred install started**. If `.m2-deferred` was genuinely fresh, no demo artifacts exist under:

~~~text
.m2-deferred/vn/example/reactor/
~~~

Plugin and dependency artifacts from Maven Central may still have been downloaded/cached into `.m2-deferred`; only **the demo's own GAVs** are expected to be absent.

### 13.1. Do not confuse `target` with installed artifacts

`clean install` may already have created:

~~~text
core-lib/target/core-lib-1.0.0-SNAPSHOT.jar
cli-app/target/cli-app-1.0.0-SNAPSHOT.jar
~~~

before `quality-check` failed. Files remaining in `target` are **build outputs**, not proof that the Install Plugin successfully wrote to the local repository.

### 13.2. Verifying via logs

When deferred install is enabled, logs may indicate install operations were deferred/queued. Exact log order and wording vary by plugin version. Read the actual Maven command, plugin config, and repository path; do not rely solely on a single hardcoded log string.

---

## 14. Successful deferred install experiment

Use a third dedicated local repository:

~~~bash
mvn -Dmaven.repo.local=.m2-success "-DinstallAtEnd=true" "-Ddemo.fail.final=false" clean install
~~~

When tests in `quality-check` PASS and all plugins/I/O work normally:

~~~text
reactor-deferred-publish ... SUCCESS
core-lib .................. SUCCESS
cli-app ................... SUCCESS
quality-check ............. SUCCESS

BUILD SUCCESS
~~~

Deferred install can write artifacts for root, `core-lib`, `cli-app`, and `quality-check` into the local repository:

~~~text
.m2-success/vn/example/reactor/
  reactor-deferred-publish/1.0.0-SNAPSHOT/
  core-lib/1.0.0-SNAPSHOT/
  cli-app/1.0.0-SNAPSHOT/
  quality-check/1.0.0-SNAPSHOT/
~~~

Note root `packaging=pom`: the root's main artifact is a POM, not a JAR. The three `jar`-packaged children have JAR plus POM. `installAtEnd` does not merge them into one big JAR.

### 14.1. Why use three local repositories?

If the `false` experiment installed artifacts successfully and then you enable `true` while reusing **the same repository**, the old artifacts would still sit there. You could easily misread it as “`installAtEnd` doesn't work.” Separating `.m2-immediate`, `.m2-deferred`, and `.m2-success` allows comparing behaviors without wiping shared caches.

The trade-off is that on the first run each separate repository may re-download plugins/dependencies, taking time and requiring network access. In real pipelines, caches can be used, provided artifact versions, checksums, and build provenance are verified.

---

## 15. Safe deploy practice: using only a local file repository

**Never run `mvn deploy` to an organization repository or Maven Central just to test.** This lesson configures no `distributionManagement` and has no credentials. If you want to observe `deploy`, use a **local file repository strictly for testing** via the `altDeploymentRepository` user property.

### 15.1. Creating a dedicated destination on Linux/macOS Bash

~~~bash
STAGING_DIR="$(mktemp -d)"
printf 'Staging directory: %s\n' "$STAGING_DIR"
~~~

`mktemp -d` creates a new temporary directory; inspect the output for the actual destination. Never use a path containing important data. The following command sends artifacts to the local filesystem via `file://`, **never uploading over remote HTTP**:

~~~bash
mvn "-DinstallAtEnd=true" "-DdeployAtEnd=true" \
  "-DaltDeploymentRepository=demo-file::file://$STAGING_DIR" \
  "-Ddemo.fail.final=false" clean deploy
~~~

In Bash, when `STAGING_DIR` is an absolute path starting with `/`, `file://$STAGING_DIR` becomes a file URI of the form `file:///...`. `demo-file` is an arbitrary repository ID for the demo carrying no credentials. Maven Deploy Plugin 3.x uses `id::url` syntax for `altDeploymentRepository`.

When all modules PASS and the file repository is writable, artifacts for root/`core`/`cli`/`quality` can be published into `STAGING_DIR`. This is a **local file repository** experiment, not a production release.

### 15.2. Triggering a failure before deferred deploy starts

Use a separate new destination:

~~~bash
FAILED_DIR="$(mktemp -d)"

mvn "-DinstallAtEnd=true" "-DdeployAtEnd=true" \
  "-DaltDeploymentRepository=demo-file::file://$FAILED_DIR" \
  "-Ddemo.fail.final=true" clean deploy
~~~

When the `quality-check` JUnit test FAILS before reaching deploy, expect **no new demo artifacts** uploaded by deferred deploy into `FAILED_DIR`. Read the Reactor Summary, exit status, and directory contents to verify.

**Conditions:** no other plugin deploys early with `deployAtEnd=false`, no process outside the reactor mutates the same repository, and the path is genuinely fresh. Do not assert “zero files in the entire directory” if another repository manager/tool also uses that destination.

### 15.3. Observing immediate mode

In another **fresh destination**:

~~~bash
IMMEDIATE_DIR="$(mktemp -d)"

mvn "-DinstallAtEnd=false" "-DdeployAtEnd=false" \
  "-DaltDeploymentRepository=demo-file::file://$IMMEDIATE_DIR" \
  "-Ddemo.fail.final=true" clean deploy
~~~

Here `root`/`core`/`cli` may already be uploaded as each reaches the `deploy` phase before `quality-check` fails its test. This illustrates **partial publication**. Run only inside a temporary sandbox file repository, never against a real release server.

### 15.4. What about Windows?

The `mktemp` and `file://$STAGING_DIR` commands above are **Bash/Linux/macOS**, not PowerShell/CMD. On Windows, you can:

- Practice deferred **install** only, without running deploy.
- Use a valid OS-appropriate absolute sandbox file URI after verifying `altDeploymentRepository` is parsed properly by Maven/Wagon.
- Avoid converting a Bash command to CMD just by swapping slashes; URLs and environment variables must follow proper syntax.

This lesson does not require running actual deploy to understand `deployAtEnd` semantics.

---

## 16. Real deploy requires `distributionManagement` and valid credentials

An organization's POM typically declares target repositories, e.g. **illustrative snippet, do not put into the demo**:

~~~xml
<distributionManagement>
    <repository>
        <id>releases-repo</id>
        <url>https://repo.example.invalid/releases</url>
    </repository>
    <snapshotRepository>
        <id>snapshots-repo</id>
        <url>https://repo.example.invalid/snapshots</url>
    </snapshotRepository>
</distributionManagement>
~~~

The `example.invalid` domain is a non-working illustrative address; do not paste it into a project expecting a successful publish.

Maven reads credentials by matching `server id` from settings/CI secret injection. Never commit usernames/passwords/tokens to the POM. In real releases, the repository manager may forbid overwriting the same release version and have a dedicated staging/promotion workflow.

### 16.1. SNAPSHOT vs. release

The sample project uses `1.0.0-SNAPSHOT` for practice, avoiding simulating immutable release publishing. When publishing a release version such as `1.0.0`:

- Release overwrites may be blocked by repository policy.
- If partial upload occurred before an error, rerunning the same version may fail to repair the earlier portion.
- Inspect the repo and metadata, and apply staging/drop/promote or bump the version per policy.
- `deployAtEnd` provides neither automatic rollback nor promotion.

### 16.2. `installAtEnd` and `deployAtEnd` are independent

You might configure:

~~~xml
<installAtEnd>true</installAtEnd>
~~~

while `deployAtEnd` remains false in another plugin config. When running `mvn deploy`, local install is deferred while remote deploy still happens immediately per module. Conversely, deferred deploy with immediate install can leave the local repo holding partial artifacts if the last module fails.

If your requirement includes **reducing partial writes both locally and remotely**, enable/configure both and inspect the entire effective POM.

---

## 17. Prerequisites to understand before enabling at-end

### 17.1. Same reactor invocation

Defer at-end is meaningful only when **multiple modules build within the same Maven session/reactor**. If you run each child module as independent Jenkins jobs or separate Maven invocations, the plugin has no “cross-system reactor” spanning processes to coordinate deferral.

For example:

~~~bash
mvn -pl :core-lib install
mvn -pl :cli-app install
~~~

are two separate invocations and do not form a system-wide transaction. Enabling `installAtEnd=true` in each invocation **cannot prevent artifacts from the first invocation from being installed before the second invocation fails**.

### 17.2. Bind the plugin in the right place

In a multi-module project, declare the config in the parent's `build/plugins` so children inherit it if you want the same policy applied uniformly. If placed only in `pluginManagement` without the plugin being applied to modules/goals, you may not get the desired behavior.

Do not guess: run `mvn help:effective-pom` on the right module to inspect plugin versions and `installAtEnd`/`deployAtEnd` values.

### 17.3. Do not misconfigure only a subset of modules

If one module uses `installAtEnd=true` while another uses `false`, the second module can still install immediately. Likewise, `deployAtEnd=false` on one plugin execution can publish ahead of the deferred batch. “At end” applies only to executions configured/resolved properly.

### 17.4. Module ordering and other goals

Some reactors have dedicated modules for integration tests, docs, signing, distribution, or aggregate reports. If they do not participate in deploy execution yet run after deploy-eligible modules, some plugin versions/structures may flush uploads before all final checks finish.

Therefore, **empirical verification of the exact graph, plugin version, lifecycle bindings, and CI command** matters more than a blanket claim that “at end = every module passed.”

### 17.5. Install/deploy performance

Deferring I/O shifts when repository writes occur, affecting memory/disk usage and when errors print to the console. In large reactors, balance module counts, network timeouts, retries, and batch-failure diagnosability. Deferred upload does not make I/O free; it only shifts **timing**.

---

## 18. Related reactor flags

| Flag | Role | Effect to watch out for |
| --- | --- | --- |
| `-ff` / `--fail-fast` | Stops early when a project fails; default | Deferred batch may not run |
| `-fae` / `--fail-at-end` | Continues unaffected modules then still reports failure | Gathers more diagnostics; not an atomic deploy mechanism |
| `-fn` / `--fail-never` | Can exit 0 despite project failures | **Never use as a release gate** |
| `-pl` | Selects a subset of the reactor | At-end applies only across selected projects |
| `-am` | Pulls in reactor dependencies | Helpful to build a child with required upstreams |
| `-amd` | Pulls in dependents | Can widen downstream test scope |
| `-rf` | Resumes from a module | Does not restore rollback or re-validate prior modules |
| `-T` | Parallel reactor build | Log/finish order differs; must consider concurrency |

### 18.1. Caution with `-fn`

If a command uses `-fn`, Maven may ignore project failures in the process exit code and keep building other modules. This is very dangerous for release flows. **Never run `-fn clean deploy` against a production repository**, even with `deployAtEnd=true`. Deferral does not replace builds/tests actually passing.

### 18.2. `-fae` fits when you want fuller logs

~~~bash
mvn -fae clean verify
~~~

can collect results across independent branches while preserving a nonzero exit code if any fail. For publishing, maintain an explicit CI gate and decide to publish only after quality checks finish. Do not assume `-fae` builds all downstreams if an upstream module failed.

### 18.3. `-pl`/`-am` with the example

~~~bash
mvn -pl :cli-app -am clean verify
~~~

pulls `core-lib` into the reactor because `cli-app` depends on `core-lib`. However, independent `quality-check` is outside the selected scope, so a pass here **does not prove `quality-check` passed**.

To demonstrate late failure and deferred install, run the **full reactor** at root, not just CLI alone.

### 18.4. `-rf` is not a transaction resume

After a reactor fails at `quality-check`, `-rf :quality-check` may run starting from that module; earlier modules are not rebuilt, and required artifacts may be absent from the local repo if `installAtEnd` deferred them. To ensure synchronization for a release version, prefer **rebuilding the entire required scope in a clean invocation** before installing/deploying per release policy.

---

## 19. Why is at-end not equivalent to atomic publish?

There are three separate boundaries:

1. **Build readiness:** did modules pass compile/test/package/verify?
2. **Deferred operation:** starting install/deploy after related reactor activities, reducing risk from late-failing modules before the batch.
3. **Repository consistency:** are multiple files, checksums, metadata, and multiple repositories written as a single transaction?

`installAtEnd`/`deployAtEnd` address boundary #2. They **do not automatically provide** boundary #3.

For example, a deploy batch includes:

~~~text
1. root POM           --> uploaded
2. core-lib POM/JAR   --> uploaded
3. cli-app POM/JAR    --> network timeout
4. quality-check      --> not uploaded yet
~~~

Even though the batch started at the end, some artifacts were already published before the timeout. There is no default rollback.

### 19.1. Stricter release practices

- Run full builds and unit/integration tests before publishing.
- Produce consistent artifact versions and hashes/checksums.
- Publish into a **staging repository** if supported by the repository manager.
- Verify artifact counts, metadata, signatures/SBOM/licenses per policy.
- Promote the staging repository only after checks succeed.
- On failure, drop the staging repo via the repository manager tool instead of manually deleting a few files from a remote release repo.
- With immutable releases, do not blindly retry overwriting the same version after partial publication.

Deferred deploy can be one layer of protection **inside** this workflow, not a replacement for the workflow.

### 19.2. Do not misinterpret the word “end”

“At end” is not an arbitrary hook Maven runs after every command in a CI job. It applies within the active **Maven session/lifecycle/plugin behavior**. CI steps running after `mvn deploy` (e.g., security scans, end-to-end deployment tests) can still fail after artifacts are already published. If those checks are mandatory release conditions, place them **before** publishing or use staging + promotion.

---

## 20. Reading exit codes, logs, and repository state

### 20.1. Bash

~~~bash
mvn "-DinstallAtEnd=true" "-Ddemo.fail.final=true" clean install
status=$?
printf 'maven_exit=%s\n' "$status"
~~~

With an intentional JUnit failure, the exit code must be nonzero when not using `-fn`/test-ignore. If Bash uses `set -e`, use `if` to capture the status and handle reports.

### 20.2. Bash with `tee`

~~~bash
set -o pipefail
mvn clean install | tee build.log
status=$?
exit "$status"
~~~

Without `pipefail`, a Bash pipeline normally returns `tee`'s exit status, masking Maven's failure. `-fn` itself can also make Maven exit `0` even when a module failed; `pipefail` does not fix that.

### 20.3. PowerShell

~~~powershell
mvn "-DinstallAtEnd=true" "-Ddemo.fail.final=true" clean install
$code = $LASTEXITCODE
Write-Output "exit_code=$code"
~~~

### 20.4. Windows CMD

~~~bat
mvn "-DinstallAtEnd=true" "-Ddemo.fail.final=true" clean install
echo exit_code=%ERRORLEVEL%
~~~

Distinguish build process exit codes from repository state. A **nonzero exit** indicates failure, yet does not tell you which artifacts were already installed/deployed; inspect actual state if the batch started.

---

## 21. Common troubleshooting

| Symptom | Possible cause | Investigation approach |
| --- | --- | --- |
| `mvn verify` puts no artifacts in `~/.m2` | Never ran `install` phase | Run `mvn install` when truly needed |
| `mvn deploy` reports missing repository | Missing `distributionManagement`/`altDeploymentRepository` | Configure right target and credentials |
| `installAtEnd` enabled yet old artifacts remain | Local repo held data from a previous run | Use an isolated repo; compare timestamps/provenance |
| `installAtEnd=true`, last module fails, no artifacts seen | Deferred install never flushed | Expected in this experiment |
| `installAtEnd=false`, last module fails, `core` JAR still present | `core` installed early | This is a partial install |
| `deployAtEnd=true` yet remote has partial files | Error mid-batch or mixed configs/old repo | Check logs/uploads/repo metadata |
| Another project fails resolving dependency | Outside reactor or missing `-am` | Build with right selection and dependencies |
| `-pl :cli-app` passes despite `quality` test bug | `quality-check` was not selected | Run full reactor `verify` before release |
| `-rf` fails resolution | Upstream not installed/was deferred | Build full reactor or include dependencies in scope |
| Plugin config has no effect | Declared only in `pluginManagement` or overridden/inherited differently | Inspect effective POM |
| CLI `-DinstallAtEnd=false` does not change config | POM hardcoded `true` instead of property interpolation | Inspect effective config values |
| Build green while tests fail | `-fn`, `skipTests`, or `test-failure-ignore` | Remove bypasses; inspect Surefire reports |
| Root POM also gets installed | `pom` packaging still has a POM artifact | Normal behavior |
| JARs created yet not installed | Only ran `package`/`verify` or deferred never flushed | Distinguish `target` from local repo |
| Maven uses unexpected local repo | `settings.xml` / `-Dmaven.repo.local` | Verify actual path |
| Deploy fails with 401/403 | Wrong credentials or repository permissions | Check server ID, CI secret injection |
| Deploy fails because release version exists | Remote repository is immutable | Use staging/new version per policy |
| Parallel `-T` prints logs out of order | Scheduler runs independent modules concurrently | Read graph/summary; do not guess from log order |
| Source has 2 tests yet reports 0 | Surefire tests skipped or wrong discovery | Read XML reports; check JUnit version |
| Deploy misses some modules | Module has no deploy binding, different plugin behavior/version | Inspect reactor graph/executions and flush timing |

### 21.1. Six-step investigation workflow

1. Record exact Maven command, phase, selected modules, and Maven/JDK/plugin versions.
2. Run `mvn help:effective-pom` on parent and child to verify plugin configurations/inheritance.
3. Read the Reactor Summary and Surefire reports: which modules are SUCCESS/FAILURE/SKIPPED?
4. Locate when `install`/`deploy` goals actually ran or were deferred in logs.
5. Inspect the **exact local/remote repo**, GAV/version/classifier of new artifacts.
6. If partial publication occurred, **do not blindly retry into a release repo**; verify repo state, and use staging/rollback/promotion or a new version per policy.

---

## 22. When to enable vs. keep default?

### Consider `installAtEnd=true` when

- The reactor has multiple modules and a late module can fail.
- You want to avoid installing artifacts from an overall failing build into the local repo.
- CI needs consistency across a set of GAVs from the same revision.
- Parent POM + modules share a clear install policy.
- You do not want stale artifacts sharing a SNAPSHOT version in the local repo from failed builds.

### Consider `deployAtEnd=true` when

- A multi-module build needs to publish together if pre-batch checks pass.
- You want to reduce the chance consumers see partial artifacts when a late module fails.
- The repository manager/pipeline also has staging/promotion/verification.
- The team has verified behavior on the exact Maven Deploy Plugin version and reactor topology.

### Keep `false` when

- Building only a single module, with no significant gain from batching.
- Independent artifacts are intentionally published separately.
- The workflow manages publish transactions at another layer and requires per-module uploads for specific reasons.
- Project/plugin compatibility constraints exist, or the pipeline prefers tested default semantics.

**Do not turn on `true` just because you can**: understand the lifecycle, module graph, failure handling, repository, and release policy. For a simple reactor without remote deploy, `mvn verify` may be the best testing command, avoiding `install`/`deploy` on every PR.

---

## 23. Practice exercises

**Exercise A — Reading the lifecycle.** Distinguish `mvn verify`, `mvn install`, and `mvn deploy`. If you run `deploy`, does `install` execute beforehand?

**Exercise B — Baseline build.** Create the 8 files from sections 6–10 and run `mvn clean verify`. Confirm 4 projects SUCCEED and 2 JUnit tests PASS. Run the CLI and verify stdout `answer=42`.

**Exercise C — Inspecting the POM.** Identify which root plugin configs control `installAtEnd` and `deployAtEnd`. Why use property expressions instead of hardcoded literals?

**Exercise D — Immediate install failure.** Run `mvn -Dmaven.repo.local=.m2-immediate -DinstallAtEnd=false -Ddemo.fail.final=true clean install`. Show that `root`/`core`/`cli` artifacts appeared in the local repo despite reactor FAILURE.

**Exercise E — Deferred install failure.** Repeat with a fresh repository and `-DinstallAtEnd=true`. Why are JARs in `target` yet absent from the local repo?

**Exercise F — Deferred install success.** With a third fresh repo and `-Ddemo.fail.final=false`, run `clean install`. How many Maven projects install successfully? What main artifact type does root `packaging=pom` produce?

**Exercise G — Non-atomic.** Suppose a deferred install batch wrote `root`/`core` and then disk ran full at CLI. Does `installAtEnd=true` roll back `root`/`core` automatically? What verification/recovery steps are required?

**Exercise H — File-based deploy.** Only in a Bash sandbox, use `mktemp -d` and `-DaltDeploymentRepository=demo-file::file://...` to publish a PASSING build. Never use an organizational repository.

**Exercise I — Deferred deploy failure.** In another sandbox destination, enable `-DdeployAtEnd=true` and `-Ddemo.fail.final=true`. Read logs and inspect the directory. Why are there no new uploads when tests fail before the batch?

**Exercise J — Immediate deploy failure.** In a third sandbox destination, set `-DdeployAtEnd=false` and fail the final test. Compare repository contents with Exercise I.

**Exercise K — Two flags.** If `installAtEnd=false` while `deployAtEnd=true` and the last module fails, how can local repo and remote repo states differ?

**Exercise L — Partial repository failure.** If a deploy batch uploaded `core` and then network failed on `cli`, can you call it an atomic transaction? With an immutable release repository, how should it be handled?

**Exercise M — Module selection.** Run `mvn -pl :cli-app -am verify`. Was `quality-check` tested? Why can't a subset's success be treated as system-wide success?

**Exercise N — `-fn` and CI.** Why shouldn't you run `mvn -fn clean deploy` just to “avoid stopping on test failures”? How does it affect exit codes and publishing decisions?

**Exercise O — Effective configuration.** Run `mvn help:effective-pom` and inspect Install/Deploy Plugin versions alongside `installAtEnd`/`deployAtEnd` values. When children inherit plugin config, how do you detect a child overriding it to `false`?

**Exercise P — Release gate.** Design a pipeline with build/test, deferred deploy, staging, GAV/classifier/checksum verification, promotion, and partial failure handling. Specify which parts Maven handles and which require the repository manager.

---

## 24. Checklist before applying to CI/releases

- [ ] Accurately distinguish local `install` from remote `deploy`.
- [ ] Identify reactor modules and dependency graph.
- [ ] Pin Maven Install/Deploy Plugin versions with tested behavior.
- [ ] Know both parameters default to `false` in the chosen plugin versions.
- [ ] Configure `installAtEnd`/`deployAtEnd` on the right plugins and modules.
- [ ] Check config inheritance, overrides, and effective POM.
- [ ] If toggling modes via CLI properties, plugin config must reference properties.
- [ ] Never confuse `target` directory with the local Maven repository.
- [ ] Never confuse `mvn verify` with `mvn install` or `mvn deploy`.
- [ ] When comparing, use clean/isolated local repos or file repos.
- [ ] Do not let stale artifacts of the same version mislead checks.
- [ ] Run all required modules, not a subset missing `quality-check`.
- [ ] Read Surefire reports to confirm tests actually executed.
- [ ] Never use `-fn`, `-DskipTests`, or ignore flags to bypass quality gates.
- [ ] Understand at-end provides no transaction/rollback if writing/pushing fails mid-batch.
- [ ] Do not assume deferred publish covers CI steps running **after** Maven deploy.
- [ ] Use staging/promotion when required by the repository manager and policy.
- [ ] Never publish release versions to a real remote repo during practice exercises.
- [ ] Never log or commit credentials; verify the right repository ID.
- [ ] If partial publication happens, inventory actual state before retrying.
- [ ] Ensure Maven's exit code is faithfully returned to CI by wrapper scripts.

**Conclusion:** `installAtEnd=true` defers writes to the local Maven repository; `deployAtEnd=true` defers uploads to the remote Maven repository in a multi-module reactor. Both options help prevent earlier modules' artifacts from being written **before a failure in a later module is detected**, yet **they do not turn the repository into an atomic transaction**, do not roll back failed mid-batch writes/uploads, and do not replace quality gates, staging, or promotion. Enable them when suited to the entire reactor, and verify via artifacts, repository contents, logs, and test reports from that exact invocation.

## 25. Official references

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): distinguishing `verify`/`install`/`deploy`.
- [Apache Maven — Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Reactor sorting, `-pl`, `-am`, `-rf`, and handling failures.
- [Maven Install Plugin 3.1.4 — install:install](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html): `installAtEnd`, default false, scope, and behavior.
- [Maven Install Plugin — Introduction](https://maven.apache.org/plugins/maven-install-plugin/): local repository and install lifecycle.
- [Maven Deploy Plugin 3.1.4 — deploy:deploy](https://maven.apache.org/plugins-archives/maven-deploy-plugin-3.1.4/deploy-mojo.html): `deployAtEnd`, `altDeploymentRepository`, default false.
- [Maven Deploy Plugin — deploy:deploy](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): notes on non-atomic/partial uploads in current documentation.
- [Maven Deploy Plugin — Project Deployment](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): `distributionManagement` and remote repositories.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): `localRepository`, server credentials, mirrors.
- [Maven Surefire Plugin — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html): running JUnit Jupiter tests.
- [Maven Compiler Plugin — Setting --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): Java 17 target.
