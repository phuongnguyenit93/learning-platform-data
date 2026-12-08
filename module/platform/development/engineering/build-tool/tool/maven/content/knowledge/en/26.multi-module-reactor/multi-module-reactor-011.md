# Limiting Recursive Builds with `-N` in a Multi-Module Maven Reactor

## 1. Objective

A multi-module Maven project typically declares its subdirectories in the `<modules>` section of the root POM. When running a phase from the root directory, Maven can create a **reactor build**: collecting the projects, ordering them by dependency/parent relationships, and executing the lifecycle across multiple modules.

However, sometimes you only want to process the **current POM**: validating parent configuration, installing only the parent POM, inspecting the effective POM, or executing a goal on the aggregator project itself. The `-N` flag solves this exact need:

~~~bash
mvn -N validate
~~~

`-N` stands for **`--non-recursive`**. It instructs Maven not to recurse into child modules from the starting project. In Maven 3.9.x, put simply: **build only the starting POM's project, without building all projects listed in `<modules>`**.

Keep two parallel points in mind:

- `-N` restricts the **set of projects built**, not a switch turning off all Maven plugins.
- `mvn -N verify` on a `pom`-packaged root POM can report **`BUILD SUCCESS`** without compiling or testing any child Java module.

Thus this flag is helpful for root-only tasks, yet can produce false quality signals if accidentally placed in a "verify entire repository" CI command.

## 2. What `-N` Does and Does Not Do

Two equivalent forms:

~~~bash
mvn -N validate
mvn --non-recursive validate
~~~

Maven identifies the starting POM from the working directory or `-f`. It constructs the effective model for that project, including parent inheritance, properties, profiles, and required plugin configurations. With `-N`, Maven does not collect submodules to run a normal recursive reactor build.

**What `-N` does not guarantee:**

1. Does not disable plugin goals bound to the starting project's lifecycle.
2. Does not disable dependency/plugin resolution from local or remote repositories.
3. Does not ignore the starting project's parent inheritance.
4. Does not skip unit tests of the starting project itself if it has tests and the goal runs.
5. Does not restrict plugin side effects to a single directory; custom plugins can still write files or call external services.
6. Does not automatically select a child module; to choose another starting POM use `-f`, or use reactor project selection like `-pl`.

**In short:** `-N` controls **module recursion**, not build policies for plugins, tests, dependencies, or security.

## 3. Aggregator, Parent, and Reactor Differ

Suppose the project is:

~~~text
reactor-n-lab/
├── pom.xml                  root, packaging=pom
├── core/
│   └── pom.xml              packaging=jar
└── app/
    └── pom.xml              packaging=jar
~~~

Root is an **aggregator** if it declares:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>core</module>
    <module>app</module>
</modules>
~~~

`<modules>` holds directory paths that Maven collects, **not dependency declarations**.

Root can also be a **parent** if child POMs declare:

~~~xml
<parent>
    <groupId>dev.example</groupId>
    <artifactId>reactor-n-lab</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

The parent manages properties, `dependencyManagement`, `pluginManagement`, and inherited configuration. This relationship **does not vanish** when running child-only with `-N`.

The **Reactor** is the project list in a multi-module invocation, with build order computed by Maven based on declared relationships. If `app` depends on `core`, the reactor must build `core` before `app`.

The same POM can serve as both parent and aggregator, yet **reading a parent to inherit** differs from **building the parent as a reactor project**.

## 4. Visualizing Command Scope

From the root directory:

~~~text
mvn verify
  |
  +-- reactor-n-lab (root POM)
  +-- core          (JAR module)
  +-- app           (JAR module)

mvn -N verify
  |
  +-- reactor-n-lab (root POM)
~~~

If root acts as a `pom`-packaged aggregator, `mvn -N verify` does not compile `core`/`app` code. Even so, a plugin execution bound on root can still run and print logs.

### Easily Confused Commands

