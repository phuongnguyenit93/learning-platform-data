# Pinning Maven Plugin Versions to Control Build Changes

## 1. Why Must Plugin Versions Be Pinned?

In Maven, **plugins** are the components that execute build tasks: cleaning old outputs, copying resources, compiling Java, running tests, packaging JARs, generating reports, installing artifacts into a local repository, or deploying to a remote repository. Each plugin has **goals**; Maven invokes goals via the command line directly or through **lifecycle phases**.

For example:

```bash
mvn clean verify
```

A `jar`-type Java build typically involves multiple plugins: Maven Clean Plugin, Resources Plugin, Compiler Plugin, Surefire Plugin, JAR Plugin, and so on. If a team does not lock plugin versions, the same POM can end up using different plugin versions when the Maven runtime, metadata, or resolution configuration changes. This can introduce changes to:

- A plugin's defaults: how unit tests are discovered, compiler flags, resource handling, manifest contents, or reports.
- JDK/Maven compatibility: a newer plugin version may require a different minimum runtime.
- Failure behavior: a newer plugin release may enforce stricter checks, drop a deprecated option, or alter error reporting.
- Output artifacts: the same source code can produce different JARs or reports across machines or CI.
- Operational safety: plugins can read files, execute commands, download artifacts, or deploy releases; versions should not change outside a review process.

**Plugin version pinning** means the project selects **specific, verifiable versions** of the plugins used by the build, records those choices in the POM/parent POM, and upgrades only through deliberate changes.

According to official Apache Maven guidance, plugins should have `groupId`, `artifactId`, and `version`; Maven recommends managing build plugin versions in `<build><pluginManagement>`, typically placed in the parent POM.

Pinning **does not by itself guarantee byte-for-byte identical builds**: you also need to control Maven/JDK versions, plugin configurations, dependencies, profiles, encoding, build timestamps, environment, repository sources, and plugin determinism. However, it eliminates an important variable that the project can fully control.

## 2. Three Easily Confused Components: Maven, Plugins, and Dependencies

| Component | Example | Function | How to control |
| --- | --- | --- | --- |
| Maven runtime | Maven 3.9.x | Reads POMs, builds project model, orchestrates lifecycle/Reactor, runs plugins | Use Maven Wrapper or require an approved Maven version |
| Build plugin | `maven-compiler-plugin:3.13.0` | Runs `compile`/`testCompile` goals and related tasks | Pin `<version>` in `<build><plugins>` or `<pluginManagement>` |
| Project dependency | `junit-jupiter:5.10.2` | Provides libraries for compile/runtime/test classpaths | Pin in `<dependencies>`/`<dependencyManagement>` |
| Plugin dependency | Artifact inside `<plugin><dependencies>` | Provides libraries for the plugin itself in the plugin realm | Inspect plugin configuration and related dependency versions |
| Reporting plugin | `maven-javadoc-plugin` when used for site reports | Generates project reports | Pin version in `<reporting><plugins>`; manage separately if invoked as a build plugin |

**Do not confuse the two types of versions:**

- `<dependencies><dependency><version>...` determines the **project's library version**; it does not pin the Maven Compiler Plugin version.
- `<build><plugins><plugin><version>...` or `<build><pluginManagement>` determines the **build plugin version**; it does not automatically upgrade JUnit/Jackson/Commons Lang on the application classpath.

Similarly, Maven Wrapper only locks **the Maven distribution** when invoked via the Wrapper script; it **does not substitute** for pinning the versions of plugins executed by that Maven installation.

## 3. Plugin Goals Differ from Lifecycle Phases

Maven provides phases such as `validate`, `compile`, `test`, `package`, and `verify`. When a user invokes a phase, Maven runs the goals **bound** to the phases in the project's lifecycle, including default bindings for the `packaging` and executions added by the POM.

```text
mvn verify              → runs lifecycle up to the verify phase
mvn compiler:compile    → invokes the compile goal via the compiler plugin prefix
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile
                        → invokes the exact compile goal with plugin version 3.13.0
```

