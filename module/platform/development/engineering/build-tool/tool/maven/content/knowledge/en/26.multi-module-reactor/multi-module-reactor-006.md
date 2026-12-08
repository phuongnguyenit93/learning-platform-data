# Building Modules with `-pl`: Distinguishing Paths from `:artifactId` in Maven Reactor

> **Build Tool Maven · Multi-Module Reactor**  
> Focus: selecting the right **project in the reactor** with `-pl`/`--projects`, understanding why `-pl apps/cli` differs from `-pl :cli-tool`, when to use `groupId:artifactId`, and how to combine `-am`, `-amd`, and `-rf` in Maven 3.x. Includes a multi-module **Java 17** project, complete POMs, reproducible commands, and verifiable outputs.

## 1. Shortest Answer: `-pl` Takes a *Project Selector*, Not Just a Module Name

In a Maven multi-module build, the command:

```bash
mvn -pl apps/cli clean package
```

means **select the project located at path `apps/cli`**, relative to the reactor collected by Maven from the root POM.

Meanwhile:

```bash
mvn -pl :cli-tool clean package
```

means **select the project with `artifactId=cli-tool`** in the reactor.

If you want to use explicit Maven coordinates:

```bash
mvn -pl org.example:cli-tool clean package
```

then Maven selects the project with **`groupId=org.example` and `artifactId=cli-tool`** in the reactor.

These selectors can point to **the same project**, even though the strings `apps/cli`, `:cli-tool`, and `org.example:cli-tool` look different. Conversely:

```bash
mvn -pl cli-tool clean package
```

does **not** mean "select artifactId `cli-tool`." According to Apache Maven documentation, a **bare name without a colon** is interpreted as a **path**. If there is no `cli-tool` module directory at the corresponding location, the selector fails to find the project.

**Remember:** `-pl relative/path/to/dir`, `-pl :artifactId`, `-pl groupId:artifactId`.

### Comparison Table

| Selector | How Maven Interprets It | What It Depends On | Example |
| --- | --- | --- | --- |
| `-pl apps/cli` | Project path in the reactor | Module directory location | Selects POM at `apps/cli/pom.xml` |
| `-pl ./apps/cli` | Relative path | Directory location and reactor root | Equivalent in intent to `apps/cli` |
| `-pl :cli-tool` | Artifact ID | Project's `<artifactId>` value | Selects project with artifactId `cli-tool` |
| `-pl org.example:cli-tool` | Group ID + Artifact ID | Effective POM G:A coordinates | Exactly selects `org.example:cli-tool` |
| `-pl cli-tool` | **Path `cli-tool`** | A module must exist at that path | Does **not** automatically look up artifactId |
| `-pl :apps/cli` | Artifact ID `apps/cli` | Must have matching artifactId (nonsensical here) | **Not** the path `apps/cli` |
| `-pl apps/cli,apps/web` | Comma-separated list of two paths | Both must be collected projects | Selects two modules |
| `-pl :cli-tool,:web-app` | Comma-separated list of two artifact IDs | Project IDs must exist in the reactor | Selects two modules |

`-pl` is short for `--projects`; it is a **Maven CLI option**, not a Maven plugin to declare in the POM. `-P` (uppercase P) **selects profiles**, completely different from `-pl` (lowercase p + lowercase l).

## 2. What Is the Maven Reactor?

A multi-module project typically has a root POM:

```xml
<packaging>pom</packaging>
<modules>
    <module>shared/core</module>
    <module>apps/cli</module>
    <module>apps/web</module>
</modules>
```

When running Maven from the root POM, the **reactor**:

1. Collects projects declared via `<modules>` along with appropriately configured components.
2. Determines **relationships and build order** between projects.
3. Selects a project subset if `-pl` and complementary options are present.
4. Executes lifecycle goals/phases on the selected projects in the required order.

Without `-pl`:

```bash
mvn clean package
```

Maven normally builds all projects collected in the reactor, including parent/aggregator and modules.

If you run:

```bash
mvn -pl apps/cli clean package
```

Maven **selects only the CLI project**; it does not mean CLI automatically gets to build all dependent modules in the reactor. To also build modules it needs, typically add **`-am`**.

### 2.1. Aggregation Is Not Inheritance

Two common relationships:

- **Aggregation:** Root POM has `<modules>` to collect reactor projects and specify their paths.
- **Inheritance:** Child POM has `<parent>` to receive Maven configuration from the parent POM such as properties, `pluginManagement`, and `dependencyManagement`.

A module listed under `<modules>` **does not automatically inherit** all parent configuration if its POM lacks the proper `<parent>` declaration. Conversely, a child can inherit a parent POM from a repository while **not being collected in the current reactor** if it is absent from the current modules/collection scope.

`-pl` selects from the **set of projects known to the current invocation**; it does not search arbitrary artifacts on Maven Central or across the entire filesystem.

### 2.2. Reactor Sorts by Dependencies, Not Simply by Declaration Order

If `apps/cli` depends on `shared/core`, the reactor must build **core before CLI** even if `<modules>` lists CLI first. The Apache Maven Reactor Guide lists relationships affecting sort order such as dependencies, plugin dependencies, build extensions, and parent relationships. In many cases where no other relationship exists, `<modules>` order acts as a tie-breaker.

Note: Having an entry solely in `<dependencyManagement>` or `<pluginManagement>` without an actually used dependency/plugin **does not automatically create a sort-order relationship**.

### 2.3. `-pl` Selects a Subset; `-am` and `-amd` Expand the Subset

A very memorable rule:

```text
-pl   = Which projects do I want?
-am   = Also build upstream projects in the reactor that this selection needs.
-amd  = Also build downstream projects in the reactor that depend on this selection.
```

