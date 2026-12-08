# Distinguishing Building Inside the Reactor from Consuming Installed Artifacts

## 1. Overview: Two Completely Different Maven Contexts

When developing a **multi-module Reactor** in Maven, you can build module `app` using code from module `core` **without running `mvn install` first**. Yet an independent Maven project using the same `core` dependency can fail with `Could not find artifact`, even though `core`'s JAR sits inside `target/`.

There is no contradiction. Distinguish:

1. **Building inside the reactor:** Maven collects modules participating in the **same Maven invocation**, sorts order by dependency graph, and resolves outputs/artifacts from reactor projects currently being built. It does not require each upstream module to be installed before a downstream module compiles.
2. **Consuming artifacts from a repository:** A Maven project outside that invocation resolves dependencies by GAV via configured local/remote Maven repositories. It does not automatically scan arbitrary `target` directories of nearby source projects.
3. **Install:** the `install` phase installs eligible binary artifacts/POMs/attachments into the Maven local repository so other Maven projects can locate them by GAV.
4. **Deploy:** the `deploy` phase publishes artifacts to an authorized remote repository for other environments to consume.

```text
SCENARIO A: BUILDING INSIDE THE REACTOR

reactor-lab/pom.xml
   |-- greeting-core
   +-- greeting-cli  --dependency--> greeting-core

mvn -f reactor-lab/pom.xml clean verify
   |
   +-- reactor knows both projects
   +-- core builds before cli per dependency
   +-- cli resolves core from the same reactor build
   +-- NO requirement to install core into local repository


SCENARIO B: CONSUMER OUTSIDE THE REACTOR

external-client/pom.xml
   |
   +-- dependency: dev.learning:greeting-core:1.0.0-SNAPSHOT

mvn -f external-client/pom.xml clean package
   |
   +-- core is absent from this command's reactor
   +-- Maven looks up GAV from local/remote repositories
   +-- artifact absent -> can FAIL
   +-- artifact present -> uses found copy, which may be stale
```

**Do not say "a consumer outside the reactor always requires running `install`."** If the artifact is already published in a remote repository, Maven can download it directly. The crux is **whether the artifact is resolvable through the repository system**, and whether it is the exact version/build you intend.

This lesson uses Maven **3.9.x**, Java **17**, JUnit Jupiter **5.11.4**, and pinned plugin versions to create a standalone example. Do not assume these versions are the latest at all times.

## 2. The Reactor Collects, Sorts, and Builds Modules

Per Maven 3 documentation, the reactor does three things:

- **Collect:** gathers the list of projects/modules to build.
- **Sort:** determines order based on dependency/parent/plugin relationships.
- **Build:** runs lifecycle phases/goals of the selected projects.

An actual project dependency from `greeting-cli` to `greeting-core` causes Core to build before CLI. This holds even when the root POM lists CLI before Core in `<modules>`.

```text
Root <modules> order:
  1. greeting-cli
  2. greeting-core

Relationship:
  greeting-cli ---> greeting-core

Reactor Build Order:
  maven-reactor-lab (parent/aggregator)
  greeting-core
  greeting-cli
```

Several other relationships also affect sorting: a parent project in the reactor, a plugin artifact in the reactor, a plugin dependency, or a build extension when actually declared. When no other constraints apply, `<modules>` order may be used.

**Merely having `dependencyManagement` or `pluginManagement` does not create a sorting edge.** They only supply metadata/versions when the corresponding dependency or plugin is actually used.

### 2.1. Aggregator Is Not Synonymous with Parent

| Role | Primary XML | Purpose |
| --- | --- | --- |
| Aggregator | `<modules>` | Collects modules for reactor builds |
| Parent POM | `<parent>` | Lets children inherit GAV, properties, and management |
| Dependency | `<dependencies>` | Puts dependency on classpath and creates resolution edge |
| Dependency management | `<dependencyManagement>` | Manages versions/scopes; does not add dependency automatically |
| Plugin management | `<pluginManagement>` | Manages plugin version/config; does not run plugin automatically |
| Parent packaging | `<packaging>pom</packaging>` | Typically used for aggregators/parents |

