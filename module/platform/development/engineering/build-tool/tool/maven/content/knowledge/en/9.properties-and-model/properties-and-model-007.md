# Using `help:effective-pom` to Trace Maven Configuration Sources

## 1. Why Is the `pom.xml` You Have Open Not the Whole Build Configuration?

You open `app/pom.xml` and see no `maven-compiler-plugin` version declared, yet Maven still knows to use a specific version. You do not see `maven.compiler.release` in the module's POM, yet the build compiles for Java 17. Or someone runs Maven on their machine and gets a different dependency version from CI despite both using the exact same source code.

That is when you need to inspect the **effective POM**: the final POM model Maven constructs from project configuration, parent POMs, the Super POM, active profiles, and model interpolation/assembly. The `help:effective-pom` goal of the **Maven Help Plugin** outputs this model as XML so learners can check final values and pinpoint their sources.

This lesson explains how to use **`help:effective-pom` to trace configuration sources**. The focus is on a method for investigating a value that is missing, differs from expectations, or has been overridden—not just memorizing one command.

After this lesson, you will be able to:

1. Explain the differences among the source POM, parent POM, Super POM, and effective POM.
2. Run `help:effective-pom` using a pinned Help Plugin version, export the output to a file, and enable **`verbose`** to read origin comments.
3. Trace compiler, plugin, dependency, and property configurations back to the child POM, parent POM, profile, or default configuration.
4. Combine `help:active-profiles`, `help:evaluate`, `help:effective-settings`, `dependency:tree`, and logs to diagnose the exact issue.
5. Distinguish what the **effective POM shows** from what it **does not prove**: resolved dependencies, goal execution order, runtime values, settings/credentials, and the CI environment.
6. Apply a repeatable diagnostic workflow before editing the POM.

**Sample scenario:**

~~~text
app/pom.xml:
    no compiler plugin version visible
    no maven.compiler.release visible
                  |
                  v
          Maven Model Builder
             /    |     \
  app/pom.xml  parent POM  Super POM
              active profiles
                  |
                  v
          Effective POM (XML)
                  |
                  v
    compiler plugin 3.14.0
    maven.compiler.release = 17
                  |
                  v
    Inspect source: parent POM? profile? default?
~~~

This is a conceptual model. The effective POM describes the **project model after Maven merges configuration sources**, but does not mean every final runtime parameter of every plugin has already been computed.

## 2. Configuration Source Layers to Distinguish

### 2.1. The Module's Direct POM

Normally this is `pom.xml` in the directory of the module being built. It can contain `<properties>`, `<dependencies>`, `<dependencyManagement>`, `<build>`, `<plugins>`, `<pluginManagement>`, and `<profiles>`. A module often declares only specific overrides, because shared configuration lives in the parent.

### 2.2. Parent POM and Inheritance

A module points to a parent POM via `<parent>`. Maven can inherit properties, plugin and dependency lists, plugin management, dependency management, and many other settings according to Maven Model Builder rules.

For example, if the module omits `maven.compiler.release` while the parent has:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

then this value can appear in the module's effective POM. When investigating, examine the **entire parent chain**; a parent can itself inherit from another parent.

`<relativePath>` inside `<parent>` tells Maven where to look on disk for the parent POM when applicable. If the path does not match, Maven may look up the parent via repositories depending on configuration, or fail if it cannot be found. **Parent** and **aggregator** differ: `<parent>` creates an inheritance relationship; `<modules>` creates a list of modules processed by the reactor. One POM can serve both roles, yet `<modules>` does not by itself cause modules to inherit properties.

### 2.3. Super POM

Maven includes a **Super POM** providing baseline values such as default repository configurations, build directory names, and other defaults. When you omit a field, part of the value may come from the Super POM or from **packaging/Maven-version bindings**, rather than necessarily being set by a corporate parent POM.

Do not modify a "Super POM" file to alter builds. Necessary changes should be declared intentionally in the project's POM or shared parent, pinning Maven/plugin versions appropriately.

