# Distinguishing Plugin Dependencies from Application Dependencies

A Java project typically declares both build tool plugins and libraries used by the application. Both types of components can be downloaded from repositories and can pull in transitive libraries, but they serve two different environments and two different purposes.

**Plugin dependencies** provide executable code for Gradle or Maven to extend the build process: creating tasks, adding goals, processing resources, compiling, testing, packaging, or publishing. **Application dependencies** provide classes and functionality that application code or test code needs during compilation and execution.

Distinguishing these two groups accurately helps you declare dependencies on the right classpath, avoid packaging build tools into the application product, understand why a library might be downloaded yet remain invisible to Java code, and diagnose discrepancies when local builds behave differently from CI.

## 1. Two Dependency Groups Serve Two Different Environments

Imagine a Spring Boot application using Gradle. The application might need Spring Web to handle HTTP requests and JUnit to run tests. Meanwhile, Gradle needs the Java plugin to understand source sets, compile Java code, and build a JAR; the project might also need the Spring Boot Gradle plugin to create an executable archive or add application-running tasks.

These components operate at different layers:

```mermaid
flowchart TD
    BUILD["Gradle / Maven"] --> PLUGINS["Plugins and build logic"]
    PLUGINS --> TASKS["Tasks / plugin goals"]
    TASKS --> COMPILER["Compiler, test runner, packager"]
    APP["Application source code"] --> PROJECT_DEPS["Application dependencies"]
    PROJECT_DEPS --> CLASSPATH["Compile / runtime / test classpath"]
    CLASSPATH --> COMPILER
    COMPILER --> ARTIFACT["JAR / WAR / artifact"]
    PLUGINS -. "orchestrates artifact creation" .-> ARTIFACT
```

| Criterion | Plugin Dependency | Application Dependency |
|---|---|---|
| Purpose | Extends or configures the build tool | Provides APIs and functionality for the application or tests |
| Used by | Gradle/Maven and build logic | Application source code, test code, or the running program |
| Primary classpath | Plugin/buildscript classpath or plugin classloader | Project compile, runtime, and test classpaths |
| Common Gradle declaration | `plugins {}` or build logic/plugin classpath | `dependencies { implementation ... }` and other configurations |
| Common Maven declaration | `build/plugins` or `pluginManagement` | Project-level `<dependencies>` element |
| Examples | Java plugin, Spring Boot Gradle plugin, Maven Compiler Plugin | Spring Web, Jackson, JDBC driver, JUnit |
| Automatically packaged into application JAR? | No | Depends on packaging configuration and dependency type |

A plugin may need its own libraries to function. Those libraries are plugin dependencies and belong to the build execution environment. They do not automatically become application dependencies.

Conversely, an application can declare a library to use its API. Declaring that library does not give Gradle or Maven any new tasks or goals. To extend the build tool, the project must apply the corresponding plugin or configure build logic.

## 2. Gradle: How Are Plugins Resolved and Applied?

Gradle has a dedicated plugin declaration mechanism. For plugins supported by the Plugins DSL, the `plugins {}` block is usually the clearest and easiest way to manage them.

Example:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
```

Here:

- `java` is a core plugin provided by Gradle.
- `org.springframework.boot` is an external plugin with a declared version.
- Gradle resolves the plugin via its plugin resolution mechanism, downloads the required implementation, and applies the plugin to the project.

Declaring a plugin is not the same as declaring a library in `dependencies {}`. A plugin can add tasks, extensions, configurations, and conventions to a project. For example, the Java plugin creates tasks such as `compileJava`, `test`, `jar`, and default source sets.

### 2.1. Plugin Repositories Differ from Project Dependency Repositories

Gradle allows configuring where to search for plugins inside `pluginManagement` in the settings script:

```groovy
// settings.gradle
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
        // Add internal plugin repositories here if required by your organization.
    }
}
```

Meanwhile, repositories used to resolve project dependencies are usually declared in the build script:

```groovy
// build.gradle
repositories {
    mavenCentral()
}
```

These two repository groups serve different resolution purposes. `pluginManagement.repositories` serves plugin resolution; project `repositories` serves dependency resolution for configurations such as `compileClasspath` and `runtimeClasspath`.

Do not assume that because a library can be downloaded from `mavenCentral()` in a project, the corresponding plugin will automatically be found under that same configuration. Check the appropriate repository section when encountering missing-plugin or missing-application-dependency errors.

### 2.2. Plugin Markers and Implementation Artifacts

When using the Plugins DSL, Gradle typically resolves a plugin via a plugin marker coordinate tied to the plugin ID and version. The marker points to the implementation artifact needed to provide the plugin. Consequently, the plugin ID in `plugins {}` does not necessarily match the group and artifact name of the implementation library.

Usually, users only need to declare the plugin ID and version. Gradle handles locating the marker and implementation according to plugin repository conventions. For internal plugins or plugins with custom distribution layouts, settings may need `pluginManagement` or `resolutionStrategy` configuration to map the plugin ID to the appropriate implementation module.

Key point: a plugin ID is an identifier for applying a plugin; it is not a dependency to place in your application's `implementation`.

### 2.3. Plugin Version Catalogs

For projects managing versions with a Gradle version catalog, plugins can be declared in `gradle/libs.versions.toml`:

```toml
[versions]
spring-boot = "3.3.5"

