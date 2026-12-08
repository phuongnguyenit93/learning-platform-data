# From Dependency Declarations to the Actual Library Graph

In a Java project, a build script typically declares only a handful of direct libraries. When Gradle prepares to compile or run the application, it may need dozens or hundreds of additional modules: transitive dependencies of those libraries, versions selected after conflict resolution, variants intended for compile or runtime, and components added by a platform or plugin.

Therefore, the list of dependencies in a build script is not always identical to the final list of libraries that a task uses. A **dependency graph** is the model Gradle constructs for a specific configuration after following direct and transitive declarations, reading metadata, applying version selection rules, and selecting the appropriate variants.

Understanding this process helps answer common questions:

- Why does declaring a single library cause Gradle to download many other libraries?
- Why do two libraries both request the same module at two different versions?
- Why are the compile classpath and runtime classpath not identical?
- Why might changing a dependency in a build script not change the actual version as expected?
- How can you tell which library was selected and what brought it into the graph?

## 1. Dependency declarations are only the starting point

A dependency declaration usually tells Gradle which module the project wants to use and within which scope. For example, in Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.google.guava:guava:33.3.1-jre'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}
~~~

Here, the project declares two direct dependencies:

- Guava is used in main source code through the `implementation` configuration.
- JUnit Jupiter is used in test code through the `testImplementation` configuration.

This declaration does not list every module that will end up on the classpath. Guava may depend on other modules; JUnit may also pull in supporting modules. Gradle needs to read each module's metadata to discover those transitive dependencies.

You can picture the overall flow as follows:

~~~mermaid
flowchart TD
    A["Declarations in dependencies {}"] --> B["Configuration is consumed"]
    B --> C["Read dependency metadata"]
    C --> D["Traverse direct and transitive dependencies"]
    D --> E["Resolve versions and constraints"]
    E --> F["Select matching variant"]
    F --> G["Resolved dependency graph"]
    G --> H["Download required artifacts"]
    H --> I["Task uses compile/runtime classpath"]
~~~

An important point: the graph is resolved per configuration. There is no single list representing every task in the project. Compile, runtime, test, and custom configurations can each have different graphs.

## 2. Reading dependency coordinates

For a Maven-compatible repository, the common declaration format is:

~~~text
group:name:version
~~~

For example:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

The three components represent:

| Component | Example value | Meaning |
|---|---|---|
| Group | org.apache.commons | Namespace or publishing organization |
| Name/module | commons-lang3 | Module name |
| Version | 3.17.0 | Requested version |

These coordinates typically correspond to a module in a repository. Gradle uses the configured repositories to locate metadata and artifacts.

A dependency can also point to another project in the same build:

~~~groovy
dependencies {
    implementation project(':shared-library')
}
~~~

This is a project dependency. Instead of downloading a module from a Maven repository, Gradle links the current project to the component provided by the `shared-library` project. This relationship also participates in the dependency graph and task graph so Gradle knows the dependent project's output must be produced before the consumer uses it.

Beyond module dependencies and project dependencies, Gradle also supports file dependencies, dependencies from included builds, platforms, and other dependency types. Each type has its own identification and metadata.

## 3. Configurations determine where a dependency is used

A dependency declaration always belongs to a configuration. The configuration defines the intended usage and which dependencies are placed onto the corresponding classpath.

With the Java plugin, common configurations include:

| Configuration | Purpose |
|---|---|
| implementation | Dependencies needed for the project's main code and runtime |
| compileOnly | Needed at compile time but not included in the project's runtime classpath via this configuration |
| runtimeOnly | Needed at runtime but not required to compile main sources |
| testImplementation | Dependencies used when compiling and running tests |
| testRuntimeOnly | Dependencies needed only when running tests |
| annotationProcessor | Processors used during compilation of main sources |
| testAnnotationProcessor | Processors used when compiling test sources |

The Java Library plugin adds the `api` configuration, used for dependencies that are part of the public API and must be visible to consumers on their compile classpath.