These three commands are **not equivalent**:

- `verify` runs a sequence of phases and corresponding goals; this may include resources, compile, test, package, and more.
- `compiler:compile` directly invokes one goal; it does not automatically ensure all necessary preceding phases ran.
- Full coordinates state the version for **that specific plugin invocation**. Other plugins in the build still must be managed separately.

For example, when a module has `packaging=jar`, the Compiler Plugin and Surefire Plugin goals are already bound to default phases by Maven's lifecycle. If the parent POM manages the Compiler Plugin version, Maven can apply that version to the lifecycle-bound compile goal without the child adding a new execution.

**`pluginManagement` does not automatically activate arbitrary goals.** Managing a plugin's version is one thing; telling Maven which phase to run that goal in is another.

## 4. Pinning Plugins in the POM: Two Places Used Properly

### 4.1. `<build><plugins>` — Declaring Plugins Used by the Project

Example of a project directly declaring Maven Compiler Plugin:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a **POM snippet**, which must sit inside a valid `<project>`. The plugin has coordinates `org.apache.maven.plugins:maven-compiler-plugin:3.13.0`. The module uses that version when Maven executes the plugin in applicable contexts.

The advantage of `<build><plugins>` is visibility into which plugins and executions the project configures. The drawback is that across many modules, copy-pasting versions per module easily leads to version drift during upgrades.

### 4.2. `<build><pluginManagement>` — Centralized Version and Configuration Management

Example parent POM:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

For a module declaring `<parent>` pointing to this parent, versions/configurations are **managed** for the corresponding plugins per Maven rules. If the module needs to add Surefire configuration:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The module **does not need to repeat `<version>3.2.5</version>`** if the version is already managed in the parent. Maven merges the declaration with managed version/configuration in the effective model.

Points to remember:

- An entry in `pluginManagement` is **a policy for the plugin when used**; it does not automatically bind arbitrary goals to the build.
- For plugins **already invoked by the default lifecycle**, version management can take effect without the module needing to re-declare the plugin in `<plugins>` just to run default goals.
- For plugins **without default bindings**, a project wanting to run a goal in a specific phase must declare `<build><plugins>` and `<executions>`, or invoke it directly on the CLI.
- A parent POM only provides this policy to projects that **actually inherit** from the parent via `<parent>`. The root listing a module in `<modules>` does not create an inheritance relationship.

### 4.3. Do Not Put Plugin Versions into `dependencyManagement`

The following is **not** a way to manage build plugins:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`dependencyManagement` manages **project dependencies**, not the plugin version Maven chooses when running compilation. Putting plugin GAV coordinates here does not achieve build plugin pinning and risks confusion about the project classpath.

## 5. Which Plugins Need Pinning in a Typical Java Build?

For a `jar` project, audit both plugins **explicitly listed in `<build><plugins>`** and plugins **invoked by the default lifecycle**. Example review checklist:

| Plugin | Typical goal/phase | Why version changes can matter |
| --- | --- | --- |
| Maven Clean Plugin | `clean:clean` when running `mvn clean` | Output deletion behavior and file-handling options |
| Maven Resources Plugin | `resources:resources` at `process-resources`; `testResources` | Encoding, filtering, resource copying |
| Maven Compiler Plugin | `compiler:compile`, `compiler:testCompile` | Java release, compiler options, incremental compilation |
| Maven Surefire Plugin | `surefire:test` at `test` | Test discovery/execution, JUnit Platform, forking, and reports |
| Maven JAR Plugin | `jar:jar` at `package` for `jar` | Manifest, metadata, and JAR structure |
| Maven Install Plugin | `install:install` at `install` | Installing artifacts into the local repository |
| Maven Deploy Plugin | `deploy:deploy` at `deploy` | Publishing artifacts to a remote repository |
| Maven Failsafe Plugin | `integration-test`/`verify` when configured | Integration test discovery/execution and result verification |
| Maven Dependency Plugin | `dependency:tree`, `copy-dependencies`... | Graph analysis and artifact manipulation |
| Maven Shade Plugin / Assembly Plugin | Packaging goals when declared by project | Fat JARs, relocation, file layout |
| Maven Enforcer Plugin | `enforce` per POM execution | Policies checking dependencies/plugins/JDK |
| Reporting plugins | Site/report generation goals | Report format and content |

