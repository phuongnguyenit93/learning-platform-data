# Mental Model of Maven: POM, Lifecycle, Plugins, Dependencies, and Artifact Repositories

## 1. The Big Picture: What Does Maven Do?

Apache Maven is a tool for managing the **build** and **dependencies** of a project, especially popular with Java. Instead of writing custom scripts for each task—compiling, running tests, packaging, and releasing—you describe the project in `pom.xml` and ask Maven to execute a lifecycle **phase**. Maven computes the project model, resolves the required artifacts, and invokes the plugin **goals** bound to those phases.

Five concepts that should always be kept distinct:

| Concept | Question it answers | Role |
| --- | --- | --- |
| **POM** (`pom.xml`) | What is the project and what configuration does it need? | Describes identity, components, dependencies, plugins, and build settings. |
| **Lifecycle / phase** | Which milestone in the build workflow do we want to reach? | Defines the **order** of stages such as `compile`, `test`, `package`. |
| **Plugin / goal** | What executes the concrete work? | Compiler compiles, Surefire runs unit tests, JAR plugin packages... |
| **Dependency** | Which libraries does the project source code need? | Maven builds the library graph and classpath according to scope. |
| **Artifact repository** | Where does Maven find and store published packages? | Local/remote repositories supply POMs, JARs, plugins, and receive published artifacts. |

Mental flow:

```text
pom.xml (declares project, dependencies, build/plugins)
   |
   +--> Effective POM (current POM + parent + inherited configuration)
   |
   +--> Dependency resolution --> local repository <--> remote repositories
   |
   +--> mvn clean verify
           |            (clean lifecycle, then default lifecycle up to verify)
           v
       phases in order
           |
           v
       plugin goals bound to each phase
           |
           +--> compiler:compile --> target/classes
           +--> surefire:test    --> unit test reports
           +--> jar:jar          --> target/<artifactId>-<version>.jar
```

**Core point:** a phase is a *milestone* in the build; a goal is an *action*; a POM is a *manifest/declaration*; a dependency is an *input*; a repository is *where artifacts are found or published*. Do not use these five terms as synonyms.

## 2. POM: A Project Declaration, Not a Sequential Script

POM stands for **Project Object Model**. Every Maven project has a `pom.xml` at its root directory. Common fields:

- `modelVersion`: POM model version, commonly `4.0.0`; **not** the installed Java or Maven version.
- `groupId`: owning group/organization, e.g., `dev.example`.
- `artifactId`: artifact identifier name, e.g., `maven-mental-model`.
- `version`: artifact version, e.g., `1.0.0` or `1.0.0-SNAPSHOT`.
- `packaging`: output type (`jar`, `war`, `pom`...), typically defaulting to `jar`. Packaging also determines the **default goals** bound to the lifecycle.
- `properties`: configuration variables such as UTF-8 encoding or Java 17 compilation target.
- `dependencies`: libraries used by the project.
- `build/plugins`: versions/configurations of plugins executing build tasks.

An artifact is typically identified by **coordinates** `groupId:artifactId:version`, accompanied by `type/extension` and `classifier` when needed. For example, `dev.example:maven-mental-model:1.0.0` is stored in a path layout like `dev/example/maven-mental-model/1.0.0/maven-mental-model-1.0.0.jar`. A `-sources.jar` archive can use the `sources` classifier while belonging to the same primary coordinate group.

Maven applies directory conventions to minimize configuration:

```text
project/
  pom.xml
  src/
    main/
      java/          # production Java code
      resources/     # resources shipped with production code
    test/
      java/          # test code
      resources/     # test resources
  target/            # generated build outputs, can be deleted/recreated
```

The actual POM Maven uses is the **effective POM**: the result of merging the current POM with the parent POM, defaults, and active configuration/profiles. The `mvn help:effective-pom` command lets you inspect the final configuration; this is helpful when a plugin or version takes effect even though it is not immediately visible in the child POM.

For multi-module setups, distinguish **inheritance** (a module inherits from `<parent>` to share configuration) from **aggregation** (an aggregator POM declares `<modules>` so Maven builds modules together in a reactor). A single POM can do both, but the two relationships are not automatically identical. An aggregator POM typically uses `<packaging>pom</packaging>` and does not produce an application JAR itself.

## 3. Lifecycle: Pick the Final Outcome, Maven Runs Earlier Phases

Maven has three built-in lifecycles: **default** (building and distribution), **clean** (cleaning build outputs), and **site** (generating site documentation). Each lifecycle consists of phases in a **fixed order**; invoking a phase executes all phases preceding it within the **same lifecycle**, where only phases with bound goals perform work.

Key milestones of `default`, in order:

| Phase | What to understand |
| --- | --- |
| `validate` | Checks the project model and basic prerequisites. |
| `compile` | Compiles production code; related resource/source preparation steps run earlier. |
| `test` | Compiles and runs unit tests; for JAR projects, Surefire is typically used by default. |
| `package` | Creates the distribution package (JAR/WAR...) according to packaging. |
| `verify` | Runs configured checks on the build results, including integration tests if an appropriate plugin is configured. |
| `install` | Installs the artifact into the **local repository** so other projects on the same machine can reference it. |
| `deploy` | Pushes the artifact to a configured **remote repository** for sharing/releasing. |

Between these milestones lie additional phases such as `process-resources`, `test-compile`, `pre-integration-test`, `integration-test`, and `post-integration-test`. Avoid running `integration-test` alone on a project with integration setup/teardown: cleanup steps may only complete when running through `verify`. **Not every project automatically has integration tests**; they require the corresponding plugin and bindings, typically Failsafe.

Examples:

- `mvn test`: runs the default chain up to `test`; does not mean a JAR has been packaged.
- `mvn package`: goes through earlier phases, including `test`, and then creates the package.
- `mvn verify`: goes up to `verify`; the right choice when you want to verify the full build as configured by the project.
- `mvn clean verify`: first runs `clean` in the **clean lifecycle**, then runs default up to `verify`. `clean` does not happen automatically when calling only `mvn verify`.
- `mvn install`: goes up to `install`, so earlier phases run as well; not synonymous with deploying to a server.
- `mvn deploy`: use only when release configuration/permissions are in place, since it pushes artifacts to a remote repository.

If a unit test fails, `mvn package` normally stops before producing a valid artifact. Do not infer that the current build passed just because files exist in `target/`: they could be leftovers from an earlier run.

## 4. Plugins and Goals: Who Actually Does the Work?

Maven core **orchestrates**, while plugins provide concrete work. A plugin can have multiple goals: `maven-compiler-plugin` has `compiler:compile` and `compiler:testCompile`; `maven-surefire-plugin` has `surefire:test`; `maven-jar-plugin` has `jar:jar`.

For `<packaging>jar</packaging>`, Maven has typical default bindings:

| Phase | Typical default goal |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `process-test-resources` | `resources:testResources` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |

Thus, `mvn package` is **not the name of a plugin**: it is a request to reach the `package` phase, triggering multiple goals along the way. Conversely, `mvn dependency:tree` directly invokes a goal of the Maven Dependency Plugin; calling that goal does not mean Maven automatically runs the full `compile → test → package` sequence.

In `pom.xml`, `<build><plugins>` declares and configures plugins directly. `<executions>` can bind goals to phases, adding tasks like source generation or quality checks. Choosing the right execution timing matters more than merely adding a plugin name to the POM.

Distinguish:

- `<dependencies>`: dependencies used by **application/test source code**.
- `<build><plugins>`: tools **Maven uses to build** the project. Plugins are also downloaded from artifact repositories, but have their own classpath and resolution mechanism.
- `<dependencyManagement>`: manages versions/scopes for dependencies when they are declared or enter the graph; merely declaring them here **does not put the library onto the classpath**.
- `<pluginManagement>`: manages plugin versions/configurations applied when the plugin is used, including via default bindings; putting an arbitrary plugin here **does not automatically bind new goals** to the lifecycle.

For multi-module projects, centralizing plugin and dependency versions in a parent/BOM keeps modules consistent, but you must understand the difference between **managing configuration** and **activating usage**.

## 5. Dependencies: Library Graph, Scopes, and Version Conflicts

When declaring `<dependency>`, you state an artifact your code needs. Maven reads that artifact's POM and may pull in **transitive dependencies**. For example, app A depends on B, and B depends on C: A can use C on the appropriate classpath without declaring C directly. However, if A's source **directly imports classes from C**, declare C directly so you do not rely accidentally on B's dependency layout.

**Scope** answers which stages a library is present in:

| Scope | Production compile | Runtime | Test | Common use case |
| --- | --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Yes | Libraries the app needs to compile and run. |
| `provided` | Yes | Not on Maven-constructed runtime classpath | Yes | APIs provided by the container/JDK at runtime. |
| `runtime` | No | Yes | Yes | JDBC drivers or runtime-only libraries. |
| `test` | No | No | Yes | JUnit, Mockito. |
| `system` | Yes, via explicit file path | Yes, as declared | Yes | Legacy cases; avoid because it depends on a specific machine. |
| `import` | Not a classpath scope | No | No | Only used for `pom`-typed POMs inside `dependencyManagement`, typically to import a BOM. |

The table above describes the project's direct classpath; propagation across multiple hops also follows transitive scope rules. `provided` and `test` are not propagated transitively like normal `compile` dependencies.