For example:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'com.example:public-model:2.0.0'
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    runtimeOnly 'org.postgresql:postgresql:42.7.4'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}
~~~

`api` and `implementation` are not merely two ways of writing the same thing. They express the library's contract with its consumers:

- `api`: types or members from the dependency appear in the public API, and consumers need that dependency to compile.
- `implementation`: the dependency serves internal implementation; consumers do not need to receive it as a public compile dependency.

For an application that does not publish a public library API to other consumers, `implementation` is the configuration typically used for main dependencies.

### 3.1. Compile classpath and runtime classpath

A Java project has multiple classpaths. For example, `compileClasspath` serves main source compilation, whereas `runtimeClasspath` serves running the application.

Broadly speaking:

- `compileClasspath` contains dependencies needed for compilation, including `implementation` and `compileOnly` along with appropriately inherited API components.
- `runtimeClasspath` contains dependencies needed at runtime, such as `implementation` and `runtimeOnly`, plus required transitive dependencies.
- `testCompileClasspath` and `testRuntimeClasspath` additionally include test dependencies and the output of the main source set.

Therefore, a library declared with `compileOnly` can appear during compilation yet be absent from the runtime classpath. If the application needs that library at runtime without another source providing it, it may encounter `ClassNotFoundException` or `NoClassDefFoundError`.

For example, an annotation API needed only by the compiler may fit `compileOnly`; a JDBC driver is commonly declared with `runtimeOnly` if the code does not reference driver types at compile time.

### 3.2. Dependency declarations and configurations can inherit from one another

A configuration can inherit dependencies from another configuration. For instance, the Java plugin's test configurations are designed to use the main source set's outputs and appropriate dependencies. Configurations can also be created and wired together by plugins.

Consequently, you should not look at the `dependencies` block in isolation and mentally sum its lines to deduce the classpath. Inspect the graph of the specific configuration used by the task.

## 4. Direct dependencies and transitive dependencies

A **direct dependency** is a dependency declared directly by the project in its build logic.

A **transitive dependency** is a dependency requested by another dependency in its metadata, or pulled in through subsequent dependency relationships.

Suppose a project has the following graph:

~~~text
orders-service
└── library-a:1.0
    ├── common-core:2.1
    │   └── logging-api:1.5
    └── json-support:3.0
        └── common-core:2.0
~~~

The project declares only `library-a:1.0`, yet Gradle must consider `common-core`, `logging-api`, and `json-support`. `common-core` appears along two paths and has two different version requests. Gradle must resolve the conflict to determine the selected version in that configuration.

Transitive dependencies save consumers from having to manually declare every library needed by their direct dependencies. However, they also make the actual graph larger than the list declared in the build script.

### 4.1. A module can be requested along multiple paths

For example:

~~~text
application
├── library-a:1.0
│   └── commons-io:2.11.0
└── library-b:2.0
    └── commons-io:2.15.1
~~~

Two direct dependencies both request the `commons-io` module, but at different versions. Gradle must apply resolution rules to select an appropriate version for the configuration.

In a resolved graph, the same component/version is typically shared rather than downloaded twice solely because it appears on two paths. However, a graph can contain multiple versions of the same module in cases where resolution rules, capabilities, or special configurations allow it; you should not assume every graph has at most one version for every module.

### 4.2. A dependency graph is not just a list of JARs

The graph represents relationships between components and dependency requests. A component can have multiple variants or artifacts. A variant can provide multiple artifacts; an artifact can be a JAR, ZIP, or another file type.

Therefore, it is important to distinguish:

- **Component/module:** a product identified by coordinates or project identity.
- **Dependency edge:** a request from one component to another component.
- **Variant:** how a component is provided for a specific usage.
- **Artifact:** the physical file downloaded or taken from a project's output.

Graph resolution selects the appropriate components and variants before the task retrieves the necessary artifacts.