This is an **as-needed checklist**, meaning not every project must configure all of these plugins. For example, if a project never invokes `deploy`, pinning Maven Deploy Plugin is not essential to a `verify` demo; however, **before introducing `deploy` into CI**, pin and verify that plugin version.

The versions in the examples below are **milestones chosen for illustration**, not claims of being the latest releases. When upgrading in practice, evaluate JDK/Maven compatibility, security advisories, and project needs.

## 6. Complete Java 17 + JUnit 5 Example: Parent POM Managing Plugin Versions

We build a two-level Maven repository: a root parent/aggregator and an `app` module. The project **pins the plugins used in `clean verify`**, uses JDK 17 and JUnit Jupiter 5.10.2, and verifies with Maven/Java commands.

Prerequisites: JDK 17+ installed; compatible Maven; permission to download plugins/JUnit from a valid repository. You may substitute the matching Maven Wrapper for `mvn` if the project already has a verified Wrapper.

### 6.1. Directory Tree

```text
pinned-plugin-demo/
├── pom.xml
└── app/
    ├── pom.xml
    └── src/
        ├── main/java/edu/demo/app/PinnedApp.java
        └── test/java/edu/demo/app/PinnedAppTest.java
```

### 6.2. Root `pom.xml` — Centralized Plugin Version Management

File `pinned-plugin-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>edu.demo</groupId>
    <artifactId>pinned-plugin-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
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
                    <version>3.2.5</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-dependency-plugin</artifactId>
                    <version>3.6.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Purpose of this POM:

- `<modules>` tells the Maven Reactor to collect the `app` module when running from root.
- `<dependencyManagement>` manages the JUnit version, **separate** from the plugin management area.
- `<pluginManagement>` pins lifecycle plugins for the `clean verify` build, and pins Dependency Plugin for analysis use.
- `maven.compiler.release=17` sets the language/bytecode target for the compiler plugin; it does not install JDK 17 itself.

Because root has `packaging=pom`, it does not compile Java classes into an application JAR itself. The `app` module uses the parent POM to inherit version policies and is built by Maven as a regular JAR.

### 6.3. `app/pom.xml` — Module Inheriting Versions While Activating Only Needed Plugins

File `pinned-plugin-demo/app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>edu.demo</groupId>
        <artifactId>pinned-plugin-demo</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

`app` declares the JUnit test dependency **without repeating version 5.10.2**, because the version comes from the parent's `dependencyManagement`. `maven-surefire-plugin` configures `failIfNoTests=true` and likewise **does not repeat the version** because the parent's `pluginManagement` pins `3.2.5`.

Other plugins such as Resources, Compiler, and JAR Plugin are invoked by the `jar` project's lifecycle under standard default bindings. The parent manages their versions to avoid leaving versions to Maven/Super POM or metadata implicitly.

**Important:** do not infer that declaring Dependency Plugin in `pluginManagement` automatically runs `dependency:tree` on every build. It is used only when the goal is invoked or bound via an execution in `plugins` at the right phase.

### 6.4. Production Java 17 Code

File `pinned-plugin-demo/app/src/main/java/edu/demo/app/PinnedApp.java`:

```java
package edu.demo.app;

public final class PinnedApp {
    private PinnedApp() {
    }

    public static String message(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name is blank");
        }
        return "Build pinned: " + name.strip();
    }

    public static void main(String[] args) {
        System.out.println(message("Maven"));
    }
}
```