### 2.4. Active Profiles

Profiles in `pom.xml` or Maven settings can add or alter configuration sections for different environments. Profiles can activate via `-P`, `-D` properties, JDK, OS, files, or `settings.xml` depending on configuration.

Important point: **profiles are not simply inherited as intact objects**. Maven processes profiles while constructing the model; the **effects of active profiles** are merged into the corresponding model and can then be inherited. Thus, when seeing different values between two environments, check **which profiles are active**, not just diff two `pom.xml` files.

### 2.5. Maven Command and External Configuration

Some changes come from the command line and environment:

- `-Pdev` selects a profile.
- `-Dmaven.compiler.release=21` or other `-D...` flags can govern plugins/configuration at execution time.
- `.mvn/maven.config` can supply Maven options for the project.
- `~/.m2/settings.xml` and global settings manage mirrors, servers, proxies, and repositories/profiles.
- Maven Wrapper determines which Maven version the project runs; JDK/`JAVA_HOME` determines the JVM.
- Environment variables, system properties, plugin configuration, and how plugins evaluate expressions can affect the final result.

**Do not assume all of these sources appear as lines in the effective POM.** Complementary tools are needed to verify profiles, settings, dependency resolution, or runtime plugin parameters.

## 3. Basic Command and Options for Tracing Sources

Apache Maven Help Plugin provides the goal:

~~~bash
mvn help:effective-pom
~~~

It can print very long XML to the terminal. When investigating seriously, pin the Help Plugin version and write to a file for searching and comparison.

This lesson uses **Maven Help Plugin 3.5.2** as the illustrative version. You can invoke full plugin coordinates to avoid relying on implicitly resolved versions:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-pom.xml
~~~

Command parts:

| Component | Effect |
| --- | --- |
| `-B` | Batch mode, suitable for scripts/CI |
| `-ntp` | Suppresses artifact download progress in logs |
| `org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom` | Selects exact plugin group, artifact, version, and goal |
| `-Doutput=effective-pom.xml` | Writes the effective POM to a UTF-8 file instead of printing all XML to the console |

If you need to know **where each element came from**, use:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom-verbose.xml
~~~

The `verbose` option (user property `verbose`) has been supported by the Maven Help Plugin since version **3.2.0**. When enabled, the plugin adds **XML comments showing the input location/source** for elements. This is the single most useful tool for tracing values back to a parent, current POM, or appropriate model source.

**Evidence caveat:** comments generated by the plugin reflect element locations in model sources known to Maven; after merging, interpolation, and version management, not every final decision has a single "POM line" that explains everything. Use comments as **leads**, then open source files, check profiles, and verify with appropriate Maven commands.

With Help Plugin versions **older than 3.2.0**, the `verbose` parameter is unsupported. If running an older command produces no comments, check the actual plugin version; the most reproducible approach is invoking full coordinates as shown.

### 3.1. Selecting the Right POM of the Right Module

In a directory containing `pom.xml`:

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

In a multi-module reactor, the goal acts as an **aggregator** and can process multiple projects in the build session. When you only want to trace configuration sources for `app`, **cd into the `app` directory containing the matching POM**, or use `-f` to point directly to that POM:

~~~bash
mvn -B -ntp -f app/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=app-effective-pom.xml
~~~

The `app/pom.xml` path is relative to the current directory. Relative output paths may be resolved per project/goal context; verify the actual file location afterward or use an absolute path if needed. Do not confuse the effective POM of a `packaging=pom` parent with the effective POM of an application module.

### 3.2. Enabling Profiles Exactly Like the Real Build Command

To inspect configuration with profile `local` enabled:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Plocal -Dverbose=true -Doutput=effective-pom-local.xml
~~~

**Important:** `-Plocal` in the effective-POM inspection command must match `-Plocal` in the real build. If the build uses `-Denv=prod` to activate a profile via a property, reproduce that activation condition when diagnosing.

### 3.3. Why Save Both the Normal and Verbose Outputs?