[plugins]
spring-boot = { id = "org.springframework.boot", version.ref = "spring-boot" }
```

The build script uses the alias:

```kotlin
plugins {
    alias(libs.plugins.spring.boot)
    java
}
```

A catalog centralizes versions and aliases. It does not turn a plugin into an application dependency; Gradle still resolves and applies the plugin via the Plugins DSL.

## 3. Gradle: Application Dependencies Live in Project Configurations

Application dependencies are declared inside the project's `dependencies {}` block. Configurations determine which phase a dependency appears in and how it is consumed.

Example:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web:3.3.5'

    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.3'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.3'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

In this example, the Spring Boot Gradle plugin is a build plugin; `spring-boot-starter-web` is an application dependency; JUnit is a testing dependency. Common configurations from the Java plugin include:

| Configuration | Role |
|---|---|
| `implementation` | Dependency used when compiling and running main code; not exposed as an API dependency to Java library consumers. |
| `api` | Dependency exposed through the API of a project using `java-library` and required on consumers' compile classpaths. |
| `compileOnly` | Present on the compile classpath but not added to the runtime classpath via this configuration. |
| `runtimeOnly` | Needed only at runtime, not used to compile main code. |
| `testImplementation` | Dependency used when compiling tests. |
| `testRuntimeOnly` | Dependency needed only when running tests. |
| `annotationProcessor` | Annotation processor executed during main code compilation. |
| `testAnnotationProcessor` | Annotation processor used when compiling test code. |

These configurations belong to the project's dependency model. They are not where Gradle plugins are declared.

### 3.1. Which Classpath Does a Dependency Appear On?

The build tool constructs different classpaths per task:

```text
compileClasspath
    → dependencies needed to compile main code

runtimeClasspath
    → main code outputs and dependencies needed at runtime

testCompileClasspath
    → main code outputs plus dependencies needed to compile tests

testRuntimeClasspath
    → main code outputs, test outputs, and dependencies needed to run tests
```

For example, if a library is declared only with `runtimeOnly`, Java source code cannot by default import classes from that library during compilation. The library is only placed on the runtime classpath per that configuration.

This is why a dependency can download successfully yet the compiler still reports `package ... does not exist`: the dependency may be declared in the wrong configuration, or declared in another project.

### 3.2. Transitive Application Dependencies

Application dependencies can pull in transitive dependencies. Example:

```text
Application
└── spring-boot-starter-web
    ├── spring-web
    ├── spring-webmvc
    └── spring-boot-starter-json
        └── jackson-databind
```

When declaring a starter, Gradle resolves metadata to find the artifacts the starter requires. Those artifacts can participate in the compile or runtime classpath depending on metadata and configuration.

Plugins also have their own transitive dependencies, but those belong to the plugin classpath. Do not infer that a plugin's transitive dependencies will appear on the application's runtime classpath.

## 4. Gradle: Build Script Dependencies and Plugin Classpath

Gradle also has the `buildscript {}` mechanism for declaring dependencies for the build script itself. This mechanism is commonly seen in older projects or specialized build logic.

Example:

```groovy
buildscript {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
    dependencies {
        classpath 'org.springframework.boot:spring-boot-gradle-plugin:3.3.5'
    }
}