Parent and aggregator **can be the same project, yet do not have to be**. In this example, root plays both roles. A module inheriting a parent does not automatically import sibling modules' classes; a module must declare a dependency on a sibling to use its API.

### 2.2. The Reactor Does Not Create a Permanent Repository

Within the same invocation, the Maven resolver can use reactor projects, output classes, and artifacts built by appropriate phases. However, the reactor is **not** a Maven repository server or an implicit install step.

After `mvn verify`, `core/target/core.jar` may exist, yet core's GAV **is not automatically installed into `~/.m2/repository`**. Therefore, another Maven process running outside the reactor still must resolve dependencies via the normal repository system.

## 3. Relevant Maven Lifecycle Phases

| Command | Primary Action |
| --- | --- |
| `mvn compile` | Produces classes in `target/classes` |
| `mvn test` | Compiles/runs tests per configured plugins |
| `mvn package` | Packages JAR/WAR into `target/` |
| `mvn verify` | Verifies build through `verify` phase; **does not auto-install** |
| `mvn install` | Installs artifact and POM into Maven local repository |
| `mvn deploy` | Publishes to remote repository per config and permissions |

The default local repository is typically:

```text
~/.m2/repository/
```

Yet it can be changed via `settings.xml` or system property `-Dmaven.repo.local`. Two Maven invocations using **two different local repository paths** will not automatically see the same installed artifacts.

Core's GAV in the example is:

```text
groupId    = dev.learning
artifactId = greeting-core
version    = 1.0.0-SNAPSHOT
type       = jar
```

After installing into the default repository, Maven may create:

```text
~/.m2/repository/dev/learning/greeting-core/1.0.0-SNAPSHOT/
    greeting-core-1.0.0-SNAPSHOT.jar
    greeting-core-1.0.0-SNAPSHOT.pom
    maven-metadata-local.xml
```

A consumer resolving by GAV **does not scan every `target/` on disk**. It must find the exact coordinates through the repository system.

## 4. Complete Example: Two Maven Modules and an Independent Consumer

Create the following tree in a workspace of your choice:

```text
workspace-lab/
├── reactor-lab/
│   ├── pom.xml
│   ├── greeting-core/
│   │   ├── pom.xml
│   │   └── src/
│   │       ├── main/java/dev/learning/core/Greeter.java
│   │       └── test/java/dev/learning/core/GreeterTest.java
│   └── greeting-cli/
│       ├── pom.xml
│       └── src/
│           ├── main/java/dev/learning/cli/App.java
│           └── test/java/dev/learning/cli/AppTest.java
└── external-client/
    ├── pom.xml
    └── src/main/java/dev/consumer/ConsumerApp.java
```

**`external-client` is a sibling of `reactor-lab`, not a module of `reactor-lab`.** Do not add it to root `<modules>`, because the entire goal is proving a consumer genuinely outside the reactor invocation.

The POMs below properly use Java 17, test dependencies in test scope only, and explicit plugin versions.

### 4.1. Root Aggregator/Parent — `reactor-lab/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning</groupId>
    <artifactId>maven-reactor-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <!-- Intentionally place CLI before Core to observe sorting -->
        <module>greeting-cli</module>
        <module>greeting-core</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>dev.learning</groupId>
                <artifactId>greeting-core</artifactId>
                <version>1.0.0-SNAPSHOT</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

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
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.2</version>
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

Root `packaging=pom` both collects modules and acts as parent. `<dependencyManagement>` holds Core and JUnit versions, yet **does not create a Core dependency in CLI** unless CLI declares it.

### 4.2. Core Module — `greeting-core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.learning</groupId>
        <artifactId>maven-reactor-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeting-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
