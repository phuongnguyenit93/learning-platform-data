# Invoking Maven Plugins by Prefix or Full Versioned Coordinates

## 1. Reading a Maven Command Correctly

In a Java project, Maven uses **plugins** to perform specific tasks such as compiling, testing, packaging, checking dependencies, or generating reports. Each plugin can provide one or more **goals** (the units of work executed by the plugin).

The following three commands look similar in form but carry different meanings:

```bash
mvn package
mvn dependency:tree
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

- `mvn package` instructs Maven to run up to the **`package` phase of the build lifecycle**. Which plugin goals execute depends on packaging, phase bindings, and POM configuration.
- `mvn dependency:tree` invokes the **`tree` goal of a plugin** using the short prefix `dependency`. Maven must resolve which plugin this prefix points to and which version to use.
- `mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree` directly invokes the **`tree` goal of Maven Dependency Plugin version `3.6.1`**, using the full plugin identifier.

The last two commands may both print the project's dependency tree, but only when the short command actually resolves to the **same plugin and same version** can we fairly compare behavior under the same configuration. The goal name `tree` alone does not specify a plugin version.

Key point: **phases belong to a lifecycle; goals belong to a plugin; a prefix is a shorthand name used to look up a plugin; full coordinates pinpoint both the plugin and its version**.

## 2. Syntax for Invoking Plugins from the Command Line

### 2.1. Short Form: `prefix:goal`

```text
mvn <prefix>:<goal>
```

Examples:

```bash
mvn dependency:tree
mvn help:effective-pom
mvn compiler:compile
```

Here:

- `dependency` maps to the plugin with `artifactId` `maven-dependency-plugin`.
- `help` maps to `maven-help-plugin`.
- `compiler` maps to `maven-compiler-plugin`.
- `tree`, `effective-pom`, and `compile` are **goal names** of those respective plugins, not mandatory Maven phases.

Short names are convenient for daily work and easy to remember. In return, Maven must perform two steps: look up the plugin from the prefix and determine the plugin version to run. The outcome can depend on the effective POM, user machine settings, repository metadata, and local repository state.

### 2.2. Full Versioned Form: `groupId:artifactId:version:goal`

```text
mvn <groupId>:<artifactId>:<version>:<goal>
```

Example using a Maven Dependency Plugin version with published release documentation:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Breaking down each part:

| Component | Value in Example | Role |
| --- | --- | --- |
| `groupId` | `org.apache.maven.plugins` | Group publishing the plugin |
| `artifactId` | `maven-dependency-plugin` | Artifact name of the plugin |
| `version` | `3.6.1` | Plugin version requested to run |
| `goal` | `tree` | Dependency tree analysis task |

Colons separate the **plugin coordinates and goal**. This is not a file path, nor is it a dependency added to the application. Maven downloads/resolves the plugin and its required components to execute the goal according to the POM and repository settings.

Maven also supports `groupId:artifactId:goal` without specifying a version directly in the command. However, if the goal is to lock down a specific plugin release, use all **four parts**, or manage the plugin version consistently in the POM.

**Version `3.6.1` here is solely for a reproducible example with its own documentation page**. In real usage, choose a plugin version supported by your project and check Maven/JDK requirements and team update policies.

### 2.3. Do Not Confuse a Prefix with an artifactId or Phase

`maven-dependency-plugin` is the `artifactId`, while `dependency` is the prefix. `mvn maven-dependency-plugin:tree` is not a reliable substitute for `mvn dependency:tree`: the prefix resolver looks up **prefix mappings**, rather than accepting every `artifactId` directly.

`mvn compile` requests running the `compile` phase. `mvn compiler:compile` invokes the plugin's compile goal; the two commands are related in a typical Java project, yet not equivalent in every POM. A phase may include other goals and preparatory steps before it.

## 3. How Does Maven Find a Plugin When Using a Prefix?

A prefix is a **mapping from a short name to `groupId:artifactId`**. When you invoke `mvn dependency:tree`, Maven must locate the plugin associated with `dependency` before it can run the `tree` goal.

### 3.1. Naming Conventions Help Identify It, but Metadata Drives Resolution

Official Maven plugins generally follow the naming pattern `maven-<prefix>-plugin`. Third-party plugins typically follow `<prefix>-maven-plugin`. For example, `maven-dependency-plugin` normally uses the prefix `dependency`.

A plugin can declare a custom prefix. When a plugin is published, prefix mapping information is provided via **plugin group metadata in the repository**, which Maven queries and caches in the local repository. Therefore, do not assume every plugin's prefix equals the part left after stripping "maven" and "plugin".

During resolution, Maven inspects project configuration and looks up plugin metadata in configured groups using permitted repositories. If no mapping is found, Maven may report an error:

```text
No plugin found for prefix '...' in the current project and in the plugin groups ...
```

The line above is an **illustrative error pattern**, not a fixed full log. Causes can include a misspelled prefix, missing plugin group, unreachable metadata, blocked repository/proxy, or machine configuration differences.

### 3.2. Plugin Groups Searched by Default

In Maven, two groups are searched by default for prefix commands:

- `org.apache.maven.plugins`: official plugins such as Compiler, Surefire, Dependency, and Help.
- `org.codehaus.mojo`: community plugin group supported by Maven for prefix lookup.

If you use a plugin from another third-party group and want to invoke it by prefix, you can add that group in `settings.xml`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <pluginGroups>
        <pluginGroup>com.example.build.plugins</pluginGroup>
    </pluginGroups>
</settings>
```