apply plugin: 'org.springframework.boot'
```

Dependencies in `buildscript.dependencies.classpath` are placed on the classpath used to evaluate the build script and load plugins declared this way. They do not become the application's `implementation` dependencies.

For new projects, prefer the Plugins DSL when the plugin supports it:

```groovy
plugins {
    id 'org.springframework.boot' version '3.3.5'
}
```

Avoid declaring the same plugin with both the Plugins DSL and `buildscript {}` without a specific reason. Mixing both approaches makes configuration harder to follow and can cause classpath or version issues.

### 4.1. Build Logic Using Its Own Libraries

Build scripts or internal plugins may need libraries to carry out build logic. For instance, an internal convention plugin might need a YAML library to read build configuration. That dependency belongs to the build-logic project, not to the application being built.

Ways to organize build logic include:

- Plugins written inside `buildSrc`.
- An included build using `includeBuild(...)` in settings that provides convention plugins.
- A plugin packaged and distributed as a separate module.

In `buildSrc` or an included build, dependencies are declared in the build script of the build logic itself. When the plugin is applied, plugin code can use those libraries in the plugin execution environment. These libraries are not automatically added to the application classpath.

Conceptual layout example:

```text
repository/
├── settings.gradle
├── app/
│   ├── build.gradle
│   └── src/main/java/
└── build-logic/
    ├── settings.gradle
    └── convention/
        ├── build.gradle
        └── src/main/kotlin/
            └── JavaConventionsPlugin.kt
```

`build-logic/convention` is the project that builds the plugin. Its dependencies serve compiling and running the plugin. `app` still declares the libraries needed by application code in `app/build.gradle`.

## 5. Maven: Project Dependencies and Plugin Dependencies

Maven also separates project dependencies from plugin dependencies.

### 5.1. Application Dependencies in `dependencies`

In `pom.xml`, project dependencies are declared in the project-level `<dependencies>` element:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
        <version>3.3.5</version>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.3</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

The first dependency serves application code. JUnit has scope `test`, so it serves test compilation and execution under the Maven dependency model rather than normal production runtime.

Common Maven scopes:

| Scope | General Purpose |
|---|---|
| `compile` | Default scope; available during compilation, testing, and runtime per the dependency model. |
| `provided` | Needed at compile and test time, but expected to be supplied by the runtime environment (such as Servlet API in certain deployments). |
| `runtime` | Not needed to compile main code, but needed when running or testing. |
| `test` | Only for compiling and running tests. |
| `system` | Uses a JAR from a declared local path; generally discouraged because it reduces portability. |
| `import` | Used in dependency management to import a BOM with `pom` packaging. |

Scope governs project dependencies. It is not a way to specify dependencies for a Maven plugin.

### 5.2. Plugins in `build/plugins`

Maven plugins are declared under `<build><plugins>`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>21</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The Maven Compiler Plugin provides goals to compile Java code and is configured to target release 21. This is a build plugin, not a library imported by application classes.

Declaring plugins and versions explicitly helps the build control its execution tools. If omitted, Maven may rely on managed versions or defaults from the environment and super POM; projects should manage plugin versions intentionally to avoid unexpected differences.

### 5.3. Plugin-Specific Dependencies Inside `<plugin><dependencies>`

A plugin may need additional libraries to execute. In that case, dependencies are declared directly inside the `<plugin>` element:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.example.build</groupId>
            <artifactId>report-maven-plugin</artifactId>
            <version>1.2.0</version>

            <dependencies>
                <dependency>
                    <groupId>org.example.tools</groupId>
                    <artifactId>report-renderer</artifactId>
                    <version>2.4.0</version>
                </dependency>
            </dependencies>
        </plugin>
    </plugins>
</build>
```

The `org.example.*` coordinates here are illustrative of a hypothetical plugin and library. `report-renderer` is added to the execution environment of `report-maven-plugin` so the plugin can use it when running its goals. It does not automatically become a dependency of application code.

### 5.4. `pluginManagement` Is Not the Same as `plugins`

Maven can manage plugin versions and configurations centrally in `<pluginManagement>`:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>21</release>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

`pluginManagement` provides default configuration for plugins when used in the project or child projects via inheritance. Merely placing a plugin in `pluginManagement` does not mean that plugin will always run. `<plugins>` is where plugins directly used in the project's build are declared; some plugins also have default bindings from the packaging lifecycle.

