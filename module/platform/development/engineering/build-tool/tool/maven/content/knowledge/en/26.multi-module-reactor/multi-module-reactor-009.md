# Resuming from a Module with `-rf` and Which Inputs Must Still Be Available in the Maven Reactor

## 1. The Problem: A Multi-Module Build Fails in the Middle

A Maven project may have a parent/aggregator POM and multiple interdependent modules:

```text
reactor-resume-lab (aggregator, packaging=pom)
    ├── core-lib        -> core library
    ├── service-app     -> depends on core-lib
    └── ops-cli         -> depends on service-app
```

When running from the root directory:

```bash
mvn clean verify
```

Maven **Reactor** collects, sorts, and builds the selected modules according to dependency relationships. Suppose `core-lib` succeeds, yet a unit test in `service-app` fails. Under default fail-fast mode, module `ops-cli` afterward is not built.

Maven typically suggests:

```text
After correcting the problems, you can resume the build with the command
  mvn <args> -rf :service-app
```

You fix the error and run:

```bash
mvn verify -rf :service-app
```

At first glance it looks sufficient: no time wasted re-running `core-lib`. Yet in **Maven 3.x**, this command can fail immediately during dependency resolution:

```text
Could not find artifact com.example:core-lib:jar:1.0-SNAPSHOT
```

Why? Because `-rf` **excludes projects prior to the starting point from the build set**, while `service-app` **still needs the artifact** provided by `core-lib`. If earlier you only ran `verify` or `package`, `core-lib`'s artifact may sit in `core-lib/target/` yet **not be installed into the local Maven repository**. When `core-lib` is no longer an active reactor member, Maven does not automatically use `target/core-lib-1.0-SNAPSHOT.jar` instead of coordinate-based dependency resolution.

**Core message: `-rf` saves the effort of rebuilding earlier projects, yet does not save their state and does not prepare missing inputs automatically.** Every input needed by subsequent projects must already be available via the Maven reactor, repository, filesystem, or corresponding infrastructure.

This lesson focuses on:
1. How `--resume-from`/`-rf` selects the module set.
2. Differences among `-rf`, `-pl`, `-am`, `-amd`, `-N`, and failure modes.
3. Which inputs must remain available: internal JARs/POMs, parent, plugins, generated resources, external services.
4. Why `target/*.jar` differs from `~/.m2/repository` and reactor-resolved artifacts.
5. **Maven 3**'s limitation when combining `-rf` with `-am`, and **Maven 4**'s improvements.
6. A complete multi-module Java 17 example: intentionally failing a test, fixing it, and resuming properly.
7. Using `verify`, `install`, isolated local repositories, and CI safely.
8. Troubleshooting, checklist, and verification exercises.

The primary examples use **Maven 3.9.x**, **JDK 17+**, Maven Compiler Plugin 3.13.0, Surefire 3.5.2, and JUnit Jupiter 5.11.4. Maven 4 is covered separately because subproject selection order, `--resume`, and `--also-make` combinations differ.

## 2. What Is the Reactor and How Does Maven Decide Order?

### 2.1. Aggregation Is Not Inheritance

A POM with:

```xml
<packaging>pom</packaging>
<modules>
    <module>core-lib</module>
    <module>service-app</module>
    <module>ops-cli</module>
</modules>
```

acts as an **aggregator**: Maven sees the list of modules to build together.

A child POM with:

```xml
<parent>
    <groupId>com.example</groupId>
    <artifactId>reactor-resume-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
</parent>
```

is an **inheritance** relationship: the child inherits properties, `pluginManagement`, and allowed configurations from the parent. The two concepts are often combined, yet **are not synonymous**. Projects exist where an aggregator is not the parent or the parent lives outside the source tree. When resuming, having the aggregator/parent POM **read to construct the model** differs from having the parent **executed as a project through lifecycle phases**.

In the lab, the root POM acts as both aggregator and parent for simplicity. `<modules>` specifies module directories; `<parent>` in each child tells Maven which POM to inherit from.

### 2.2. Reactor Collection, Sorting, and Selection

Maven documentation describes three core tasks of the Reactor:
1. **Collect** modules declared in the aggregator.
2. **Sort** so a project providing a dependency builds before a project using it.
3. **Execute** selected projects in the proper order.

Relationships influencing sorting include:
- A dependency from one module to another in the reactor.
- A plugin declaration using a plugin built in the reactor.
- A plugin dependency and build extension belonging to the reactor.
- Parent/subproject relationships per Maven model and version.
- `<modules>` order when no stronger relationship determines order.

**Merely appearing in `dependencyManagement` or `pluginManagement` does not create an instantiated build-order relationship.** To make `service-app` actually depend on `core-lib`, declare the dependency in `<dependencies>` (or an actual plugin/build extension relationship), not merely a version in `dependencyManagement`.

In the example project:

```text
reactor-resume-lab
       |
       v
   core-lib
       |
       v
  service-app
       |
       v
    ops-cli
```

Arrows represent **required order**: `service-app` needs `core-lib`; `ops-cli` needs `service-app`. Even if `<modules>` lists them in another order, the Reactor must still sort by dependency relationships.

### 2.3. Failure Modes Affect Projects After an Error

```bash
mvn -ff verify
mvn -fae verify
mvn -fn verify
```

- `-ff`/`--fail-fast`: stops at the first failure; typical default.
- `-fae`/`--fail-at-end`: continues modules that can build independently, then reports failures at the end.
- `-fn`/`--fail-never`: continues and does not return a failing exit status as usual; very easy for CI to misinterpret.

After `-fae`, the Reactor Summary can contain **FAILURE**, **SUCCESS**, and **SKIPPED** at various positions; `-rf` cannot be treated as "re-run only the failed modules." It selects **a slice from a starting point in reactor order**. Independent modules earlier than the selected point that had failed will not be re-run.