| Command | Controls |
| --- | --- |
| `mvn -N verify` | Blocks recursion into submodules from the starting POM |
| `mvn -q verify` | Reduces logging; **does not block modules** |
| `mvn -ntp verify` | Suppresses transfer progress; **does not block modules** |
| `mvn verify -DskipTests` | Skips test execution per supporting plugins; **still builds modules** |
| `mvn -pl :app verify` | Selects module via reactor selector |
| `mvn -pl :app -am verify` | Selects `app` and its reactor prerequisites |
| `mvn -N -f core/pom.xml verify` | Selects `core` as starting POM and does not recurse from `core` |

## 5. Java 17 Practice Lab with Two Modules

To clearly observe what gets built, let us create a project with:

- Root `pom.xml` with `pom` packaging, managing two modules.
- Module `core` containing class `Greeting` and one JUnit test.
- Module `app` depending on `core`, containing `App.main` and one JUnit test.
- Maven AntRun Plugin running in the `validate` phase and printing the executing `project.artifactId`.

The project needs no Spring Boot, database, or network runtime. The first build still requires Maven to resolve plugins and JUnit from valid Maven repositories.

Structure:

~~~text
reactor-n-lab/
├── pom.xml
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/example/core/Greeting.java
│       └── test/java/dev/example/core/GreetingTest.java
└── app/
    ├── pom.xml
    └── src/
        ├── main/java/dev/example/app/App.java
        └── test/java/dev/example/app/AppTest.java
~~~

### 5.1. Complete Root `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>reactor-n-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>app</module>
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
                    <version>3.2.5</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>print-project</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo message="ACTIVE_PROJECT=${project.artifactId}"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Explanation:**

1. Root declares `core` and `app` under `<modules>` via two separate `<module>` elements.
2. Root `pom` packaging does not create an application JAR when running root-only.
3. Plugin versions are pinned in `pluginManagement`. Maven lifecycle bindings of `jar`-packaged children use the needed plugins per effective model.
4. AntRun Plugin sits in `<build><plugins>` and binds goal `run` to `validate`. Because executions are inherited by default, a full reactor build prints markers in root, `core`, and `app`.
5. `${project.artifactId}` changes with the current Maven project. Markers serve as proof of which projects Maven actually processed.
6. Nothing in AntRun compiles or tests Java; it only prints information.

### 5.2. Module `core`: `core/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>reactor-n-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>core</artifactId>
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

Parent provides `groupId`, `version`, and Java release configuration. Module `core` uses JUnit in `test` scope.

### 5.3. `core/src/main/java/dev/example/core/Greeting.java`

~~~java
package dev.example.core;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String value) {
        return "Hello, " + value;
    }
}
~~~

### 5.4. `core/src/test/java/dev/example/core/GreetingTest.java`

~~~java
package dev.example.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void formatsMessage() {
        assertEquals("Hello, Core", Greeting.message("Core"));
    }
}
~~~

### 5.5. Module `app`: `app/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>reactor-n-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>dev.example</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

**Note:** `<modules>` only lists directories. For Java code in `app` to import `core`'s classes, the **dependency declaration** above is required.

### 5.6. `app/src/main/java/dev/example/app/App.java`

~~~java
package dev.example.app;

import dev.example.core.Greeting;

public final class App {
    private App() {
    }