```

The module inherits `groupId`/`version`, compiler release, and `pluginManagement` from parent. The JUnit Jupiter dependency is declared for real, while its version/scope are managed in root.

### 4.3. CLI Module — `greeting-cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.learning</groupId>
        <artifactId>maven-reactor-lab</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>greeting-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.learning</groupId>
            <artifactId>greeting-core</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
```

The Core dependency **is declared inside `<dependencies>`**, granting CLI permission to compile code using Core's public classes. Core's version is omitted here because root `dependencyManagement` defined it. This is the exact relationship Maven uses to order Core before CLI.

## 5. Java 17 Code and Tests

### 5.1. Core's `Greeter.java`

Create `reactor-lab/greeting-core/src/main/java/dev/learning/core/Greeter.java`:

```java
package dev.learning.core;

public final class Greeter {
    private Greeter() {
    }

    public static String say(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "Tên không được để trống");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

The code uses only the Java 17 Standard Library.

### 5.2. `GreeterTest.java`

Create `reactor-lab/greeting-core/src/test/java/dev/learning/core/GreeterTest.java`:

```java
package dev.learning.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreeterTest {
    @Test
    void formatsName() {
        assertEquals("Xin chào, Lan!", Greeter.say(" Lan "));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeter.say("  "));
    }

    @Test
    void rejectsNull() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeter.say(null));
    }
}
```

Core has **3 unit tests**.

### 5.3. CLI's `App.java`

Create `reactor-lab/greeting-cli/src/main/java/dev/learning/cli/App.java`:

```java
package dev.learning.cli;

import dev.learning.core.Greeter;

public final class App {
    private App() {
    }

    public static String render(String name) {
        return "CLI: " + Greeter.say(name);
    }

    public static void main(String[] args) {
        System.out.println(render(" Lan "));
    }
}
```

Importing Core requires Core on the classpath. Inside the reactor, Maven supplies Core module's output; outside the reactor, the dependency must exist in a repository or be supplied on the classpath by another means.

### 5.4. `AppTest.java`

Create `reactor-lab/greeting-cli/src/test/java/dev/learning/cli/AppTest.java`:

```java
package dev.learning.cli;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void rendersUsingCore() {
        assertEquals("CLI: Xin chào, Lan!",
                App.render(" Lan "));
    }
}
```

CLI has **1 unit test**. Total reactor: **4 tests** across two modules.

## 6. Building the Full Reactor — Only Through `verify`

Standing at `workspace-lab`:

```bash
mvn -version
mvn -f reactor-lab/pom.xml clean verify
```

With valid Maven/JDK, required plugins/JUnit in repositories, and exact source files:

1. Maven collects root + Core + CLI.
2. Core builds before CLI per the dependency graph (even though root lists CLI first).
3. Core runs **3 tests**, creates the Core JAR.
4. CLI compiles/tests with Core from the reactor, runs **1 test**, creates the CLI JAR.
5. Reactor Summary reports modules succeeding.

Representative log lines:

```text
[INFO] Building maven-reactor-lab 1.0.0-SNAPSHOT
[INFO] Building greeting-core 1.0.0-SNAPSHOT
[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
[INFO] Building greeting-cli 1.0.0-SNAPSHOT
[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
```

This is an **illustration of numbers and order**, not the full Maven log.

Output files:

```text
reactor-lab/greeting-core/target/greeting-core-1.0.0-SNAPSHOT.jar
reactor-lab/greeting-cli/target/greeting-cli-1.0.0-SNAPSHOT.jar
reactor-lab/greeting-core/target/surefire-reports/
reactor-lab/greeting-cli/target/surefire-reports/
```

The `verify` command does not include the `install` phase. Thus it **does not automatically install the new Core artifact into the local repository**, even though CLI built cleanly from Core's source.

### 6.1. Running CLI with the Java Classpath

On Bash/zsh:

```bash
java -cp "reactor-lab/greeting-cli/target/classes:reactor-lab/greeting-core/target/classes" dev.learning.cli.App
```

On Windows PowerShell:

```powershell
java -cp "reactor-lab/greeting-cli/target/classes;reactor-lab/greeting-core/target/classes" dev.learning.cli.App
```

**Exact stdout printed by the application:**

```text
CLI: Xin chào, Lan!
```

Because the POM does not configure an executable/fat JAR, do not run `java -jar greeting-cli-...jar` as if the Core dependency were embedded inside this JAR.

### 6.2. Manual Compilation with `javac` to Understand the Classpath

On Bash/zsh at `workspace-lab`:

```bash
mkdir -p manual/core manual/cli
javac -encoding UTF-8 --release 17 -d manual/core \
  reactor-lab/greeting-core/src/main/java/dev/learning/core/Greeter.java
javac -encoding UTF-8 --release 17 -cp manual/core -d manual/cli \
  reactor-lab/greeting-cli/src/main/java/dev/learning/cli/App.java
java -cp "manual/core:manual/cli" dev.learning.cli.App
```

The output is also `CLI: Xin chào, Lan!`. Yet this is **not a reactor build**, merely manual Java compilation ordered Core then CLI. If `-cp manual/core` is omitted when compiling CLI, `javac` cannot find the `Greeter` class.

## 7. Building Part of the Reactor: `-pl`, `-am`, `-amd`, and `-rf`

| Option | Long Name | Role |
| --- | --- | --- |
| `-pl` | `--projects` | Selects only the specified module |
| `-am` | `--also-make` | Also builds reactor modules that the selected module depends on |
| `-amd` | `--also-make-dependents` | Builds reactor modules depending back on the selected module |
| `-rf` | `--resume-from` | Resumes from a module after a build failure |
| `-N` | `--non-recursive` | Builds only the current project without descending into child modules |

### 7.1. Building CLI with Core from Source

```bash
mvn -f reactor-lab/pom.xml -pl :greeting-cli -am clean verify
```

The `:` in `-pl :greeting-cli` selects the module by `artifactId`. `-am` brings **Core** and required upstream reactor projects into the build. This is the right command when Core source is being edited and you want CLI to use the fresh result.

Compared with:

```bash
mvn -f reactor-lab/pom.xml -pl :greeting-cli clean verify
```

This command may **skip building Core**. CLI can fail due to a repository missing Core, or worse, **PASS using an old installed Core artifact** with the same GAV. Thus `BUILD SUCCESS` of an isolated module does not guarantee fresh upstream source was verified.

### 7.2. Building Core and Dependent Modules

```bash
mvn -f reactor-lab/pom.xml -pl :greeting-core -amd clean verify
```

In this example, CLI depends on Core, so `-amd` includes CLI in the build. Use when modifying Core's API and needing to check downstream impact.

### 7.3. Resuming from a Module

```bash
mvn -f reactor-lab/pom.xml -rf :greeting-cli verify
```

`-rf` chooses a resume starting point in reactor order, **without guaranteeing rebuilding upstream Core**. When Core source changed or cache lacks a matching artifact, prefer `-pl :greeting-cli -am verify` or a full reactor build.

## 8. Independent Consumer Outside the Reactor

Create project `workspace-lab/external-client`, **without** adding it to root modules.

### 8.1. `external-client/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.consumer</groupId>
    <artifactId>external-client</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.learning</groupId>
            <artifactId>greeting-core</artifactId>
            <version>1.0.0-SNAPSHOT</version>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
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

Consumer declares exact Core GAV yet has no `<parent>maven-reactor-lab</parent>` and is outside `reactor-lab` modules. Consumer's Maven resolves Core via repositories.

### 8.2. `ConsumerApp.java`

Create `workspace-lab/external-client/src/main/java/dev/consumer/ConsumerApp.java`:

```java
package dev.consumer;

import dev.learning.core.Greeter;

public final class ConsumerApp {
    private ConsumerApp() {
    }

    public static void main(String[] args) {
        System.out.println(
                "Consumer: " + Greeter.say(" Minh "));
    }
}
```

When dependencies resolve, Java main stdout:

```text
Consumer: Xin chào, Minh!
```

## 9. Testing the Consumer Before and After `install`

### 9.1. Before `install`

Suppose you **only** ran the reactor through `verify`. If Core's GAV **does not exist in the local repository or any remote repository** used by consumer, the command:

```bash
mvn -f external-client/pom.xml clean package
```

fails with a message similar to:

```text
Could not resolve dependencies for project ...
Could not find artifact dev.learning:greeting-core:jar:1.0.0-SNAPSHOT
```

This is an **error sample**, not verbatim logs. Even though Core has a JAR in `reactor-lab/greeting-core/target`, consumer cannot automatically see that artifact by GAV.

If local/remote repos **already hold** Core's GAV, the command can pass. Still, verify that the copy matches your current source/build; never infer consumer used the new Core solely from a `PASS` status.

### 9.2. Installing the Full Reactor

Run:

```bash
mvn -f reactor-lab/pom.xml clean install
```

Maven builds and installs the root parent POM, Core JAR/POM, and CLI JAR/POM. Paths in the default local repository typically include:

```text
~/.m2/repository/dev/learning/maven-reactor-lab/1.0.0-SNAPSHOT/
    maven-reactor-lab-1.0.0-SNAPSHOT.pom

~/.m2/repository/dev/learning/greeting-core/1.0.0-SNAPSHOT/
    greeting-core-1.0.0-SNAPSHOT.jar
    greeting-core-1.0.0-SNAPSHOT.pom

~/.m2/repository/dev/learning/greeting-cli/1.0.0-SNAPSHOT/
    greeting-cli-1.0.0-SNAPSHOT.jar
    greeting-cli-1.0.0-SNAPSHOT.pom
```

The parent POM is critical when Core's artifact inherits metadata from the parent: a consumer outside the source tree can require the parent for Maven to resolve the artifact's model.

### 9.3. Consumer After `install`

```bash
mvn -f external-client/pom.xml clean package
mvn -q -f external-client/pom.xml compile exec:java -Dexec.mainClass=dev.consumer.ConsumerApp
```

Exec Maven Plugin runs the Java class with a project classpath containing the Core JAR resolved by GAV. Stdout printed by the program:

```text
Consumer: Xin chào, Minh!
```

`-q` reduces Maven logs, though environments may still emit warnings; the **application stdout line** is what you check.

The difference is that the **repository now holds Core's artifact/POM**, not that consumer automatically discovered Core source in a neighboring folder.

## 10. Using an Isolated Local Repository to Avoid Stale Artifacts

A developer might have installed Core from an earlier build. That causes consumer to **still pass before the fresh install test**, making you think `verify` published Core automatically. A good verification technique is using a separate lab local repository.

From `workspace-lab`:

Bash/zsh:

```bash
LAB_REPO="$(pwd)/.maven-repo-lab"
mvn -f reactor-lab/pom.xml "-Dmaven.repo.local=$LAB_REPO" clean verify
mvn -f external-client/pom.xml "-Dmaven.repo.local=$LAB_REPO" clean package
```

PowerShell:

```powershell
$labRepo = Join-Path (Get-Location).Path ".maven-repo-lab"
mvn -f reactor-lab/pom.xml "-Dmaven.repo.local=$labRepo" clean verify
mvn -f external-client/pom.xml "-Dmaven.repo.local=$labRepo" clean package
```

In a lab repo lacking Core where remote repositories do not serve that GAV, consumer reports missing Core; reactor `verify` still passes because it builds modules in the same invocation.

**Note:** a fresh empty lab repo must download Maven plugins, JUnit, and other metadata. If network blocks downloads, plugin download errors are not proof of reactor/consumer behavior.

Then install into that exact lab repo:

Bash/zsh:

```bash
mvn -f reactor-lab/pom.xml "-Dmaven.repo.local=$LAB_REPO" clean install
mvn -q -f external-client/pom.xml "-Dmaven.repo.local=$LAB_REPO" compile exec:java -Dexec.mainClass=dev.consumer.ConsumerApp
```

PowerShell:

```powershell
mvn -f reactor-lab/pom.xml "-Dmaven.repo.local=$labRepo" clean install
mvn -q -f external-client/pom.xml "-Dmaven.repo.local=$labRepo" compile exec:java -Dexec.mainClass=dev.consumer.ConsumerApp
```

**You must pass the exact same repository path** for install and consumer. Installing into repo A while consumer reads repo B fails even though install succeeded in A.

Add caches and build outputs to `workspace-lab/.gitignore`:

```gitignore
.maven-repo-lab/
**/target/
manual/
```

Do not commit `.m2` or JAR outputs to Git merely to avoid setting up Maven repos properly.

## 11. Risk of Stale Artifacts with the Same Version

Suppose Core `1.0.0-SNAPSHOT` was installed last week. You edit `Greeter.java` today yet **have not re-installed**. Then you run only:

```bash
mvn -f reactor-lab/pom.xml -pl :greeting-cli verify
```

Because `-am` is omitted, Core is excluded from the selected reactor. Maven resolves the dependency from local/remote repositories—an artifact **with the same version yet lacking your new source**. CLI may still compile/test green against the old API.

To ensure building from source:

```bash
mvn -f reactor-lab/pom.xml -pl :greeting-cli -am clean verify
```

This forces upstream reactor dependencies into the build.

Other CLI flags:

- `-U` checks updates for remote artifacts/snapshot metadata per Maven settings; it **does not compile Core source** if Core is not in the selected reactor.
- `-o` uses offline cache; it **does not turn sibling source into an available dependency**.
- `-N` at root does not build child modules; installing only the parent POM does not install the Core JAR.
- `-rf :greeting-cli` resumes from CLI, **without guaranteeing refreshing upstream Core**.

**Do not "fix" issues by deleting the whole local repository or manually copying JARs into cache**. Identify the right Maven invocation, project selection, GAV, install/deploy, and repository path.

## 12. Quick Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Full reactor `verify` PASSES yet consumer FAILS | Core missing from consumer's repo | Install to right repo or publish in controlled step |
| `-pl :greeting-cli` FAILS despite Core source existing | Core wasn't built and repo lacks artifact | Add `-am` |
| CLI passes yet Core behavior didn't change | Used stale installed artifact | Build Core with CLI via `-am` |
| CLI compile reports `package dev.learning.core does not exist` | CLI lacks Core dependency or resolution failed | Check CLI POM and dependency graph |
| Core is only in parent `dependencyManagement` | Management adds no classpath | Declare Core in CLI dependencies |
| Reactor sorts Core before CLI | Dependency edge has priority | Expected behavior; do not alter order arbitrarily |
| Consumer picks wrong version | GAV/version mismatch | Check exact `groupId`/`artifactId`/`version` |
| Consumer cannot see artifact after `install` | Different `maven.repo.local` or settings | Use the same repo path |
| Parent POM fails to resolve | Core artifact inheriting parent is missing parent in repo | Install parent alongside modules |
| CI fails while laptop passes | Laptop has private local artifacts | Use clean repo/controlled CI cache |
| `-U` still picks old API | Did not rebuild Core source | Fix reactor selection, not just update metadata |
| `NoClassDefFoundError` running JVM | Runtime classpath lacks Core | Pass proper `-cp` or appropriate packaging |
| `-o` fails in fresh repo | Plugins/JUnit/dependencies uncached | Configure repository/network |
| Reactor builds only root | Passing `-N` or modules unselected | Inspect command and root POM |
| `dependency:tree` fails due to missing artifact | Goal needs resolution; GAV unresolved | Check repo/phase and run full reactor |

Useful inspection commands:

```bash
mvn -version
mvn -f reactor-lab/pom.xml help:effective-pom
mvn -f reactor-lab/pom.xml -pl :greeting-cli dependency:tree
mvn -f reactor-lab/pom.xml -pl :greeting-cli -am clean verify
mvn -f reactor-lab/pom.xml clean install
mvn -f external-client/pom.xml dependency:tree
```

`help:effective-pom` shows parent inheritance, `dependencyManagement`, `pluginManagement`, and profiles. `dependency:tree` shows dependencies/versions, though the goal itself can fail if artifacts remain unresolved.

## 13. CI and Testing Distributability

For a multi-module source repository, internal CI can run:

```bash
mvn -B -ntp -f reactor-lab/pom.xml clean verify
```

This verifies building/testing Core and CLI from current source **without requiring `install` beforehand**.

If a project publishes libraries for external consumers, an artifact validation step is also needed:

1. Build the full reactor and run tests.
2. Install into a lab local repo or publish to a controlled staging repository.
3. Build an external consumer with matching repository settings.
4. Run `ConsumerApp`/tests verifying distributed behavior.
5. Confirm the parent POM, Core JAR/POM, and transitive dependencies resolve cleanly.
6. Deploy to remote repos only when authorized and per release process.

**Reactor verify and external consumer contract tests check two different requirements.** One verifies source modules build together; the other verifies distributed artifacts can be resolved and consumed independently.

## 14. Exercises

1. Create the `workspace-lab` tree with root reactor, Core, CLI, and external consumer as shown.
2. Explain the difference among root aggregator, parent POM, and Core dependency.
3. Reverse entries in `<modules>`; why is the reactor's build order still Core before CLI?
4. Delete the Core dependency from CLI while keeping `dependencyManagement`; what does the compiler report?
5. Run `mvn -f reactor-lab/pom.xml clean verify`; verify Core's 3 tests, CLI's 1 test, and both JARs.
6. Run `java -cp` with both `classes` directories, and compare with a classpath containing only CLI.
7. Run `javac` manually and explain why Core must compile before CLI.
8. Run `-pl :greeting-cli -am clean verify`; which modules does Maven build?
9. Run `-pl :greeting-core -amd clean verify`; why is CLI selected?
10. Create the external consumer; explain why sitting as a sibling folder does not put it in the reactor.
11. After full reactor `verify` yet before `install`, when does consumer fail and when might it pass?
12. Run full reactor `install` and then consumer; verify stdout `Consumer: Xin chào, Minh!`.
13. Use an isolated lab local repository. Why must every command pass the same `-Dmaven.repo.local`?
14. Edit Core source without re-installing; why might `-pl :greeting-cli` use old code?
15. Compare the purposes of `-U`, `-o`, `-am`, and `-rf`.
16. Why does a project outside the reactor need the artifact POM and potentially the parent POM?
17. Distinguish `mvn verify`, `mvn install`, and `mvn deploy` regarding repository side effects.
18. Why is a clean-repository CI job helpful for catching hidden cache bugs?
19. When is a reactor build not proof that an artifact was validly published?
20. With immutable release artifacts, what goes wrong if you overwrite published contents while keeping the same version?

## 15. Summary

**Building inside the Maven reactor** means Maven sees modules participating in the same invocation and can consume artifacts/outputs of upstream reactor modules **without installing each module beforehand**.

**Consuming an installed artifact** is a different scenario: a consumer outside the reactor resolves dependencies by GAV from local/remote repositories. A JAR inside `target/` after `verify` **does not automatically become an artifact in the local repo**. Run `install` into the right repository or publish to a remote repository per process when external consumers need it.

Use `-pl :greeting-cli -am verify` to build Core together with CLI from current source. Use `mvn install` and an independent consumer to verify distributability. Beware stale SNAPSHOTs or local artifacts sharing the same GAV: a passing build does not by itself prove the latest source was used.

## 16. References

- [Maven 3 — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-lifecycle.html)
- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Maven — Guide to Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Maven 4 — Multiple Subprojects](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)