In quality-check pipelines, normally keep fail-fast or fail-at-end per policy; never use fail-never to mask test failures.

## 3. What Does `-rf` / `--resume-from` Actually Do?

### 3.1. Syntax

Two equivalent forms:

```bash
mvn verify -rf :service-app
mvn verify --resume-from :service-app
```

Selector `:service-app` targets the project with `artifactId=service-app` in the reactor; `groupId:artifactId` or a relative path is also helpful when names collide. For example:

```bash
mvn verify -rf com.example:service-app
mvn verify -rf service-app
```

When run from an aggregator root containing module directory `service-app`, all three forms target the same module. However, **do not guess selectors when a monorepo has duplicate `artifactId`s**: use full `groupId:artifactId` or paths and verify Reactor Build Order.

In Maven 3, running from the **root aggregator** is least error-prone. If inside another directory, use `-f path/to/root/pom.xml` or switch back to root so the Reactor sees the intended project set.

### 3.2. Resuming "From" Means Including the Starting Module

Suppose the post-sorting order is:

```text
1. reactor-resume-lab (parent)
2. core-lib
3. service-app      <- failed
4. ops-cli
```

The command:

```bash
mvn verify -rf :service-app
```

selects modules from `service-app` onward in reactor order:

```text
service-app
ops-cli
```

**Does not select `core-lib`**, nor run lifecycles on the parent aggregator. That is the optimization of `-rf`: **not redoing earlier modules**. Yet those earlier parts may still supply dependencies, plugin JARs, generated code, files, or services needed by the later two modules.

`-rf` **does not reopen a stopped Maven process**, does not keep an in-memory dependency graph, does not snapshot `target`, and does not save unit test results already run. Each Maven command starts a fresh reactor/project session.

### 3.3. Do Not Mistake `-rf` for Incremental Build or Cache

If you run:

```bash
mvn clean verify -rf :service-app
```

`clean` applies to **the projects actually included in the selected build**, not running `clean` on skipped `core-lib`. Yet it also does not make Maven "remember" that `core-lib` compiled cleanly last time in a way the dependency resolver can consume.

Similarly, if you edit `core-lib`'s source after a failed build and only resume from `service-app`, an old JAR version in the local repository can be picked up, making the build **green while testing against old code**. Whenever upstream source changes, re-include upstream in the reactor with `-pl ... -am` or run a full build.

### 3.4. `-rf` Selects a Suffix, Not a Single Module Alone

When `ops-cli` follows `service-app`, `-rf :service-app` runs **both** (unless filtered otherwise). If you only want to run `service-app` and its required dependencies, use:

```bash
mvn -pl :service-app -am verify
```

This command selects the target module and required upstream reactor dependencies without pulling in all downstream modules. When checking how a change in `core-lib` affects both `service-app`/`ops-cli`, you can run the full reactor or select the final downstream target with `-am`:

```bash
mvn -pl :ops-cli -am verify
```

This command is very useful for our lab, since `ops-cli` depends on `service-app` and then `core-lib`; Maven puts all needed prerequisites into the reactor selection.

## 4. Which Inputs Must Remain Available When Using `-rf`?

Not every downstream module needs only its own bytecode. A module can require **multiple kinds of inputs**, and since `-rf` drops earlier projects, you must identify which sources remain resolvable.

### 4.1. Internal Artifacts of Upstream Modules

For example, `service-app` declares:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>core-lib</artifactId>
    <version>1.0-SNAPSHOT</version>
</dependency>
```

When running the **full reactor**, Maven has project `core-lib` in the session and can use **reactor workspace resolution** for `com.example:core-lib:1.0-SNAPSHOT`. No installation into `~/.m2` is needed for a full-reactor `verify` to work.

When running `-rf :service-app` on Maven 3, `core-lib` is excluded from active build selection. Maven needs an artifact resolvable by coordinates, typically from:
- Local repository: `~/.m2/repository/com/example/core-lib/1.0-SNAPSHOT/...jar` and related POM, installed via a previous `mvn install`.
- Remote repository/mirror, if the artifact was published at a matching dependency version.
- Another intentional workspace/custom resolver, if supported by the environment.

**Having `core-lib/target/core-lib-1.0-SNAPSHOT.jar` sitting in the source tree is not enough on its own.** `package` produces outputs in `target`; `install` adds artifacts and metadata into the local repository. Never mistake `BUILD SUCCESS` on `core-lib package` for consumers outside the active reactor being able to resolve those coordinates.

### 4.2. Parent POM and Imported BOMs

Child modules have parent:

```xml
<parent>
    <groupId>com.example</groupId>
    <artifactId>reactor-resume-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

Maven can read the parent POM at `../pom.xml` to construct the effective project model even though the parent is not executed in the `-rf` slice. However, if the parent resides only in a repository, `relativePath` is wrong, or the parent is an artifact of a module outside the current build, resolving model/plugin versions can fail.

If the parent was installed in a prior `mvn install`, model resolution is more stable, yet **never treat an existing parent POM as a substitute for other required artifacts**. Parent config and compiling/packaging libraries are two separate tasks.

For BOM imports or plugins used in the build, Maven still needs the corresponding POMs/JARs from local/remote repos or the reactor if present. `-rf` does not turn an incomplete Maven offline cache into a complete one.

### 4.3. Generated Outputs from Upstream

Some projects use plugins to produce:
- Java sources or bytecode before `compile`;
- OpenAPI/Protobuf/Avro schemas, generated classes;
- shared test fixtures/`test-jar` artifacts with classifier `tests`;
- filtered resource bundles/configs;
- WARs, ZIPs, Docker images, database migrations, or deployment descriptors;
- artifacts built by a plugin published by another module.

If `service-app` needs `core-lib` to produce `core-lib-1.0-SNAPSHOT-tests.jar`, then the **`tests`-classifier JAR** must also be built/resolved, not just the main JAR. If a build plugin in an earlier module writes files to a path outside its own module, `-rf` does not guarantee those files remain or match the right version.

