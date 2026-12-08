# Reading the Effective POM to Verify Configuration After Inheritance in Maven

## 1. Why Inspect the Effective POM?

In a Maven project, the `pom.xml` file a developer opens **does not necessarily contain all of the configuration Maven actually uses**. A module may declare only a few lines, while final values come from multiple layers:

- **Super POM**: default configuration supplied by Maven.
- **Parent POM**: configuration inherited from one or more ancestor POMs.
- **Current module's POM**: module-specific declarations, which may override or merge with inherited values.
- **Activated profiles**: add or alter settings based on environment, conditions, and invocation flags.
- **Property interpolation**: resolves expressions such as `${project.version}` or `${maven.compiler.release}` where Maven supports interpolation.

The **Effective POM** is the resulting POM model Maven computes for a project in a specific build context. Reading the Effective POM answers: "After Maven applies inheritance and related settings, where is the final value, what is it, and why did it appear?"

Real-world situations:

- A child POM omits `<version>`, yet the artifact still has a version.
- The Compiler Plugin uses a version not written directly in the child POM.
- A dependency omits `<version>` in the child POM, yet Maven still resolves a version.
- A property from the parent is overridden by the child module.
- CI activates a different profile than a developer's laptop, producing different build configuration.
- The child POM is tiny, yet Maven still has default plugins, repositories, and directory paths.

The command for inspecting it is **`help:effective-pom`** from the **Maven Help Plugin**.

## 2. Basic Commands to View or Save the Effective POM

Run inside the directory containing the `pom.xml` of the project you want to inspect:

```bash
mvn help:effective-pom
```

The Maven Help Plugin produces an XML representation of the effective POM. When run without `output`, Maven prints the contents to the console along with relevant execution logs.

To save it to a file for easier searching, use:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
```

The `-Doutput` parameter of this goal specifies the **output file**; the plugin writes the file as UTF-8. The file can be very long because it includes defaults and inherited values; do not copy all of it back into your source `pom.xml`.

You can pin the Maven Help Plugin version so everyone gets consistent behavior and access to the `verbose` origin parameter:

```bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
```

Where:

- `-B` enables batch mode, suitable for non-interactive scripts.
- `-ntp` suppresses transfer progress output when downloading artifacts.
- `org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom` is the full plugin/goal coordinates, avoiding reliance on inferred plugin versions or prefix resolution.
- `-Dverbose=true` asks the Help Plugin to add **XML comments indicating the origin** of configuration elements; this feature has been available since Maven Help Plugin 3.2.0.
- `-Doutput=effective-pom.xml` writes the result to the specified file.

If the project includes a Maven Wrapper, replace `mvn` with `./mvnw` (Linux/macOS) or `.\mvnw.cmd` (Windows PowerShell) to use the project's pinned Maven version.

**Prerequisites:** requires a working Maven or Maven Wrapper installation, valid POMs, a resolvable parent, and the Help Plugin either cached or downloadable from a repository. Parent/plugin download failures must be resolved before expecting an effective POM.

## 3. Which Configuration Layers Form the Effective POM?

Conceptual diagram:

```text
Super POM (Maven defaults)
              |
              v
Parent POM (potentially multiple levels)
              |
              v
Child module POM + effective profiles
              |
              v
Maven resolves inheritance, merging, defaults, and interpolation
              |
              v
Effective POM of the module in the current execution context
```

This is a **conceptual diagram**, not a claim that Maven applies every transformation in strictly one linear pass as drawn. Key point to remember: the result is **one computed configuration model**, not a single parent or child file.

### 3.1. Super POM

The Super POM provides several defaults for Maven projects. For example, a `jar` project uses standard source, test, and output conventions:

```text
src/main/java
src/main/resources
src/test/java
src/test/resources
target/classes
target/test-classes
```

These paths and related configuration can appear in the effective POM even if the module's POM does not declare them explicitly.

### 3.2. Parent POM

A child POM declares inheritance via `<parent>`:

```xml
<parent>
    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../parent/pom.xml</relativePath>