The normal output is easy to read for determining **effective values**. The verbose output contains rich comments for **tracing sources**. When comparing before/after a change, generate both under identical Maven, JDK, profile, and CLI conditions:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-pom.xml
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom-verbose.xml
~~~

Keep exported XML files only for investigation; do not blindly commit them to the repository. The effective POM can expose internal configuration or values from profiles/environment properties. Review it before sharing and avoid putting secrets into logs/reports.

## 4. Runnable Example: Parent POM, Child Module, and Profile

Let's create a small Maven project to observe a configuration "missing" from the child POM yet appearing in the effective POM. The project has a parent/aggregator and one Java 17 module.

Structure:

~~~text
config-trace/
├── pom.xml
└── app/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                └── dev/
                    └── example/
                        └── App.java
~~~

### 4.1. Parent POM: `config-trace/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>config-trace</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <demo.label>from-parent</demo.label>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.0</version>
                    <configuration>
                        <release>${maven.compiler.release}</release>
                    </configuration>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

Explanation:

- `<packaging>pom</packaging>` allows the parent to serve as an aggregator; `<modules>` includes one module `app`.
- `maven.compiler.release=17` and `demo.label=from-parent` are properties from the parent.
- `pluginManagement` sets the Compiler Plugin version to `3.14.0` and configures `release` via a property. It manages the plugin's configuration when the plugin is used; this is **not** a new execution that runs automatically.
- There is no Java source code in the parent, so the `packaging=pom` parent is not expected to compile any Java classes itself.

### 4.2. Module POM: `config-trace/app/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.example</groupId>
        <artifactId>config-trace</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>app</artifactId>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>local</id>
            <properties>
                <demo.label>from-local-profile</demo.label>
            </properties>
        </profile>
    </profiles>
</project>
~~~

Intentional points in the example:

- The child POM **does not declare** a project `<version>`: it inherits `1.0.0` from the parent.
- The child POM **does not declare** `maven.compiler.release`: obtained from the parent.
- The child POM uses `maven-compiler-plugin` but **declares no version**: the version and configuration are managed by the parent's `pluginManagement`.
- The child POM's `local` profile only changes `demo.label` when activated with `-Plocal`; it has no `<activation>`, so it does not turn on automatically.

The child module's `packaging` is omitted, so Maven uses the default `jar`. Do not confuse this with the parent's `packaging=pom`: the child POM is still a JAR project with compiler and jar goals per lifecycle.

### 4.3. Java 17: `config-trace/app/src/main/java/dev/example/App.java`

~~~java
package dev.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Effective POM demo OK");
    }
}
~~~

From the `config-trace/app` directory (containing the child POM), run:

~~~bash
java -version
mvn -version
mvn -B -ntp compile
java -cp target/classes dev.example.App
~~~

With JDK 17+ and a successful build, the **exact stdout of the final Java command** is:

~~~text
Effective POM demo OK
~~~

Maven may download plugins on the first run. This is a complete, standalone runnable program requiring no frameworks or third-party dependencies.

### 4.4. Tracing `release` and Plugin Version

In `config-trace/app`, run:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

Open `effective-pom.xml` and locate:

- `<artifactId>app</artifactId>`: confirming you are inspecting the **module's POM**.
- `<packaging>jar</packaging>`: final packaging of `app`.
- `<maven.compiler.release>17</maven.compiler.release>`: inherited property.
- `<artifactId>maven-compiler-plugin</artifactId>` and `<version>3.14.0</version>`: plugin version managed from parent.
- `<release>17</release>` or corresponding expression in plugin configuration (depending on interpolation stage and rendering): check `maven.compiler.release`, `pluginManagement`, and `plugins`.

**How to trace the source:** read the XML comments added by `-Dverbose=true` next to the relevant elements. Cross-reference them with `../pom.xml`, `app/pom.xml`, and any higher parents. Comments illustrate **input locations**, not a confirmation tool proving dependencies/plugins ran successfully.

