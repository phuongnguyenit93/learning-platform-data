# Declaring Verification Plugins and Analysis-Only Dependencies

In a Java project, quality verification tools are typically integrated through a build tool such as Gradle or Maven. It is necessary to distinguish build plugins from application dependencies: plugins and analysis libraries serve the build, testing, or code analysis process; they generally do not need to appear in the application's runtime classpath or deployment package. Declaring them in the right place lets the pipeline run the required rules without bloating runtime dependencies, causing version conflicts, or shipping development tools into production.

In a continuous code quality evaluation workflow, teams may integrate Checkstyle, PMD, SpotBugs, Error Prone, or scanners such as SonarScanner. Each tool has its own way of declaring plugins, engines, rule sets, and extensions. What matters is managing plugin versions and engine versions separately, understanding which classpath dependencies are resolved onto, and tying analysis results to the exact commit, test reports, and quality gate.

## 1. Distinguishing Build Plugins, Analysis Engines, and Application Dependencies

A Java project can contain several categories of components:

| Component | Purpose | Example Declaration Location |
|---|---|---|
| Build plugin | Adds tasks or integrates tools into the build lifecycle | `plugins {}` in Gradle; `<build><plugins>` in Maven |
| Analysis engine | Performs code checks or supplies the analyzer for a plugin | Dedicated configurations such as `checkstyle`, `pmd`, `errorprone`; dependencies inside a Maven plugin |
| Rule set or analyzer extension | Adds rules or detectors to an engine | Plugin-specific configurations such as `spotbugsPlugins` or `<plugin><dependencies>` |
| Application dependency | Provides APIs and libraries used by production code | `implementation`, `api`, `runtimeOnly` in Gradle; `<dependencies>` in Maven |
| Compile-only dependency | Provides types or annotations for the compiler without being needed at runtime | `compileOnly` in Gradle; `provided` in Maven |
| Test suite dependency | Used when compiling or running tests | `testImplementation`, `testRuntimeOnly` in Gradle; `test` scope in Maven |

Just because a library is used by an analysis tool does not mean it must be declared in application dependencies. A plugin can create its own classpath and automatically load the engine or extension. If an analysis library is mistakenly placed in `implementation` or Maven's default dependencies, it may enter the runtime classpath or deployment artifact even though the application does not need it.

### Three Layers to Identify

1. **Plugin:** integrates the tool into Gradle or Maven, creating tasks, goals, or attaching checks to the lifecycle.
2. **Engine and rules:** performs the analysis, such as the Checkstyle check suite or SpotBugs engine.
3. **Application code:** source code and dependencies genuinely required to compile, test, or run the product.

A plugin can manage its engine in a separate classloader. Some plugins also require additional dependencies to recognize annotations or extend rules. Consult the specific plugin's documentation to see which configurations are created and which classpath receives dependencies.

## 2. Rules for Choosing Where to Declare Dependencies

Before adding a dependency, identify the stage at which it is used:

- If it adds tasks or integrates with the build tool, declare the plugin in the plugin configuration.
- If it is an engine or extension loaded only by the analysis tool, use the plugin's dedicated configuration or dependencies nested inside the Maven plugin declaration.
- If source code directly references types or annotations in the library, use a scope matching compile and runtime needs; typically `compileOnly` or `provided` if the library is not needed at runtime.
- If it is used only by tests, place it in the test configuration.
- If the application actually calls the library's API at runtime, declare the appropriate runtime dependency.

For example, a project using SpotBugs to analyze bytecode might need the SpotBugs plugin and an additional detector. That detector belongs to the SpotBugs environment, not the application's business libraries. Meanwhile, if source code uses annotations from `spotbugs-annotations`, the compiler needs to see those annotations; the dependency can be declared `compileOnly` if the annotations are not needed at runtime.

Do not choose a scope simply to shorten the dependency tree. Scopes must reflect how code or tools actually use the library.

## 3. Gradle: Declaring Verification Plugins

Gradle provides the Plugin DSL to declare build plugins with explicit IDs and versions. Standard plugins `java`, `checkstyle`, and `pmd` are provided by Gradle; external plugins such as SpotBugs, Error Prone, or SonarQube must be declared by ID and compatible version.

Example with `build.gradle.kts`:

```kotlin
plugins {
    java
    checkstyle
    pmd
    id("com.github.spotbugs") version "<spotbugs-gradle-plugin-version>"
    id("net.ltgt.errorprone") version "<errorprone-gradle-plugin-version>"
    id("org.sonarqube") version "<sonarqube-gradle-plugin-version>"
}
```

The angle-bracketed strings are placeholders to be replaced with versions selected and verified for compatibility by the project. Do not use `latest.release` or omit versions in build configurations where reproducible results are needed. The Plugin DSL makes plugin management clearer than manual declarations in `buildscript`.

### Managing Plugin Sources

In `settings.gradle.kts`, you can declare where Gradle resolves plugins:

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

Add only repositories approved by the organization. If an internal repository is used, ensure plugins and dependencies are proxied or controlled according to software supply chain policies.

### Multi-Module Projects

For multi-project builds, plugin versions can be declared centrally at the root using `apply false`, then applied in modules that need verification. This structure prevents each module from picking a different version.

```kotlin
plugins {
    id("com.github.spotbugs") version "<spotbugs-gradle-plugin-version>" apply false
    id("org.sonarqube") version "<sonarqube-gradle-plugin-version>" apply false
}
```

Submodules apply the plugin using the ID managed at the root. If all modules must follow the same rules, use convention plugins or centralized configuration to reduce drift. If modules differ in language, artifact type, or risk, define the application scope explicitly rather than mechanically applying plugins across the entire repository.

## 4. Gradle: Declaring Engines and Analysis-Only Dependencies

Gradle plugins often create dedicated configurations to load engines or extensions. These configurations are separate from the application's `implementation` and `runtimeOnly`.

### Checkstyle and PMD

Gradle's `checkstyle` and `pmd` plugins provide corresponding verification tasks and configurations. Engine versions, rule sets, and configuration files can be set:

```kotlin
checkstyle {
    toolVersion = "<checkstyle-engine-version>"
    configFile = rootProject.file("config/checkstyle/checkstyle.xml")
}

pmd {
    toolVersion = "<pmd-engine-version>"
    ruleSetFiles = files("config/pmd/ruleset.xml")
    ruleSets = emptyList()
}
```

`toolVersion` specifies the engine used by the task. Configuration files and rule sets should be managed in the repository so reviewers know which criteria apply to a commit. If a custom rule module is needed, add it to the configuration supported by the Checkstyle or PMD plugin after verifying the plugin loading mechanism for the version in use.

### SpotBugs and Additional Detectors

SpotBugs analyzes Java bytecode to find potential bugs. The Gradle plugin integrates SpotBugs tasks into the build; the Gradle plugin version and SpotBugs engine version are two separate concepts.

Illustrative example:

```kotlin
spotbugs {
    toolVersion.set("<spotbugs-engine-version>")
}

dependencies {
    // Extension loaded by SpotBugs, not an application runtime dependency.
    spotbugsPlugins("com.example:custom-spotbugs-detector:<detector-version>")
}
```

The `spotbugsPlugins` configuration is provided by the SpotBugs plugin for detector extensions. Configuration names and DSL syntax can depend on the plugin version; check the corresponding documentation before applying. If there are no additional detectors, this dependency does not need to be declared.

### Error Prone

Error Prone checks Java code during compilation through compiler integration. With the corresponding Gradle plugin, the engine is typically declared in the `errorprone` configuration:

```kotlin
dependencies {
    errorprone("com.google.errorprone:error_prone_core:<errorprone-engine-version>")
}
```

This dependency serves compiler analysis. It should not be placed in `implementation` merely so the compiler can run Error Prone. The plugin configures the compiler task using its own mechanism. Check the compatibility matrix across the plugin, Error Prone version, JDK, and Gradle before upgrading.

### Annotations Used by Source Code

If source code directly uses annotations from an analysis library, that is a compile-time requirement of the source code. Example:

```kotlin
dependencies {
    compileOnly("com.github.spotbugs:spotbugs-annotations:<annotations-version>")
}
```

`compileOnly` lets the compiler find the annotations without adding the library to the runtime classpath by default. If the application or framework actually reads the annotations at runtime, this scope is unsuitable; runtime needs must be re-evaluated. The annotations dependency is also distinct from the SpotBugs engine: one provides types for source code, while the other performs analysis.

## 5. Gradle: Integrating Tasks and Reports into the Build Lifecycle