When the graph pulls **two versions of the same artifact**, Maven uses *dependency mediation*: it usually picks the definition **closest to the project** in the tree; at equal depth, the declaration appearing first wins. Direct dependency declarations, `dependencyManagement`, and BOMs help control the outcome. Do not assume Maven always picks the **newest** version.

Graph management tools:

- `mvn dependency:tree`: inspect direct and transitive dependencies, chosen versions, and scopes.
- `<exclusions>`: exclude a transitive dependency from a specific declaration path; keep in mind another path may still pull it in.
- `<optional>true</optional>`: for a library you publish, indicates that the dependency does not propagate by default to consumers of your library.
- **BOM**: a POM using `dependencyManagement` to align versions across a family of artifacts; imported via a dependency with `<type>pom</type>` and `<scope>import</scope>` inside `dependencyManagement`.

Note that a project's `dependencyManagement` manages project dependencies and **does not automatically control internal dependencies of a Maven plugin**. To adjust a plugin, configure that plugin and the corresponding plugin management mechanism directly.

## 6. Repositories: Where Maven Finds Plugins and Dependencies, and Receives Releases

Artifacts are not just JAR files. A Maven repository can hold **POMs, JARs, WARs, plugins, and metadata**. There are two main types:

1. **Local repository**: usually at `~/.m2/repository` on the machine running Maven. It caches downloaded artifacts and stores artifacts installed with `mvn install`. It is **different** from `target/`: `target/` holds build outputs inside a single project, whereas the local repository is a shared cache on the machine.
2. **Remote repository**: Maven Central or an internal repository (Nexus, Artifactory...), from which Maven downloads artifacts. `mvn deploy` pushes project artifacts to a configured and authorized remote repository.

Simple mental model when needing library `group:lib:1.2.3`:

```text
dependency or build plugin needs artifact
        |
        v
Maven checks local repository and update policy
        |
        +-- suitable version present --> use it
        |
        +-- needs download/update --> remote repository / mirror
                                     |
                                     v
                            download POM + artifact + required metadata
                                     |
                                     v
                            save to local repository
```

Commonly confused configuration points:

- `<repositories>` in the POM describes where to download **project dependencies**; `<pluginRepositories>` describes where to find **build plugins**.
- `~/.m2/settings.xml` can hold machine/user-level configuration: mirrors, proxies, servers/credentials, profiles. Never put passwords into a POM committed to a source repository.
- `<distributionManagement>` in the POM can declare the destination repository for `deploy`; declaring `<repositories>` alone does not configure an upload target.
- A **mirror** in `settings.xml` can override the actual endpoint of declared repositories; companies commonly use a repository manager to control and cache artifacts.
- `1.0.0-SNAPSHOT` is typically a development version that can update according to metadata/policies; a release version like `1.0.0` should be treated as immutable. For reliably repeatable builds, pin explicit versions and avoid arbitrarily mutable version ranges.

Useful commands: `mvn -o verify` runs **offline** (succeeds only if all required artifacts, plugins, and metadata are already cached); `mvn -U verify` tells Maven to check for updates of snapshots/missing releases per applicable policy. Do not use `-U` as a blanket fix for every error, and do not hastily delete all of `~/.m2/repository` when only one artifact is corrupted.

## 7. Hands-On Java 17 Example: One POM Connecting All Five Pieces

Requirements: JDK 17+, a working Maven installation (`mvn -version`), and repository connectivity on the first build. Create three files:

```text
maven-mental-model/
  pom.xml
  src/main/java/demo/App.java
  src/test/java/demo/AppTest.java
```

**File `pom.xml`:**

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>maven-mental-model</artifactId>
    <version>1.0.0</version>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`maven.compiler.release=17` tells the compiler to target Java 17 APIs and bytecode (requiring a compatible JDK). The compiler and Surefire plugins have pinned versions to avoid accidentally relying on default binding/plugin versions. `junit-jupiter` is declared as `test`: present during test compilation/execution, not as an application runtime library. Because `packaging=jar`, Maven also binds the JAR packaging goal to the `package` phase.

**File `src/main/java/demo/App.java`:**