Check in practice:
1. **Is the input a Maven artifact?** Can `GAV + packaging + classifier` be resolved in the reactor/repository?
2. **Is the input a file path?** Does the file still exist at the right path, version, and checksum?
3. **Is the input external state?** Is the service/container/db/environment variable still alive and idempotently initialized?
4. **Is the input a plugin/build extension?** Can the Maven resolver locate the plugin artifact, plugin dependencies, and generated metadata?
5. **Is the input a secret/toolchain?** Are settings, profiles, JDK, Maven Wrapper, certificates, and credentials identical to the initial run?

### 4.4. Install, Deploy, Package, and Local Repository

| Phase/Command | Typical Output | Meaning for Resume |
| --- | --- | --- |
| `mvn compile` | `target/classes` | Classfiles for the module; does not create a resolvable JAR in local repo |
| `mvn package` | `target/*.jar` | Packages artifact; does not install into `~/.m2` |
| `mvn verify` | Artifact passed checks through `verify` | Normally has not installed artifact into local repo |
| `mvn install` | JAR/POM installed into local repo | Installed upstream modules can be resolved by a later `-rf` slice |
| `mvn deploy` | Artifact published to remote repo | Can be downloaded by later runs via repository/mirror |
| `mvn clean` | Deletes `target` of selected modules | Does not clean `~/.m2` |

**Do not default to running `install` every time.** Many teams prefer `mvn verify` to avoid pushing work-in-progress SNAPSHOTs into the local repo, preventing masking bugs with stale artifacts. `install` is only useful when you **have a reason** for consumers outside the active reactor to resolve artifacts by coordinates.

### 4.5. Stale SNAPSHOTs: A Green Build Can Still Be Wrong

Suppose `~/.m2` already contains:

```text
com.example:core-lib:1.0-SNAPSHOT  (yesterday's build)
```

Today you edit `core-lib/NumberRules.java` yet run only `mvn verify -rf :service-app`. If Maven resolves yesterday's SNAPSHOT, `service-app` may compile/test against the old API or hit `NoSuchMethodError` at runtime.

Do not use `-U` as a magic wand for every situation:
- `-U` controls checking/updating remote repository artifacts/SNAPSHOTs per policy and Maven version.
- It **does not compile the latest `core-lib` source** if `core-lib` is absent from the reactor and unpublished.
- If the remote repository holds an old snapshot, `-U` could even download that stale build instead of working-tree code.

Inputs must match the right **source revision + artifact version + configuration**, not just "resolve anything with the same GAV."

## 5. Distinguishing `-rf`, `-pl`, `-am`, and `-amd`

### 5.1. Maven 3 Comparison Table

| Parameter | Full Name | Effect |
| --- | --- | --- |
| `-rf :service-app` | `--resume-from` | Starts at `service-app` in reactor order and continues through following modules |
| `-pl :service-app` | `--projects` | Selects only the named module (when not combined with other options) |
| `-pl :service-app -am` | `--also-make` | Selects `service-app` **and upstream prerequisites** in the reactor |
| `-pl :core-lib -amd` | `--also-make-dependents` | Selects `core-lib` **and modules depending on it** |
| `-pl :ops-cli -am` | `--projects` + `--also-make` | Selects `ops-cli` and modules it needs: `core-lib`, `service-app`, parent/model as needed |
| `-N` | `--non-recursive` | Builds only the current project instead of entering modules |
| `-ff` | `--fail-fast` | Stops at the first failure |
| `-fae` | `--fail-at-end` | Continues buildable modules, reports failure afterward |

In Maven 3, when standing at **root**, `:artifactId` is clearer than relative paths; `-pl module-dir` also works when the directory is valid. In Maven 4, selection introduces changes for subproject discovery/aggregators, so consult the guide for your major version.

### 5.2. Do Not Equate `-am` and `-amd`

`-am` selects **dependencies walking upward** from the target module: selecting `ops-cli` includes `service-app` and `core-lib`.

`-amd` selects **dependents walking downward**: selecting `core-lib` adds modules that use it (directly or indirectly) to the build set.

One of the safest commands when modifying `core-lib` and testing all related modules is:

```bash
mvn -pl :ops-cli -am verify
```

It rebuilds the full dependency chain up through the final `ops-cli` check. If the project has multiple downstream branches not passing through `ops-cli`, a full build or `-amd` from `core-lib` is more suitable.

### 5.3. Maven 3: `-rf` and `-am` Have a Documented Trap

Maven 3 has a long-standing limitation/bug **MNG-6863**: combining `--resume-from` with `--also-make` does not rebuild upstream modules as some users expect.

The command:

```bash
mvn verify -rf :service-app -am
```

**is not a reliable fix** when `core-lib` was not previously installed and is excluded from the resume slice. It can still miss `core-lib`'s artifact. When current upstream code is needed, on Maven 3 prefer:

```bash
mvn -pl :ops-cli -am verify
```

or the full reactor:

```bash
mvn verify
```

Official Maven 4 documentation notes reactor improvements: MNG-6863 is fixed, and `-rf ... -am` can re-select upstream dependencies under the new rules. Do not apply Maven 4 solutions to CI environments still running Maven 3.

### 5.4. Maven 4: Adding `--resume`/`-r`

Maven 4 adds:

```bash
mvn verify --resume
mvn verify -r
```

to resume from the failed subproject of the previous build per Maven 4 capabilities. On Maven 4, the docs also illustrate:

```bash
mvn verify -rf :service-app -am
mvn verify -r -am
```

These options **should not be copied verbatim to Maven 3**. In the hands-on lab below, we deliberately use Maven **3.9.x** and `-rf` naming a module, ensuring upstream artifacts are available or rebuilt with `-pl/-am`.

## 6. Complete Java 17 Example: One Root and Three Modules