You can use a text search command appropriate for your OS:

Linux/macOS:

~~~bash
grep -n -C 4 "maven.compiler.release" effective-pom.xml
grep -n -C 4 "maven-compiler-plugin" effective-pom.xml
~~~

Windows PowerShell:

~~~powershell
Select-String -Path .\effective-pom.xml -Pattern 'maven.compiler.release','maven-compiler-plugin' -Context 4,4
~~~

`grep`/`Select-String` output may match multiple locations. Look at the **XML context**: a plugin can appear under `<pluginManagement>`, `<plugins>`, or elsewhere, and not every occurrence carries the same meaning.

## 5. Tracing How Profiles Change Values

In `app/pom.xml`, the `local` profile sets `demo.label=from-local-profile`. Let's compare two cases.

### 5.1. With No Profile Enabled

In `config-trace/app`:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-base.xml
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=demo.label -DforceStdout
~~~

Under the example's conditions and with no other settings/profiles altering the value, `help:evaluate` is expected to print:

~~~text
from-parent
~~~

The value is inherited from `config-trace/pom.xml`. A typical XML excerpt in the effective POM:

~~~xml
<properties>
    <demo.label>from-parent</demo.label>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

In practice, the effective POM file contains many more properties/elements and comments; the snippet above extracts only the fields of interest, **not the entire output**.

### 5.2. With the `local` Profile Enabled

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Plocal -Dverbose=true -Doutput=effective-local.xml
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Plocal -Dexpression=demo.label -DforceStdout
~~~

Value of `demo.label` in the model after activating the `local` profile:

~~~text
from-local-profile
~~~

Compare `effective-base.xml` against `effective-local.xml` using a diff viewer; look for `demo.label` and the source comment next to the property. The difference shows the profile was applied to the model; if not seen, check whether the profile actually exists in the project being run and whether another profile modifies the same property.

### 5.3. Command to Inspect Active Profiles

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles -Plocal
~~~

`help:active-profiles` lists active profiles for the build, typically along with each profile's source. It helps investigate profiles from POMs or settings that you do not immediately see in the open POM file.

**Do not equate:** declaring `<profile>` in a POM **does not mean it is active**. The effective POM reflects **the effects of activated profiles**, while `help:all-profiles` helps discover available profiles.

## 6. Six-Step Process to Trace Any Configuration Value

When encountering a setting whose origin is unclear, follow these six steps.

### Step 1: Reproduce the Exact Build Context

Record:

- Which **module** and which `pom.xml`? If needed, specify `-f path/to/pom.xml`.
- Which Maven/JDK? `mvn -version` or `./mvnw -version`.
- Are there `-P...`, `-D...`, `.mvn/maven.config`, or relevant environment variables?
- Does CI/IDE use its own Maven Runner or shell/Wrapper?
- Is the build mode `compile`, `test`, `package`, or a direct plugin goal?

Do not take the effective POM of the **parent at the root directory** to draw conclusions about a specific module when the two POMs have different configurations.

### Step 2: Export Effective POM Under Identical Conditions

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

If the actual build passes `-Pci`, include `-Pci` in the diagnostic command. If the actual build has a property triggering profile activation, include that matching property. Ensure profiles, JDK, Maven, POM, and user settings match the failing environment.

### Step 3: Locate the Right XPath/XML Context

Common locations:

| What to Trace | Where to Look in Effective POM |
| --- | --- |
| Java release | `/project/properties/maven.compiler.release` and the compiler plugin section |
| Plugin version | `/project/build/plugins/plugin` or `/project/build/pluginManagement/plugins/plugin` |
| Direct dependency version | `/project/dependencies/dependency` |
| Version managed by `dependencyManagement` | `/project/dependencyManagement/dependencies/dependency` |
| Source/resource paths | `/project/build/sourceDirectory`, `resources`, or `testResources` |
| Version/project coordinates | `/project/groupId`, `artifactId`, `version` |
| Applied build profiles | Observe merged result and supplement with `help:active-profiles` |