The goal is for checks to be invoked consistently locally and in CI. Checkstyle and PMD plugins typically integrate tasks into the `check` lifecycle; the SpotBugs plugin may attach tasks to verification depending on version and configuration. Error Prone typically runs during compilation. Scanners such as SonarQube have dedicated analysis tasks.

Common verification commands:

```bash
./gradlew clean check
./gradlew <analysis-task>
```

The analysis task name depends on the plugin and version. Confirm actual tasks via the project's Gradle task list and plugin documentation. If CI runs only `build` and the analysis task is not wired into that lifecycle, reports may not be generated. You can create an aggregate verification task or explicitly invoke required tasks in the pipeline.

### Reports and Failure Conditions

Each tool has its own report formats and properties. Configure at a minimum:

- Machine-readable reports such as XML or SARIF if supported by the tool.
- HTML reports for reviewers to inspect conveniently when needed.
- Stable file locations in the build directory for CI artifact collection.
- Error or warning handling rules appropriate to the adoption stage.
- Baselines or suppressions with rationale and review if supported by the tool.

Do not configure all warnings as blocking errors right when introducing a tool into a codebase with high existing technical debt. You can start by capturing a baseline, gating new code, and then tightening strictness based on data and remediation capacity. However, critical bugs or security issues must adhere to the project's risk policy.

## 6. Maven: Declaring Verification Plugins in the Build

In Maven, build plugins are declared inside `<build><plugins>`. Versions can be managed centrally under `<pluginManagement>` in a parent POM, and the plugins actually applied are then declared in `<plugins>`.

Example with Checkstyle:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-checkstyle-plugin</artifactId>
      <version>${checkstyle-maven-plugin.version}</version>
      <configuration>
        <configLocation>config/checkstyle/checkstyle.xml</configLocation>
        <consoleOutput>true</consoleOutput>
        <failOnViolation>true</failOnViolation>
      </configuration>
      <executions>
        <execution>
          <id>check-source-style</id>
          <phase>verify</phase>
          <goals>
            <goal>check</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

The example uses a property to manage the version; the property must be defined in `<properties>` or the parent POM. Binding the goal to the `verify` phase lets `mvn verify` invoke the check as part of the lifecycle. Projects can also invoke goals directly to run in a separate step.

### Distinguishing Project Dependencies and Plugin Dependencies

Maven has two locations that are easy to confuse:

```xml
<dependencies>
  <!-- Dependencies of application or test code -->
</dependencies>

<build>
  <plugins>
    <plugin>
      <groupId>...</groupId>
      <artifactId>...</artifactId>
      <version>...</version>
      <dependencies>
        <!-- Dependencies for the plugin itself and its extensions -->
      </dependencies>
    </plugin>
  </plugins>
</build>
```

Project-level `<dependencies>` participate in the application's classpath according to the chosen scope. `<dependencies>` inside a plugin declaration are resolved for the plugin realm, serving that plugin and its extensions. Do not move application dependencies into plugin dependencies just to keep them out of runtime; likewise, do not place analysis engines at the project level if the plugin already provides a dedicated dependency mechanism.

## 7. Maven: Adding Extensions for Analysis Tools

Some tools allow adding detectors or rule extensions by declaring dependencies inside the plugin. Conceptual example with the SpotBugs Maven Plugin:

```xml
<plugin>
  <groupId>com.github.spotbugs</groupId>
  <artifactId>spotbugs-maven-plugin</artifactId>
  <version>${spotbugs-maven-plugin.version}</version>
  <configuration>
    <effort>Max</effort>
    <threshold>Low</threshold>
  </configuration>
  <dependencies>
    <dependency>
      <groupId>com.example</groupId>
      <artifactId>custom-spotbugs-detector</artifactId>
      <version>${custom-spotbugs-detector.version}</version>
    </dependency>
  </dependencies>
  <executions>
    <execution>
      <phase>verify</phase>
      <goals>
        <goal>check</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

The detector dependency here belongs to the SpotBugs plugin, not project dependencies. The example uses illustrative artifact coordinates; replace them with an actual extension supported by the plugin version. Not every rule library is compatible with every engine. If a tool does not support extensions this way, use its official configuration mechanism.

### Other Plugins

Maven can integrate PMD, Checkstyle, SpotBugs, and other tools using their respective plugins. When selecting a plugin:

- Declare the plugin version explicitly.
- Determine whether goals are invoked directly or bound to phases.
- Keep rule sets in the repository and version them alongside code.
- Configure report outputs so CI can collect them.
- Check whether the plugin manages the engine itself or requires separate dependency declarations.
- Review how the plugin handles existing findings, baselines, and errors during analysis.

Do not assume all Maven plugins share the same XML structure or goal names. Use the documentation for the exact artifact and version declared.

## 8. Java Dependency Scopes: `implementation`, `compileOnly`, `annotationProcessor`, and `test`

In Gradle, application dependency scopes determine whether a dependency participates in the compile classpath, runtime classpath, or test classpath. These scopes are distinct from configurations created by analysis plugins.

| Configuration | Primary Purpose | Should It Be Used for an Analysis Engine? |
|---|---|---|
| `implementation` | Application dependency needed at compile time and runtime | Only if the application actually uses the library at runtime |
| `api` | Dependency exposed through the API of a library module | Do not use merely to run a scanner |
| `runtimeOnly` | Dependency needed only to run the application | Do not use for build-only tools |
| `compileOnly` | Dependency needed at compile time but absent from the default runtime classpath | Can be used for annotations/types referenced by source but not needed at runtime |
| `annotationProcessor` | Annotation processor running during compilation | Used for processors that generate or check code at compile time |
| `testImplementation` | Dependency needed to compile and run tests | Used if tests directly use the library |
| Plugin configuration | Dependency or extension loaded by an analysis plugin | Usually the right place for analyzer engines and detectors |

In Maven, common scopes include `compile`, `runtime`, `provided`, `test`, and `annotationProcessorPaths` on the Maven Compiler Plugin. The `provided` scope is usually present at compile and test time but is not packaged like a regular runtime dependency. Read the project's packaging and classloader setup before concluding a library cannot appear in the final product.

### Annotation Processors Differ from Analyzer Plugins

An annotation processor can generate source code or bytecode during compilation, such as a processor generating code from annotations. It is declared in Gradle's `annotationProcessor` or Maven Compiler Plugin's processor path configuration. An analyzer like SpotBugs typically runs in a separate verification step on bytecode. Although both serve the build, they have different lifecycles and classpaths.

If a processor is also referenced by application code or needed at runtime, analyze each role separately. Do not habitually move every annotation-related dependency into `implementation`.

## 9. Version Management and Compatibility

Plugins, engines, rule extensions, and the JDK can have independent release cycles. Upgrading one component can change analysis behavior, finding counts, or the ability to run on the current JDK.

Teams should separately manage:

- Gradle or Maven version.
- Build plugin version.
- Analysis engine version.
- Rule extension or custom detector version.
- JDK version used to run the build and the application's source/target compatibility version.
- Rule set and quality profile configuration version.

With Gradle, a version catalog can centralize plugin and dependency versions; dependency locking and dependency verification help control resolution. With Maven, properties or a parent POM can manage plugin versions while controlling dependencies via dependency management. These mechanisms support reproducibility, though they must be configured and updated intentionally.

Before upgrading, check the vendor compatibility matrix, test on a separate branch, compare before/after reports, and record rule or metric calculation changes. Do not treat every new finding after an upgrade as a new source bug when the cause may be the engine or profile.

## 10. Integrating with CI and Quality Gates

Plugins declared in the build only add value when the pipeline actually runs the corresponding tasks or goals and collects reports. A Java workflow may include:

1. Check out the exact commit and prepare the JDK and build tool.
2. Restore dependencies according to the lockfile or managed configuration.
3. Compile code; Error Prone or compiler-attached checks can run in this step.
4. Run unit tests and generate coverage reports.
5. Run Checkstyle, PMD, SpotBugs, and additional analysis tasks per project configuration.
6. Run an aggregate scanner if present, importing coverage and Git metadata.
7. Collect XML, HTML, SARIF, or tool-supported formats.
8. Evaluate the quality gate and publish PR status.

Exact placement depends on the tool. For instance, Error Prone runs with compilation; SpotBugs typically needs compiled bytecode; a scanner importing coverage must run after coverage reports are generated. Independent steps can run in parallel, but all results must be tied to the same commit and configuration revision.

### Example CI Commands

Gradle:

```bash
./gradlew clean check
./gradlew <sonar-analysis-task>
```

Maven:

```bash
mvn --batch-mode clean verify
mvn --batch-mode <analysis-plugin-prefix>:<analysis-goal>
```

Placeholders must be replaced with actual project tasks or goals. If analysis is already bound to the `check` or `verify` lifecycle, a separate invocation may not be needed. Avoid running the same scanner twice with different configurations without a clear reason.

### Secrets and Connection Details

Analysis service tokens or repository access credentials must be supplied via the CI secret store or corresponding security mechanism. Never write tokens directly into `build.gradle`, `pom.xml`, rule set files, or logs. Non-sensitive properties such as project key, server URL, and report paths can be managed in project configuration; secrets should be injected at runtime with least privilege.

## 11. Inspecting Dependency Trees and Output Artifacts

After declaring plugins and dependencies, verify that they resolve onto the right classpaths. With Gradle, tasks like `dependencies` or `dependencyInsight` show a specific configuration. Inspect both application configurations and analyzer configurations.

Example:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration errorprone
```