## 6. Plugin Classpath and Application Classpath

The most important distinction is **the environment into which the dependency is loaded**.

### 6.1. Plugin Classpath

The plugin classpath contains plugin code and the libraries the plugin needs to execute. When Gradle applies a plugin or Maven invokes a plugin goal, the build tool loads the implementation and its dependencies into the plugin's execution environment.

For example, a report-generation plugin might use a library to read bytecode or render HTML. Those libraries are necessary for the plugin to work, even though the application never imports them.

### 6.2. Application Classpath

The application classpath contains classes and libraries needed by the application or tests. In Gradle, compile/runtime/test classpaths are constructed from dependency configurations and source set outputs. In Maven, classpaths are determined by the dependency model and corresponding scopes.

For example, if `OrderService.java` imports `com.fasterxml.jackson.databind.ObjectMapper`, a library providing that class must exist on the project's compile classpath. Adding a plugin that happens to use Jackson internally does not make `ObjectMapper` appear on the application's compile classpath.

### 6.3. A Plugin Can Interact with Application Dependencies

Plugins can read the project model, inspect dependencies, generate sources, add configurations, or adjust packaging. That does not merge the two classpaths into one.

For example, a dependency analysis plugin can inspect the application's dependency graph to produce a report. It uses Gradle or Maven APIs to query the project, while the library it uses internally to generate the report belongs to the plugin classpath. The plugin might write the report to `build/reports/`, but the report-processing library is not automatically packaged into the application JAR.

Some plugins actively configure dependencies or source sets for the application. In that case, a dependency only appears on the application classpath because the plugin explicitly added it to a project configuration by design. Check the plugin's configuration and documentation rather than assuming all plugin dependencies are added to the project.

## 7. Annotation Processors Are Not Build Plugins

Annotation processors are an easy source of confusion because they execute code during compilation. A processor can read annotations, analyze types, and generate additional Java code. However, it is neither a Gradle plugin nor a Maven plugin.

In Gradle, processors are typically declared in dedicated configurations:

```groovy
dependencies {
    compileOnly 'org.projectlombok:lombok:1.18.34'
    annotationProcessor 'org.projectlombok:lombok:1.18.34'

    testCompileOnly 'org.projectlombok:lombok:1.18.34'
    testAnnotationProcessor 'org.projectlombok:lombok:1.18.34'
}
```

In Maven, processors can be configured via `annotationProcessorPaths` on the Maven Compiler Plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <annotationProcessorPaths>
            <path>
                <groupId>org.projectlombok</groupId>
                <artifactId>lombok</artifactId>
                <version>1.18.34</version>
            </path>
        </annotationProcessorPaths>
    </configuration>
</plugin>
```

Processors are loaded during compilation to process annotations. They have their own classpath per compiler configuration. Do not confuse an annotation processor with a plugin that orchestrates the overall build. An annotation API library sometimes needs to be on the compile classpath while the processor implementation belongs on the processor path; exact roles depend on the library.

## 8. Plugin Dependencies and Transitive Dependencies

Both plugins and application dependencies can bring in transitive dependencies, but their graphs are resolved in separate scopes.

```text
Build logic
└── Plugin P
    ├── Plugin library A
    └── Plugin library B

Application project
└── Library X
    ├── Runtime library Y
    └── API library Z
```

If plugin P upgrades its version and swaps library A, that may affect build execution, but it does not automatically alter the application's dependency graph. If application library X upgrades its version and changes dependency Y, that affects the project's compile/runtime graph according to metadata and configurations.

Some cases can overlap:

- A plugin can analyze the project's dependency graph.
- A plugin can add dependencies to a project configuration.
- A plugin can generate source code referencing application libraries.
- A packaging plugin can alter how runtime dependencies are bundled into an archive.

Those changes are explicit behaviors performed by the plugin according to its configuration. They are not a default rule that plugin dependencies get bundled into the application artifact.

## 9. Impact on Artifacts and Application Runtime

Normally, an application JAR contains the project's bytecode and resources. A standard library JAR does not automatically bundle all external dependencies. For applications requiring a self-contained runnable archive, a packaging plugin can produce an executable/fat JAR and include runtime dependencies in the archive according to specific rules.

Example with the Spring Boot Gradle plugin:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web:3.3.5'
}
```