## 5. How Gradle turns declarations into a graph

The process can be broken down into conceptual steps:

1. A task or build logic requests a configuration, such as `runtimeClasspath`.
2. Gradle reads the direct dependencies declared in that configuration and in the configurations it inherits from.
3. Gradle locates the metadata for each module from the corresponding repository or project.
4. Metadata specifies transitive dependencies, variants, constraints, and provided artifacts.
5. Gradle expands the graph by following the requested dependencies.
6. Gradle resolves version conflicts and applies constraints, platforms, and resolution rules.
7. Gradle selects variants matching the consumer's attributes.
8. When the task needs physical files, Gradle retrieves the artifacts belonging to the selected variants and places them onto the classpath or task inputs.

This is a conceptual description; internal steps may be optimized and do not necessarily occur sequentially in a single simple pass. Some metadata or artifacts may already be cached, and some configurations may not need to be resolved during the current invocation.

### 5.1. Where does metadata come from?

Gradle can read metadata from:

- Gradle Module Metadata (`.module`).
- Maven POM (`.pom`).
- Ivy metadata.
- Metadata from project dependencies or components provided by plugins/build logic.

Metadata tells Gradle which dependencies a module requires, which variants exist, the attributes of each variant, and the corresponding artifacts. Gradle Module Metadata can represent a richer variant model than a Maven POM. When a repository provides both, Gradle can prefer Gradle metadata when published according to the corresponding mechanism.

If metadata is incorrect or incomplete, the graph may miss dependencies, select an unsuitable variant, or give the consumer a different classpath than expected.

## 6. Version conflict resolution

A conflict occurs when the graph contains multiple version requests for the same module. For example:

~~~text
orders-service
├── library-a:1.0
│   └── jackson-databind:2.15.0
└── library-b:2.0
    └── jackson-databind:2.17.1
~~~

Under Gradle's standard default rules, when the same module is requested at multiple versions, Gradle selects the higher version according to its version comparison rules. Thus, in the simple example above, `jackson-databind:2.17.1` is typically selected for that configuration.

This is the default resolution rule, not a guarantee that the highest version is always compatible with every library. Upgrading a version can change behavior or cause compatibility errors. The team must verify tests and constraints of the ecosystem in use.

### 6.1. Why you should not look only at directly declared versions

Suppose the build script states:

~~~groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.15.0'
}
~~~

However, another dependency requests `2.17.1`. The resolved graph can select `2.17.1` under default rules. The direct declaration line represents a version request, not necessarily the final version used.

To find the selected version, inspect the graph or use the `dependencyInsight` task instead of inferring from the build script.

### 6.2. Rich version constraints

Gradle supports richer version constraints than a simple version string. For example:

~~~groovy
dependencies {
    implementation('com.example:shared-core') {
        version {
            strictly '2.4.0'
        }
    }
}
~~~

Common concepts include:

- `require`: requires a version or version range according to the constraint.
- `strictly`: restricts allowed versions; if the constraint cannot be satisfied, resolution can fail.
- `prefer`: expresses a preferred version when possible.
- `reject`: excludes unacceptable versions.

Example of a `prefer` declaration:

~~~groovy
dependencies {
    implementation('com.example:shared-core') {
        version {
            prefer '2.4.0'
        }
    }
}
~~~

`prefer` is not a hard lock. A stronger constraint or another request in the graph can lead to a different selection. If you need a strict restriction, use the appropriate constraint mechanism and understand its impact on consumers.

### 6.3. Dependency constraints

A dependency constraint specifies which version should or must be used if that module appears in the graph. A constraint does not add the module to the graph by itself.

For example:

~~~groovy
dependencies {
    implementation 'com.example:orders-client:1.0.0'

    constraints {
        implementation('com.example:shared-core:2.4.0') {
            because 'Modules in the application need the same shared-core line'
        }
    }
}
~~~