The example avoids Spring, databases, or external services to focus on **reactor dependency resolution**. It has a math library, a string-formatting service, and a printing CLI. The middle module contains a JUnit test whose assertion we can edit to **intentionally fail the build mid-reactor**.

### 6.1. Directory Structure

```text
reactor-resume-lab/
├── pom.xml
├── core-lib/
│   ├── pom.xml
│   └── src/main/java/com/example/core/NumberRules.java
├── service-app/
│   ├── pom.xml
│   ├── src/main/java/com/example/service/ReportService.java
│   └── src/test/java/com/example/service/ReportServiceTest.java
└── ops-cli/
    ├── pom.xml
    └── src/main/java/com/example/cli/CliApp.java
```

**Dependency graph:**

```text
ops-cli -> service-app -> core-lib
```

In root's `<modules>`, we **intentionally list dependency order in reverse** to prove the Reactor reorders properly using instantiated dependency relationships.

### 6.2. Complete Root `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>reactor-resume-lab</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <!-- Intentionally list dependency order in reverse -->
    <modules>
        <module>ops-cli</module>
        <module>service-app</module>
        <module>core-lib</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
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
                    <version>3.1.3</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

**Analysis:**
- Root both aggregates and acts as parent.
- `<modules>` lists `ops-cli` before `core-lib`, yet the Reactor uses the dependency graph to order `core-lib` before `service-app` before `ops-cli`.
- `pluginManagement` in root manages versions for goals used by lifecycle mappings; it **does not create dependency relationships between modules**.
- `project.build.sourceEncoding` and Java `release=17` are inherited by children.
- Plugins are pinned so the build relies less on Super POM/default versions; `mvn -version` still must show a valid JDK.
- `1.0-SNAPSHOT` coordinates stay consistent across all four POMs. When changing version, update all references properly.

### 6.3. `core-lib/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>reactor-resume-lab</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>core-lib</artifactId>
    <packaging>jar</packaging>
</project>
```

Because it has a parent, the module inherits `groupId`/`version`. If deploying the module standalone without the parent at `../pom.xml`, the parent must be provided via repository or `relativePath` adjusted. This example keeps the parent on the filesystem for easy verification.

### 6.4. `core-lib/src/main/java/com/example/core/NumberRules.java`

```java
package com.example.core;

public final class NumberRules {
    private NumberRules() {
    }

    public static int twice(int number) {
        return number * 2;
    }
}
```

This is library code needing no external dependencies. `NumberRules.twice(4)` returns `8`, which is the input to the service module.

### 6.5. `service-app/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>reactor-resume-lab</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>service-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>core-lib</artifactId>
            <version>1.0-SNAPSHOT</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

**Note:** In this POM, the `core-lib` dependency is an **actual** relationship in `<dependencies>`, not unused version management. It forces the Reactor to order `core-lib` before `service-app`. JUnit Jupiter is strictly a test-scope dependency and does not enter `service`'s runtime classpath.

### 6.6. `service-app/src/main/java/com/example/service/ReportService.java`

```java
package com.example.service;

import com.example.core.NumberRules;

public final class ReportService {
    private ReportService() {
    }

    public static String render(int value) {
        return "value=" + NumberRules.twice(value);
    }
}
```

`service` directly references `core-lib`'s class. If `core-lib` is missing from the **compile classpath**, the Maven Compiler Plugin cannot compile. If compile passes yet runtime classpath lacks `core-lib`, calling `render` causes `NoClassDefFoundError`/`ClassNotFoundException`.

### 6.7. `service-app/src/test/java/com/example/service/ReportServiceTest.java`

```java
package com.example.service;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class ReportServiceTest {
    @Test
    void rendersDoubledNumber() {
        assertEquals("value=8", ReportService.render(4));
    }
}
```

This test **PASSES by default**. To **reproduce a mid-reactor failure**, we will temporarily change expected value `"value=8"` to `"value=9"`. Do not leave the wrong assertion in final code; it is solely for the failure-and-resume experiment.

Because Surefire 3.5.2 supports JUnit Jupiter and the class name ends with `Test`, this test is discovered when running the `test` phase in `service-app`.

### 6.8. `ops-cli/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.example</groupId>
        <artifactId>reactor-resume-lab</artifactId>
        <version>1.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>ops-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>service-app</artifactId>
            <version>1.0-SNAPSHOT</version>
        </dependency>
    </dependencies>
</project>
```

`ops-cli` directly depends on `service-app` and receives `core-lib` as a transitive dependency where scopes apply. Using a transitive dependency does not alter runtime needs: when actually running, both `service-app` and `core-lib` must be on the runtime classpath. The CLI demo uses all three `target/classes` directories so the command runs independently of whether JARs are installed.

### 6.9. `ops-cli/src/main/java/com/example/cli/CliApp.java`

```java
package com.example.cli;

import com.example.service.ReportService;

public final class CliApp {
    private CliApp() {
    }