</parent>
```

The XML snippet above is **part** of `<project>`, not a standalone POM file. It tells Maven how to find the parent POM via coordinates and relative path. In the child POM, `groupId` and `version` can be inherited from the parent, while `artifactId` identifies the child module.

### 3.3. Values Declared by the Child Module

A child module can override certain properties or merge lists, plugins, and configurations according to Maven's rules. Not every element obeys "child replaces parent entirely": scalar fields override, while list elements merge by identity keys and specific rules. Therefore, **inspect the actual computed output** rather than guessing from two source files.

### 3.4. Profiles

Profiles can be activated via `-P<id>`, POM activation conditions, or related settings. Once active, their changes are incorporated into the effective POM. **Comparing the effective POM with and without a profile** is how to verify an environment-dependent change.

## 4. Practical Example: A Runnable Parent–Child Project

Create the following project structure. The parent resides in `parent`, the application module in `app`; inheritance uses an explicit `relativePath`. **The parent does not need to list `<modules>` for this inheritance example to work**.

```text
maven-effective-demo/
├── parent/
│   └── pom.xml
└── app/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                └── com/
                    └── example/
                        └── training/
                            └── App.java
```

The example requires **JDK 17+**, a compatible Apache Maven 3 installation, and repository access if plugins/dependencies are not yet cached.

### 4.1. `parent/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <demo.label>parent-value</demo.label>
    </properties>

    <dependencyManagement>
        <dependencies>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Rationale behind these choices:

- `<packaging>pom</packaging>`: the parent acts as a configuration POM and does not require packaging a JAR.
- `project.build.sourceEncoding` and `maven.compiler.release`: shared properties enabling UTF-8 and Java 17 compiler settings for children.
- `demo.label`: an intentional value to test whether the child module overrides it.
- `dependencyManagement`: manages versions and metadata for modules that **actually declare usage** of that dependency.
- `pluginManagement`: manages plugin versions/configuration. It **does not automatically add a new execution** to every module; the module or lifecycle must use the appropriate plugin.

### 4.2. `app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.training</groupId>
        <artifactId>training-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../parent/pom.xml</relativePath>
    </parent>

    <artifactId>training-app</artifactId>
    <packaging>jar</packaging>

    <properties>
        <demo.label>child-value</demo.label>
    </properties>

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
                <artifactId>maven-compiler-plugin</artifactId>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>dev</id>
            <properties>
                <demo.mode>development</demo.mode>
            </properties>
        </profile>
    </profiles>
</project>
```

Predictions to make **before** running the Help Plugin:

1. The child module **does not declare** `groupId` and `version` directly, yet inherits `com.example.training` and `1.0.0` from the parent.
2. The application's `artifactId` is `training-app`, not `training-parent`.
3. The application's `packaging` is `jar` per its own declaration. Do not assume it must be `pom` simply because the parent has `packaging=pom`.
4. `maven.compiler.release` in the child module remains `17` even though the child file omits it.
5. `demo.label` resolves to `child-value` because the child overrides the parent.
6. `maven-compiler-plugin` is declared by the child without a version; version `3.14.1` is supplied by the parent's `pluginManagement`.
7. Dependency `junit-jupiter` is **declared for use** by the child without a version; `dependencyManagement` in the parent provides `5.11.4`. `scope=test` restricts it to appropriate test contexts.
8. Property `demo.mode` from profile `dev` enters the effective model only when that profile is activated; currently the profile is not marked `activeByDefault`.

### 4.3. `app/src/main/java/com/example/training/App.java`

```java
package com.example.training;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Effective POM demo");
    }
}
```

The `public` class and filename `App.java` are valid for Java 17. This program intentionally does not read `demo.label`: **Maven properties do not automatically become Java system properties**. Values in `pom.xml` serve build configuration; passing them into runtime requires explicit mechanisms such as resource filtering, JVM arguments, or appropriate plugin configuration.

To test building after inspecting the configuration, run from `app`:

```bash
mvn -B -ntp clean package
java -cp target/classes com.example.training.App
```

**Exact stdout of the second `java` command**, once compilation succeeds:

```text
Effective POM demo
```

Logs from `mvn clean package` include INFO lines, artifact download notices, and build status; do not equate them with the Java stdout above. If the module has no tests, no tests will execute even though JUnit is declared.

## 5. Generating the Effective POM for the Exact Module

From the example root, enter the application directory:

```bash
cd app
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
```

This directs the Help Plugin to `app/pom.xml`; the parent is located at `../parent/pom.xml` via the declared `relativePath`. `effective-pom.xml` is **diagnostic output** in the project's working directory, not a source build file to maintain by hand.

When running from another directory or inside CI, you can select the POM with `-f`, for example:

```bash
mvn -f app/pom.xml help:effective-pom -Doutput=app-effective-pom.xml
```

With `-f`, check the actual output file location, since relative paths depend on how the plugin handles the base directory and working directory. To avoid confusion, the consistent approach in this lab is **`cd app` and then running the command**.

The Maven Help Plugin also has the short goal syntax:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
```