If `shared-core` is pulled in through a transitive dependency, the constraint can influence the selected version. If no dependency edge brings the module into the graph, a constraint alone does not cause the module to appear.

This differs from declaring a direct dependency.

### 6.4. Force and resolution strategy

Gradle can force a version using a resolution strategy:

~~~groovy
configurations.configureEach {
    resolutionStrategy {
        force 'com.example:shared-core:2.4.0'
    }
}
~~~

`force` is a powerful tool and can be useful when a uniform version must be applied within a defined scope. However, it can override intentions from metadata or other constraints, easily masking the root cause of a conflict.

Prefer using dependency constraints, platforms/BOMs, or version catalogs combined with clear rules whenever possible. If you use `force`, limit its scope and document the reason.

## 7. Platforms and BOMs help align multiple dependencies

Some libraries are released as a compatible set of versions. For instance, an ecosystem may have many related modules and the vendor publishes a BOM (Bill of Materials) to recommend compatible versions.

In Gradle, you can import a platform:

~~~groovy
dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.3.5')

    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
}
~~~

The platform provides dependency constraints for the modules in that version set. As a result, the project does not need to specify individual versions for each starter in the example.

`platform(...)` imports constraints using standard platform semantics. `enforcedPlatform(...)` applies stronger, enforced constraints to consumer resolution; use it carefully because it can propagate to projects consuming a published component.

### 7.1. A BOM does not necessarily add every module to the graph

A BOM primarily manages versions. If a BOM lists a hundred modules but the project declares only three, that does not mean all hundred modules are downloaded. Modules not requested through a dependency edge will not appear simply because they have a version in the BOM.

### 7.2. A version catalog differs from a platform

A version catalog (`libs.versions.toml`) centralizes aliases, versions, and plugin declarations to make build scripts easier to read.

For example:

~~~toml
[versions]
junit = "5.11.0"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
~~~

Used in a build script:

~~~kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
}
~~~

A version catalog manages declarations at the build level. It does not replace dependency graph resolution and is not a lockfile. Final versions remain subject to transitive dependencies, constraints, platforms, and resolution rules.

## 8. Variant selection: same module, different ways of providing it

A module can provide multiple variants for different purposes. For example, a Java library might publish variants for compile and runtime. One variant might contain the API needed for compilation; another variant provides runtime dependencies.

Gradle uses attributes to match consumer requirements against producer-supplied variants. Common attributes relate to:

- Usage: `java-api` or `java-runtime`.
- Category: `library`, `platform`, or `documentation`.
- Target JVM version.
- Library elements such as JAR or classes.
- Bundling or packaging style.

For example, `compileClasspath` needs a variant suitable for compilation, while `runtimeClasspath` needs a variant suitable for runtime. The same module coordinates can be resolved to different variants depending on the configuration.

If a producer does not publish a compatible variant, Gradle may fail with an error stating no compatible variant was found. This is not necessarily a "version not found" error; the module may exist yet lack a variant satisfying the consumer's attributes.

### 8.1. Capability conflicts

Some components can provide the same capability—that is, both declare that they provide a particular feature or API. If the graph pulls in two providers that cannot coexist, Gradle may report a capability conflict.

For example, two different implementations of the same logging backend might both provide a similar capability. Simply adding a dependency or removing a version conflict does not properly solve the problem; you must choose the desired provider through appropriate dependency metadata or resolution rules.

### 8.2. Platform-specific variants

For native libraries or plugins with multiple targets, variants may differ by OS, architecture, or ABI. The consumer must declare or provide matching attributes so Gradle picks the right variant. Without a matching variant, downloading an artifact with the same name built for a different platform can lead to runtime failures.

## 9. Exclusions and dependency substitution

### 9.1. Excluding transitive dependencies

If a dependency pulls in an unwanted module, Gradle supports exclusions on the dependency edge:

~~~groovy
dependencies {
    implementation('com.example:legacy-client:1.2.0') {
        exclude group: 'commons-logging', module: 'commons-logging'
    }
}
~~~