`String.isBlank()` and `String.strip()` exist in Java 11 and later, so the code is valid on Java 17. The program uses no external runtime libraries, letting us test Maven compilation and packaging without adding classpath JARs to `java` when running.

### 6.5. JUnit Jupiter Test

File `pinned-plugin-demo/app/src/test/java/edu/demo/app/PinnedAppTest.java`:

```java
package edu.demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PinnedAppTest {

    @Test
    void formatsMessage() {
        assertEquals("Build pinned: Maven", PinnedApp.message(" Maven "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                     () -> PinnedApp.message("   "));
    }
}
```

This file uses JUnit Jupiter 5.10.2 (via `dependencyManagement`) and Surefire Plugin 3.2.5 (via `pluginManagement`). If you remove the JUnit dependency while keeping JUnit only in management, tests will lack JUnit on the test classpath and fail to compile.

### 6.6. Build the Full Reactor and Verify Results

In `pinned-plugin-demo/`:

```bash
mvn -version
mvn -B clean verify
```

With compatible Maven/JDK/repository:

1. The managed Maven Clean Plugin removes outputs in `target` for this build run.
2. Resources Plugin handles resources per lifecycle; when a module has no dedicated resources, it may report nothing to copy.
3. Compiler Plugin compiles `PinnedApp.java` at Java release 17.
4. Compiler Plugin compiles `PinnedAppTest.java` in test sources.
5. Surefire Plugin runs **2 tests, 0 failures, 0 errors**, assuming no skip flags or overriding profiles.
6. JAR Plugin produces `app/target/app-1.0.0.jar` for the module.

To verify tests actually ran, check the reports:

```text
app/target/surefire-reports/
```

Do not read only `BUILD SUCCESS`: if tests were skipped, the build can be green without proving test verification. Setting `failIfNoTests=true` in `app` helps catch cases where the plugin finds no tests; it **does not** replace checking reports when skip flags or other configurations exist.

Run the program on Linux/macOS from root:

```bash
java -cp app/target/classes edu.demo.app.PinnedApp
```

With the sample code compiled as written, the **stdout of this Java command alone** is:

```text
Build pinned: Maven
```

On Windows PowerShell, you can pass the same relative classpath with:

```powershell
java -cp app\target\classes edu.demo.app.PinnedApp
```

The `app` JAR is a **plain JAR** without a `Main-Class` manifest entry configured, so it will not run directly with `java -jar app/target/app-1.0.0.jar` by default. That is independent of plugin version pinning.

## 7. Verifying Which Plugin Versions Maven Actually Selected

### 7.1. Reading Build Output

When executing `mvn -B clean verify`, Maven normally prints plugin name/version at the start of each goal. Items to observe:

```text
maven-clean-plugin:3.3.2:clean
maven-resources-plugin:3.3.1:resources
maven-compiler-plugin:3.13.0:compile
maven-compiler-plugin:3.13.0:testCompile
maven-surefire-plugin:3.2.5:test
maven-jar-plugin:3.4.2:jar
```

This is a **list of expected plugins/goals and versions**, not verbatim Maven log lines. Real output also contains execution ids, artifactIds, lifecycle ordering, project roots, and other goals. If Maven prints a different version, investigate why version management did not apply to that project.

### 7.2. Viewing the Effective POM

Maven Help Plugin has the `effective-pom` goal to inspect the configuration after combining Super POM, parents, profiles, and child POMs. You can invoke it with a specific Help Plugin version:

```bash
mvn -B -pl :app org.apache.maven.plugins:maven-help-plugin:3.4.0:effective-pom -Doutput=target/effective-pom.xml
```

With a relative goal and output path, check the file location **relative to the `app` project's basedir**. The aim is to inspect inherited `pluginManagement` entries, effective `plugins` declarations, and the plugin versions published by the model.

To read directly on the console:

```bash
mvn -B -pl :app org.apache.maven.plugins:maven-help-plugin:3.4.0:effective-pom
```