Long option names:

```text
-pl   == --projects
-am   == --also-make
-amd  == --also-make-dependents
-rf   == --resume-from
```

`-am` does not build dependencies **outside the reactor** and does not download dependency source code. External dependencies outside the reactor are still resolved by Maven via local/remote repositories as usual.

## 3. Sample Java 17 Project: Folder Names Differ from `artifactId`

This lesson uses a Maven 3.x project with one parent/aggregator POM and **three JAR modules**.

| Role | Directory Path | `groupId:artifactId` | Depends on Module in Reactor |
| --- | --- | --- | --- |
| Aggregator/parent | `.` | `org.example:reactor-selector-demo` | None |
| Core library | `shared/core` | `org.example:util-core` | None |
| CLI application | `apps/cli` | `org.example:cli-tool` | `org.example:util-core` |
| Web-style demo application | `apps/web` | `org.example:web-app` | `org.example:util-core` |

**Design intent:** **no module has a folder name matching its `artifactId`** (`shared/core` vs. `util-core`, `apps/cli` vs. `cli-tool`). Thus you cannot confuse path and `:artifactId` and still have it work "by accident."

### 3.1. Directory Tree

```text
reactor-selector-demo/
├── pom.xml
├── shared/
│   └── core/
│       ├── pom.xml
│       └── src/
│           └── main/
│               └── java/
│                   └── org/example/core/Greeting.java
└── apps/
    ├── cli/
    │   ├── pom.xml
    │   └── src/
    │       └── main/
    │           └── java/
    │               └── org/example/cli/Main.java
    └── web/
        ├── pom.xml
        └── src/
            └── main/
                └── java/
                    └── org/example/web/WebMain.java
```

`web` here is only a module name illustrating another **downstream consumer** of core. It is a plain Java JAR project—**not** setting up an HTTP server, servlet container, or Spring Boot. That keeps the exercise focused on **reactor selection** without framework coupling.

### 3.2. Root `reactor-selector-demo/pom.xml` — Complete POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>reactor-selector-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>shared/core</module>
        <module>apps/cli</module>
        <module>apps/web</module>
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
                    <version>3.14.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

**Explanation:**

- `<packaging>pom</packaging>` for the root aggregator/parent; root does not generate an app `.jar` like the children.
- `<modules>` declares **directory paths** relative to the root POM, **not artifactIds**.
- `maven.compiler.release=17` sets the Java 17 target.
- `pluginManagement` pins Maven Compiler Plugin/JAR Plugin versions for child builds to inherit; plugin versions are chosen intentionally so code compiles with JDK 17.
- Root is project `org.example:reactor-selector-demo`, responsible for build orchestration rather than holding the modules' main Java sources.

Do not confuse `<module>shared/core</module>` with `<artifactId>util-core</artifactId>`: **both are valid, yet represent two different things**.

### 3.3. `shared/core/pom.xml` — Complete POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example</groupId>
        <artifactId>reactor-selector-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../../pom.xml</relativePath>
    </parent>

    <artifactId>util-core</artifactId>
    <packaging>jar</packaging>
</project>
```

Because the module sits at `shared/core`, the path back to the root parent POM is `../../pom.xml` (walking up from `core` through `shared` to root).

`groupId=org.example` and `version=1.0.0` are **inherited from parent**, so the effective module coordinates are:

```text
org.example:util-core:jar:1.0.0
```

When using `-pl`, the corresponding G:A selector is:

```bash
mvn -pl org.example:util-core clean package
```

Do not include packaging/version in the project selector when the syntax expects `[groupId]:artifactId`.

### 3.4. `shared/core/src/main/java/org/example/core/Greeting.java`

```java
package org.example.core;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello from core";
    }

    public static int add(int a, int b) {
        return a + b;
    }
}
```

This is standalone Java source belonging to module `util-core`. Both consumers can call `Greeting.message()` and `Greeting.add()`. There are no external runtime dependencies, so printed output is consistent on Java 17.

### 3.5. `apps/cli/pom.xml` — Complete POM

**Complete `apps/cli/pom.xml`:** Directory `apps/cli` differs from artifactId `cli-tool`; the project depends on module `util-core` in the reactor. Inherits parent via path `../../pom.xml`.

```xml
xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                    https://maven.apache.org/xsd/maven-4.0.0.xsd"
```

**Meaning:** The child POM inherits `groupId=org.example`, `version=1.0.0`, Java release, and plugin versions from the parent. Dependency `org.example:util-core:1.0.0` establishes a build relationship so when both core and CLI are selected, the reactor places core before CLI.

### 3.6. `apps/cli/src/main/java/org/example/cli/Main.java`

```java
package org.example.cli;

import org.example.core.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("CLI: " + Greeting.message());
        System.out.println("2 + 3 = " + Greeting.add(2, 3));
    }
}
```

When the classpath has both `cli-tool` output and `util-core` output, the **exact stdout** is:

```text
CLI: Hello from core
2 + 3 = 5
```

### 3.7. `apps/web/pom.xml` — Complete POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.example</groupId>
        <artifactId>reactor-selector-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../../pom.xml</relativePath>
    </parent>
    <artifactId>web-app</artifactId>
    <packaging>jar</packaging>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>util-core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

The path is still `apps/web`, not `web-app`. The name `web-app` sits inside `<artifactId>`.

### 3.8. `apps/web/src/main/java/org/example/web/WebMain.java`

```java
package org.example.web;

import org.example.core.Greeting;

public final class WebMain {
    private WebMain() {
    }