Configuration names can differ by plugin. If verifying a SpotBugs extension dependency, inspect the corresponding configuration created by that plugin version.

With Maven, dependency tree can inspect project dependencies. Plugin dependencies are managed in the plugin realm and therefore do not necessarily appear in the application's dependency tree. Check plugin configuration and artifact download logs when needed.

Beyond the dependency tree, inspect the final artifact:

- The application JAR/WAR does not contain analysis-only engines or detectors if they are not needed at runtime.
- Annotation libraries in `compileOnly` or `provided` are handled according to the application contract.
- Analysis reports are stored in the build directory or artifact store, not accidentally packaged into the product.
- The dependency tree does not contain multiple conflicting engine versions pulled onto the same classpath by both the plugin and the project.

## 12. Common Declaration Mistakes

| Mistake | Consequence | How to Check or Fix |
|---|---|---|
| Adding an analysis engine to `implementation` | Engine may appear in runtime classpath or artifact | Move to the plugin's dedicated configuration if supported |
| Putting a plugin in project dependencies | Build tool does not apply the plugin as intended | Use the Plugin DSL or `<build><plugins>` |
| Confusing plugin version with engine version | Plugin downloads an incompatible engine or produces unexpected results | Manage and record the two versions separately |
| Using dynamic versions | Two CI runs may resolve different versions | Pin versions and use locking/verification where appropriate |
| Declaring an extension in the wrong configuration | Analyzer cannot load custom rules or detectors | Check configuration/plugin realm in documentation |
| Plugin not attached to the lifecycle | CI runs the build without generating analysis reports | Verify task/goal and execution phase |
| Rule set not committed or versioned | Local and CI may use different criteria | Manage configuration files in the repository |
| Writing tokens directly in build files | Secrets may leak via Git or logs | Use a secret store and protected environment variables |
| Disabling errors so the pipeline stays green | Important warnings are ignored | Apply a baseline, gate on new code, and require rationale for exceptions |

## 13. Java Configuration Review Checklist

- [ ] Verification plugins are declared in the correct plugin section of Gradle or Maven.
- [ ] Plugin, engine, and extension versions are managed explicitly.
- [ ] Analyzer-only dependencies reside in the corresponding configuration or plugin realm.
- [ ] Source dependencies needed for compilation are separated from engines running analysis.
- [ ] `implementation`, `runtimeOnly`, `compileOnly`, `annotationProcessor`, and test scopes reflect actual usage.
- [ ] Rule sets and analyzer configurations are managed in the repository.
- [ ] Tasks or goals are attached to the lifecycle or explicitly invoked in CI.
- [ ] Reports have formats and paths that CI can collect.
- [ ] Scanners run on the exact commit and after dependent steps such as build or coverage.
- [ ] Secrets are passed securely, never stored in build files or logs.
- [ ] Dependency trees and output artifacts have been checked for accidentally packaged analysis libraries.
- [ ] Quality gates are applied consistently, and exceptions have scope, rationale, and owners.

Properly declaring verification plugins and analysis-only dependencies helps Java projects maintain clear boundaries between build tools, analysis engines, and product libraries. When versions are managed, classpaths are separated properly, tasks are integrated into CI, and reports are tied to commits, teams can apply rules and quality gates reliably without making application runtime depend on development tools.