Note: **the effective POM is not an execution log of every goal**. It shows the effective configuration, while evidence of which goals **actually ran** comes from build logs and reports/tests/artifacts. When inspecting a plugin invoked directly on the CLI by full coordinates, the CLI version is a separate input that must be recorded.

### 7.3. Using Pinned Plugin Versions for Diagnostic Tools

In the example, to analyze the dependency graph consistently:

```bash
mvn -B -pl :app org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Full coordinates `org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree` pin the version for **the CLI-invoked goal**, avoiding reliance on prefix metadata to pick a version.

If you only run:

```bash
mvn dependency:tree
```

Maven must resolve prefix/plugin/version using the effective POM and appropriate resolution rules. When the parent manages Dependency Plugin, the managed version usually feeds into plugin selection when applicable; however, **using full coordinates with an explicit version is clearest in scripts needing independent verification**.

Do not plug dynamic placeholders like `LATEST` or `RELEASE` into `<version>` to "always stay newest." Use a specific reviewed release version.

## 8. Parent POM and Reactor: Central Management Independent of Module Location

A multi-module layout often looks like:

```text
workspace/
├── pom.xml              parent + aggregator (may be the same file)
├── api/pom.xml
├── service/pom.xml
└── cli/pom.xml
```

The root can be both a **parent** holding `pluginManagement` and an **aggregator** listing `modules`. Yet the two mechanisms are independent:

- `service`'s POM must declare `<parent>...` to inherit managed plugin versions from the parent.
- Root declaring `<module>service</module>` only adds the project to the Maven Reactor to build in the same run; it does not make `service` inherit configuration.
- If `cli` has a different parent, `pluginManagement` must be placed/shared via `cli`'s actual parent chain or pinned separately; sharing the same root aggregator does not imply every module uses the same compiler plugin version.

When upgrading a plugin version in the parent, every module that inherits and actually uses that plugin can be affected. Run tests across all affected modules, not just the easiest module.

A version in parent `pluginManagement` can be **overridden** by an explicit `<version>` in a child POM's `<build><plugins>`, or affected by active profiles/configurations. Therefore, check the effective POM of **each important module** before asserting the entire Reactor uses the same version.

## 9. Pinning Versions Does Not Activate Plugins: A Custom Goal Example

Suppose a project wants to run Maven Dependency Plugin to copy runtime libraries into a distribution directory. The parent only has:

```xml
<pluginManagement>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-dependency-plugin</artifactId>
            <version>3.6.1</version>
        </plugin>
    </plugins>
</pluginManagement>
```

This declaration **does not make `copy-dependencies` run on every `mvn package`**. A module wanting that goal to run in a phase must declare an execution:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-dependency-plugin</artifactId>
            <executions>
                <execution>
                    <id>copy-runtime-jars</id>
                    <phase>prepare-package</phase>
                    <goals>
                        <goal>copy-dependencies</goal>
                    </goals>
                    <configuration>
                        <includeScope>runtime</includeScope>
                        <outputDirectory>${project.build.directory}/lib</outputDirectory>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is an **additional POM snippet for a module** whose parent manages Dependency Plugin version 3.6.1. The execution is bound to `prepare-package`, so Maven runs that goal when the lifecycle passes through that phase.

In Maven Dependency Plugin, `includeScope=runtime` filters dependencies suitable for runtime, including compile/runtime scope dependencies per goal semantics. It **does not** copy test-only dependencies into this runtime directory.

Clearly distinguish three questions:

1. **Which plugin version?** Parent manages `3.6.1`.
2. **Which goal runs?** `copy-dependencies` in the execution.
3. **When does it run?** The `prepare-package` phase specified by `<phase>`.

Do not confuse version pinning with creating executions. At the same time, default lifecycle-bound plugins operate per packaging rules and do not need the project to create duplicate executions.

## 10. Full CLI Coordinates vs. Prefix: Avoiding Unintended Versions in Scripts

Maven supports invoking plugins with short prefixes:

```bash
mvn dependency:tree
mvn compiler:help -Ddetail
```

In many cases, Maven resolves group/artifact/version via project configuration, plugin groups, and repository metadata. Relying on metadata or per-machine settings for plugin version selection can make scripts ambiguous.

Versioned invocation:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:help -Ddetail
```