    public static String message() {
        return Greeting.message("Maven Reactor");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 5.7. `app/src/test/java/dev/example/app/AppTest.java`

~~~java
package dev.example.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void usesCore() {
        assertEquals("Hello, Maven Reactor", App.message());
    }
}
~~~

**Exact Java output:** with a runtime classpath containing both `app` and `core`, `App.main` prints one line:

~~~text
Hello, Maven Reactor
~~~

## 6. First Run: Full Reactor

Standing at root `reactor-n-lab`:

~~~bash
mvn -version
mvn -B -ntp clean verify
~~~

With the `app → core` dependency, the logical reactor build order is:

~~~text
reactor-n-lab   pom
core            jar
app             jar
~~~

AntRun markers will appear in the log for each project, not necessarily adjacent:

~~~text
[echo] ACTIVE_PROJECT=reactor-n-lab
[echo] ACTIVE_PROJECT=core
[echo] ACTIVE_PROJECT=app
~~~

These are **excerpts of expected lines**, not the full Maven log.

Expected results:

- `core` compiles and runs `GreetingTest`.
- `app` compiles using the `core` dependency in the reactor and runs `AppTest`.
- `jar` modules produce `core/target/core-1.0.0.jar` and `app/target/app-1.0.0.jar`.
- Root POM is processed through the lifecycle.
- Maven reports `BUILD SUCCESS` if all steps pass.

### Running the Application After a Full Build

On Linux/macOS:

~~~bash
java -cp "app/target/classes:core/target/classes" dev.example.app.App
~~~

On Windows PowerShell:

~~~powershell
java -cp "app\target\classes;core\target\classes" dev.example.app.App
~~~

Stdout:

~~~text
Hello, Maven Reactor
~~~

The classpath separator is `:` on Unix-like systems and `;` on Windows. Never run `java -jar app/target/app-1.0.0.jar` as if it were a fat/executable JAR: the demo POM has no `Main-Class` and the app JAR does not bundle the core dependency.

## 7. Second Run: Root-Only `-N`

From root:

~~~bash
mvn -B -ntp -N clean verify
~~~

This command builds only the root project, so the expected AntRun marker is:

~~~text
[echo] ACTIVE_PROJECT=reactor-n-lab
~~~

There are no AntRun markers from `core`/`app` in **this invocation**. Maven does not run JUnit tests of child modules because you requested blocking recursion.

Root has `packaging=pom`, so `BUILD SUCCESS` here only proves the **root lifecycle/goals completed**. It **does not prove**:

- `core` compiled.
- `app` compiled.
- Both JUnit tests ran.
- Both child JARs were freshly created.
- Reactor dependency `app → core` was verified.

In particular, if you ran a full build earlier, files under `core/target` and `app/target` may still exist. `-N clean` at root does not guarantee deleting child module outputs, because they were not built/cleaned in this reactor.

## 8. Validating Only the Root POM

~~~bash
mvn -B -ntp -N validate
~~~

This is a common pattern for fast root-only checks. In the demo, AntRun at `validate` still executes:

~~~text
[echo] ACTIVE_PROJECT=reactor-n-lab
~~~

If root also configures the Enforcer Plugin, parent config validation, or goals bound to `validate`, those goals still run. **`-N` does not disable root plugin executions.**

**Limitation:** a broken child POM or uncompilable child Java module will go undetected by a root-only validate run. Thus this job should never be named "validate all modules."

## 9. Installing Only the Parent POM with `-N`

~~~bash
mvn -B -ntp -N install
~~~

With root `pom` packaging, Maven proceeds to the `install` phase of the **root project**. The artifact has coordinates:

~~~text
dev.example:reactor-n-lab:pom:1.0.0
~~~

A default local repository path typically looks like:

~~~text
~/.m2/repository/dev/example/reactor-n-lab/1.0.0/
~~~

with file `reactor-n-lab-1.0.0.pom`. On Windows, custom repositories, or CI runners, the exact path may differ.

**This command does not build or install `core.jar` and `app.jar`.** Installing the parent POM alone is useful when another project needs to resolve parent inheritance, yet does not replace building/installing module artifacts.

To install the entire reactor:

~~~bash
mvn -B -ntp clean install
~~~

When this command succeeds, `core` and `app` artifacts are also installed per reactor project selection.

## 10. `-f` Selects Another Starting POM

To build/test module `core` from root:

~~~bash
mvn -B -ntp -N -f core/pom.xml test
~~~

The starting POM is now **`core`**. Maven still reads the parent via `relativePath` to inherit configuration; however, the test lifecycle runs only on `core`, not on the parent as a separate reactor project.

AntRun marker line:

~~~text
[echo] ACTIVE_PROJECT=core
~~~

Test result:

- `GreetingTest` runs.
- `app` module is not built.
- `core` still inherits compiler release 17 and Surefire version from parent.

Similarly:

~~~bash
mvn -B -ntp -N -f app/pom.xml test
~~~

selects **`app`**. However, `app` requires `dev.example:core:jar:1.0.0`, so Maven must resolve `core` from local/remote repositories since `core` is absent from this reactor build.

If `core` is not yet installed, you may encounter:

~~~text
Could not find artifact dev.example:core:jar:1.0.0
~~~

This is a predictable dependency resolution error, not a `-N` bug.

### Stale Dependencies Are a Risk

After a full install:

~~~bash
mvn -B -ntp clean install
~~~

an app-only `-N -f app/pom.xml test` can PASS thanks to `core` sitting in the local repository. Yet that `core` JAR may be **older than the current `core` source code**. Therefore, to verify against the same repository revision, run `-pl :app -am` from root.

## 11. `-pl` Selects a Child Module in the Reactor

`-pl`/`--projects` selects projects instead of building the full reactor:

~~~bash
mvn -B -ntp -pl :core test
mvn -B -ntp -pl :app test
~~~

`:core` is an `artifactId` selector. The form:

~~~bash
mvn -B -ntp -pl core test
~~~

normally selects a module by **relative path** `core`. The two forms can behave differently if directory name and `artifactId` do not match.

**How it differs from `-N`:** `-pl` is a filter over reactor projects. `-N` stops recursion from the starting POM. To target a child within a multi-module repo, `-pl` is the proper tool rather than relying solely on `-N` at root.

## 12. `-am` Follows Dependencies

To build `app` **and the `core` that `app` needs**:

~~~bash
mvn -B -ntp -pl :app -am clean verify
~~~

Meaning:

- `-pl :app` selects `app`.
- `-am` adds projects required by `app` in the reactor, including `core` when an actual dependency is declared.
- Maven orders, compiles, and tests `core` and then `app`.
- No need to manually install `core` into the local repository beforehand.

This is usually better than `-N -f app/pom.xml test` when you are editing code across both modules and need to verify the same source revision.

The root parent POM may also appear in the selected reactor depending on Maven version/model relationships; read the real log to confirm the exact project set.

## 13. `-amd` Follows Dependents

If you edit `core` and want to check modules using `core`:

~~~bash
mvn -B -ntp -pl :core -amd clean verify
~~~

`-amd`/`--also-make-dependents` adds modules that **depend on** the selected module. In the lab, `app` depends on `core`, so `app` is also built/tested.

Remember the directions:

| Flag | Added Projects |
| --- | --- |
| `-am` | Dependencies/prerequisites that the selected project needs |
| `-amd` | Dependents/consumers that use the selected project |

Do not confuse the two flags. A library with hundreds of consumers can cause `-amd` to select a larger set than expected.

## 14. Maven 3 and Maven 4: Be Careful Combining `-N` with `-pl`

In the Maven 3 reactor guide, `--non-recursive` is described as **not using a reactor build even when the current POM declares modules**. Thus in Maven 3.9.x, clear invocations are:

- Root-only: `mvn -N validate`.
- Child-only: `mvn -pl :core test` or `mvn -N -f core/pom.xml test`.
- App with dependencies: `mvn -pl :app -am verify`.
- Core and dependents: `mvn -pl :core -amd verify`.

**Maven 4 has a different nuance:** the official guide *Working with Multiple Subprojects in Maven 4* describes combining `-N` with `-pl` to prevent a selected aggregator from automatically pulling its descendants into the build set.

Therefore you should not claim "`-N` and `-pl` can never be combined"; yet you should **also not port `-N -pl ...` combinations from Maven 4 to Maven 3 without testing**.

Always verify:

~~~bash
mvn -version
~~~

and read Reactor Build Order/Summary for the exact Maven version. If a project uses the Maven Wrapper, use the version pinned by the wrapper to avoid local/CI drift.

## 15. Command Selection Table for the Lab

| Command from Root | Root | Core | App |
| --- | :---: | :---: | :---: |
| `mvn validate` | Yes | Yes | Yes |
| `mvn -N validate` | Yes | No | No |
| `mvn clean verify` | Yes | Yes | Yes |
| `mvn -N clean verify` | Yes | No | No |
| `mvn -N install` | Yes | No | No |
| `mvn -N -f core/pom.xml test` | Read as parent only | Yes | No |
| `mvn -N -f app/pom.xml test` | Read as parent only | No | Yes |
| `mvn -pl :app -am verify` | Per reactor parent selection | Yes | Yes |
| `mvn -pl :core -amd verify` | Per reactor parent selection | Yes | Yes |

The table describes primary intent and behavior in Maven 3.9.x. Specifically for `-pl/-am/-amd`, Maven may also select the parent POM via reactor relationships; do not hardcode project counts instead of inspecting logs.

With `-f child/pom.xml`, the root parent is **read for inheritance**, which is not executing the root reactor project's lifecycle.

## 16. `-N` Differs from `skipTests`

These two commands **are not equivalent**:

~~~bash
mvn -B -ntp -N verify
mvn -B -ntp verify -DskipTests
~~~

At the lab root:

- The first builds only the root POM, **without compiling/packaging child modules**.
- The second still collects/builds multiple modules via the reactor; Surefire normally skips **test execution**, while compilation/packaging still happen per config.

`-Dmaven.test.skip=true` can skip test compilation as well in supporting plugins, yet is likewise not a reactor selector.

When tests must be skipped in an exceptional situation, choose the proper test flag and document the risk; **never use `-N` to pretend all modules were built**.

## 17. Dependency Resolution Is Not Disabled by `-N`

App's POM has:

~~~xml
<dependency>
    <groupId>dev.example</groupId>
    <artifactId>core</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

When running app-only:

~~~bash
mvn -B -ntp -N -f app/pom.xml test
~~~

Maven still must locate the `core` JAR for the compile/test classpath. Without `core` in the reactor for this build, the artifact must come from a local or remote repository.

Consequences:

- `-N` does not remove dependency declarations.
- `-N` does not mean an offline build.
- `-N` does not guarantee tests use the latest `core` source.
- `-N` can save time when dependency artifacts already exist, at the cost of reduced verification of repository source.

In a CI quality gate for a PR touching both `app` and `core`, use reactor `-am` to ensure dependencies are built from the exact source revision.

## 18. `-N clean` and Stale Outputs

Two commands:

~~~bash
mvn -B -ntp clean
mvn -B -ntp -N clean
~~~

differ in module collection:

- Full reactor `clean` runs the Clean Plugin on root and selected modules.
- Root-only `-N clean` requests cleaning only the starting project.

If `core`/`app` targets remain from an earlier run, root-only clean **does not guarantee** deleting them. Therefore:

- Do not see `core/target/core-1.0.0.jar` and assume the root-only run just built `core`.
- Do not treat child test reports from an older run as evidence of the current build.
- When investigating cache/stale outputs, run a full reactor `mvn clean verify`.

Custom plugins/scripts in root might delete other paths, yet that is a **custom side effect**, not default `-N` behavior.

## 19. `-N` and Maven Inspection Goals

A useful root-only command:

~~~bash
mvn -B -ntp -N help:effective-pom -Doutput=effective-root.xml
~~~

This inspects the effective POM of the **starting root project**. It does not mean you verified the effective POMs of `core`/`app`. Children can declare their own dependencies/profiles.

Similarly:

~~~bash
mvn -B -ntp -N dependency:tree
~~~

on a `pom`-packaged root may print very little if root has no dependencies. Do not treat its output as an aggregated dependency graph of the entire repository.

To inspect `app`'s dependency tree:

~~~bash
mvn -B -ntp -N -f app/pom.xml dependency:tree
~~~

These goals may still resolve plugin artifacts and dependencies as needed; `-N` does not make them run "without repositories."

**Note:** for a plugin goal with aggregator logic or multi-POM/file operations, read the goal's documentation before assuming `-N` strictly bounds all side effects.

## 20. Plugin Inheritance Remains Active

In the lab root, AntRun Plugin is declared in `<build><plugins>` with an execution at `validate`. Child modules inherit the execution per Maven plugin inheritance rules.

Running:

~~~bash
mvn -B -ntp -N -f core/pom.xml validate
~~~

prints marker:

~~~text
[echo] ACTIVE_PROJECT=core
~~~

This **does not prove the root project ran its lifecycle**. It proves the child executed the inherited goal, and Maven property `project.artifactId` resolved to the child's value.

If a goal should run only at root, design inheritance/plugin execution properly (for example `<inherited>false</inherited>` where appropriate) rather than passing `-N` in every job to hide accidental goal inheritance.

## 21. With Nested Aggregators

A repository may have multiple layers:

~~~text
platform/
├── pom.xml
├── api/
│   ├── pom.xml
│   ├── model/pom.xml
│   └── client/pom.xml
└── services/
    ├── pom.xml
    ├── service-a/pom.xml
    └── service-b/pom.xml
~~~

Root `platform` lists `api`/`services`; each sub-aggregator lists its own modules.

From `platform` root:

~~~bash
mvn -N validate
~~~

processes only the starting `platform` POM in Maven 3, without recursing into children/grandchildren.

To process only the `api` aggregator:

~~~bash
mvn -N -f api/pom.xml validate
~~~

the starting POM is now `api`, and Maven does not descend into `model`/`client` child modules.

To run the full reactor:

~~~bash
mvn validate
~~~

without `-N`.

## 22. Profiles Containing Modules

A profile can conditionally control collected modules:

~~~xml
<profiles>
    <profile>
        <id>with-integration-tests</id>
        <modules>
            <module>integration-tests</module>
        </modules>
    </profile>
</profiles>
~~~

This is a **separate illustrative POM snippet**, not part of the runnable lab since the lab has no `integration-tests` directory.

When running:

~~~bash
mvn -Pwith-integration-tests verify
~~~

the profile can contribute the extra module to the reactor. However:

~~~bash
mvn -N -Pwith-integration-tests verify
~~~

still requests no recursion into child modules from the starting POM. The profile **can still modify properties/plugins** of the starting project, so `-N` does not disable all profiles.

## 23. `-N` with `-T` and Parallel Builds

~~~bash
mvn -T 4 verify
~~~

lets Maven use multiple threads across eligible modules in the reactor, subject to dependency constraints and thread safety.

~~~bash
mvn -N -T 4 verify
~~~

with only a single starting project creates no child modules to run in parallel. `-T` does not override the non-recursive behavior of `-N`.

However, a plugin inside the starting project may spawn its own threads/processes, so `-N` is **not a command limiting all concurrent activity**.

## 24. Be Careful with `install`/`deploy` in CI

Compare:

~~~bash
mvn -B -ntp -N install
mvn -B -ntp install
~~~

The first on a `pom`-packaged root installs only the root POM. The second builds/installs collected modules.

Similarly:

~~~bash
mvn -B -ntp -N deploy
mvn -B -ntp deploy
~~~

If the goal is publishing **all module artifacts**, `-N deploy` at root has the wrong scope: it will not deploy child JARs. If the goal is publishing only the parent POM, `-N` can be helpful yet still requires valid `distributionManagement`, credentials, and release version.

**Never test-deploy to production just to see which command selects which modules.** Use `validate`/`verify` and logs to confirm the project set first, then release in an authorized environment.

## 25. Common Errors and Resolutions

| Symptom | Cause | Fix |
| --- | --- | --- |
| `-N verify` is green yet no test reports exist | Child modules did not run | Full reactor verify or `-pl ... -am` |
| `-N install` produces no `core.jar` | Only parent POM installed | Run full install if child artifacts are needed |
| `-N` does not build the module you expected | Flag does not select children | Use `-f` or `-pl` |
| App-only fails missing `core` | `core` not installed, absent from reactor | Use `-pl :app -am` |
| App-only PASSES yet uses old `core` | Maven local repo held stale JAR | Build in same reactor/source |
| `-N clean` leaves child `target` intact | Clean runs only on starting project | Use full reactor clean |
| `-N validate` still prints AntRun log | Root execution remains active | Expected behavior; inspect effective POM |
| Child-only still inherits parent config | Inheritance is not disabled by `-N` | Check parent/`relativePath` |
| `-N dependency:tree` omits app deps | Goal runs on root project | Target app POM |
| `-N -pl` yields unexpected result | Maven version/project selection differs | Check Maven 3/4 docs and reactor log |
| Deploy missing module artifacts | Accidentally ran root-only deploy | Drop `-N` when full reactor is needed |
| Plugin modifies files outside root | Goal-specific side effects | Check plugin docs and write permissions |
| Root-only succeeds while child has compile errors | Children weren't compiled/tested | Full verify or target children |
| Logs too terse to see scope | Used `-q` or CI hid output | Remove quiet flag; read Reactor Summary |
| Child target remains after root clean | Stale build output | Clean required modules |

## 26. Command Selection Scenarios

**Scenario A — Validate only the parent POM:** choose `mvn -N validate`. Results do not substitute for child verification.

**Scenario B — Install the parent POM so another project can inherit it:** choose `mvn -N install` if parent uses `pom` packaging and module artifacts are not needed.

**Scenario C — Edit `app`, needing `core` from the same repo:** choose `mvn -pl :app -am verify`.

**Scenario D — Edit `core` API, needing to verify consumers:** choose `mvn -pl :core -amd verify`.

**Scenario E — Build only `core` via CLI:** choose `mvn -f core/pom.xml test`, optionally adding `-N` if `core` itself has submodules you want to skip recursing into.

**Scenario F — CI quality gate for the full repository:** choose `mvn clean verify` without `-N`.

**Scenario G — Inspect root's effective POM:** choose `mvn -N help:effective-pom -Doutput=effective-root.xml`.

**Scenario H — Publish all child artifacts:** do not use `-N deploy` at root; verify the reactor first, then publish in a controlled step.

## 27. Checklist Before Putting `-N` into a Build Pipeline

- [ ] I know the exact starting POM and working directory or `-f`.
- [ ] I understand whether root is parent, aggregator, or both.
- [ ] I know which modules are declared in `<modules>`.
- [ ] I truly want to skip child modules, not merely reduce log verbosity.
- [ ] I distinguish `-N` from `-pl`, `-am`, `-amd`, and `-DskipTests`.
- [ ] I know root plugin executions can still run.
- [ ] I know parent inheritance still applies when targeting a child POM.
- [ ] I understand dependency artifacts must still be resolved.
- [ ] I never treat root-only `BUILD SUCCESS` as proof that module tests PASSED.
- [ ] I never use child `target` files from an earlier build as evidence of the current build.
- [ ] I know `-N clean` does not automatically delete child outputs.
- [ ] I know `-N install` at root POM does not create child JARs.
- [ ] I know `-N deploy` publishes only the project selected by the current build.
- [ ] I checked Maven version behavior when combining `-N` with `-pl`.
- [ ] I read Reactor Build Order/Summary and module markers in logs.
- [ ] Root-only jobs and full-reactor jobs have distinct names and purposes.
- [ ] CI still enforces a gate building/testing mandatory modules.
- [ ] I check plugin-specific side effects if a goal can write files.
- [ ] I use Maven Wrapper when consistent Maven versions across CI/local are needed.
- [ ] I verify commands with `validate`/`verify` before actual deployment.

## 28. Exercises with Answers

1. **What is `-N`?**  
   **Answer:** Short form of `--non-recursive`.

2. **From root, does `mvn -N validate` build the lab's `core`/`app`?**  
   **Answer:** No.

3. **Why does `-N validate` still print `ACTIVE_PROJECT` at root?**  
   **Answer:** Root's AntRun goal is bound to `validate` and still runs.

4. **Does a successful `mvn -N verify` prove `GreetingTest` and `AppTest` ran?**  
   **Answer:** No.

5. **What does `mvn -N install` on a `pom`-packaged root do?**  
   **Answer:** Installs the parent/root POM without building/installing child JARs.

6. **Want to build the whole repo?**  
   **Answer:** `mvn clean verify` without `-N`.

7. **Want to select only `core` from the reactor?**  
   **Answer:** `mvn -pl :core test`.

8. **Want to run `core` from its own POM?**  
   **Answer:** `mvn -N -f core/pom.xml test`.

9. **Want `app` along with `core` from current source?**  
   **Answer:** `mvn -pl :app -am verify`.

10. **Want `core` along with its dependents?**  
    **Answer:** `mvn -pl :core -amd verify`.

11. **Does `-N` disable dependency resolution?**  
    **Answer:** No.

12. **Does `-N` disable parent inheritance?**  
    **Answer:** No.

13. **Is `-N` the same as `-DskipTests`?**  
    **Answer:** No; one controls the project set, while the other controls test execution per plugin.

14. **Why can an app-only build fail when `core` is not installed?**  
    **Answer:** `core` is not built by the reactor, so the dependency must resolve from repositories.

15. **Why can an app-only build PASS against an old `core`?**  
    **Answer:** Maven fetches the artifact from the local repository rather than building `core` source.

16. **Does `-N clean` clean child targets?**  
    **Answer:** Not by default.

17. **What is `-f` used for?**  
    **Answer:** Selecting the starting POM.

18. **How does `-pl :app` differ from `-pl app`?**  
    **Answer:** The form with a colon selects by `artifactId`; the other form selects by relative path.

19. **In which direction does `-am` add modules?**  
    **Answer:** Dependencies needed by the selected project.

20. **In which direction does `-amd` add modules?**  
    **Answer:** Dependents that depend on the selected project.

21. **What nuance does Maven 4 have with `-N` and `-pl`?**  
    **Answer:** Documented cases allow combining them to prevent a selected aggregator from automatically pulling in descendants.

22. **Does `-N` force every plugin to read only root files?**  
    **Answer:** No; goal-specific side effects can still occur.

23. **Why is the parent read yet not necessarily built when targeting `core`?**  
    **Answer:** Reading for model inheritance differs from running the lifecycle of the parent reactor project.

24. **What should you check to confirm which exact projects were built?**  
    **Answer:** Maven version, starting POM, Reactor Build Order/Summary, and plugin markers.

25. **When should you not use `-N`?**  
    **Answer:** When needing to compile/test/package/deploy all modules or build reactor dependencies together.

## 29. References

- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor, `-N`, `-pl`, `-am`, `-amd`, and module order.
- [Apache Maven — Working with Multiple Subprojects in Maven 4](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html): Maven 4 project collection and combining `-N` with `-pl`.
- [Apache Maven — Maven CLI Options Reference](https://maven.apache.org/ref/3.9.9/maven-embedder/cli.html): short/long command-line flags for Maven 3.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): parent/aggregation/inheritance.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): modules, parent, packaging, `pluginManagement`.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): lifecycle phases and packaging.
- [Apache Maven — Maven AntRun Plugin](https://maven.apache.org/plugins/maven-antrun-plugin/): AntRun execution bound to the `validate` phase.
- [Apache Maven — Maven Help Plugin](https://maven.apache.org/plugins/maven-help-plugin/): effective POM.
- [Apache Maven — Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): unit tests in the Maven lifecycle.

**Conclusion:** `-N`/`--non-recursive` tells Maven **not to recurse into child modules**. It fits root-only checks or installing the parent POM alone, yet **does not replace** a full reactor verification. To select a module and its needed dependencies, combine `-pl` with `-am`; to test modules depending on a library, use `-amd`. When assessing build quality, examine the **actual project set**, not just the `BUILD SUCCESS` line.