This is a **configuration template**; `com.example.build.plugins` is a hypothetical group name and does not represent a runnable plugin. Personal `settings.xml` usually resides in the user's `.m2` directory. Do not place `pluginGroups` inside `pom.xml`.

Group order can affect the outcome if multiple plugins declare the same prefix. Hence, shortening commands by adding too many plugin groups can cause collisions or make it harder to verify which plugin actually ran. For rarely used or third-party plugins, writing full coordinates is often easier to audit.

**Do not equate `pluginGroups` with `pluginRepositories`:** `pluginGroups` tells Maven **which groups to search for prefixes**; `pluginRepositories` and repository/mirror settings tell Maven **where to fetch plugin artifacts and metadata**. Adding a plugin group does not grant repository access, and declaring a repository does not add every group to the prefix search list.

## 4. Hands-on Example: Same Goal, Two Ways to Invoke It

Create an empty directory and place the following `pom.xml` at its root. This is a usable Maven POM for running the Dependency Plugin; no Java code is needed to demonstrate dependency inspection, since the focus is **Maven command syntax**.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>plugin-cli-demo</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation:

- The project has a sample dependency with `scope=test`. The `tree` goal displays resolved dependencies, including actual transitive relationships.
- `maven-dependency-plugin` is declared under `build/plugins` with version `3.6.1`. That is one way to keep the plugin version stable when invoked directly by prefix.
- There is no `<executions>` element binding this plugin to a phase; declaring the plugin here **does not make the `tree` goal run automatically on every `mvn package`**.

From the directory containing the POM, run:

```bash
mvn dependency:tree
```

Then run the same goal using pinned coordinates:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

In this example, both commands target **Maven Dependency Plugin `3.6.1` and goal `tree`**. The displayed tree can span multiple lines due to transitive dependencies; avoid asserting a fixed stdout string without locking repository state and all project dependencies.