**Pinning versions on the CLI** is useful for one-off diagnostic runs or specialized scripts. However, you should not replace `pluginManagement` entirely by writing dozens of plugin coordinates in every CI job: the lifecycle still invokes many bound goals automatically, and IDE users may run `mvn verify` without passing every version on the command line.

In practice, combine:

- **POM/parent:** pin versions of all plugins participating in lifecycle builds and custom plugins used.
- **CLI:** use full coordinates with version when invoking plugins directly independent of POM versions, especially during diagnostics or upgrades.
- **Maven Wrapper/JDK:** lock tooling environment to team standards.
- **CI:** run approved phases and log exact commands and plugin versions.

## 11. Distinguishing Build Plugin Version Pinning from Reporting Plugins

Maven has **build plugins** in `<build>` and **reporting plugins** in `<reporting>`, used when generating sites/reports via the appropriate mechanism.

Example of a report plugin:

```xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.7.0</version>
        </plugin>
    </plugins>
</reporting>
```

This is an illustrative POM snippet for a project needing Javadoc reporting, not a required part of the runnable Java example above.

Per Apache Maven, reporting plugins should specify versions in `<reporting><plugins>`; when the same plugin is also used as a build plugin, managing its version in `<build><pluginManagement>` is appropriate practice. **Do not assume** pinning a plugin in `<reporting>` automatically pins every direct invocation of that goal in the build lifecycle.

If CI only runs `mvn clean verify` without running site/reporting, do not claim reports were generated. Distinguish the set of plugins that actually execute from those declared for later use.

## 12. Adding Maven Enforcer to Prevent Unpinned Plugins

To turn this recommendation into an automated check, you can use **Maven Enforcer Plugin** with the `requirePluginVersions` rule. This rule requires plugins to have versions defined in the POM itself or in `pluginManagement` of the POM/parent per rule semantics, with options to ban `LATEST`, `RELEASE`, or snapshot plugins.

Example **plugin snippet** added to `<build><plugins>` in a POM you want checked:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.4.1</version>
    <executions>
        <execution>
            <id>check-plugin-versions</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requirePluginVersions>
                        <banLatest>true</banLatest>
                        <banRelease>true</banRelease>
                        <banSnapshots>true</banSnapshots>
                        <banMavenDefaults>true</banMavenDefaults>
                    </requirePluginVersions>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

This is an **advanced configuration snippet**, not attached by default to the runnable POM in Section 6. With `banMavenDefaults=true`, the rule can require the project to explicitly control additional plugin versions from default lifecycle bindings, even plugins you have not invoked in `clean verify`. Therefore, inventory and pin everything per policy before enabling this gate in CI.

Rule documentation lists key options:

| Parameter | Meaning |
| --- | --- |
| `banLatest` | Bans using the `LATEST` version for plugins |
| `banRelease` | Bans using the `RELEASE` version for plugins |
| `banSnapshots` | Bans snapshot plugins per rule logic |
| `banMavenDefaults` | When true, does not treat versions from Super POM/default lifecycle as a substitute for project/parent version declarations |
| `banTimestamps` | Controls timestamped snapshots under conditions supported by the rule |

A transitional option is temporarily setting `banMavenDefaults=false` to accept certain Maven default versions during an audit; however, this **relaxes** the policy and does not achieve full explicit control over all plugin versions like `true`.

**Enforcer does not replace tests.** The rule can detect unpinned plugins or policy-violating version formats, but it cannot guarantee a pinned plugin version is compatible, secure, or produces valid product artifacts.

## 13. Do Not Use Dynamic Versions for Critical Plugins

