# Conceptual Comparison of Dependency Models and Extensibility

When choosing a build tool for a Java project, two critical questions are: how does the tool model dependencies, and how far can the team extend the build workflow? Both Maven and Gradle can download libraries, compile, run tests, package, and publish applications. However, they differ in how they represent dependencies, select versions, organize build steps, and expose extension points.

Maven structures its workflow around a project model, lifecycles, phases, and plugin goals. Dependencies are declared in the POM, after which Maven resolves the graph using scopes and mediation rules. Gradle structures its workflow around projects, plugins, configurations, variants, and a task graph. Dependencies are declared in configurations; Gradle resolves the graph using version constraints, attributes, and variant selection. Both have broad plugin ecosystems, yet their flexibility, expressiveness, and build logic maintenance costs differ.

Neither tool is universally better for every project. The choice should be guided by dependency graph complexity, multi-module needs, tooling integration requirements, build standardization goals, team experience, and long-term workflow maintenance cost.

## 1. What is a dependency model?

A dependency model is how a build tool describes the components a project needs to perform a task. In Java, a dependency may be a compile library, runtime library, test framework, annotation processor, build plugin, or another project in the same repository.

A dependency model typically must answer:

- Which modules are required? For example, `group:artifact:version`.
- At which stage is the dependency used: compile, runtime, test, or build logic?
- Is the dependency propagated to consumers when the project is used as a library?
- By which rules is a version selected when multiple branches request different versions?
- Does the dependency have variants by JDK, platform, capability, or other attributes?
- Which repository sources are permitted to supply the module?
- How are versions locked, artifacts verified, and resolution results reproduced?

Both Maven and Gradle model a dependency graph rather than simply downloading a flat list of JARs. However, their abstractions and resolution rules are not identical.

## 2. Declaring dependencies: POM vs. Gradle configurations

### 2.1. Maven: dependencies declared in the POM

Maven uses `pom.xml` as the project descriptor. Dependencies are declared in `<dependencies>` with group ID, artifact ID, version, and scope.

Example:

```xml
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-text</artifactId>
    <version>1.12.0</version>
  </dependency>

  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
  </dependency>
</dependencies>
```

The POM model has a clear, standardized XML structure. Readers can identify direct dependencies, scopes, and versions right inside the file. Shared rules can be placed in a parent POM or BOM via `dependencyManagement`.

### 2.2. Gradle: dependencies declared in configurations

Gradle groups dependencies by configuration. The Java Plugin creates configurations with specific roles, such as `implementation`, `api`, `compileOnly`, `runtimeOnly`, `testImplementation`, and `testRuntimeOnly`.

Groovy DSL example:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-text:1.12.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}
```

Kotlin DSL example:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-text:1.12.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
```

A configuration determines what purpose a dependency serves and can carry attributes to participate in variant selection. Gradle build scripts are configuration code executed during the configuration phase; Kotlin DSL provides static type checking and stronger IDE assistance in many situations, while Groovy DSL offers concise, flexible syntax.

### 2.3. Conceptual comparison

| Aspect | Maven | Gradle |
|---|---|---|
| Project description | XML POM with standard schema and structure. | Groovy/Kotlin build script plus project/plugin model. |
| Dependency classification | Scopes such as `compile`, `provided`, `runtime`, `test`. | Configurations such as `api`, `implementation`, `compileOnly`, `runtimeOnly`, test configurations. |
| Role of configuration | Scopes tie into lifecycle and classpaths per Maven rules. | Configurations are resolvable, inheritable dependency buckets that can carry attributes. |
| Extending the dependency model | Plugins, dependency management, BOMs, profiles, and extensions. | Plugins, configurations, attributes, capabilities, constraints, platforms, and component metadata rules. |
| Expressing build logic | The POM declares the project; plugin goals execute work. | Build scripts configure the model and task graph; plugins encapsulate logic. |