    public static void main(String[] args) {
        System.out.println(ReportService.render(4));
    }
}
```

This is a minimal executable class without a `Main-Class` manifest entry. Hence the example runs via `java -cp`; do **not** run `java -jar ops-cli/target/ops-cli-1.0-SNAPSHOT.jar` expecting an entry point.

### 6.10. Creating the Project and Checking the Baseline

From the `reactor-resume-lab` directory:

```bash
mvn -version
mvn clean verify
```

Expected Maven Reactor Summary when tests pass:

```text
reactor-resume-lab .................... SUCCESS
core-lib .............................. SUCCESS
service-app ........................... SUCCESS
ops-cli ............................... SUCCESS
BUILD SUCCESS
```

Timings, lines, and full logs may differ. What to observe is that **execution order** differs from the reverse-listed `<modules>` order. Surefire runs **1 test, 0 failures** in `service-app`; `core-lib` and `ops-cli` have no tests.

Run the CLI from **root** on Linux/macOS:

```bash
java -cp "ops-cli/target/classes:service-app/target/classes:core-lib/target/classes" com.example.cli.CliApp
```

Or Windows PowerShell/CMD:

```powershell
java -cp "ops-cli/target/classes;service-app/target/classes;core-lib/target/classes" com.example.cli.CliApp
```

**Exact stdout of the Java program:**

```text
value=8
```

This is stdout from `CliApp.main`, not the full Maven log. In real projects, you can use the dependency plugin or exec plugin to construct classpaths, configured carefully to avoid confusion with deployment artifacts.

## 7. Experiment A: `verify` Fails, `-rf` Lacks Upstream Artifact

### 7.1. Preparing an Isolated Local Repository (Optional, Helpful for Verification)

If you have previously run `install` with `com.example:core-lib:1.0-SNAPSHOT` into `~/.m2`, a resume command might "accidentally" succeed using the old copy. To observe the true mechanism without deleting shared data, use an **isolated test local repo**. Pass the same option on all illustrative commands:

```bash
-Dmaven.repo.local=./.m2-reactor-demo
```

This is a new directory under root **of your own choosing**; Maven can re-download required plugins/dependencies into this repo. **Do not delete `~/.m2` or your real working repository to reproduce errors.** If isolation is unnecessary, omit this option and note that results depend on your existing local repository/cache.

When using an isolated repo, **keep the same property across every run in the experiment sequence**, avoiding one command reading repo A and the next reading repo B.

### 7.2. Intentionally Failing the Test

In `ReportServiceTest.java`, temporarily change:

```java
assertEquals("value=8", ReportService.render(4));
```

to:

```java
assertEquals("value=9", ReportService.render(4));
```

Run from root:

```bash
mvn -Dmaven.repo.local=./.m2-reactor-demo clean verify
```

Expected (after downloading required plugins/dependencies):
- Root aggregator `SUCCESS`.
- `core-lib` compile/package `SUCCESS`.
- `service-app` test FAILS because expected `value=9` vs. actual `value=8`.
- `ops-cli` `SKIPPED` due to fail-fast.
- `core-lib/target/core-lib-1.0-SNAPSHOT.jar` exists because `verify` passes through `package`.
- **No new `core-lib` JAR is installed into the test local repo solely from `verify`**.

Summary:

```text
reactor-resume-lab ............... SUCCESS
core-lib ......................... SUCCESS
service-app ...................... FAILURE (unit test assertion)
ops-cli .......................... SKIPPED
BUILD FAILURE
```

**Do not misdiagnose the cause:** in the initial run, `service-app` used `core-lib` from the reactor, so the dependency was available. The intentional error was an **assertion mismatch**, not a dependency resolution error.

### 7.3. Fixing the Test and Trying to Resume

Restore the correct assertion:

```java
assertEquals("value=8", ReportService.render(4));
```

Then run:

```bash
mvn -Dmaven.repo.local=./.m2-reactor-demo verify -rf :service-app
```

With **Maven 3** and an **isolated repo without `core-lib` installed**, this command fails before running tests:

```text
Could not resolve dependencies for project com.example:service-app...
Could not find artifact com.example:core-lib:jar:1.0-SNAPSHOT
```

This is the **expected error form**; plugin/stack traces, repository URLs, and exact wording vary by Maven/settings. Maven does not pull `core-lib` from the reactor because it precedes `service-app` and was excluded by `-rf` from the active reactor selection. `core-lib/target/...jar` is only workspace output, not installed.

**Do not try `-rf :core-lib -am` expecting Maven 3 to handle every upstream as desired.** The simplest, most reliable fix here is selecting a project set containing prerequisites:

```bash
mvn -Dmaven.repo.local=./.m2-reactor-demo -pl :ops-cli -am verify
```

or the full reactor:

```bash
mvn -Dmaven.repo.local=./.m2-reactor-demo verify
```

Both include `core-lib` in the active reactor, so `service-app` resolves the dependency from the project currently being built. With the restored code, tests pass and `ops-cli` completes.

### 7.4. Why Not Recommend Turning Every `verify` into `install`?

Another approach is installing upstream into the local repository. However, running `mvn install` for every build during the day can leave stale `SNAPSHOT`s in the local repo, raising the risk of consumers resolving code different from the working tree. Maven 4 improves reactor behaviors and recommends `verify` for ordinary builds when possible.

Practical advice:
- **Developing and testing within the same reactor:** `verify` or `-pl ... -am verify`.
- **Needing `-rf` on Maven 3:** do so only when upstream artifacts are already available at the exact version, or prepared intentionally.
- **Needing consumers outside the reactor to use an internal artifact:** `install` may fit, yet manage freshness, repositories, and CI carefully.

## 8. Experiment B: `install` Fails, `-rf` Reuses Installed Upstream

### 8.1. Triggering the Failure and Running `install`

To contrast with Experiment A, set the assertion back to `"value=9"` once more (only for the experiment), and run:

```bash
mvn -Dmaven.repo.local=./.m2-reactor-demo clean install
```

Building in order:
1. Root aggregator is `install`ed into the local repo (POM).
2. `core-lib` compiles, packages, and **installs** its main JAR + POM into the local repo.
3. `service-app` compiles because the reactor has `core-lib`, yet the test fails.
4. `service-app` does not reach the `install` phase; `ops-cli` is skipped.

The result is still `BUILD FAILURE`, yet differs from Experiment A because the **`core-lib` artifact was installed into the local repository**. Inside the test repo, paths look like:

```text
.m2-reactor-demo/
  com/example/reactor-resume-lab/1.0-SNAPSHOT/...pom
  com/example/core-lib/1.0-SNAPSHOT/...jar
  com/example/core-lib/1.0-SNAPSHOT/...pom