Example to avoid:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>LATEST</version>
</plugin>
```

Dynamic versions like `LATEST` or `RELEASE` are unsuitable for reproducible builds; a newer plugin version may be chosen on a different run even though the POM did not change. Maven/Enforcer may also reject or warn on these discouraged version forms.

Also avoid:

```xml
<version>3.2-SNAPSHOT</version>
```

when targeting stable release builds. Snapshot plugins can change contents under the same base version depending on metadata and update policies; this carries the same risk as snapshot dependencies.

A pinned plugin version must also be **resolved from a controlled, trusted repository**. If a repository allows overwriting released artifacts under the same coordinates, pinning GAV alone does not prove bytes are immutable. For high-audit environments, record checksums, provenance, artifact manifests/SBOMs, and repository immutability policies.

## 14. Controlled Plugin Upgrades Rather Than Freezing Forever

Pinning does not mean **never upgrading versions**. It means every upgrade is a **reviewed change** that can be rolled back and regression-verified.

A safe upgrade workflow:

1. **Inventory active plugins** across root/parent and modules: lifecycle-bound plugins, custom executions, reporting plugins, and plugins invoked directly in CI.
2. **Record the baseline**: Maven/JDK versions, effective POM, and actual goal/version logs.
3. **Read the target version's changelog**: minimum Maven/JDK versions, changed parameters, default behavior changes, bug fixes, and compatibility notes.
4. **Update the version in a single primary management location** (usually parent `pluginManagement`), avoiding scattered duplicate versions.
5. **Verify plugin configuration**: flags, parameter names, execution ids, phase bindings, default behaviors, and plugin dependencies as needed.
6. **Run a clean build** `mvn -B clean verify` and inspect actual test reports, not just `BUILD SUCCESS`.
7. **Inspect output artifacts**: class target release, JAR manifest, resource filtering, Surefire/Failsafe reports, and binary compatibility as required.
8. **Run in standard CI**: same Wrapper/JDK, not relying on locally cached plugins.
9. **Document results in the PR**: before/after plugin GAVs, rationale, impact, tests run, and rollback steps.
10. **After merging**: monitor pipelines/releases for issues appearing only during packaging, deployment, or runtime.

Example edit:

```xml
<!-- Before -->
<version>3.2.5</version>