These paths illustrate the XML structure; Maven POMs have an XML namespace so real XPath tools must handle namespaces properly. Text search is usually sufficient for a few attributes.

### Step 4: Follow the Origin Comments

Enable `-Dverbose=true` and inspect comments near the element. From there, open the corresponding parent POM or module POM to locate the original definition. If a comment points to a dependency/parent POM in the Maven local repository, inspect the parent coordinates and version rather than assuming the repository automatically uses the latest version.

Be careful if you see multiple values with the same tag name: a plugin's `<version>` **differs** from a dependency's `<version>`; `<source>` in Compiler Plugin **differs** from Java source files. Always identify the **full XML path** before deciding.

### Step 5: Verify with the Right Complementary Tools

- `help:active-profiles`: which profiles are actually active?
- `help:evaluate`: what is the specific expression value in this Maven context?
- `help:effective-settings`: final Maven settings after merging user/global settings (may contain sensitive info).
- `dependency:tree`: which dependencies were actually resolved, and which were chosen by mediation?
- `help:describe`: goals, parameters, and default phase of a plugin goal.
- Normal logs or `-X` (only when necessary, avoiding credential leaks): plugin version/goal/execution and parameters actually used.

### Step 6: Fix at the Right Level and Re-Compare

If a plugin version is inherited from the parent, consider updating the shared parent when it is a system-wide policy, or intentionally overriding in the module that needs an exception. If a dependency version is managed in a BOM, update `dependencyManagement` or upgrade the BOM rather than patching individual dependencies haphazardly. If an unwanted profile is active, fix the activation condition or CLI/CI invocation.

After making changes, re-export the effective POM with the **same** arguments, diff the relevant sections, and run the required build/tests to prove the issue is solved. **The effective POM is evidence of model configuration; build/tests are evidence of actual behavior.**

## 7. Common Diagnostic Scenarios

### 7.1. Compiler Plugin Uses a Version Not Declared in the Module

**Symptom:** logs show `maven-compiler-plugin:x.y.z:compile` even though the module POM has no `<version>`.

**Investigation:**

1. Search for `maven-compiler-plugin` in the effective POM.
2. Compare `build/plugins` against `build/pluginManagement`; note the version in the parent.
3. Read the `verbose` comment to find the source file.
4. Check whether `jar` packaging has default compiler bindings or the module defines custom `<executions>`.
5. Cross-check the version printed in the `compile` log, since the effective POM alone does not prove the goal ran.

**Reasonable conclusion:** a plugin can have its **version configured** in `pluginManagement` yet only **be invoked** by default bindings or an appropriate execution. `pluginManagement` by itself does not cause Maven to run a new goal.

### 7.2. Java Release Changes Even Though Child POM Declares Nothing

**Symptom:** JDK 21 is installed, yet the project uses Java release 17 or fails with `release version 21 not supported`.

**Investigation:**

~~~bash
java -version
javac -version
mvn -version
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=maven.compiler.release -DforceStdout
~~~

Then inspect `maven.compiler.release` and the Compiler Plugin configuration in the verbose effective POM.

**Distinction:** `maven.compiler.release=17` only sets the compiler target Java level; it **does not determine which JDK runs Maven**. `mvn -version` shows which Java launches Maven. The compiler can use another JDK via Toolchains. If discrepancies persist, inspect the actual configuration of the compiler goal and Maven Toolchains rather than guessing from a single XML value.

### 7.3. Dependency Has No Version Yet the Build Resolves One

A dependency in `<dependencies>` can omit `<version>` because a parent or BOM manages it via `<dependencyManagement>`.

Read the effective POM and locate that exact dependency in `<dependencyManagement>` and `<dependencies>`; check `groupId`, `artifactId`, `type`, and `classifier` if needed. If a BOM is imported, trace the BOM's coordinates/version and the BOM's contents. **Not every managed version source will have a simple comment pointing solely to the current POM.**