Do not treat Maven scopes and Gradle configurations as one-to-one equivalent names. They play similar roles, yet propagation rules, variant selection, and classpaths can differ.

## 3. Maven scopes vs. Gradle configurations

### 3.1. Maven scopes

Maven defines these common scopes:

| Scope | Compile classpath | Runtime classpath | Test classpath | Primary meaning |
|---|---|---|---|---|
| `compile` | Yes | Yes | Yes | Default; dependency needed for most project activities and propagated transitively. |
| `provided` | Yes | Usually not packaged for project runtime | Yes | Container/JDK or deployment environment is expected to supply the dependency. |
| `runtime` | Not needed for main compilation | Yes | Yes | Needed at runtime, such as drivers or implementations loaded dynamically. |
| `test` | No | No | Yes | Used only for testing. |
| `system` | Yes | Not via normal repository dependencies | Yes | References a JAR by local file path; hard to reproduce and usually discouraged. |
| `import` | Not a regular dependency scope | No | No | Used inside `dependencyManagement` to import a BOM with `pom` packaging. |

Scope affects classpaths and how dependencies propagate across the graph. For instance, a `test` dependency does not become a runtime dependency of a published artifact.

### 3.2. Gradle configurations

With the Java Library Plugin, common configurations include:

| Configuration | Role |
|---|---|
| `api` | Dependency belonging to the public API that consumers need on their compile classpath. |
| `implementation` | Dependency used internally when compiling/running the module; not exposed as a compile API dependency to consumers. |
| `compileOnly` | Needed to compile, but not placed on the runtime classpath via this configuration. |
| `runtimeOnly` | Needed only at runtime. |
| `testImplementation` | Compile dependency for test code. |
| `testRuntimeOnly` | Dependency needed only when running tests. |
| `annotationProcessor` | Annotation processors executed during compilation. |

Notably, Gradle distinguishes public API dependencies from internal implementation dependencies. For example, if a library exposes a public method accepting `com.example.types.Money`, the library defining `Money` may need to be declared via `api` so consumers can compile against that API. If used only internally in the implementation, `implementation` is usually appropriate.

### 3.3. Why mechanical scope mapping fails

Do not blindly convert every Maven `compile` to Gradle `api`, or every Maven `provided` to `compileOnly`, without checking how the dependency is used and how the artifact is consumed.

Key differences:

- Maven `compile` dependencies propagate transitively according to Maven rules. In Gradle Java Library, `api` and `implementation` explicitly separate public API from implementation details.
- Maven `provided` expresses a dependency supplied by the deployment environment; Gradle `compileOnly` approximates compile-time visibility, but runtime packaging/consumer semantics need separate inspection.
- Gradle `runtimeOnly` and Maven `runtime` both serve runtime-only dependencies, yet variant and graph selection still differ.
- Each tool's test scope/configuration ties into its own lifecycle/task model.

When migrating a build from Maven to Gradle, analyze consumer classpaths and artifact packaging instead of mapping scope names with a simple lookup table.

## 4. Dependency graph and transitive dependencies

A direct dependency is a module declared by the project. A transitive dependency is a module pulled in by another dependency.

Example:

```text
application
├── web-client:4.0
│   ├── http-core:2.3
│   └── json-api:1.8
└── metrics-agent:1.2
    └── json-api:1.5
```

The application declares `web-client` and `metrics-agent`, while the graph also includes `http-core` and `json-api`. The build tool must resolve the conflict when two branches request different versions of `json-api`.

### 4.1. Maven dependency mediation

Maven uses dependency mediation to pick one version when the graph has multiple requests for the same artifact. The primary rule is usually described as nearest definition: the dependency found at a shallower depth from the project generally wins; at equal depth, declaration order can decide. `dependencyManagement` can govern which version applies to dependencies within its scope.

This makes graph depth and declaration order significant. Adding a direct dependency can change which version is selected for a transitive dependency because it becomes the nearer definition.