This exclusion removes the module from that specific dependency branch. If another dependency still pulls `commons-logging` into the graph along a different path, the module can still appear.

Therefore, an exclusion is not an unconditional "delete module from the entire build" command. Inspect the graph afterward and identify any remaining paths that introduce the module.

Do not exclude a dependency just to make the graph shorter. If the library actually needs that dependency at runtime, removing it can cause runtime errors.

### 9.2. Dependency substitution

Dependency substitution allows replacing a dependency with another component. For example, during development, an external module can be replaced by a local project:

~~~groovy
configurations.configureEach {
    resolutionStrategy.dependencySubstitution {
        substitute module('com.example:shared-core') using project(':shared-core')
    }
}
~~~

This is useful in multi-project builds or when developing multiple related modules simultaneously. Gradle can use the project output instead of a published module.

Substitution changes the selected component in the graph. Consequently, it can alter the task graph, artifact source, and how versions are determined. Verify the exact project path and avoid letting a rule meant only for local development accidentally affect publications or CI.

## 10. Repositories affect metadata and artifact lookup

Gradle requires repositories to locate external modules. For example:

~~~groovy
repositories {
    mavenCentral()
    maven {
        url = uri('https://repo.example.com/releases')
    }
}
~~~

When resolving dependencies, Gradle searches for a module's metadata in the configured repositories. Metadata can lead to binary artifacts and transitive dependencies.

A few points to keep in mind:

- Repositories must be declared in the appropriate scope for the dependencies being resolved.
- Plugin repositories and dependency repositories are two distinct configuration scopes.
- Private repositories may require authentication credentials.
- Do not add untrusted repositories just to make a dependency resolve.
- Having the same module coordinates with different metadata across repositories can yield unpredictable results; manage release sources consistently.

Gradle has a mechanism that associates a discovered module with its originating repository to avoid arbitrarily mixing metadata and artifacts for the same module across multiple repositories. Thus, repository order and configuration content are part of dependency control.

## 11. Observing the actual graph with Gradle

You do not need to guess the dependency graph from the build script. Gradle provides tasks to display the graph per configuration.

### 11.1. Viewing all dependencies of a configuration

For example, inspecting the runtime graph:

~~~bash
./gradlew :orders-service:dependencies --configuration runtimeClasspath
~~~

Inspecting the compile graph:

~~~bash
./gradlew :orders-service:dependencies --configuration compileClasspath
~~~

The output shows direct dependencies, transitive dependencies, and selected versions in the corresponding configuration. The output may include symbols indicating version conflicts or dependency states.

If the project has a test source set, you can inspect:

~~~bash
./gradlew :orders-service:dependencies --configuration testRuntimeClasspath
~~~

Choose the configuration that matches the question you are investigating. Inspecting `runtimeClasspath` does not fully answer what is on `testCompileClasspath`.

### 11.2. Finding out why a version was selected

The `dependencyInsight` task helps trace a specific module:

~~~bash
./gradlew :orders-service:dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
~~~

The output can tell you:

- Which module is being examined.
- Which version was selected.
- Other requested versions.
- Which dependency paths brought the module into the graph.
- Which constraints or rules influenced the result.
- Why Gradle selected that version.

This is typically the most useful command when a dependency appears at a version different from the one written in the build script.

### 11.3. Inspecting project dependencies and build logic

If a dependency comes from another project, inspect the dependency graphs of both the consumer project and the producer project. If a dependency comes from a plugin, distinguish the plugin classpath from the application's dependency configurations. A plugin dependency does not automatically mean it is on the application's runtime classpath.

## 12. End-to-end example: from two declarations to a resolved graph

Suppose the `orders-service` project declares:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.example:orders-client:1.0.0'
    implementation 'com.example:reporting-core:2.0.0'
}
~~~

Module metadata illustrates the following dependencies:

~~~text
orders-service
├── orders-client:1.0.0
│   ├── shared-core:2.1.0
│   └── jackson-databind:2.15.0
└── reporting-core:2.0.0
    ├── shared-core:2.3.0
    └── jackson-databind:2.17.1
~~~

Gradle expands the graph and detects:

- `shared-core` is requested at `2.1.0` and `2.3.0`.
- `jackson-databind` is requested at `2.15.0` and `2.17.1`.

With default resolution and no other constraints or rules, Gradle typically selects the higher version for each module:

~~~text
orders-service
├── orders-client:1.0.0
│   ├── shared-core:2.3.0 (selected)
│   └── jackson-databind:2.17.1 (selected)
└── reporting-core:2.0.0
    ├── shared-core:2.3.0 (selected)
    └── jackson-databind:2.17.1 (selected)
~~~

This is an illustrative post-resolution graph. Both dependency paths are preserved in the graph relationships, yet both refer to the selected component version. Gradle then selects the appropriate variants for `compileClasspath` or `runtimeClasspath` and retrieves the corresponding artifacts when tasks need them.

If `orders-client` is compatible only with `shared-core:2.1.0`, selecting `2.3.0` can cause compatibility errors. The team may need to upgrade `orders-client`, use an appropriate platform/constraint, or handle the version according to the library's compatibility policy. Forcing a lower version without verification will merely shift the failure into another form.

## 13. Stability of the dependency graph

A graph can change over time if a build uses dynamic versions, changing modules, or metadata from repositories that changes.

For example:

~~~groovy
dependencies {
    implementation 'com.example:shared-core:2.+'
}
~~~

The `2.+` declaration requests a matching version in the 2.x line. When the repository publishes a new version, the graph may select a different version on a subsequent resolution depending on the cache and repository state.

Forms such as `latest.release` or snapshots can also cause results to vary. They are useful in certain development workflows, but reduce stability if used in release builds without control mechanisms.

### 13.1. Dependency locking

Dependency locking records the resolved versions for locked configurations. Example configuration:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

Next, the project must resolve configurations and generate/update lock state following an agreed workflow. The lockfile is managed in source control so subsequent builds use the same locked versions unless the lock state is intentionally updated.

Locking controls graph versions. It does not by itself verify the contents of downloaded files, nor does it replace metadata or repository policies.

### 13.2. Dependency verification

Dependency verification enables verifying checksums or signatures of downloaded artifacts. It helps detect unexpected artifact modifications or mismatches against managed verification metadata.

Locking answers "which version was selected?". Verification answers "does the downloaded artifact match configured trust evidence?". The two mechanisms complement each other.

### 13.3. A version catalog is not a lockfile

A version catalog centralizes aliases and version requests. Dependency locking records resolved versions. Dependency verification checks artifact contents. These mechanisms serve different purposes:

| Mechanism | What does it control? |
|---|---|
| Version catalog | How dependencies and versions are declared in the build |
| Dependency constraints/platform | Version rules in the graph |
| Dependency locking | Resolved versions for configurations |
| Dependency verification | Integrity/authenticity of downloaded artifacts |

A project can use all four together for clearer dependency control.

## 14. Common mistakes when reading the graph

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Actual version differs from directly declared version | Another dependency requests a higher version or a constraint applies | Use `dependencyInsight` |
| Missing class at runtime | Dependency is only on compile classpath or was excluded | Compare `compileClasspath` and `runtimeClasspath` |
| Dependency appears despite not being directly declared | Pulled in via transitive dependency or another plugin/configuration | Inspect paths in `dependencies` |
| Two configurations produce different results | Each configuration has its own graph and attributes | Inspect each specific configuration |
| No compatible variant found | Consumer attributes do not match producer variants | Inspect the variant error message and metadata |
| Resolution fails due to strict version | Constraints cannot be satisfied simultaneously | Check constraints and `dependencyInsight` |
| Exclusion does not remove module | Another dependency path still brings the module into the graph | Inspect all paths in the graph |
| Local build and CI resolve differently | Different repositories, dynamic versions, lock state, or metadata | Compare repositories and dependency locks |
| Declared dependency is not downloaded immediately | Configuration has not been consumed by a task or artifact is not needed yet | Identify which task and configuration are resolved |