More importantly, the effective POM is **not the resolved dependency graph**; it does not fully show transitively selected dependencies or conflict mediation. Use:

~~~bash
mvn -B -ntp dependency:tree
~~~

when you need to know the final version Maven actually chose in the dependency graph. For projects requiring high reproducibility, consider pinning the Maven Dependency Plugin version in CI workflows.

### 7.4. Local and CI Profiles Produce Different Configuration

**Symptom:** personal machine uses `demo.label=from-local-profile`, while CI uses `from-parent`.

**Investigation:** compare active profiles via `help:active-profiles` and diff the effective POMs of both environments. Look for `-P` in CI commands, `.mvn/maven.config`, and activation conditions driven by properties, JDK, OS, or files.

Do not edit the shared `pom.xml` just to force a local environment value. First determine why the profile was not activated or was overridden by another profile.

### 7.5. Plugin Version Differs Between Two Machines

If a team runs `mvn package` with different Maven core versions, different parent versions, or unpinned plugins, default plugin versions or resolution behavior may vary. Two effective POMs with **identical content are not enough proof** that both environments share the same runtime; cross-check `mvn -version`, Maven Wrapper, parent/BOM, and logs.

For reproducibility: use the Wrapper, manage critical plugin versions via `pluginManagement` or explicit POM declarations, and do not depend on implicit plugin versions when stability matters.

### 7.6. Unexpected Repository or Mirror

`help:effective-pom` may show `<repositories>` or `<pluginRepositories>` in the model, yet **mirrors, proxies, server credentials, and settings profiles** can be governed by `settings.xml`, which do not reside entirely in the effective POM.

When needed, use:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings -Doutput=effective-settings.xml
~~~

**Protect sensitive information:** effective settings may reflect servers/proxies/credentials or internal environment details. Store only in a safe location and never commit, paste into public tickets, or upload to external services. Review `effective-pom` data before sharing as well.

### 7.7. A `-D` Value Appears Not to Match the Property in XML

CLI user properties can affect how Maven/plugins evaluate expressions at runtime while `<properties>` in the effective POM may not fully display the source or precedence order in the way you expect.

Run `help:evaluate` with the **exact same** `-D...`, `-P...`, and settings as the build command; then inspect plugin configuration and execution logs. Do not conclude `-D` had no effect just because a parent POM property appears unchanged on screen.

## 8. Multi-Module Cases: Ask the Right Question Before Opening XML

Suppose the reactor is:

~~~text
workspace/
├── pom.xml               (parent and aggregator, packaging=pom)
├── api/pom.xml
├── service/pom.xml
└── cli/pom.xml
~~~

You want to know why `service` uses a different Compiler Plugin version than `api`. Compare the **effective POM of each module**:

~~~bash
mvn -B -ntp -f service/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=service-effective.xml
mvn -B -ntp -f api/pom.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=api-effective.xml
~~~

This example assumes the folder structure actually exists. Inspect which parent configuration each module inherits, which module overrides `plugins`, and which profiles are active. If run from the aggregator POM, the Help Plugin can emit multiple effective POMs for the build session, leading beginners to mistake one module's section for another's.

In multi-module projects, check the **module header** and `artifactId` when reading output. Some Help Plugin goals have aggregator behavior, so the reactor scope and `-f` can affect how many models are exported. The reliable approach is targeting the current POM and finding the exact block for the module of interest.

## 9. Limitations of the Effective POM: What It Does Not Prove