### 4.2. Gradle conflict resolution

By default, Gradle resolves version conflicts by selecting an appropriate version according to conflict resolution rules—typically the higher version among comparable versions. However, the outcome can also be influenced by rich version constraints, platforms, strict constraints, resolution rules, and variant attributes.

Gradle does not simply pick the highest version in all situations. A strict constraint, platform, or rule can restrict choices; dynamic versions and component metadata also affect resolution.

### 4.3. Inspecting the graph

Maven:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:json-api
```

Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency json-api --configuration runtimeClasspath
```

These commands explain which dependency pulls a module in, which version was selected, and why resolution picked it. When investigating runtime errors, inspect the runtime graph rather than only the compile graph.

## 5. Centralized version management: Parent POM, BOM, and Version Catalog

Across many modules, repeating versions increases the risk of version drift. Both Maven and Gradle provide centralized management mechanisms, though they work differently.

### 5.1. Maven `dependencyManagement`

A parent POM can define shared versions:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Child modules declare the dependency without repeating the version:

```xml
<dependencies>
  <dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

`dependencyManagement` does not add dependencies to a module by itself. It provides version/scope/exclusion management metadata for dependencies declared or managed under Maven rules.

### 5.2. Maven BOM

A BOM (Bill of Materials) is a `pom`-packaged POM used to manage a related set of versions. Projects can import a BOM in `dependencyManagement`:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-dependencies</artifactId>
      <version>3.3.5</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

A BOM helps modules in the same ecosystem use a set of versions tested together. It does not automatically declare all dependencies for the project.

### 5.3. Gradle Version Catalog

A Gradle Version Catalog centralizes aliases and versions in `gradle/libs.versions.toml`:

```toml
[versions]
junit = "5.11.0"
commons-text = "1.12.0"

[libraries]
junit = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
commons-text = { module = "org.apache.commons:commons-text", version.ref = "commons-text" }
```

Build scripts use aliases:

```kotlin
dependencies {
    testImplementation(libs.junit)
    implementation(libs.commons.text)
}
```

A Version Catalog standardizes dependency references and eliminates duplicated coordinates/versions. It does not by itself guarantee which version wins resolution; constraints, platforms, and the dependency graph still influence resolution.

### 5.4. Gradle platforms and constraints

Gradle can consume Maven BOMs via `platform`:

```kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.3.5"))
    implementation("org.springframework:spring-core")
}
```

A platform propagates dependency constraints into the graph. `enforcedPlatform` applies stronger constraints and requires caution because it can force versions onto consumers. Version Catalogs are a convenient place for aliases/versions; platforms/BOMs govern versions inside the dependency graph. Both mechanisms complement each other rather than replacing one another.

## 6. Variant selection: a major difference in Gradle

A dependency does not always consist of a single JAR. A component can offer multiple variants: API/runtime, debug/release, JVM version, operating system, architecture, or distinct capabilities.

Gradle uses attributes to choose the variant matching the consumer. For instance, a consumer requests a JVM runtime library, while a producer publishes API and runtime variants with matching attributes.

Conceptually:

```mermaid
flowchart TD
    A[Consumer configuration] --> B[Required attributes and capabilities]
    B --> C[Producer component variants]
    C --> D[Matching variant selected]
    D --> E[Artifacts and transitive dependencies]
```

The traditional Maven dependency model relies primarily on coordinates, scopes, classifiers, and POM metadata. Maven can use classifiers, profiles, and plugins to distinguish artifacts, but lacks a core variant-aware dependency model equivalent to Gradle attributes in the same way.

This makes Gradle effective in builds with multiple variants or components publishing distinct API/runtime/platform variants. In return, variant selection introduces extra concepts to understand and can make resolution errors harder to read if attributes/capabilities are poorly designed.

## 7. Dependency exclusions, optional dependencies, and capabilities

### 7.1. Exclusions in Maven

Maven allows excluding transitive dependencies per dependency declaration:

```xml
<dependency>
  <groupId>org.example</groupId>
  <artifactId>legacy-client</artifactId>
  <version>2.0</version>
  <exclusions>
    <exclusion>
      <groupId>org.example</groupId>
      <artifactId>old-logging</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