If Maven cannot resolve the `help` prefix or you need to guarantee a version supporting `verbose`, use the full plugin coordinates shown at the start of the section.

**Note** for multi-module projects: `help:effective-pom` is an aggregator-style goal and can process multiple projects in a build session. When inspecting a single specific module, run directly inside that module or scope the POM/reactor precisely, then verify the artifact name in the output so you do not misread another module's POM.

## 6. Reading the Output with a Targeted Checklist

An effective POM file is long because it contains many default sections. **You do not need to read every line from top to bottom.** Search for the specific sections to verify and compare them with parent/child POMs.

| Item to Check | Path/Keyword in Effective POM | Expected Result in Example |
| --- | --- | --- |
| Module coordinates | `project/groupId`, `project/artifactId`, `project/version` | `com.example.training:training-app:1.0.0` |
| Packaging type | `project/packaging` | `jar` |
| Java release | `project/properties/maven.compiler.release` | `17` |
| Encoding | `project/properties/project.build.sourceEncoding` | `UTF-8` |
| Overridden value | `project/properties/demo.label` | `child-value` |
| JUnit version | `project/dependencies/dependency` for `junit-jupiter` | `5.11.4` |
| Compiler plugin | `project/build/plugins/plugin` for `maven-compiler-plugin` | `3.14.1` |
| Managed compiler plugin | `project/build/pluginManagement/plugins/plugin` | `maven-compiler-plugin` version `3.14.1` |
| Is profile `dev` active? | `project/properties/demo.mode` | Shows `development` when `-Pdev` is enabled |

Locate the **exact XML branch**. The `<version>` tag appears many times: once for the project artifact, and many times under dependencies, plugins, and parent. Searching blindly for `<version>3.14.1</version>` is not enough; verify it sits inside the plugin with `artifactId=maven-compiler-plugin`.

**Illustrative snippet** of the relevant output portion (not the entire effective POM; tag ordering and details may differ by Maven/Help Plugin version):

```xml
<groupId>com.example.training</groupId>
<artifactId>training-app</artifactId>
<version>1.0.0</version>
<packaging>jar</packaging>
<properties>
    <demo.label>child-value</demo.label>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

This snippet **only illustrates the values to verify**, not a standalone XML file or a guarantee of property ordering in real output.

Another section to read is the dependencies list:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

This is also a **conceptual excerpt** inside the effective POM's `dependencies` list. Version `5.11.4` is managed in the parent; in the child POM, the dependency usage declaration omits the version directly.

Seeing a dependency only inside `dependencyManagement` and not inside `dependencies` **does not prove the dependency is placed on the classpath**. `dependencyManagement` mainly provides defaults for declared dependencies and related management rules; inspect `dependencies` directly and, when needed, inspect the resolved dependency tree.

## 7. Using `-Dverbose=true` to Trace Configuration Origins

Knowing only the final value is sometimes not enough. For instance, with three parent POMs and a profile, you need to know **which line introduced compiler release into the build**.

Run:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-verbose.xml
```