    public static void main(String[] args) {
        System.out.println("WEB: " + Greeting.message());
    }
}
```

With a classpath containing `web-app` and `util-core`, the exact stdout is:

```text
WEB: Hello from core
```

## 4. Building the Full Reactor to Understand Order

Standing in directory **`reactor-selector-demo/` containing the root `pom.xml`**:

```bash
java -version
javac -version
mvn -version
mvn -B clean package
```

The Maven reactor will walk through four projects:

```text
reactor-selector-demo (pom)
util-core             (jar)
cli-tool              (jar)
web-app               (jar)
```

This is an **illustrative relationship order**: parent before children, `util-core` before both `cli-tool` and `web-app`. The two consumers do not depend on each other, so the order they run can follow `<modules>` order or vary during parallel builds. Never write integration tests relying on an order not guaranteed by the dependency graph.

After the build, the expected artifacts are:

```text
shared/core/target/util-core-1.0.0.jar
apps/cli/target/cli-tool-1.0.0.jar
apps/web/target/web-app-1.0.0.jar
```

The modules' main JARs have no `Main-Class` in the manifest, so do not assume `java -jar` works. Run the Java CLIs using a classpath containing the **two respective output directories**:

**Linux/macOS:**

```bash
java -cp "apps/cli/target/classes:shared/core/target/classes" org.example.cli.Main
java -cp "apps/web/target/classes:shared/core/target/classes" org.example.web.WebMain
```

**Windows PowerShell/cmd:**

```powershell
java -cp "apps/cli/target/classes;shared/core/target/classes" org.example.cli.Main
java -cp "apps/web/target/classes;shared/core/target/classes" org.example.web.WebMain
```

CLI program stdout:

```text
CLI: Hello from core
2 + 3 = 5
```

WebMain program stdout:

```text
WEB: Hello from core
```

**Explaining the difference between `:` and `;`:** they are **OS-dependent Java CLI classpath separators**, unrelated to the `:` in Maven's `:artifactId` selector. On Windows, `-pl :cli-tool` still uses a colon normally; only `java -cp` uses `;` to separate multiple paths.

## 5. `-pl` by Path: When Is It Right, When Is It Wrong?

All commands below run **from the reactor root** of the example project, unless noted otherwise.

### 5.1. Right: Using the Module Path

```bash
mvn -pl shared/core -am clean package
mvn -pl apps/cli -am clean package
mvn -pl apps/web -am clean package
```

Why:

- `<modules>` in root declares these exact paths.
- Maven finds the corresponding POM, reads its GAV, and selects the project.
- `-am` ensures required **reactor dependencies** are included in the build (Section 8).

### 5.2. Wrong for This Layout: Using `artifactId` as a Folder Name

```bash
mvn -pl cli-tool clean package
```

Maven interprets **path `cli-tool`**, whereas the CLI project sits at `apps/cli`. There is no `cli-tool` module at root, so Maven may report:

```text
Could not find the selected project in the reactor: cli-tool
```

This is a **typical error form**, not guaranteeing verbatim log text across all Maven versions. The problem is not that artifactId `cli-tool` does not exist; more precisely, the **selector is in path form** and does not match any project path.

How to fix:

```bash
mvn -pl apps/cli -am clean package
```

or:

```bash
mvn -pl :cli-tool -am clean package
```

### 5.3. Do Not Prepend `:` Before a Path

The command:

```bash
mvn -pl :apps/cli clean package
```

does not mean "select directory `apps/cli`." It tries to match **artifactId `apps/cli`** (which does not match this project). When wanting a path, keep `apps/cli` **without a leading `:`**.

### 5.4. Paths Are Interpreted Within the Reactor Invocation Scope

A path selector is **not a machine-wide search mechanism**. Maven must know the project from the collected reactor. If you edit `<modules>` to remove `apps/cli` from root, `-pl apps/cli` from root does not mean Maven automatically adds that project back to the reactor just because the directory remains on the filesystem.

Similarly, a library POM outside the root reactor with the same folder name cannot be selected with `-pl` unless it participates in that invocation's collection.

### 5.5. Use Forward Slashes for Paths in Maven Commands

Writing:

```bash
mvn -pl apps/cli -am package
```

is portable across Windows, Linux, and macOS. Do not confuse Maven module paths in `<modules>` with Java classpath separators: `apps/cli` is a project directory path, not a list of multiple paths.

## 6. `-pl :artifactId`: Selecting by Maven Identity

Commands that are equivalent regarding **selected project** in the demo:

```bash
mvn -pl apps/cli clean package
mvn -pl :cli-tool clean package
mvn -pl org.example:cli-tool clean package
```

However, **build success** also depends on whether `util-core` is resolved. Therefore in the hands-on demo, add `-am` when building CLI from a clean reactor:

```bash
mvn -pl :cli-tool -am clean package
```

### 6.1. Advantage of `:artifactId`

If the CLI directory moves from:

```text
apps/cli
```

to:

```text
tools/command-line
```

and root `<modules>` is updated accordingly, the selector:

```bash
mvn -pl :cli-tool -am clean package
```

still selects the project because the **artifactId did not change**. Meanwhile `-pl apps/cli` must change to match the new layout.

Conversely, if the artifactId changes from `cli-tool` to `command-line-tool` while the path stays `apps/cli`, then the **path selector** still works whereas `:cli-tool` no longer matches.

### 6.2. When Should You Use `groupId:artifactId`?

In a large reactor, multiple projects may have the **same `artifactId`** with different `groupId`s:

```text
org.example.frontend:shared
org.example.backend:shared
```

The selector:

```bash
mvn -pl :shared clean package
```

specifies only the artifactId, which can be **ambiguous** when multiple projects share the same artifact name. Depending on Maven version/collection, the result may not be what you expected or the selector may fail uniqueness checks. In this situation, use:

```bash
mvn -pl org.example.backend:shared clean package
```

to specify **explicit G:A**.

In our current demo, the syntax:

```bash
mvn -pl org.example:cli-tool -am clean package
```

selects CLI accurately. **Do not** pass:

```text
org.example:cli-tool:1.0.0
```

as a standard `-pl` selector, which only expects `[groupId]:artifactId`. Version in full artifact coordinates is separate information.

### 6.3. Does `:` Need Escaping?

No. In ordinary Maven commands:

```bash
mvn -pl :cli-tool -am package
```

the argument `:cli-tool` is a project selector string. **The `:` is not a classpath separator here**, and you do not substitute an OS path separator for it.

## 7. Project Lists: One Command Can Select Multiple Modules

Maven accepts a **comma-separated list** after `-pl`:

```bash
mvn -pl apps/cli,apps/web -am clean package
```

or:

```bash
mvn -pl :cli-tool,:web-app -am clean package
```

or:

```bash
mvn -pl org.example:cli-tool,org.example:web-app -am clean package
```

If shells have differing rules for special characters, **quote the entire list** to avoid unwanted shell parsing:

```bash
mvn -pl ':cli-tool,:web-app' -am clean package
```

When selecting both apps, `-am` adds `util-core` because both apps depend on it. It does not build `util-core` **twice** just because two apps use it; the reactor manages **one project** per module.

### 7.1. Mixing Path and artifactId in the Same List

Selectors can be combined:

```bash
mvn -pl 'shared/core,:cli-tool' -am clean package
```

One entry selects by **path**, the other by **artifact ID**. However, in CI scripts, pick a consistent style for readability, especially as project layouts evolve.

### 7.2. Distinguish Selection from Sorting Order

The order written in the `-pl` list **does not override dependency order**. For example:

```bash
mvn -pl ':cli-tool,:util-core' clean package
```

does not mean CLI builds before core when both are selected and have a dependency relationship. The reactor sorts core before CLI.

### 7.3. Excluding Projects with `!` — Remember Shell Quoting

Maven 3.x supports negation `!` for project selectors in standard versions. For example, to exclude the `web` module from the selected set:

```bash
mvn -pl '!apps/web' clean package
```

In Bash, `!` can trigger history expansion if unquoted; in PowerShell as well, quoting the selector improves portability. Exclusion only applies within the **collected reactor**: it does not alter `<modules>` or remove dependencies from project POMs.

If a remaining module **needs** the excluded module and the dependency artifact cannot be resolved from repositories, the build fails; exclusion does not delete GAV dependencies.

**Caution:** selection rules combining exclusions with `-am`/`-amd` across Maven versions can be subtle. For critical CI, verify the **Reactor Build Order** before relying on negation selectors.

## 8. The Biggest Trap: `-pl` Does Not Automatically Build Required Modules

In the demo:

```text
util-core
   |--------------------|
   v                    v