Next, try goal-specific parameters:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -DoutputType=dot -DoutputFile=dependencies.dot
```

In this plugin version, `outputType=dot` requests rendering the dependency tree in DOT format, and `outputFile=dependencies.dot` writes that content to a file in the project directory. These are parameters of the **`tree` goal**, not options applicable to every Maven plugin. Each parameter's allowed values must be checked in the documentation for the specific goal and version in use.

If Maven Wrapper is set up for the project, replace `mvn` with `./mvnw` on Linux/macOS or `.\mvnw.cmd` on Windows PowerShell. Wrapper manages the **Maven version running the command**; it does not pin the version of every invoked plugin.

## 5. Pinning Versions in the POM and the Effect of Full Commands

### 5.1. Why Do Short Commands Need a Version Strategy?

The command `mvn dependency:tree` contains no plugin version. Maven resolves the version from the effective POM configuration (when properly declared) or through plugin resolution rules. If the project does not explicitly manage versions, runs in different environments may select different versions and hit differences in goals, parameters, outputs, or runtime requirements.

To improve reproducibility, Maven recommends declaring **plugin versions** in the POM, typically managed centrally via `build/pluginManagement` in a parent POM. The snippet below is a **POM fragment**, placed inside `<build>`:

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

`pluginManagement` manages versions/configurations for plugins used by modules, but **does not force a goal to execute in a phase**. If a plugin needs to participate in the lifecycle, you must understand how it is applied, whether it has default lifecycle bindings for the packaging, and whether `<executions>` are required. Do not treat "declared in `pluginManagement`" as proof that a goal executed.

In the lab in section 4, we declared the plugin directly under `<build><plugins>` so the used plugin and its version are immediately clear. In a multi-module project, version management can be moved to the parent to avoid inconsistent declarations across modules.

### 5.2. When the Command Specifies a Version, Which Version Does Maven Run?

If a user runs:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

then the requested plugin version to execute is **`3.6.1`**. Do not assume Maven will replace it with a different version from `pluginManagement`. Plugin configuration in the POM can still influence matching goal behavior, but the **version coordinate on the command line** is an explicit request for that plugin artifact.

You can test a newer version on the command line, but verify compatibility before adopting it in official workflows. If CI must reproduce builds reliably, record the Maven/Wrapper version, plugin versions, effective POM, and repositories used.

Another point: **pinning plugin versions alone does not make an entire build strictly reproducible**. Results also depend on dependencies, JDK version, configuration parameters, plugin dependencies, repository mirrors, snapshot artifacts, and the runtime environment.

## 6. Distinguishing Direct Goal Calls from Lifecycle Phases

Look at these commands:

```bash
mvn test
mvn surefire:test
mvn package
mvn dependency:tree
```

`mvn test` executes the phases up to `test` in the project lifecycle; for a Java project, this typically includes processing resources, compiling main code, compiling tests, and running tests. `mvn surefire:test` invokes only the Surefire Plugin goal. A direct goal invocation may skip preparatory steps that earlier lifecycle phases would run, so if test classes are not compiled yet, behavior can differ.

`mvn package` packages the project according to its packaging type and goals bound up to `package`. `mvn dependency:tree` only requests dependency analysis; it is **not implicitly equivalent to packaging, compiling, or running tests**.

Some plugin goals are designed to be run directly, some have prerequisites from prior build steps, and some may trigger/fork a lifecycle per goal metadata. Thus, there is no universal rule across all plugins that "calling a goal executes strictly one step and cannot trigger another phase". Check the **Attributes / Requires Project / Requires Dependency Resolution / Executes Phase** section of the specific goal's documentation.

To run multiple targets in one command, Maven executes the listed targets in order:

```bash
mvn clean package
mvn package org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

The second command requests packaging first and then running the `tree` goal. However, do not rely on arbitrary combinations as a workaround for every error: phase structure, goal bindings, and input prerequisites still need to be understood and verified.

## 7. Passing Parameters to Plugins from the CLI

Maven lets you pass **user properties** via `-Dkey=value`. A plugin goal can expose parameters bound to those properties. For example, with Dependency Plugin `3.6.1`:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -Dscope=compile
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -DoutputType=dot
```

Here `scope` filters dependency scope, while `outputType` changes output formatting. Neither command modifies the dependencies declared in the POM.

**Do not mechanically guess property names from parameter names**: many plugins use distinct property names, sometimes with custom prefixes. Before using a `-D` flag, check the exact goal/version documentation or run the help goal:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-dependency-plugin -Dgoal=tree -Ddetail
```

This invokes the **Maven Help Plugin** to inspect the plugin/goal description; it must also be resolved and downloaded by Maven if not cached. For projects requiring strict pinning of every tool run on CI, you can pin the Help Plugin version as well when running diagnostics.

Options like `-B` (batch mode) or `-o` (offline mode) are general Maven CLI options; they differ from `-DoutputType=dot`, which is understood by a specific plugin goal.

## 8. Usage in Multi-Module Projects and CI

In a multi-module Maven reactor, running a goal at the parent may execute that goal across multiple modules depending on the goal's characteristics and reactor structure. To target a single module:

```bash
mvn -pl :service-api org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

`:service-api` here is a **hypothetical artifactId** and should be replaced with the module's actual artifactId. `-pl` selects the module; when dependent modules in the same reactor must also be built, `-am` can include those required modules, though which goals run on which modules depends on the plugin and project model.

In CI, commands with explicit versions are easier for reviewers to read and audit. However, you do not have to write full GAV coordinates for *every* goal if the parent POM already manages plugin versions properly and the pipeline is controlled. A practical strategy:

- **Routine development:** use short commands like `mvn dependency:tree` when the POM manages versions.
- **CI scripts, rarely run plugins, or debugging version mismatches:** prefer declaring versions in the POM or using explicit `groupId:artifactId:version:goal` coordinates.
- **Third-party plugins:** verify plugin group, source, repository policy, and release details; never run plugins from untrusted sources just because coordinates can be typed.

Plugins are **executable code running during the build**, so treat plugin or repository changes in pull requests as changes impacting the CI environment. Version pinning helps control changes, alongside controlling artifact sources and access to tokens/secrets.

## 9. Diagnosing Common Errors

| Symptom | Possible Cause | Check and Resolution |
| --- | --- | --- |
| `No plugin found for prefix ...` | Wrong prefix, missing plugin group, unreachable metadata | Check official prefix, `settings.xml`, repository/proxy; try verified full plugin coordinates |
| `Plugin ... could not be resolved` | Plugin or version absent from allowed sources, network/mirror or cache issue | Inspect GAV/version, `pluginRepositories`, mirrors, root log error; do not randomly switch to unapproved versions |
| Goal does not exist | Misspelled goal name or goal absent in running version | Open docs for the exact version, list goals, and try Help Plugin |
| Same `prefix:goal` behaves differently on machine A vs. B | Different versions, effective POM, profiles, settings, or repository metadata | Compare Maven versions, plugin configs, `mvn help:effective-pom`, and plugin resolution logs |
| Full command works, short command fails | Prefix mapping or plugin group unresolved even though artifact can download by GAV | Check prefix metadata, plugin groups, and settings; consider GAV in CI |
| Direct goal fails due to missing outputs | Goal requires previously generated classes/resources/test outputs | Run an appropriate phase like `mvn test`/`mvn package` first, or use the lifecycle properly |
| Plugin loads but `-D` parameter has no effect | Wrong user property name or wrong goal version | Check "User Property" in docs for the exact version; inspect effective POM and goal config |
| `-o` fails even though app dependencies are cached | Plugins, plugin dependencies, or required metadata are missing from the local repository | Populate cache properly in an online environment; do not treat app dependencies as the entire build input |

When detailed logs are needed, Maven provides `-X` for diagnostic output. Remember that debug logs may contain internal URLs or environment details; handle logs according to project security policies.

## 10. Checklist for Reading and Writing a Plugin Command

When encountering a Maven command in a README or pipeline, identify in order:

1. **What precedes the colon?** `dependency` is a prefix, while `org.apache.maven.plugins:maven-dependency-plugin:3.6.1` explicitly identifies the plugin by GAV.
2. **Which goal is requested?** `tree` is dependency analysis; you cannot assume it compiles, tests, or packages without reading the goal description.
3. **Where does the plugin version come from?** Specified in the command, in the POM/parent POM, or resolved from a repository?
4. **Where is the plugin resolved from?** Are prefix lookup groups, `pluginRepositories`, settings, mirrors, and local repository state appropriate?
5. **Does the goal need a POM or prior build outputs?** Check the specific goal documentation; `dependency:tree` requires a Maven project, while other goals may have different requirements.
6. **Do CLI flags belong to Maven or the goal?** Verify exact `-D` property names in the plugin version's docs.
7. **Is the command reproducible on another machine or CI?** Pin plugin and Maven versions as needed, control repositories, and verify in a clean environment.

Writing commands to fit your needs:

```bash
# Concise for everyday work in a project with managed plugin versions
mvn dependency:tree

# Explicit plugin, version, and goal for unambiguous comparison
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree

# Explicit version and goal parameters for a specific output
mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree -DoutputType=dot -DoutputFile=dependencies.dot
```

Run commands in the directory containing `pom.xml`, with Maven and repository access properly configured. Versions in the examples illustrate syntax confirmed by official documentation; when upgrading a plugin version, re-verify compatibility and goal parameters.

### Official References

- [Apache Maven — Introduction to Plugin Prefix Resolution](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Guide to Developing Java Plugins, Goal Invocation Syntax](https://maven.apache.org/guides/plugin/guide-java-plugin-development)
- [Apache Maven Dependency Plugin 3.6.1 — tree goal](https://maven.apache.org/plugins-archives/maven-dependency-plugin-3.6.1/tree-mojo.html)
- [Apache Maven — Guide to Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