Exclusions must be placed on the appropriate dependency branch. They do not automatically exclude that module from every other branch in the graph.

### 7.2. Exclusions in Gradle

Gradle also supports exclusions:

```groovy
dependencies {
    implementation('org.example:legacy-client:2.0') {
        exclude group: 'org.example', module: 'old-logging'
    }
}
```

Additionally, Gradle offers component metadata rules, dependency substitution, and capabilities to model more complex situations. Use these mechanisms when there is a clear requirement, as overly broad rules can make the graph hard to predict.

### 7.3. Maven optional dependencies

A dependency with `<optional>true</optional>` is not propagated transitively to consumers like a normal dependency. Consumers wishing to use it must declare it directly. Optional does not mean the dependency is absent in the declaring project; it primarily controls propagation.

### 7.4. Gradle capabilities

Capabilities describe features a component provides. They help Gradle recognize two modules as alternative implementations offering the same capability, enabling policy-based conflict handling. This is a component-modeling tool, not merely a mechanism for stripping duplicate JAR names.

## 8. Dependency resolution and repository sources

Both Maven and Gradle require repositories to download dependencies. Both support multiple repositories, mirrors/proxies, and source control policies, though configuration lives at different scopes.

Maven typically manages repositories in the POM and mirrors/profiles in `settings.xml`. Organizations can configure an internal repository manager as a mirror for public and private sources.

Gradle separates repositories for project dependencies, plugin management, and buildscript classpaths. `dependencyResolutionManagement` in settings can centralize repositories for subprojects; `pluginManagement.repositories` controls sources for the `plugins` DSL.

Do not treat repository declarations as a substitute for dependency version management. A strictly pinned dependency version can still come from an untrusted source if repository policies are lax. Conversely, controlled repositories do not guarantee a compatible version graph.

For both tools, consider:

- Organization-approved repository managers/mirrors.
- Restricting internal namespaces to private repositories only.
- Immutable release versions; never overwrite the same version.
- Locking or dependency management to keep versions stable.
- Checksum/signature verification to validate artifact contents.
- Audit logs showing which source each artifact resolved from.

## 9. Maven's extensibility model

Maven favors conventions and standard lifecycles. Plugins provide goals bound to lifecycle phases or invoked directly.

### 9.1. Lifecycles and phases

With `jar` packaging, the default lifecycle includes phases such as `validate`, `compile`, `test`, `package`, `verify`, `install`, and `deploy`. Plugin goals bind to phases to execute work.

For instance, the Maven Compiler Plugin binds compile goals to the `compile` phase; the Surefire Plugin runs unit tests in the `test` phase; the JAR Plugin packages in the `package` phase.

When running:

```bash
mvn verify
```

Maven executes phases preceding `verify` in lifecycle order, including goals bound to those phases. Users generally do not wire compile/test/package steps manually.

### 9.2. Plugin goals

Plugins are Maven's primary unit of extension. A plugin can provide multiple goals, each with parameters and optional lifecycle phase bindings.

Direct goal invocation example:

```bash
mvn dependency:tree
```

Plugin configuration example in the POM:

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

Plugins encapsulate logic while the POM configures parameters. This is a convention-driven extension model that is easy to standardize across many modules.

### 9.3. Other Maven extension points

Maven also offers:

- Build extensions declared via `<extensions>` or `.mvn/extensions.xml` to alter or supply build components.
- Core extensions that hook deeper into the Maven runtime/model.
- Maven profiles to activate configuration by environment/property/JDK/OS.
- Parent POMs to share plugin management, dependency management, properties, and build configuration.
- Archetypes to scaffold projects from templates.
- Custom Maven Plugins to implement custom goals in Java.