cli-tool               web-app
```

`cli-tool` needs `util-core`. If you run:

```bash
mvn -pl :cli-tool clean package
```

Maven selects **only the CLI project**. It still sees inside CLI's POM:

```xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>util-core</artifactId>
    <version>${project.version}</version>
</dependency>
```

yet Maven **does not automatically pull `util-core` into the reactor build** just because you passed `-pl`. If `org.example:util-core:1.0.0` is missing from local/remote repositories, the build reports:

```text
Could not find artifact org.example:util-core:jar:1.0.0
```

If the local repository happens to contain an older `util-core` installed previously, CLI may succeed **yet compile against the old version**, not your latest source changes in the reactor. This is a frequent debugging trap.

### 8.1. The Standard Way: Add `-am`

Run:

```bash
mvn -pl :cli-tool -am clean package
```

`-am` (*also make*) tells Maven to build **the projects in the reactor that the current selection depends on**. In the demo, the key set consists of:

```text
reactor-selector-demo (parent/aggregator when included via build relationship)
util-core
cli-tool
```

`web-app` is not selected because it **depends on core**, rather than CLI **depending on web**.

Depending on the Maven version and how the parent is collected/selected, the reactor summary may show the parent as a built project. Do not rely on exact parent log line counts; the criterion is **core and CLI are built, while web is not pulled in merely for also using core**.

### 8.2. `-am` Only Adds Modules *Within the Reactor*

If CLI also depends on a JAR outside the reactor, such as from Apache Commons, `-am` does not download Commons' source project or build it from scratch. Maven still resolves external dependencies normally via local/remote repositories.

So the phrase "`-am` builds all dependencies" should be understood accurately as **dependency projects present in the reactor** (plus relationships Maven supports during selection). Maven does not clone every dependency's source repository.

### 8.3. Do Not Confuse `package` with `install`

The command:

```bash
mvn -pl :cli-tool -am clean package
```

creates artifacts in the modules' `target/` directories, yet **does not necessarily install them into the local Maven repository `~/.m2/repository`**. `package` produces artifacts, whereas `install` performs the additional step of installing artifacts into the local repository.

If you then run a **new invocation selecting only CLI** without `-am`, it may not see the latest `util-core` via repositories. Keeping `-am` in selective builds avoids relying on locally cached artifacts.

When you need to install into the local repository for an out-of-reactor invocation:

```bash
mvn -pl :cli-tool -am clean install
```

Note that `install` mutates the runner's local Maven repository. Do not make it mandatory for every CI run that only needs build verification; in CI, `verify` with explicit artifact/cache management is usually preferred.

### 8.4. Recommended Command on a Clean Checkout

Recommended:

```bash
mvn -B -pl :cli-tool -am clean verify
```

Maven builds the required reactor dependencies and checks CLI through the `verify` phase. **The command does not guarantee tests ran** if a project lacks test sources or Surefire/Failsafe are skipped/misconfigured; check test reports when that is a quality gate.

## 9. `-amd` Is the Opposite Direction of `-am`

`-amd` stands for `--also-make-dependents`: starting from a selected project, Maven considers **other projects in the reactor that depend on it**.

In the demo, modifying `Greeting.message()` in `util-core` can impact both CLI and `web-app`. To build core together with its consumers:

```bash
mvn -pl :util-core -amd clean package
```

Key result regarding **module scope**:

```text
util-core
cli-tool
web-app
```

These are the relevant projects in the downstream direction. Parent/aggregator may appear in the summary depending on how Maven collects, yet **never think `-amd` means "only build core's dependencies"**—that is the **opposite direction**.

### 9.1. A Visual Illustration

```text
             util-core
             /      \
            v        v
         cli-tool   web-app