| Question | Does Effective POM Fully Answer It? | What to Supplement With |
| --- | --- | --- |
| How is a property declared in the final model? | **Usually yes** | `help:evaluate` if expression evaluation is needed |
| What plugin/dependency version is configured? | **Shows** declared/managed version | Plugin logs, `dependency:tree` if asking about resolved version |
| Did a property come from parent or child POM? | **Provides leads** via `-Dverbose=true` | Read actual parent chain/profiles |
| Which profiles are active? | Shows only effects on the model | `help:active-profiles` |
| Which artifacts are downloaded and how are dependency conflicts handled? | **Incomplete** | `dependency:tree` and resolver logs |
| Which plugin goals actually run in which phases? | Model config helps infer partially | Packaging bindings, build logs, `help:describe` |
| Which Java runtime runs Maven? | **No** | `mvn -version` |
| Which JDK actually compiles (Toolchains)? | **Uncertain** | Compiler Plugin/Toolchains logs |
| Where are mirrors, proxies, and credentials? | **Incomplete** | `help:effective-settings` and system config (handle safely) |
| Which command line/profiles does CI use? | **Unknown** outside invoked command context | CI workflow, job logs, `.mvn/maven.config` |
| Is the build guaranteed to succeed? | **No** | Run `compile`, `test`, `verify` and inspect results |

The effective POM is **not a POM to copy over your source POM**. It holds inherited values, defaults, and model assembly results for **inspection** purposes. Copying this entire file into a project's `pom.xml` introduces redundancy, hardcodes environment specifics, or destroys parent/profile management structure. When fixing something, fix the right configuration source.

## 10. Common Errors When Using `help:effective-pom`

### `No plugin found for prefix 'help'`

**Cause:** Maven cannot resolve the plugin prefix, the plugin repository is unreachable, or resolver config is broken.

**Fix:** try invoking the plugin with full `groupId`/`artifactId`/`version`/`goal` as shown in this lesson. If it still fails, check network, mirrors, settings, and plugin cache. Do not switch to an untrusted repository.

### `The goal you specified requires a project to execute`

**Cause:** running in a directory with no `pom.xml` or `-f` pointing to the wrong location.

**Fix:** enter the right module/project or use `-f path/to/pom.xml`; `help:effective-pom` requires a Maven project.

### `Non-resolvable parent POM`

**Cause:** Maven cannot access the parent at the right coordinates/version, wrong `relativePath`, or repository/mirror lacks the artifact.

**Fix:** inspect `<parent>` in the child POM, the parent's location on disk, local/remote repositories, and access permissions. Do not change the parent version arbitrarily, as that discards team-verified configuration.

### Origin Comments Do Not Appear

**Cause:** run without `-Dverbose=true` or Help Plugin is too old (pre-3.2.0).

**Fix:** invoke full plugin `3.5.2` and enable `-Dverbose=true`; if the exported XML looks unexpected, verify the newly written output file and the plugin version in the log.

### Effective POM File Is Generated but Recent Changes Are Missing

**Possible causes:** viewing a stale output file, a different module's POM, profile not active, parent not the version being resolved, or CLI/environment differing from the build command.

**Fix:** check output file modification timestamp, `-f`, `-P`, `-D`, `help:active-profiles`, `mvn -version`, and source comments. Generate the file under a new name for comparison if needed.

### Multiple `<version>` Tags Appear in the File and It Is Unclear Which Applies

**Cause:** project, parent, dependency, plugin, report plugin, and managed versions are distinct concepts; they share the `<version>` tag name at different XML paths.

**Fix:** read the full chain of parent elements and distinguish `<dependencies>` from `<dependencyManagement>`, and `<plugins>` from `<pluginManagement>`. For versions chosen among transitive dependencies, use `dependency:tree`.

### `help:evaluate` Does Not Print the Expected Value

**Cause:** wrong expression name, value absent from the model, shell altering arguments, wrong project/profile, or property meaningful only in plugin runtime context.

**Fix:** use exact expression names, such as `maven.compiler.release`, `project.version`, `project.build.directory`, combined with `-DforceStdout`, and compare with the effective POM. Do not interpret an empty value as proof that no configuration exists in every plugin.

### Maven Logs Print a Different Value Than Effective POM

**Possible causes:** plugin overrides config per execution, user property, toolchain, JVM runtime, or effective POM was generated in a different context.

**Fix:** match the exact Maven command/profile/JDK, check `<executions>`, and consult logs/plugin documentation. Enable `-X` only when truly needed and **strip sensitive data** before sharing.