Maven fits when a team wants a clear lifecycle, standard conventions, and extensibility primarily through plugins with defined goals/parameters. As custom build logic grows, teams can write custom plugins, though they must adhere to the Maven Plugin API and lifecycle model.

## 10. Gradle's extensibility model

Gradle also uses plugins as its central extension point, but plugins typically configure the project model and register tasks into a task graph. Build scripts combine DSLs, providers, extensions, and task dependencies to describe workflows.

### 10.1. Plugins and the task graph

A Gradle plugin can:

- Create extensions for user configuration.
- Create configurations and dependency constraints.
- Register tasks.
- Wire tasks using dependencies.
- Configure tasks based on plugins or project properties.
- Add variants/artifacts and component metadata.

Simple example:

```kotlin
tasks.register("generateVersionInfo") {
    val output = layout.buildDirectory.file("generated/version.txt")
    outputs.file(output)

    doLast {
        val file = output.get().asFile
        file.parentFile.mkdirs()
        file.writeText(project.version.toString())
    }
}
```

Tasks are the unit of work in Gradle. The task graph is built from requested tasks and inter-task dependencies. Gradle executes only the tasks needed for that graph, based on dependencies and up-to-date/cache status.

### 10.2. Extensions and DSL

Plugins can create extensions so build scripts configure them using a domain-specific language:

```kotlin
abstract class ApiDocsExtension {
    abstract val title: Property<String>
    abstract val outputDirectory: DirectoryProperty
}
```

Plugin consumers configure the extension in their build script. This exposes a domain-named build API instead of requiring users to modify task implementations directly.

### 10.3. Convention plugins and included builds

Convention plugins package organizational conventions such as Java toolchains, test frameworks, compiler options, coverage, and publishing. Plugins can live in a `build-logic` included build or `buildSrc`.

The strength of this approach is that build logic can be tested, versioned, and reused. Modules simply apply the plugin matching their role.

### 10.4. Custom task types and lazy configuration

Gradle allows defining custom task types with input/output annotated properties. The Provider API and configuration avoidance defer reading values and configuring tasks until needed.

This helps when building large pipelines or tasks with complex inputs/outputs. However, custom tasks must declare inputs/outputs accurately for up-to-date checking, incremental execution, and the build cache to work properly.

## 11. Comparison of extensibility approaches

| Aspect | Maven | Gradle |
|---|---|---|
| Primary unit of extension | Plugins and goals. | Plugins, extensions, and tasks. |
| Workflow model | Lifecycle/phases with bound goals. | Task graph built from task dependencies. |
| Plugin configuration | XML parameters in POM/settings. | Groovy/Kotlin DSL, extension objects, and providers. |
| Custom build logic | Custom Maven Plugins, build/core extensions, profiles. | Custom plugins, task types, convention plugins, build logic included builds. |
| Organizing conventions | Parent POM, plugin management, archetypes. | Convention plugins, version catalogs, settings plugins, and build logic. |
| Flexibility | High within the lifecycle/plugin model. | Very flexible due to programmable task graph and DSL. |
| Maintenance risk | POM/profile/plugin configuration can grow complex. | Build scripts can turn into unruly custom code if not packaged into plugins. |

Gradle is more flexible in modeling task graphs and writing build logic. That does not automatically make every Gradle build easier to maintain. A build script filled with ad-hoc logic, unchecked project state access, or cross-project configuration can be harder to understand than a Maven POM using standard plugins.

Maven offers clear conventions and a familiar lifecycle. In return, when a workflow does not match the lifecycle or build logic has complex data dependencies, teams may need to write custom plugins or configure many goals/profiles.

## 12. Multi-module builds and sharing conventions

### 12.1. Maven reactor and parent POM