The Spring Boot plugin provides the build logic to produce an executable archive. Starter Web is an application dependency; the plugin uses the project's dependency model to identify the runtime libraries to package in the executable JAR format. The plugin is the tool creating the archive, while Spring Web is the component the application needs at runtime.

If the build plugin is removed from configuration, application code can still declare Spring Web, but the specialized tasks provided by the plugin may disappear. If the application dependency is removed, the plugin can still resolve and apply, but application code may fail to compile or run due to missing required APIs.

## 10. Version Management and Reproducibility

Builds can change when either plugin versions or application dependency versions change. Therefore, both groups must be managed deliberately.

### 10.1. Pinning Plugin Versions

In the Gradle Plugins DSL:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
```

In Maven:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
</plugin>
```

Managing plugin versions keeps build logic controlled and reduces the risk of different environments selecting different releases.

### 10.2. Managing Application Dependency Versions

In Gradle, you can use version catalogs, platforms/BOMs, dependency constraints, or dependency locking to manage versions. In Maven, you can use `<dependencyManagement>` or BOMs to keep versions consistent across modules.

Dependency locking records resolved versions; it does not replace dependency declarations. BOMs or dependency management manage versions; they do not automatically convert dependencies into plugins.

### 10.3. Wrappers and Toolchains Solve Different Parts

The Gradle Wrapper or Maven Wrapper standardizes the build tool version. Java toolchains or Maven Toolchains control the JDK used for compilation or execution. They do not replace version management for plugins and application dependencies.

For a stable build, treat these factors as distinct inputs: build tool version, plugins, application dependencies, JDK/toolchain, configuration, and environment.

## 11. Diagnosing When a Dependency Downloads Yet the Project Still Fails

Several common errors stem from declaring the right artifact in the wrong place.

| Symptom | Likely Cause | What to Check |
|---|---|---|
| Gradle reports plugin ID not found | Wrong plugin repository, plugin version, or marker/implementation resolution | Check `pluginManagement.repositories`, `plugins {}`, and plugin resolution logs. |
| Maven cannot find plugin or goal | Wrong plugin coordinates/version/repository or plugin not declared properly | Check `<build><plugins>`, `pluginManagement`, and Maven logs. |
| Compiler cannot find a class even though a plugin downloaded that library | The library is only on the plugin/buildscript classpath | Declare the library in a project dependency configuration or Maven `<dependencies>` if application code needs it. |
| Build script cannot find a library class | Dependency was declared in project `implementation` instead of the build logic classpath | Move the library into build logic or plugin dependencies in the appropriate scope. |
| App runs locally but misses classes when running the artifact | Dependency missing from runtime classpath or packaging excludes runtime dependencies | Check the runtime dependency graph and packaging rules. |
| Plugins run but tests lack JUnit | JUnit not declared in test configurations/scopes | Check `testImplementation`, `testRuntimeOnly`, or Maven scope `test`. |
| Upgrading a plugin breaks the build even though app dependencies did not change | New plugin version changed tasks, build APIs, plugin classpath, or Gradle/JDK requirements | Read release notes and verify Gradle/JDK compatibility. |

### 11.1. Inspecting Application Dependencies in Gradle

View compile and runtime classpaths:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

To see why a dependency was selected:

```bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
```

These commands inspect the dependency graph of project configurations. They are not a general way to view the entire plugin implementation classpath.

For dependencies declared via `buildscript {}`, you can inspect the buildscript classpath with:

```bash
./gradlew buildEnvironment
```

For plugins declared via the Plugins DSL, inspect `plugins {}`, `pluginManagement`, version catalogs, and plugin resolution logs. Do not rely solely on `dependencies --configuration runtimeClasspath` to conclude whether a plugin resolved.

### 11.2. Inspecting Dependencies and Plugins in Maven

View the project's dependency graph:

```bash
./mvnw dependency:tree
```

View the effective POM, including inherited plugin configurations:

```bash
./mvnw help:effective-pom
```

Describe a plugin and its goals:

```bash
./mvnw help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin
```

To resolve plugins and their dependencies, the Maven Dependency Plugin provides the `resolve-plugins` goal:

```bash
./mvnw dependency:resolve-plugins
```

`dependency:tree` primarily displays the project's dependency graph. It does not replace inspecting plugin dependencies. When resolution details are needed, run Maven with `-X` and read logs related to plugin realms/class realms.