Do not fix graph errors by adding versions or exclusions at random. First find the dependency path introducing the module, the version requests, and the resolution rules in effect.

## 15. Workflow for investigating an unwanted dependency

When encountering an unexpected library or version, follow this sequence:

1. **Identify the task and configuration.** For example, if an error occurs when running the application, start with `runtimeClasspath`; for compile errors, inspect `compileClasspath`.
2. **List the graph.** Run `dependencies` for that configuration to see the dependency paths.
3. **Trace the module.** Use `dependencyInsight` with the module name to see version requests and selection reasons.
4. **Inspect metadata.** Check the POM or Gradle Module Metadata of relevant modules to understand transitive dependencies and variants.
5. **Check constraints/platforms.** Look for BOMs, version constraints, rich versions, resolution strategies, or dependency substitutions.
6. **Choose the right fix.** Upgrade the parent dependency, update the platform, add a reasoned constraint, or exclude an unnecessary dependency if safe.
7. **Re-verify the graph.** Re-run `dependencies` and `dependencyInsight` to confirm the correct version/variant.
8. **Run relevant verification.** Compile, run tests, and run smoke tests to confirm the change does not break compatibility.

If consistent builds between local and CI are required, update lock state and dependency verification according to the project's workflow.

## 16. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Lines in the `dependencies` block are all the libraries used | They are only direct declarations; metadata may pull in transitive dependencies |
| Every dependency always has exactly one version request | A module can be requested via multiple paths with multiple versions |
| The version written in the build script is always the final version | Resolution may select a different version due to conflicts and constraints |
| `implementation` and `runtimeOnly` are identical | One participates in compile and runtime; the other is for runtime only |
| A BOM automatically downloads every library in its list | A BOM provides constraints; modules enter the graph only when requested |
| A version catalog locks the graph | A catalog aids declarations; a lockfile controls resolved versions |
| Excluding on one dependency removes the module from the entire build | Another path may still pull the module into the graph |
| Same coordinates always mean the same variant | Variants are selected according to consumer attributes |
| The dependency graph is the task graph | The dependency graph describes components/modules; the task graph describes work to execute |
| Having a JAR in the cache means the dependency is being used | You must check the graph of the configuration consumed by the task |

## 17. Checklist for reading and controlling the dependency graph

When you need to understand a project's actual libraries, determine:

- [ ] In which configuration is the dependency directly declared?
- [ ] Which configuration does the task use?
- [ ] What transitive dependencies are in the graph?
- [ ] Is any module requested via multiple paths?
- [ ] Which version was selected and why?
- [ ] Do any platforms/BOMs or dependency constraints influence the result?
- [ ] Is the variant suitable for compile/runtime and the target platform?
- [ ] Are there any exclusions, substitutions, forces, or resolution rules?
- [ ] Are repositories and source metadata consistent?
- [ ] Is dependency locking used for builds requiring stability?
- [ ] Does dependency verification check downloaded artifacts?
- [ ] After modifying the graph, have compile/tests/smoke tests confirmed behavior?

## Conclusion

Dependency declarations in a build script describe only the modules a project directly requests and the configurations that use them. Gradle reads metadata, expands transitive dependencies, resolves version conflicts and constraints, selects variants matching consumer needs, and supplies the required artifacts to the compile or runtime classpath. The result is a concrete dependency graph for each configuration.

To know which libraries are actually used, inspect the graph instead of merely reading the `dependencies` block. The `dependencies` task reveals dependency paths; `dependencyInsight` explains the selected version and its reasons. Combining appropriate configurations, platforms/constraints, dependency locking, and verification makes the graph understandable, stable, and traceable.