Maven uses `<modules>` to include modules in the reactor build:

```xml
<modules>
  <module>app</module>
  <module>core</module>
  <module>adapter</module>
</modules>
```

A parent POM can share versions, plugin configurations, and properties. One POM can act as both aggregator and parent, though the two roles are distinct: the aggregator defines which modules build together; the parent expresses configuration inheritance.

### 12.2. Gradle multi-project builds and convention plugins

Gradle uses settings to declare projects:

```kotlin
rootProject.name = "shop-platform"
include("app", "core", "adapter")
```

Modules depend on other modules via project dependencies:

```kotlin
dependencies {
    implementation(project(":core"))
}
```

Convention plugins can share compiler/test/publishing rules. The root project can define aggregate tasks to coordinate checks across modules. Including a project via `include` does not automatically make subprojects inherit the root's entire build script.

### 12.3. Comparison

| Need | Maven | Gradle |
|---|---|---|
| Declaring modules | `<modules>` | `include` in settings. |
| Sharing dependency versions | Parent `dependencyManagement`, BOM. | Version Catalog, platforms/BOMs, constraints. |
| Sharing plugin configuration | Parent `pluginManagement`/plugin configuration. | Convention plugins or settings/build logic. |
| Module dependency | Dependency coordinates of another module in the reactor. | `project(":module")` component dependency. |
| Build orchestration | Reactor and lifecycle. | Task graph and aggregate tasks. |

## 13. Reproducibility and dependency control

A reliable build must produce consistent results when rerun under identical conditions. Both the dependency model and extensibility model affect this capability.

### 13.1. Version pinning and locking

Maven manages versions using parent POMs, BOMs, dependency management, and Enforcer rules. Gradle provides version catalogs, platforms, constraints, and dependency locking.

These mechanisms help control selected versions, though they are not identical. Maven mediation and Gradle conflict resolution follow different rules; when switching tools, inspect the actual resolved dependency trees.

### 13.2. Dependency verification

Gradle supports verification metadata to verify artifact checksums and signatures. Maven relies on repository checksum/signature policies, repository managers, and add-on plugins/tooling.

Version locking does not prove an artifact comes from a trusted source. Distinguish:

- Version selection: which dependency version is chosen.
- Repository origin: where the artifact is fetched from.
- Integrity/authenticity: whether the artifact contents match and come from a trusted publisher.

### 13.3. Build cache and dependency cache

Gradle has task up-to-date checking and a build cache based on task inputs/outputs. Maven has a local repository to cache downloaded dependencies/plugins; general output caching usually requires external extensions or systems.

This can affect decisions when CI needs to share outputs across runners. However, do not compare arbitrarily caching Maven's `target/` directory against Gradle's Build Cache, because their understanding of inputs/outputs and invalidation rules differ.

## 14. Performance and scalability

Both Maven and Gradle support multi-module builds, parallel execution, and caching at different levels. Actual performance depends on graph structure, plugins, tasks, tests, I/O, dependency resolution, and how the build is invoked.

Gradle offers task avoidance, incremental execution, build cache, and configuration cache. These help when builds are modeled cleanly and tasks declare complete inputs/outputs. Overly dynamic Gradle build logic or custom tasks with inaccurate inputs/outputs can nullify these gains.

Maven offers a straightforward lifecycle, phase-bound plugins, and a local repository for reusing dependencies. Parallel reactor builds can speed up multi-module projects when module relationships are declared accurately. For specialized workflows, teams may need add-on or custom plugins.

Do not pick Gradle merely because one isolated benchmark is faster, or Maven merely because its POM is shorter. Benchmark representative scenarios: first build, clean build, warm no-change, incremental build, tests, and CI cache restore.

## 15. Extensibility and maintenance cost

Build extensibility is not just the ability to write more code. A good build must remain understandable for conventions, controlled changes, and plugin upgrades without breaking the repository.

### 15.1. Maven: favoring conventions and structured plugins