`verbose` is a Help Plugin parameter supported since version **3.2.0**. When enabled, the plugin adds **XML comments describing the source location** for elements in the output. Comments help trace back to the relevant source file and line; exact formatting depends on plugin version.

Reading workflow:

1. Search for the block containing the value to verify, such as `maven.compiler.release`, `maven-compiler-plugin`, or `demo.label`.
2. Read the origin comment next to that element to identify whether it came from a parent POM, child POM, or another source.
3. Open the **corresponding source file** and inspect the declaration.
4. If the element was merged from multiple sources, read the relevant settings across levels rather than attributing the entire merged content to a single line.
5. Edit the source file, regenerate the effective POM, and verify the result.

Do not edit comments in `effective-verbose.xml` to "change origins"; it is purely tool output. Nor should you treat plugin comments as detailed documentation of the entire merge algorithm, especially when an element was combined from multiple sources.

## 8. Comparing Before and After Enabling a Profile

In `app/pom.xml`, there is a `dev` profile:

```xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <demo.mode>development</demo.mode>
        </properties>
    </profile>
</profiles>
```

This block is already included in the complete child POM in section 4.2. Generate two versions of the effective POM across **two runs**:

```bash
mvn -B -ntp help:effective-pom -Doutput=effective-default.xml
mvn -B -ntp -Pdev help:effective-pom -Doutput=effective-dev.xml
```

Then verify:

- `effective-default.xml` does not contain property `demo.mode=development` from profile `dev`, **assuming no external configuration activates a profile with the same name**.
- `effective-dev.xml` contains property `demo.mode` with value `development` under effective properties.
- Parent/child fields unaffected by the profile, such as project coordinates and compiler release, remain unchanged.

To check which profiles are active in the **exact command context**, run:

```bash
mvn help:active-profiles
mvn -Pdev help:active-profiles
```

The output of `help:active-profiles` confirms which profiles are genuinely active; do not infer solely from `<profile>` appearing in the file. Beyond `-P`, Maven can activate profiles by JDK, OS, properties, files, or `settings.xml`. Thus, the same commit can yield different effective POMs on two machines.

**Important:** settings applied by an active profile can influence the inherited model, but `<profile>` containers themselves from a parent should not be viewed as standalone profiles copied verbatim to be toggled manually in the child. When verifying, inspect the **activated effects**.

## 9. Using the Effective POM to Inspect Dependency and Plugin Management

Two mechanisms commonly cause confusion:

### 9.1. `dependencyManagement` Manages, `dependencies` Uses

In the example:
- The parent declares `org.junit.jupiter:junit-jupiter:5.11.4` in `dependencyManagement`.
- The child declares `org.junit.jupiter:junit-jupiter` in `dependencies` without a `version`.
- The child's effective POM confirms the dependency received version `5.11.4` in the effective model.

If you remove the dependency from the child POM while keeping the parent's `dependencyManagement`, Maven **does not automatically place JUnit onto the runtime/test classpath merely because the parent manages it**. In that case, the effective POM still shows the management entry, yet no direct dependency in `dependencies`.

To inspect the resolved dependency tree (including transitive dependencies), use the Maven Dependency Plugin:

```bash
mvn dependency:tree
```

`help:effective-pom` inspects the configuration model, while `dependency:tree` inspects the actual resolved dependency graph. They answer two different questions.

### 9.2. `pluginManagement` Manages, `plugins`/Lifecycle Uses

In the example:
- The parent manages `maven-compiler-plugin:3.14.1`.
- The child declares the plugin in `<build><plugins>` without specifying a version.
- The effective POM shows the plugin version resolved from inherited management.

**Do not conclude** that every plugin in `pluginManagement` gets executed. Execution depends on default packaging/lifecycle bindings, goals declared in `executions`, CLI commands, and actual plugin configuration.