## 11. Practice Exercises with Answers

**Exercise 1 — identify compiler release source.** Use the two POM files from section 4. `app/pom.xml` has no `maven.compiler.release`. Run `help:effective-pom -Dverbose=true`. What is the expected final value and where does it come from?

**Answer:** `17`, inherited from the parent `config-trace/pom.xml`; verify via source comments and the property in the effective POM.

**Exercise 2 — trace plugin version.** Why can the module compile even without declaring `<version>` on the Compiler Plugin?

**Answer:** the parent's `pluginManagement` sets `maven-compiler-plugin` `3.14.0`; the module uses this plugin and `jar` packaging has normal compile bindings. Inspect `pluginManagement` and `plugins` in the effective POM; cross-check the compile log.

**Exercise 3 — how do profiles affect values?** Compare output when run without `-Plocal` and with `-Plocal`.

**Answer:** the `demo.label` property in the exercise changes from `from-parent` to `from-local-profile`. Use `help:active-profiles -Plocal` to confirm the profile, and `help:evaluate` to inspect the exact expression.

**Exercise 4 — distinguish model from dependency resolution.** The effective POM shows dependency version `2.1`, yet the learner needs to know why a transitive dependency resolved to `2.3`. Is reading only the effective POM enough?

**Answer:** no. Use `mvn dependency:tree` to inspect the graph and path/selected version. Then trace parent/BOM and `dependencyManagement` if applicable.

**Exercise 5 — fix in the right place.** Compiler plugin version is managed by the parent. One module needs to test a newer plugin, while other modules must stay stable. Where do you edit?

**Answer:** you can intentionally declare the version/configuration in that module if only that module needs an exception, check the effective POM, and run build/tests; change the shared parent only when updating policy for all inheriting modules.

**Exercise 6 — CI uses different configuration.** Personal machine shows `demo.label=from-local-profile` while CI shows `from-parent`. List three things to check before editing the POM.

**Suggested answer:** (1) active profiles and `-P`, (2) CLI `-D`, Maven config, and settings profiles, (3) actual POM/module and Maven version/Wrapper/JDK.

## 12. Checklist When Tracing Maven Configuration Sources

- [ ] Confirm the exact module, `pom.xml`, Maven version, and JDK.
- [ ] Reproduce the exact `-P` profiles, `-D` properties, and related settings.
- [ ] Export the effective POM using a specific Maven Help Plugin version.
- [ ] Enable `-Dverbose=true` to see comments about source element locations.
- [ ] Distinguish `dependencies` from `dependencyManagement`, and `plugins` from `pluginManagement`.
- [ ] Inspect parent POMs and Super POM defaults if omitted in the child POM.
- [ ] Verify active profiles using `help:active-profiles` when seeing environment differences.
- [ ] Use `help:evaluate` for single expressions; use `dependency:tree` for the actual resolved graph.
- [ ] Distinguish the effective POM from runtime plugin parameters and Maven settings.
- [ ] Do not commit or share diagnostic files containing internal/sensitive information.
- [ ] Edit the right configuration source, then re-run effective POM and build/tests.
- [ ] Document evidence clearly: old value, new value, source, and how it was verified.

## 13. Official Documentation

1. [Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): goal description and `output`, `verbose` parameters (added in 3.2.0).
2. [Maven Help Plugin — Usage](https://maven.apache.org/plugins/maven-help-plugin/usage.html): usage model for `effective-pom`, `effective-settings`, and `active-profiles`.
3. [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): POM structure, Super POM, inheritance, aggregation, and interpolation.
4. [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html): profile activation, effects, and inheritance limitations.
5. [Apache Maven — POM Reference](https://maven.apache.org/pom.html): structure of `dependencies`, `dependencyManagement`, `plugins`, and `pluginManagement`.
6. [Maven Help Plugin — help:active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html): listing active profiles.
7. [Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): evaluating expressions in a project.