Maven is usually predictable when projects follow the standard lifecycle and use common plugins. Parent POMs standardize configuration across modules. Plugin goals have explicit parameters, so users mostly configure rather than writing ad-hoc logic in POMs.

When custom behavior is required, teams can write a custom Maven Plugin in Java. Plugins supply goals, parameters, lifecycle bindings, and metadata. This creates reusable abstractions, though it requires understanding the Maven Plugin API, goal execution, and plugin classloaders/dependencies.

### 15.2. Gradle: favoring pluginized build logic

Gradle lets teams start with a concise DSL and later extract repeated logic into convention plugins and task types. This keeps module build scripts small while supporting complex workflows.

Risk arises when build logic scatters across `doLast`, `allprojects`, `subprojects`, unmanaged script plugins, or excessive project state access. Builds then turn into application code that is difficult to test and incompatible with the configuration cache.

### 15.3. Shared principles for both

- Use official or widely adopted plugins before writing custom logic.
- Centralize versions and policies in one place.
- Create abstractions when conventions genuinely repeat, not for every minor config line.
- Document responsibilities of custom goals/tasks.
- Avoid depending on developer machine state.
- Control plugin versions and plugin sources.
- Separate build logic from application code.
- Test behavior when upgrading JDKs, build tools, or plugins.
- Keep pipelines readable, debuggable, and reproducible.

## 16. When is Maven typically the right fit?

Maven is often a good fit when:

- The Java project primarily follows the standard compile/test/package/deploy lifecycle.
- The team wants structured XML POMs and uniform conventions.
- The existing ecosystem already has stable parent POMs, BOMs, and Maven plugins.
- Modules have relatively straightforward dependency models.
- The organization already has standardized repository managers, mirrors, and Maven pipelines.
- Team members know Maven and switching costs bring no clear advantage.
- Custom build logic is minor and handled by existing plugins.

Maven is not only for simple projects. Large multi-module enterprise systems can be managed effectively with the reactor, parent POMs, BOMs, plugin management, and disciplined custom plugins.

## 17. When is Gradle typically the right fit?

Gradle is often a good fit when:

- The build needs a custom task graph or workflows that do not fit standard lifecycles neatly.
- The project has multiple component/variant types across JDKs, platforms, or capabilities.
- The team needs convention plugins to standardize diverse module types.
- The build benefits from incremental execution, build cache, or configuration cache.
- Substantial internal build logic needs to be structured as plugins/testable code.
- Multi-project or composite builds require flexible component coordination.
- The team is ready to invest in designing and maintaining Kotlin/Groovy DSL build logic.

Gradle is not automatically better for every project. If a build only needs a standard lifecycle, heavy custom script logic can cost more to maintain than it saves.

## 18. Common misconceptions

### 18.1. "Gradle has no conventions; everything is custom"

Gradle provides conventions through plugins and plugin-defined lifecycle tasks. The Java Plugin and Java Library Plugin create standard tasks and configurations. Gradle is flexible, yet well-structured builds still rely on convention plugins and standard APIs.

### 18.2. "Maven cannot be extended"

Maven has plugins, custom goals, build extensions, core extensions, profiles, and parent POMs. It can be extended substantially, though extensibility is anchored to the lifecycle and plugin model.

### 18.3. "Gradle configurations are equivalent to Maven scopes"

Some configurations serve purposes close to scopes, but Gradle also includes API/implementation separation, attributes, capabilities, and variant-aware resolution. Names cannot be converted mechanically.

### 18.4. "BOMs or Version Catalogs automatically add dependencies"

A Maven BOM manages versions in `dependencyManagement`; a Gradle Version Catalog provides aliases/versions for reference. Neither automatically adds all dependencies to a project. Gradle platforms propagate constraints into the graph, which is also not equivalent to declaring every dependency directly.

### 18.5. "The highest version is always selected"