A plugin may also carry **internal defaults inside the plugin itself** that do not necessarily appear as explicit XML elements in the effective POM. To inspect runtime goals and parameters, read plugin documentation, run `mvn help:describe`, or inspect controlled debug logs when needed. The effective POM is invaluable, though it does not replace observing the build.

### 9.3. Importing a BOM Is Not the Same as a Parent

A project can use `<dependencyManagement>` with a `<type>pom</type>`, `<scope>import</scope>` dependency to import a BOM and manage many dependency versions. **Importing a BOM is not the same as `<parent>` inheritance**: the BOM is imported into the dependency management section, does not become a parent POM, and does not bring the BOM's build/plugin configuration into the project. When checking, inspect the `dependencyManagement` section and the resulting applied dependency versions.

## 10. When the Effective POM Differs from Expectations: Step-by-Step Diagnosis

Suppose a child POM expects Java 17, yet the effective POM shows a different value.

**Step 1 — Verify the command and exact project.**

```bash
mvn -version
mvn help:effective-pom -Doutput=effective-pom.xml
```

Run from the module you intend to inspect. In a multi-module repository, read the `groupId:artifactId:version` coordinates in the output; do not confuse them with the effective POM of the parent or another module.

**Step 2 — Locate the property and exact element.**

Search for `maven.compiler.release` under `properties` and check `maven-compiler-plugin` under `build/plugins`, including plugin `<configuration>` if present. If the plugin sets `<release>` directly, that setting can differ from property-based configuration. Do not stop at the first matching string anywhere in the file.