## 12. Common Misconceptions

### "A plugin is just another application library"

No. Plugins are loaded by the build tool to add build logic. Application dependencies are placed onto application or test classpaths according to scope/configuration. Both can be downloaded as JARs, but they run in different environments.

### "Adding a plugin that uses library X lets the application import X"

Not by default. Library X may exist only on the plugin classpath. If application code needs to import X, the project must declare the corresponding dependency on its compile classpath.

### "Adding a dependency to `implementation` installs that plugin"

No. `implementation` declares a project dependency. To use a Gradle plugin, apply it via the Plugins DSL or appropriate build logic. To use a Maven plugin, declare the plugin in build configuration.

### "Plugin dependencies are packaged inside the application JAR"

Normally no. Plugins run in the build environment. Application runtime dependencies are what packaging tasks consider according to configuration. A plugin can create special archives or modify packaging, but that is explicitly configured behavior.

### "`pluginManagement` and `dependencyManagement` are the same thing"

In Gradle, `pluginManagement` controls how plugins are resolved. In Maven, `pluginManagement` manages plugin configuration/versions, whereas `dependencyManagement` manages project dependency versions and metadata. Always interpret these names in the context of the specific build system.

### "Annotation processors are build plugins"

Annotation processors run during compilation and are configured via processor paths. They are not equivalent to Gradle or Maven plugins, even though both can execute code during the build.

## 13. Practice: Placing Each Dependency Type Correctly

Use a simple Java Gradle project and follow these steps:

1. Apply the Java plugin using `plugins { id 'java' }`.
2. Add a library genuinely needed by application code to `implementation`.
3. Add JUnit to `testImplementation` and the test launcher to `testRuntimeOnly`.
4. Run `./gradlew dependencies --configuration compileClasspath` and identify the application library.
5. Run `./gradlew dependencies --configuration testRuntimeClasspath` to see test dependencies.
6. Add a suitable build plugin and observe the newly added tasks using `./gradlew tasks --all`.
7. Run `./gradlew buildEnvironment` if the project has buildscript classpath dependencies; compare its scope with the application runtime classpath.
8. Run `./gradlew clean build` and observe which steps the plugin executes to produce the artifact.

If using a Maven project, do the same:

1. Declare application libraries in `<dependencies>`.
2. Declare plugins in `<build><plugins>` with explicit versions.
3. If a plugin needs its own libraries, declare them in `<plugin><dependencies>`.
4. Run `./mvnw dependency:tree` to inspect the project's dependency graph.
5. Run `./mvnw help:effective-pom` to inspect effective plugin configuration.
6. Run `./mvnw dependency:resolve-plugins` to inspect plugin and plugin-dependency resolution.
7. Run `./mvnw clean verify` to execute the build workflow through verification.

After practicing, answer for yourself:

- If the plugin classpath contains Jackson but the application compile classpath does not, can an application class import `ObjectMapper`?
- Does declaring a dependency in Gradle's `implementation` automatically create new tasks?
- In Maven, which component uses dependencies placed inside `<plugin><dependencies>`?
- Why can a plugin build an executable JAR while the application's runtime libraries are still managed as application dependencies?
- How does an annotation processor differ from a build plugin?
- When encountering a missing-plugin error, which repositories and configurations should you inspect first?

## 14. Conclusion

Plugin dependencies and application dependencies are both inputs to a build, yet they serve two distinct environments. Plugin dependencies supply code to Gradle or Maven to configure and execute the build process. Application dependencies supply APIs and functionality to main code, test code, or the running application.

In Gradle, plugins are typically declared via `plugins {}` and resolved via plugin management; application dependencies live in project configurations such as `implementation`, `runtimeOnly`, and `testImplementation`. Dependencies of build scripts or convention plugins belong to build logic. In Maven, plugins are declared in `build/plugins`, while plugin-specific dependencies can reside inside `<plugin><dependencies>`; application dependencies live in project-level `<dependencies>`.

Whenever you need a library, identify which component actually uses it: the build tool, a plugin, the compiler/annotation processor, application code, or tests. Then declare the dependency on the right classpath and verify with the corresponding command. This separation keeps configuration clear, artifacts focused on their purpose, and builds reproducible between local machines and CI.