<!-- After: newly verified release version -->
<version>3.5.3</version>
```

This is only an **illustrative version change for an identified plugin**; it is not an instruction to replace every `<version>` in the POM with 3.5.3. Before adopting a new release, check that specific plugin's documentation and Maven/JDK requirements.

You can use **Maven Versions Plugin** to help detect plugin updates, though a tool reporting a newer version **does not automatically prove you should upgrade right away**. Upgrades still require review and testing; if invoking Versions Plugin directly on the CLI, pin the Versions Plugin version explicitly instead of using an uncontrolled prefix in critical workflows.

## 15. Why Do Builds Still Differ Even After Pinning Plugins?

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Local uses right Surefire version, CI uses another | CI runs a different POM/parent, profile, or module override | Module effective POM + CI goal/version logs |
| `pluginManagement` lists plugin but goal never runs | Plugin has no default binding and lacks execution | Check `<build><plugins><executions>` or CLI command |
| Parent pins version yet one module uses another | Module does not inherit right parent or has `<version>` override | `<parent>`, module effective POM |
| Tests behave differently after Surefire upgrade | Provider, forking, test discovery, or configuration changes | Surefire changelog, plugin version, and reports |
| Compiler pinned yet compiles for a different Java release | Different `JAVA_HOME`/Toolchains, `maven.compiler.release`, or profile | `mvn -version`, effective POM, target bytecode |
| CI uses new plugin despite unchanged POM | Different Maven/runtime, unversioned CLI invocation, metadata change | Wrapper/version, CLI GAV, effective POM, and logs |
| Plugin download error | Repository/mirror/proxy, `pluginRepositories`, or credentials | Effective settings, `pluginRepositories`, HTTP status |
| Green build with no tests run | Skip flags, missing tests, profile/Surefire config | Surefire reports, `failIfNoTests` |
| Same dependency versions yet different JAR | Different packaging/shading/repackaging plugin or build timestamps | Artifact manifest, checksums, plugin config, and logs |
| Enforcer demands more plugin versions | `banMavenDefaults=true` or lifecycle plugin undeclared in project | List of plugins flagged by rule; pin in parent |
| Plugins fully pinned yet build not byte-reproducible | Timestamps, entry order, filesystem, encoding, nondeterminism | Reproducible builds config and artifact/checksum diff |
| Fails only on `mvn site` or `deploy` | Those plugins were outside the reviewed `verify` plugin set | Pin and test reporting/deploy plugins for those phases |
| Maven Wrapper updated while plugin versions stayed same | New Maven runtime has internal differences; plugin API compatibility needed | Maven/Java/plugin matrix and CI tests |
| Pinned plugin version yet artifact changed in repository | Release artifact overwritten or untrusted repo | Checksums/provenance and immutable repo policy |

### 15.1. Distinguishing Dependency Errors from Plugin Errors

If logs show `Plugin ... could not be resolved`, Maven could not download a **build plugin or plugin component**. Inspect `pluginRepositories`, mirrors, credentials, and declared versions.

If logs show `Could not resolve dependencies for project ...`, the issue belongs to the **project dependency graph**. It may indirectly cause a plugin goal to fail, but it is not evidence of missing plugin version pinning. Diagnose the root cause instead of changing plugin versions arbitrarily.

### 15.2. Do Not Use `-U` as a Version Management Strategy

`mvn -U` instructs Maven to check for updated snapshots/missing releases per update rules; it does not alter `<version>` in the POM and does not guarantee picking the latest plugin release.

Conversely, if an unpinned plugin resolves via repository metadata, update/cache policies can influence version selection per machine. The real fix is pinning GAVs and controlling artifact sources, **not merely adding `-U` or wiping the local repository whenever CI differs**.

## 16. Implementation Checklist for a Real Project

- [ ] Inventoried plugins actually running in `clean`, `compile`, `test`, `package`, `verify`, and `install`/`deploy`/`site` if used?
- [ ] Every critical build plugin has a **specific release version** declared in `plugins` or `pluginManagement` in the project/parent?
- [ ] Modules properly inherit from the parent without unintended plugin version overrides?
- [ ] Distinguished **`pluginManagement` managing versions** from **`plugins`/`executions` activating goals**?
- [ ] Plugins invoked directly in CI specify clear coordinates/versions?
- [ ] Reporting plugins and plugins used in other CI stages are pinned separately when used?
- [ ] Maven Wrapper and appropriate JDK are locked, without assuming Wrapper pins plugins too?
- [ ] Policies exist for `LATEST`, `RELEASE`, snapshot plugins, and immutable repositories?
- [ ] Clean builds and relevant unit/integration tests actually execute without being skipped?
- [ ] Effective POM and build logs confirm exact plugin versions in **each key module**?
- [ ] Output artifacts are inspected after plugin upgrades (JAR, manifest, classpath, reports)?
- [ ] Review, testing, rollback, and plugin security update tracking processes are in place?

**Conclusion:** to control build changes in Maven, pin plugin versions using explicit coordinates, prefer centralized management in the parent's `<build><pluginManagement>` for multi-module projects, declare executions when custom goals must run, and verify effective behavior through **effective POM, goal/version logs, test reports, and output artifacts**. Pinning forms the foundation for reproducibility, alongside Maven Wrapper, JDK, repository policies, and verified upgrade workflows.

### Official Documentation

- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to the POM, Plugin Management](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Enforcer Built-In Rules — requirePluginVersions](https://maven.apache.org/enforcer/enforcer-rules/requirePluginVersions.html)
- [Apache Maven Surefire Plugin — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