**Step 3 — Trace origins with verbose mode.**

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-verbose.xml
```

Read the origin comments, compare parent and child POMs, and see what was overridden versus merged.

**Step 4 — Inspect profiles and activation context.**

```bash
mvn help:active-profiles
```

If local and CI differ, compare actual Maven commands (especially `-P` and relevant `-D` flags), JDK/OS, `settings.xml`/profile configurations, and environment variables permitted to affect the POM.

**Step 5 — Fix the right source and re-measure.**

Do not edit the effective POM file. Fix declarations in the parent/child POM, BOM, or **active** profile, regenerate the output, and run appropriate builds/tests. If the build command still behaves unexpectedly, also inspect actual plugin settings and values passed via CLI.

## 11. Common Errors and Causes

| Symptom | Likely Cause to Check | How to Handle |
| --- | --- | --- |
| `No plugin found for prefix 'help'` | Plugin prefix cannot resolve or plugin repository is unreachable | Use full coordinates `org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom`; check network/repository |
| `Non-resolvable parent POM` | Wrong parent coordinates, `relativePath`, parent not downloaded/installed, or unreachable repo | Verify `<parent>` and file paths; check Maven repositories |
| Effective POM file does not appear | Wrong `-Doutput` path, missing write permissions, command failed, or wrong directory | Check exit code; use a simple path and check the actual directory |
| Child POM lacks `groupId/version` yet builds cleanly | Parent supplies those fields | Check `project/groupId` and `project/version` in effective POM |
| Compiler plugin version differs from expectations | `pluginManagement`, parent POM, another plugin version, or lifecycle config | Compare `build/plugins` and `build/pluginManagement` with `verbose` |
| JUnit is in management, yet tests do not find it | JUnit not actually declared in `dependencies` or wrong scope | Check direct dependencies; run `dependency:tree` |
| Profile configured, yet property does not appear | Profile is not activated or another condition governs it | Run `help:active-profiles`; try `-Pdev` |
| Child property differs from parent | Child overrode parent value or a profile changed it | Trace origin and configuration order across relevant POMs |
| Plugin parameter value missing from XML | Plugin has internal defaults not always materialized as XML | Read plugin descriptor/docs and goal execution logs |
| Two machines produce different effective POMs | Different Maven/JDK versions, profile auto-activation, settings, or CLI flags | Record versions and context; compare outputs under identical conditions |
| Effective POM looks right, yet build fails | Valid effective POM does not prove code/tests/repositories/permissions are valid | Run `validate`/`test`/`verify` and read actual errors |
| Effective POM file accidentally committed | Diagnostic output written into source tree shows up as untracked file in Git | Remove from commit; write to temp output path or add appropriate ignore rule |

## 12. Limitations to Keep in Mind When Interpreting Results

1. **The Effective POM is not a verbatim copy of parent and child POMs.** It is a computed result and can be much longer because it includes defaults, managed blocks, and resolved values.
2. **Not all environment differences appear in the Effective POM.** Settings, repository mirrors, certificates, credentials, actual JDK, cache state, and runtime plugin parameters may require other tools.
3. **It is not a complete dependency tree.** The Effective POM represents declared/managed dependencies; inspecting transitive resolution and concrete scopes requires `dependency:tree`, whose output itself depends on resolution.
4. **It does not prove a build succeeds.** Generating an effective POM does not substitute for `mvn test` or `mvn verify`.
5. **It does not exhaustively explain merge mechanics.** `-Dverbose` helps trace origins, yet when multiple sources merge, you still must read the participating POMs.
6. **It does not mean "everything is frozen."** If profiles, JDK, settings, CLI flags, or plugin versions change, behavior can change even when source POMs stay untouched.
7. **It never replaces source POMs.** Never treat generated `effective-pom.xml` as an editable source POM; update parent/child POMs, profiles, and dependency/plugin management at the source.
8. **Do not share logs/configs externally by default.** The effective POM can expose internal repository URLs, organization metadata, and sensitive property values if interpolated into configuration. Review and redact before sharing.

### Effective POM vs. Effective Settings

- `mvn help:effective-pom`: focuses on the **project model** after inheritance, interpolation, and active profiles.
- `mvn help:effective-settings`: focuses on **effective Maven settings** after merging global/user settings, such as mirrors, proxies, servers, and related configuration. Be careful exporting/sharing settings as they may involve secrets.
- `mvn help:active-profiles`: identifies which profiles are active in the current run context.
- `mvn dependency:tree`: inspects the resolved Maven dependency tree.

Pick the right tool for the question at hand; do not use a single effective POM file to draw conclusions about all four types of information.

## 13. Exercise: Verifying Inheritance with Actual Output

Using both POMs from section 4. After creating the files and changing into `app`:

1. Run `mvn help:effective-pom -Doutput=effective-default.xml` and open the file.
2. Verify the module has coordinates `com.example.training:training-app:1.0.0` even though the child POM does not directly write `groupId` and `version`.
3. Find `maven.compiler.release`, verifying `17` comes from the parent.
4. Find `demo.label`, verifying the child's `child-value` replaces `parent-value`.
5. Find `junit-jupiter` in both `dependencies` and `dependencyManagement`, verifying `5.11.4` is applied; distinguish management from usage declaration.
6. Find `maven-compiler-plugin` in `build/plugins` and `pluginManagement`, checking version `3.14.1`.
7. Re-run with `-Dverbose=true`, identifying the origin of key elements via comments.
8. Also generate `effective-dev.xml` with `-Pdev` and verify property `demo.mode=development`.
9. Run `mvn -B -ntp clean package` followed by `java -cp target/classes com.example.training.App`; if the build succeeds, Java stdout is `Effective POM demo`.
10. Try changing one property in the **child POM**, re-run Help Plugin, and confirm the output reflects the new configuration. Revert the test edit if used purely for learning.

**Completion criterion:** You can point out the *effective value*, the *XML branch where it appears*, the *source POM/profile providing the value*, and the *command to re-verify*. That is how to use the Effective POM to verify Maven configuration after inheritance with solid evidence.

## Official Documentation

- [Apache Maven — Introduction to the POM (Super POM, inheritance, interpolation)](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven Help Plugin — help:effective-pom parameters](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Help Plugin — Usage](https://maven.apache.org/plugins/maven-help-plugin/usage.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