Gradle's default conflict resolution typically picks the higher version, but constraints, platforms, strict versions, and rules can alter the outcome. Maven typically uses nearest definition and dependency management. Always inspect the actual graph.

### 18.6. "A more flexible build script means a more maintainable build"

Flexibility increases expressiveness, but it also multiplies the number of ways a team can implement the same task. Conventions, convention plugins, reviews, and documentation remain essential.

## 19. Tool evaluation process for a concrete project

Evaluate systematically:

1. **Inventory dependencies:** list direct/transitive libraries, plugins, annotation processors, test tools, and internal dependencies.
2. **Classify usage:** distinguish compile, runtime, test, provided, build logic, and public API.
3. **Inspect graph and version policy:** review conflicts, BOMs/platforms, constraints, lockfiles, and exclusions.
4. **Assess variant needs:** determine whether artifacts vary by JDK, OS, architecture, or capability.
5. **List build workflows:** compile, test, integration test, code generation, packaging, publishing, deployment.
6. **Assess extension needs:** check whether existing plugins suffice or custom goals/tasks or convention plugins are needed.
7. **Assess multi-module structure:** decide module boundaries, convention sharing, and build orchestration.
8. **Assess security/reproducibility:** repository policies, dependency locking, verification, plugin sources, and cache trust.
9. **Run representative benchmarks:** measure first build, clean, warm no-change, incremental, and CI scenarios under equivalent conditions.
10. **Evaluate team capacity:** factor in experience, documentation, ecosystem, ownership, and operational cost.

Do not decide based solely on build file syntax. A short POM may rely on hidden parent/plugin logic; a short Gradle script may call convention plugins containing most of the logic. Inspect the entire build model and the paths of dependencies and tasks.

## 20. High-level decision table

| Criterion | Maven has an edge when... | Gradle has an edge when... |
|---|---|---|
| Standard workflow | Maven's lifecycle already fits the needs. | Standard Gradle plugins fit and the team wants task avoidance/caching. |
| Dependency model | Scopes and BOMs suffice to describe the graph. | API/implementation separation, attributes, capabilities, or variants are needed. |
| Version management | Parent POM/BOM governance is already standardized. | Version Catalogs, platforms, and constraints fit build logic well. |
| Multi-module | Reactor and parent POMs match the structure. | Flexible project/composite builds and convention plugins are needed. |
| Custom workflows | Suitable Maven plugins or small custom goals exist. | Complex task graphs and custom tasks/plugins are required. |
| Build speed | Local repository, parallel reactor, and suitable plugins suffice. | Task avoidance, incremental execution, and build/configuration caches yield measurable gains. |
| Accessibility | The team knows POM/lifecycle and prefers minimal DSL code. | The team can maintain Kotlin/Groovy build logic. |
| Long-term maintenance | Parent/plugin governance is already solid. | Convention plugins/build logic are well tested and governed. |

This is directional guidance, not an absolute ranking. An organization can use both tools across different systems if there are sound operational reasons and unified dependency policies.

## 21. Selection conclusion

Both Maven and Gradle solve dependency management and build automation for Java, differing in their core abstractions. Maven builds on POMs, scopes, lifecycles, and plugin goals. Gradle builds on project models, configurations, variants, plugins, and a task graph. Maven often delivers a more predictable process when a project fits standard lifecycles; Gradle often delivers greater expressive flexibility when dependency variants or build workflows are complex.

When choosing a tool, start from the dependency graph and actual build work. If scopes, BOMs, parent POMs, and Maven plugins already meet requirements, switching tools may not yield enough benefit. If variant-aware dependency resolution, custom task graphs, convention plugins, and input/output caching are needed, Gradle may fit better. Whichever tool you pick, ultimate quality depends on how the team governs versions, repositories, plugins, build logic, security, and reproducibility. A clear, convention-driven, well-controlled build matters far more than using the maximum number of extension features.