```java
package demo;

public final class App {
    private App() {
    }

    public static String message() {
        return "Xin chao Maven";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**File `src/test/java/demo/AppTest.java`:**

```java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Xin chao Maven", App.message());
    }
}
```

From the directory containing `pom.xml`, run:

```bash
mvn clean verify
java -cp target/maven-mental-model-1.0.0.jar demo.App
```

When the build succeeds, the `java` command above prints **exactly**:

```text
Xin chao Maven
```

Explaining each piece:

1. Maven reads `pom.xml` to learn the project coordinates, Java 17 target, JUnit test dependency, and required plugins.
2. Maven downloads the plugins/JUnit (and their transitive dependencies) from the repository if not yet in local cache.
3. `clean` wipes the old `target/`. In the default lifecycle, Compiler Plugin compiles `App.java` and `AppTest.java`; Surefire runs the tests on JUnit Platform. If the assertion fails, the build fails.
4. The `jar:jar` goal, bound via `jar` packaging, creates `target/maven-mental-model-1.0.0.jar`. The `verify` phase finishes configured checks.
5. `java -cp ... demo.App` directly runs the packaged `demo.App` class. This is a **plain JAR**: the example does not declare `Main-Class` in the manifest, so `java -jar ...` is **not** the right command here. A plain JAR also **does not embed** application runtime dependencies.

Afterward, you can run `mvn install` to store this artifact in your local repository under `dev/example/maven-mental-model/1.0.0/`. That command does not upload to Maven Central.

## 8. How to Read a Maven Build End to End

When opening an unfamiliar project, follow this mental sequence:

1. **Identify the POM and coordinates:** locate `pom.xml`, `groupId/artifactId/version`, `packaging`, parent, and modules. Check whether you are at the project root or inside a submodule.
2. **Identify the build target:** does CI run `verify`, `package`, or `deploy`? Which final phase is called, and is `clean` called beforehand?
3. **Map phases → goals:** inspect packaging and plugins/`executions` binding goals to phases. When a test fails, identify whether it came from Surefire or Failsafe; when compilation fails, check Compiler Plugin/JDK.
4. **Read the dependency graph:** inspect `<dependencies>`, scopes, `dependencyManagement`/BOMs, then check the actual resolved result with `mvn dependency:tree`.
5. **Check where artifacts come from:** inspect `settings.xml`, mirrors, internal repositories, local cache, and network accessibility. Distinguish plugin download errors from application dependency download errors.

Common diagnostic commands:

| Command | When to use |
| --- | --- |
| `mvn -version` | Verify which JDK and Maven version are being used. |
| `mvn help:effective-pom` | Find the effective configuration after inheritance/management/profiles. |
| `mvn dependency:tree` | Inspect transitive dependencies and resolved versions/scopes. |
| `mvn help:active-profiles` | Check which profiles are currently active. |
| `mvn -X verify` | Get debug logs when errors are hard to explain. |
| `mvn -o verify` | Test an offline build against the current cache. |

The `help:*` and `dependency:*` goals are plugin goals too; on first run, Maven may need to download the corresponding plugin.

## 9. Common Misconceptions

**"`mvn package` only calls the packaging plugin."** False. Maven runs the entire phase sequence prior to `package` and all bound goals, including compile and test in a standard JAR configuration.

**"Declaring a dependency puts its JAR inside the application JAR."** False. Declaring a dependency affects the compile/runtime classpath per its scope; creating a *fat/uber JAR* requires configuring an appropriate packaging tool (such as the Shade or Spring Boot plugin, depending on project type).

**"`install` means pushing the build to a server."** False. `install` places the artifact into the local repository; `deploy` is for remote repositories.

**"Plugins and dependencies are the same kind of declaration."** False. Both may be downloaded as artifacts, but they serve two separate classpaths and purposes: project code versus the build process itself.

**"`dependencyManagement` adds all libraries automatically, and `pluginManagement` runs all plugins automatically."** False. They mainly manage versions/configurations for parts that are used; you must check actual dependencies or actual bindings/goals.

**"Missing a dependency? Delete all of `.m2`."** That is an overly broad fix. First check coordinates/versions, scopes, mirrors, credentials, network, `settings.xml`, and the failing artifact; if the cache is corrupted, remove only the specific broken path.

**"If it builds on my machine, it will build everywhere."** Not guaranteed. JDKs, environment variables, mirrors, profiles, plugin versions, snapshots, and external resources can differ. For reliable builds, pin versions, use Maven Wrapper if provided, place shared config cleanly in the POM/parent, and keep credentials in secure configuration channels.

## 10. Mental Model Self-Check

- Why does `mvn test` usually not produce a JAR while `mvn package` can? Because they stop at two different phases of the default lifecycle; the packaging goal is normally bound to `package`.
- What scope should a test-only library have? `test`, so it does not end up on the application's runtime classpath.
- Why can changing a parent POM alter plugin behavior even if the child POM is untouched? Because the effective POM is affected by inherited configuration and plugin management.
- Does a module built with `mvn install` automatically appear on a teammate's machine? No; each machine's local repository is separate—sharing requires a remote repository (or another distribution mechanism).
- If you want to know why library version X appeared, where should you start? `mvn dependency:tree`, then inspect direct declarations, `dependencyManagement`/BOMs, and transitive paths.

**Quick mnemonic:** *POM declares the project; lifecycle sets the order; plugin goals do the work; dependencies supply libraries; repositories store and distribute artifacts.* Read any Maven build by connecting these five links properly.

## Official Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven Compiler Plugin — Setting the release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Maven Surefire Plugin — Using JUnit 5 Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