```

The `...` in the diagram denotes metadata/SNAPSHOT filenames generated by Maven; not files to write manually. Never manually edit or copy files inside a local repo to fix resolution.

### 8.2. Fixing the Error and Resuming Properly

Restore the assertion:

```java
assertEquals("value=8", ReportService.render(4));
```

Run:

```bash
mvn -Dmaven.repo.local=./.m2-reactor-demo install -rf :service-app
```

In Maven 3, now:
- Root/`core-lib` are not rebuilt because `-rf` skips them.
- `service-app` resolves `com.example:core-lib:1.0-SNAPSHOT` from the local repo populated by the earlier `install`.
- `service-app` passes its test and is installed.
- `ops-cli` runs next, resolving `service-app` from the active reactor and `core-lib` via dependency resolution.
- Both modules in the resumed slice reach `SUCCESS` once code is restored.

Expected Reactor Summary of the **resume run**:

```text
service-app ...................... SUCCESS
ops-cli .......................... SUCCESS
BUILD SUCCESS
```

This demonstrates `-rf` working when prerequisites **are already available**. Do not assume Maven remembers earlier succeeding modules from results stored in `target`.

### 8.3. If the Initial Build Was `verify`, You Can Prepare Upstreams via Targeted `install`

Instead of running a full reactor install beforehand, you can selectively install the exact needed upstream:

```bash
mvn -Dmaven.repo.local=./.m2-reactor-demo -pl :core-lib -am install
mvn -Dmaven.repo.local=./.m2-reactor-demo -rf :service-app verify
```

The first command selects `core-lib` and its reactor prerequisites, including parent when needed, and installs the artifact. The second starts from `service-app`. This can be useful when downstream builds are heavy and upstream artifacts are well-controlled.

Still, for reproducible CI/PRs, `mvn -pl :ops-cli -am verify` or full `mvn verify` is clearer and avoids local install state.

## 9. What Counts as "Input Still Available" vs. "Right Input"?

### 9.1. Available Does Not Mean Right Version

Before resuming, answer four questions:

1. **Same coordinates?** Does the artifact match exact `groupId:artifactId:version:type:classifier`?
2. **Same source content?** Was it built from the current commit/source revision or an older one?
3. **Same build config?** Same profiles, JDK/toolchain, filter properties, and annotation processors?
4. **Same environment?** Same credentials/settings/repos as CI? Are external services still on the right schema/version?

A `core-lib:1.0-SNAPSHOT` in the local repo might have been installed from an old commit with an accidentally compatible API. A green resume does not guarantee you tested the working tree's upstream edits.

### 9.2. Generated Outputs and Idempotency

With source generation, an earlier module may generate schemas/code into `target/generated-sources`. `-rf` does not run code-generation goals in earlier modules. If downstream references files by relative path instead of a versioned Maven artifact, leftover old files can yield a false-green build.

Prefer:
- Packaging generated code/resources into an artifact with clear coordinates instead of referencing `../other-module/target` directly.
- Generating inputs in standard phases (`generate-sources`, `generate-resources`) inside the owning module.
- Making startup/migration/teardown scripts idempotent if resuming is needed.
- Checking the build pipeline README regarding generated metadata, container images, database schemas, and external state.
- When unsure which revision an artifact came from, **re-running the full reactor or `-pl ... -am`**.

### 9.3. Plugin/Build Extension Modules

Not only Java libraries are prerequisites. A module may produce a custom Maven plugin or build extension used by later modules. Reactor sorting considers instantiated plugin/build-extension relationships. If a plugin module precedes `-rf` and the plugin artifact is not installed/resolved, resuming can fail right during build setup rather than waiting for compilation.

When seeing `PluginResolutionException`, `PluginDescriptorParsingException`, or build extension loading errors, do not lump them with a missing `core-lib` JAR. Identify the **plugin/extension artifact** needed in the repo/active reactor and how Maven loads it.

### 9.4. External Infrastructure and CI Cache

`-rf` does not know whether a database container is running, a queue is initialized, a test service exists, or a secret token is still valid. A pipeline might:
- run migrations in an earlier module and tests in a later module;
- build a Docker image for integration tests;
- write fixtures to a shared directory;
- upload an artifact to an internal registry and download it later.

When resuming, such prerequisites must be **restored from artifact caches/registries** or have their **setup steps re-run** intentionally. Never rely on a container left alive from a previous run as an implicit condition for a passing build.

**Fresh CI runners often have different workspaces/local repositories/caches.** A `-rf` command passing on a laptop thanks to `~/.m2` does not mean it succeeds on a clean runner. CI should pass artifacts across jobs explicitly or build the full dependency closure within one job.

### 9.5. What Happens with `-o` and `-U`?

```bash
mvn -o verify -rf :service-app
mvn -U verify -rf :service-app
```

- `-o`/`--offline` uses only artifacts/metadata already cached locally; if `core-lib` is not installed, resume fails even more clearly.
- `-U` checks snapshot/update metadata per Maven Resolver policy; it **does not turn `core-lib/target/*.jar` into an installed artifact**.

Never try to fix missing reactor dependencies solely by turning on `-X`, passing `-U`, or deleting caches. Those commands do not rebuild upstream source. Usually you must fix the **selected reactor set** or prepare artifacts properly.

## 10. Choosing Commands by Scenario

| Scenario | Suitable Maven 3 Command | Reason |
| --- | --- | --- |
| Build/test everything | `mvn clean verify` | Reactor includes all modules and current source |
| Check only `service-app` and upstream | `mvn -pl :service-app -am verify` | `core-lib` joins the active reactor |
| Check through `ops-cli`, including prerequisites | `mvn -pl :ops-cli -am verify` | Includes both `core-lib` and `service-app` |
| Upstream installed at right version, resume from `service-app` | `mvn verify -rf :service-app` | Local repo supplies `core-lib` |
| Ran `install` and `service-app` failed | `mvn install -rf :service-app` | Avoids re-running root/`core-lib` if still valid |
| Ran only `verify`/`package` then failed; `core-lib` not installed | `mvn -pl :ops-cli -am verify` or full verify | Does not rely on upstream artifacts in repo |
| Want to install only upstream to resume later | `mvn -pl :core-lib -am install` | Installs `core-lib`/parent as prerequisites |
| `core-lib` source just changed | `mvn -pl :ops-cli -am verify` or full verify | Avoids stale SNAPSHOTs |
| Multiple independent modules after failure | Check Reactor Summary before picking `-rf` | `-rf` selects a suffix, not a list of modules to retry |
| Maven 4 and wanting resume with prerequisites | `mvn verify -rf :service-app -am` or `mvn verify -r -am` | Maven 4 handles reactor selection differently from Maven 3 |

**Remember every command must run with the same Maven major version, right root POM/settings/profiles, and expected local repo.** A `-rf` example working in Maven 4 does not prove it works the same way on Maven 3.9.x.

## 11. Troubleshooting When Resume Fails

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `Could not find artifact ...:core-lib` | `core-lib` precedes `-rf` and is not installed/published | Use `-pl ... -am` or install the right upstream |
| `Could not resolve parent POM` | Parent missing from repo/wrong `relativePath` | Check parent coordinates, `relativePath`, install parent |
| `core-lib/target/*.jar` exists yet Maven says missing | `target` output is not the local repository | `install` or include module in active reactor |
| `-rf` succeeds against old code | Old SNAPSHOT/POM in local repo | Rebuild upstream; check source/version |
| `-rf ... -am` still omits prerequisites | Maven 3 bug MNG-6863 | Use `-pl ... -am`; fixed in Maven 4 |
| `-r` does not work like examples | Running Maven 3, not Maven 4 | Use `-rf :artifactId` or corresponding Maven 3 command |
| `-rf :module` reports project not found | Wrong selector or different root reactor | Run from root, check `<modules>` and GAV |
| Module runs after `-rf` despite earlier `SUCCESS` | `-rf` selects a suffix in reactor order | Use `-pl`/`-am` if a different set is wanted |
| Earlier module `FAIL`ed yet wasn't retried | Fail-at-end produced multiple failures; `-rf` picks after one point | Read Reactor Summary, pick a wide enough scope |
| `NoClassDefFoundError` in tests | Classpath uses different artifact version/lacks runtime dep | Inspect `dependency:tree`, JAR, reactor selection |
| `PluginResolutionException` | Earlier plugin/build extension artifact unresolved | Check plugin graph, repos, cached artifacts |
| Missing generated source | Generator in skipped earlier module | Run upstream goal or build prerequisites |
| Clean CI fails while laptop passes | Fresh runner lacks local repo/install state | Build full reactor or cache/publish dependencies properly |
| `-o` causes resolution failure | Artifact absent from local repo | Drop offline mode where allowed or prepare local artifacts |
| `-U` does not help | Upstream source not built/installed | Bring upstream into reactor or install |
| Build order differs from `<modules>` | Maven sorts by instantiated dependencies | Expected behavior |
| Green build yet dependent module untested | `-pl` selected too narrowly | Select downstream target with `-am` or build full reactor |
| `-N` prevents child modules from building | Non-recursive | Drop `-N` or run proper root reactor command |
| Old test report tricks you into thinking pass | Forgot `clean` or read wrong module | Check timestamps, per-module Surefire reports |

### 11.1. Steps to Identify the Failing Module

1. Read Maven's **Reactor Summary** from the actual failure, noting the failed project/`artifactId` and which modules were `SUCCESS`/`SKIPPED`.
2. Record the **original command**, especially lifecycle goal (`package`, `verify`, `install`), `-P`, `-D`, `-s`, `-o`, `-U`, and `-Dmaven.repo.local`.
3. Identify the target module to resume by **`artifactId`/GAV or actual path**.
4. List dependency/plugin/extension prerequisites of that module.
5. Check whether they reside in the active reactor, local/remote repository, or a plugin-generated path.
6. If upstream source changed, prefer rebuilding upstream rather than relying on an old local SNAPSHOT.
7. Pick the minimal command that **includes all relevant modules**.
8. Inspect test reports, build outputs, and runtime paths after a successful run.

### 11.2. Helper Commands

```bash
mvn -version
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
mvn -pl :service-app -am verify
mvn -pl :ops-cli -am verify
```

- `help:effective-pom` verifies parent, `dependencyManagement`, and `pluginManagement` in effect.
- `dependency:tree` displays dependencies seen by the Maven resolver per module; in multi-module builds, specify `-pl`/appropriate config and remember direct plugin goals may require upstream artifacts to already be resolved.
- `mvn -X ...` provides resolution/classpath debug info, yet logs may expose internal paths, credentials, and repository endpoints; never share raw debug logs without redacting sensitive data.

## 12. Common Misconceptions That Lead to Errors

**"`-rf` remembers outputs of previously succeeded modules."** False. It only picks the reactor starting position; it does not keep an in-memory snapshot or automatically install artifacts.

**"Having `target/core-lib.jar` lets every later module resolve it."** False. Normal Maven dependency resolution uses the reactor workspace or repositories by coordinates, not arbitrary neighboring `target` files.

**"`verify` and `install` leave the same inputs for the next Maven process."** False. `install` places JAR/POM into the local repository, whereas `verify` does not.

**"Adding `-am` to `-rf` always resolves upstream dependencies."** False in Maven 3 due to limitation MNG-6863. Maven 4 changed this behavior.

**"`-pl :service-app -am` runs only `service-app`."** False. `-am` adds dependencies that need building in the reactor, avoiding reliance on local install state.

**"`-rf` means re-running only the single failed module."** False. It runs from that module to the end of the selected reactor, which may include modules not directly dependent.

**"A green build after `-rf` proves the latest upstream source was tested."** False. If `core-lib` before the resume point changed or an old SNAPSHOT sat in the local repo, tests may run against an artifact from the wrong commit.

**"Maven 4 `-r` and Maven 3 `-rf` are the same."** False. Maven 4 adds `--resume/-r` based on failure state; `-rf` always specifies a module, and Maven 3 lacks Maven 4's `-r` semantics.

**"Just passing `-U` or deleting `~/.m2` fixes it."** False. `-U` does not build source. Deleting the local repo can break steps needing installed artifacts, slowing and complicating the build.

**"Resuming automatically restores external databases, generated files, and plugins."** False. Those inputs must be recreated/resolved independently per pipeline contract.

## 13. Self-Check Exercises

**Exercise 1 — Identify the suffix.** Reactor has `root → core-lib → service-app → ops-cli`. If you run `mvn verify -rf :service-app`, which modules execute? **`service-app`, `ops-cli`**; `root`/`core-lib` before it are excluded from the execution.

**Exercise 2 — Missing artifact error.** `core-lib` ran `package` and its JAR sits in `target`. Why can `-rf :service-app` still fail? Because the artifact is not in local/remote repos once `core-lib` is excluded from the active reactor.

**Exercise 3 — Solution independent of local repo.** To run `ops-cli` and all prerequisites on Maven 3, choose `mvn -pl :ops-cli -am verify`.

**Exercise 4 — When does `-rf` succeed?** Initial build `mvn clean install`, `root`/`core-lib` `INSTALL`ed cleanly, `service-app` test FAILS. Fix the test and run `mvn install -rf :service-app` provided upstream artifacts still match the right revision/version.

**Exercise 5 — Same source, different cache.** Laptop `-rf` passes, clean CI runner fails missing `core-lib`. Why? Laptop has local artifacts, CI does not. Build required upstreams in the reactor or provide exact artifacts to CI.

**Exercise 6 — Misusing `-am`.** Why shouldn't `mvn verify -rf :service-app -am` be used as a default solution on Maven 3? Because known issue MNG-6863 and selection rules can still omit earlier prerequisites.

**Exercise 7 — Maven 4.** Which option does Maven 4 provide to resume the previous failure? `mvn verify -r`/`--resume`, which can also combine with `-am` to add prerequisites; do not apply this to Maven 3.

**Exercise 8 — Editing upstream source.** You modify `NumberRules.java` after installing `core-lib`, yet only resume `service-app`. Risk? `service-app` uses the stale JAR from the local repo; rebuild upstream using `-pl ... -am`.

**Exercise 9 — Test fixture classifier.** A later module needs a `tests`-classifier artifact from an earlier module. Is installing only the main JAR enough? **Not necessarily**: the corresponding classifier artifact must also be built/resolved.

**Exercise 10 — `-fae`.** Two independent modules fail at different positions. Should you just run `-rf` from the later failed module to retry both? **No**. Read the Reactor Summary and select enough modules or the full reactor.

**Exercise 11 — Generated source.** An earlier module generates files in `target/generated-sources` and a later module reads them directly. Does `-rf` guarantee the files were regenerated from fresh source? **No**.

**Exercise 12 — `package` vs. `install`.** How does a JAR after `package` differ from `install` for the next Maven CLI run? `install` places the JAR/POM into the local repository so it can be resolved by Maven coordinates.

## 14. Checklist Before Running Resume on a Real Project

- [ ] Know whether Maven is **3.x or 4.x** and do not use flags from the wrong major version.
- [ ] Saved the original build command and its Maven/settings/profiles/JDK/repository flags.
- [ ] Read the Reactor Summary to know exact failed and skipped modules.
- [ ] Know that `-rf` selects a suffix and does not rebuild upstreams automatically.
- [ ] Identified direct/transitive dependencies of the starting module.
- [ ] Earlier modules still supply matching artifacts via repos/active reactor when needed.
- [ ] Parent POMs, imported BOMs, and plugin dependencies can resolve properly.
- [ ] Not assuming `target/*.jar` automatically means the artifact is installed in the local repo.
- [ ] Verified no stale SNAPSHOT differing from the current source revision is used.
- [ ] If upstream code changed, prefer `-pl :downstream -am verify` or full reactor.
- [ ] If using Maven 3, do not rely on `-rf ... -am` to recover upstreams.
- [ ] Generated sources/resources, test classifiers, build extensions, and external services are ready.
- [ ] CI/cache is not treated as a guaranteed source unless versioned/verified.
- [ ] If using `-fae`, did not overlook modules failing before the resume point.
- [ ] Ran tests and verified artifacts/runtime of modules to be released.
- [ ] Release pipelines include a reliable full-build/full-test step rather than resuming only from old state.

**Conclusion:** `-rf`/`--resume-from` lets you **start from a module in the Reactor** instead of rebuilding everything. However, earlier modules do not automatically rejoin the active reactor in Maven 3, and outputs remaining in `target` are not enough for Maven dependency resolution. Treat **"inputs still available and at the right version"** as a prerequisite. When unprovable, use **`-pl :final-module -am verify`** or a full build; when upstreams have been properly **install**ed, `-rf` is a sensible optimization. Maven 4 improves `-rf/-am` and adds `--resume`, so always verify docs for your Maven major version.

### References and Official Sources

- [Apache Maven 3 — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven 4 — Guide to Working with Multiple Subprojects](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [Apache Maven — What's New in Maven 4 (reactor improvements, MNG-6863)](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven CLI Options Reference](https://maven.apache.org/ref/3-LATEST/maven-embedder/cli.html)
- [Apache Maven — Maven Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/)
- [Sonatype — Maven: The Complete Reference, Chapter 6: Running Maven](https://www.sonatype.com/maven-complete-reference/running-maven)
- [Baeldung — Starting the Maven Build From the Point Where It Failed](https://www.baeldung.com/maven-resume-failed-build)