-pl :cli-tool -am
  -> cli-tool + util-core (upstream)

-pl :util-core -amd
  -> util-core + cli-tool + web-app (downstream)
```

**`-am` is typically needed when building a module that uses internal dependencies.** **`-amd` is useful when changing a shared library and wanting to check affected consumers.**

### 9.2. Can `-am` and `-amd` Be Combined?

Some workflows need both upstream prerequisites and downstream consumers. However, the actual scope depends on the reactor graph and Maven version. A command might use:

```bash
mvn -pl :util-core -am -amd clean verify
```

What matters is **reading the reactor build order** and understanding the selected projects set: combining flags does not default to "build the entire repository" if unrelated modules exist. If you need a quality gate for the full reactor, `mvn clean verify` from root is usually clearer.

### 9.3. `-pl :cli-tool -amd` Does Not Help Build `util-core`

`-amd` selects **dependents of CLI**, not prerequisites needed by CLI. If CLI needs core and core has no artifact yet, use `-am`, not `-amd`, to fix resolving core.

## 10. `-rf` to Resume: Completely Different from `-pl`

`-rf`/`--resume-from` is an option to **continue the reactor from a project** in build order, useful after a project mid-reactor fails.

For example:

```bash
mvn -rf :cli-tool package
```

does not mean "build only CLI along with its dependencies." It means **resume the reactor from CLI onward** within the invocation's selection context. Projects prior to the resume point may not be rebuilt.

This is normally safer when earlier dependencies already finished and required artifacts already exist. After a `clean`, if `util-core` has no installed artifact or is not included in the reactor appropriately, resuming can hit resolution errors.

When needing to build a module from a clean checkout with prerequisites, typically choose:

```bash
mvn -pl :cli-tool -am clean package
```

rather than relying on `-rf` to resolve dependencies.

### 10.1. Picking the Right Selector Style in `-rf`

Just like project identification, writing `:cli-tool` specifies an artifactId; writing `apps/cli` specifies a project by path. Still, **resume build** semantics remain distinct from `-pl` **subset selection**.

### 10.2. Do Not Mechanically Substitute `-rf` with `-pl`

If a prior reactor built core successfully and failed at CLI, you may want to resume from CLI to save time. However, if upstream modules had source edits or were cleaned afterward, you need `-am` or a full build to ensure matching artifacts. Base your choice on build state rather than "which command is shorter."

## 11. Where to Run From and the Role of `-f`

All key example commands in this lesson assume **running inside `reactor-selector-demo/`**, where the root POM declares all three modules.

### 11.1. If Standing Inside `apps/cli`

```bash
cd apps/cli
mvn clean package
```

Maven on the CLI module POM can process **one project** and knows its parent via `<relativePath>`, yet **does not automatically collect sibling modules** `shared/core` and `apps/web` into the reactor. If core is not yet installed/resolved, the command will fail.

The easiest way to verify is to **return to the reactor root** and run:

```bash
mvn -pl :cli-tool -am clean package
```

### 11.2. Using `-f` to Point to the Root POM

When needing to execute from another location, Maven supports:

```bash
mvn -f /path/to/reactor-selector-demo/pom.xml -pl :cli-tool -am clean package
```

The `/path/to/...` path above is a **structural placeholder**, not a verbatim runnable command on every machine. Replace it with your actual repository path. `-f`/`--file` tells Maven which POM to start from; `-pl :cli-tool` still selects the project by artifactId inside the reactor collected by that root POM.

**To avoid path resolution confusion** when using `-f` from another directory, selecting by G:A (`-pl org.example:cli-tool`) or by artifact ID (`-pl :cli-tool`) is usually easier to read and more reliable than guessing relative paths from the current working directory.

For example, when standing inside `apps/cli` (two levels deep):

```bash
mvn -f ../../pom.xml -pl :cli-tool -am clean package
```

This syntax uses the root parent POM and selects by artifactId, without needing to know how Maven resolves a project-path selector relative to the current working directory.

### 11.3. `-N`/`--non-recursive` Works Against `-pl`'s Purpose

The command:

```bash
mvn -N validate
```

from root processes only the **current project**, without traversing child modules for a full build. Therefore:

```bash
mvn -N -pl :cli-tool package
```

can fail to find CLI in the collected reactor set because `-N` stops Maven from recursing into children as in a normal invocation. **Do not use `-N` to "build one module quickly"** when the goal is selecting among child modules with `-pl`.

## 12. Traps Regarding Module Identity

### 12.1. `<module>` Is a Path; `<artifactId>` Is an Artifact Identity

Root POM:

```xml
<module>apps/cli</module>
```

Child POM:

```xml
<artifactId>cli-tool</artifactId>
```

**There is no Maven constraint forcing the two strings to match.** You can move a directory without changing GAV; you can also rename `artifactId` while keeping the directory. That is precisely why `-pl apps/cli` and `-pl :cli-tool` differ.

### 12.2. `<name>` in POM Is Not `artifactId`

A POM might have:

```xml
<name>My Awesome Command Line Tool</name>
<artifactId>cli-tool</artifactId>
```

In that case:

```bash
mvn -pl ':My Awesome Command Line Tool' package
```

is not how you select this module. `-pl :...` uses **`artifactId`**, not the display `<name>` that Maven logs may print for the module.

### 12.3. GAV Is Not a Filesystem Path

`org.example:cli-tool:1.0.0` is Maven artifact coordinates, distinct from `apps/cli`. When using `-pl`, the G:A form:

```bash
mvn -pl org.example:cli-tool package
```

is not a Windows drive-letter style path with a `:`. Maven's parser recognizes it as a project identity selector.

### 12.4. Identical Names Across Multiple Groups

In a large enough reactor, two child modules may share artifactId `api` with different groupIds. Do not expect `-pl :api` to always pick the one human readers intended. Use G:A for clarity:

```bash
mvn -pl org.example.backend:api package
```

For modules configured via profiles, ensure the project is present in the **current reactor**; specifying G:A does not automatically activate an inactive profile containing `<module>`.

### 12.5. When a Selector Cannot Find a Project

Several causes:

1. Wrote the `artifactId` yet forgot the `:`.
2. Confused `apps/cli` with `apps/command-line` after a layout change.
3. Project is absent from `<modules>` collected by Maven.
4. Profile containing `<modules>` is only active in another environment.
5. Ran `mvn` from a child POM, so the reactor has no siblings.
6. Passed `-N`, preventing children from being collected.
7. Actual `artifactId` differs from the display name in logs.
8. Selected G:A, yet `groupId` inherited from parent differs from what was assumed.
9. Copied Maven 4 syntax **incompatible with Maven 3**.

Read Maven's error and `Reactor Build Order` rather than renaming the module project when only a project selector needs fixing.

## 13. Maven 3 vs. Maven 4: Do Not Copy Web Examples for the Wrong CLI Version

This lesson uses **Maven 3.x**. Apache Maven documentation now also has a separate guide for Maven 4, introducing several extended selector rules.

Consistent syntax across both lines:

```text
-pl relative/path
-pl :artifactId
-pl groupId:artifactId
```

In Maven 4, project selection adds features like the **optional project selector** with prefix `?`, for example:

```bash
mvn -pl '?:optional-module' package
```

The `?` allows Maven 4 to skip a selector that matches no project in certain scenarios. **Maven 3 does not support the `?` prefix for `-pl`.** If you run Maven 3 and copy `-pl ?:module` verbatim, you will hit a selector error.

Therefore, before using new syntax, always check:

```bash
mvn -version
mvn --help
```

and read **the right guide for the major version** of Maven you are running. Do not assume Maven 4 CLI options work by default in Maven 3.

## 14. CI/CD: Selecting Modules Fast Without Weakening Correctness

A pipeline with many modules often needs to build only affected modules. `-pl` + `-am` is useful to shorten the reactor:

```bash
mvn -B -ntp -pl :cli-tool -am clean verify
```

This command accomplishes two meaningful things:

- Selects only CLI as the target.
- Builds upstream reactor dependencies (e.g., `util-core`) alongside it so it does not rely on an old core already installed on the CI machine.

**It does not mean the full repository's test suite ran**. If a change in core can affect both CLI and WebMain, you can use:

```bash
mvn -B -ntp -pl :util-core -amd clean verify
```

to select downstream consumers, or run a full reactor verify per policy.

### 14.1. A CI Matrix Can Use `-pl`

Example separate job for CLI:

```bash
mvn -B -ntp -pl :cli-tool -am clean verify
```

Separate job for web:

```bash
mvn -B -ntp -pl :web-app -am clean verify
```

If internal dependencies are large, two jobs may build core separately; this can be acceptable to split tests or can be optimized with appropriate caching/artifact sharing. Still, **never trade correctness by using an old core JAR that does not match source**.

### 14.2. Per-Module Test Reports

`verify` is a Maven lifecycle phase, yet test execution can still be **0 tests** in this simple example because no JUnit tests are declared. Never report "unit tests PASS" just because `mvn verify` prints `BUILD SUCCESS`. In real projects, verify test frameworks, Surefire/Failsafe plugins, test counts, and corresponding reports.

### 14.3. Scope of `-pl` Differs from `-DskipTests`

`-pl` selects **modules/projects** on which to run the lifecycle; `-DskipTests` is a **Surefire parameter** affecting test execution within selected modules. The two are not interchangeable:

```bash
mvn -pl :cli-tool -am test
```

selects a reactor subset and runs through the `test` phase.

```bash
mvn -pl :cli-tool -am test -DskipTests=true
```

still selects the same subset, yet skips running Surefire unit tests. The latter is not a quality gate if the team requires tests to be executed.

### 14.4. Parent Relationships and Plugin Declarations

`-am` can include the parent POM or related projects required by reactor relationships, yet that **does not mean Maven builds every child module of the parent**. In the demo, CLI needs core, not WebMain. `-pl :cli-tool -am` should be limited to required projects without accidentally building web merely because web sits in the same `<modules>`.

If the parent POM has a plugin triggering unexpected tasks during `validate` or `verify`, it can still affect the build when the parent is selected. Read parent plugin/execution configuration rather than assuming `pom` packaging always does "nothing."

## 15. Troubleshooting: Common Errors Table

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| `Could not find the selected project in the reactor: cli-tool` | Forgot `:`, so `cli-tool` was treated as a path | Use `-pl :cli-tool` or `-pl apps/cli` |
| `Could not find ... :apps/cli` | Put `:` before a path | Use `-pl apps/cli` |
| `Could not find ... :api` | `artifactId` mismatch or module not in reactor | Check child POM GAV, `<modules>`, profiles |
| `-pl :cli-tool` cannot find `util-core` | Only CLI selected; core JAR unresolved | Use `-am` |
| CLI builds against stale core code | Local repository had an old core JAR | Use `-am` to build current core source |
| `-pl apps/cli` works at root yet fails elsewhere | Different POM/reactor starting point | Run from root or use `-f root/pom.xml` + `:artifactId` |
| `-pl :cli-tool` picks the wrong module | Multiple similar or duplicate GAV/artifactIds | Use `groupId:artifactId` |
| `-pl :cli-tool -amd` does not build core | `-amd` selects downstream, not upstream | Use `-am` |
| `-pl :util-core -am` does not build web | Web depends on core, not core on web | Use `-amd` if consumers are wanted |
| `-pl` does not run a newly added child | Child missing from root `<modules>` or profile inactive | Update collection/active profile properly |
| Builds by path yet fails by G:A | Effective `groupId`/`artifactId` differs from guess | Inspect child and parent POMs |
| `-P` does not select module | `-P` activates profiles | Use `-pl` |
| `-N -pl :cli-tool` fails to find child | `-N` blocks recursive collection | Remove `-N` when reactor is needed |
| `-rf :cli-tool` fails due to missing core | Resume does not rebuild all upstream prerequisites | Use `-pl :cli-tool -am` from clean checkout |
| Using `?` selector on Maven 3 errors | Optional selector is a Maven 4 feature | Remove `?` or use Maven 4 if workflow permits |
| CLI packages cleanly yet `java -jar` reports no main manifest | Sample POM has no `Main-Class` | Use `java -cp ... Main` or configure Maven JAR Plugin manifest separately |
| `BUILD SUCCESS` yet no test reports | Demo has no tests or test config is skipped | Check source/test plugins; do not infer test PASS |
| `mvn package` builds too many modules | Not using `-pl` or wrong scope chosen | Target with `-pl`, apply `-am` appropriately |
| `mvn -pl :util-core -amd` makes CI slower | Selects downstream consumers of core | That is `-amd`'s purpose; use `-am` if only prerequisites are needed |
| Module builds yet artifact missing from `~/.m2` | `package` is not `install` | Use `-am` in reactor or `install` when local repo is needed |
| Selecting two modules yet missing core | Forgot `-am`, no resolvable artifact | `-pl :cli-tool,:web-app -am` |
| Windows running Java classpath with `:` errors | Used Unix separator on Windows | Use `;` for `java -cp`; Maven `-pl :...` stays unchanged |
| Reactor order differs from `-pl` list order | Sorting follows dependency graph | Read Reactor Build Order |
| Maven 4 guide differs from Maven 3 | Major-version difference | Check `mvn -version` and version-specific docs |

## 16. Repeatable Debugging Workflow

If `-pl` fails to select a module or the build lacks dependencies, from root:

```bash
mvn -version
mvn -B -pl :cli-tool -am validate
mvn -B -pl apps/cli -am validate
mvn -B -pl org.example:cli-tool -am validate
mvn -B -pl :cli-tool -am clean package
```

Read the logs to confirm the **reactor project list** and build summary. `validate` here helps inspect selection without running compilation, though some projects bind plugin goals to `validate`, so do not treat it as guaranteed side-effect-free in every repository.

For deeper debugging:

```bash
mvn -X -pl :cli-tool -am clean package
```

Use `-X` when detailed plugin/project selection diagnostics are needed. Debug logs can reveal local paths, repository URLs, or sensitive info; review before sharing publicly.

### 16.1. Inspecting Effective POM Per Module

You can run the Maven Help Plugin for CLI:

```bash
mvn -pl :cli-tool help:effective-pom -Doutput=cli-effective-pom.xml
```

This command **writes an output file** in the working context of the selected project per Help Plugin parameters; when reading it back, verify the exact file path Maven wrote. Effective POM shows GAV and config after inheritance/profiles, confirming actual `artifactId`/`groupId`.

However, **`help:effective-pom` does not replace checking reactor collection**: a project not collected cannot be selected by `-pl` even if you know the path to a POM elsewhere.

### 16.2. Comparing Three Selectors for the Same Module

Run:

```bash
mvn -pl apps/cli -am validate
mvn -pl :cli-tool -am validate
mvn -pl org.example:cli-tool -am validate
```

**Expected:** all three select the same **target project set**, with in-reactor prerequisites pulled in via `-am`. Actual logs may vary in timings/repositories, yet the CLI module identity must be identical.

### 16.3. Quality Evidence for Selection

For the demo project, after:

```bash
mvn -pl :cli-tool -am clean package
```

verify at least:

```text
shared/core/target/util-core-1.0.0.jar
apps/cli/target/cli-tool-1.0.0.jar
```

`apps/web/target/web-app-1.0.0.jar` **should not be freshly built solely by this command**. If the web JAR exists from an earlier run, do not mistake the **stale** file's existence for the current reactor invocation building web; inspect the Maven reactor summary and timestamps. To prove web is not built, test in a clean checkout/workspace.

## 17. Self-Check

**1.** What does `-pl apps/cli` mean?  
**Answer:** Selects a project by **relative directory path** in the reactor.

**2.** What does `-pl :cli-tool` mean?  
**Answer:** Selects the project with `<artifactId>cli-tool</artifactId>`.

**3.** Does `-pl cli-tool` look up `artifactId`?  
**Answer:** No. A bare name is interpreted as a path; in the demo there is no `cli-tool` folder under root.

**4.** Which selector specifies `groupId` as well?  
**Answer:** `-pl org.example:cli-tool`.

**5.** Why does `<module>apps/cli</module>` differ from `<artifactId>cli-tool</artifactId>` yet Maven still builds?  
**Answer:** `<module>` is the path to collect the project; `artifactId` is the Maven artifact name read from the child POM.

**6.** Does `-pl :cli-tool` automatically build `util-core`?  
**Answer:** Not by default. Use `-am` to add upstream modules in the reactor.

**7.** If you use `-pl :cli-tool` and the local repo has an old core JAR, what can happen?  
**Answer:** CLI can build against old core code, because the build does not necessarily select the core reactor project.

**8.** How does `-am` differ from `-amd`?  
**Answer:** `-am` adds upstream prerequisites; `-amd` adds downstream dependents.

**9.** To build core and both consumers in the demo, what do you choose?  
**Answer:** `mvn -pl :util-core -amd clean package`.

**10.** Why won't `mvn -pl :cli-tool -amd package` fix a missing core?  
**Answer:** Because `-amd` does not add prerequisites CLI depends on; `-am` is needed.

**11.** Is `-rf :cli-tool` an alias for `-pl :cli-tool`?  
**Answer:** No. `-rf` resumes from a project, while `-pl` selects a project subset.

**12.** When standing in `apps/cli`, why might `mvn package` fail to resolve `util-core`?  
**Answer:** Because the invocation collects only the CLI project; the core module does not automatically join the reactor from a child directory.

**13.** How do `-pl` and `-P` differ?  
**Answer:** `-pl` selects projects; `-P` activates profiles.

**14.** What goes wrong if you use `-N` when wanting `-pl` to select a child module?  
**Answer:** `-N` prevents recursive reactor collection, which can exclude the child from the selectable set.

**15.** Does Maven 3 understand Maven 4's `?` optional selector prefix?  
**Answer:** No.

**16.** Does `mvn -pl :cli-tool -am package` install `util-core` into `~/.m2`?  
**Answer:** `package` does not execute the `install` phase; do not assume core is placed in the local repo.

**17.** Why does `java -cp` on Windows use `;` while `-pl :cli-tool` still keeps `:`?  
**Answer:** `;` is the Java classpath separator on Windows; `:` in `-pl` is Maven's `artifactId` selector syntax.

**18.** Can a project absent from `<modules>`/reactor collection be selected with `-pl`?  
**Answer:** No. `-pl` only selects projects collected by the reactor in the current invocation.

## 18. Checklist When Building a Maven Module

- [ ] Stand at the reactor root or use `-f` pointing accurately to the root POM.
- [ ] Confirm the child module is in active `<modules>`.
- [ ] Clearly distinguish directory (`apps/cli`) from `artifactId` (`cli-tool`).
- [ ] For a path selector, write `-pl apps/cli`.
- [ ] For an `artifactId` selector, write `-pl :cli-tool`.
- [ ] If `artifactId`s duplicate across groups, prefer `-pl groupId:artifactId`.
- [ ] Never write `-pl cli-tool` assuming Maven will infer it as an artifact ID.
- [ ] For internal dependencies not guaranteed in the local repo, add `-am`.
- [ ] When editing a shared library and wanting to verify consumers, consider `-amd`.
- [ ] Never confuse `-rf` (resume) with `-pl` (select).
- [ ] Never confuse `-P` (profiles) with `-pl` (projects).
- [ ] Never use `-N` when the goal is collecting and selecting child modules.
- [ ] Verify Java/Maven versions and syntax against the Maven major version.
- [ ] Remember Maven 3 does not support the `?` optional project selector.
- [ ] After building, read Reactor Build Order rather than checking only JAR files remaining on disk.
- [ ] Use `clean` when stale artifacts must be removed in QA.
- [ ] Verify that `BUILD SUCCESS` does not automatically mean tests ran.
- [ ] CI should have clear policies for selective module builds and full integration test gates.
- [ ] First command when needing the CLI module from a clean checkout: `mvn -pl :cli-tool -am clean verify`.

## 19. Official References

1. [Apache Maven — Guide to Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — Reactor, sorting, `-pl` selectors, and `-am`/`-amd`.
2. [Apache Maven 3 — Maven CLI Options Reference](https://maven.apache.org/ref/3.9.11/maven-embedder/cli.html) — `-pl`, `-am`, `-amd`, `-rf`, `-N`, `-P` options.
3. [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — `<modules>`, `<parent>`, `<groupId>`, `<artifactId>`.
4. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — `compile`, `test`, `package`, `verify`, `install`.
5. [Apache Maven — Guide to Working with Multiple Subprojects in Maven 4](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html) — major-version differences, e.g., optional `?` selector absent in Maven 3.
6. [Sonatype — Maven: The Complete Reference, Advanced Reactor Options](https://www.sonatype.com/maven-complete-reference/running-maven) — project subset, also-make, and resume examples.
7. [Apache Maven Compiler Plugin — Plugin Overview](https://maven.apache.org/plugins/maven-compiler-plugin/) — compiling Java code.
8. [Apache Maven JAR Plugin — Plugin Overview](https://maven.apache.org/plugins/maven-jar-plugin/) — packaging JAR modules.

**Conclusion:** In Maven 3, **a selector without `:` is interpreted as a path**, **`:artifactId` selects by Maven artifactId**, and **`groupId:artifactId` explicitly specifies project identity**. Selecting a module **does not automatically build its dependency modules**; to build upstream prerequisites in the reactor add **`-am`**, and to build consumers depending on a module consider **`-amd`**. Always run commands from the reactor root and verify the **Reactor Build Order**.
