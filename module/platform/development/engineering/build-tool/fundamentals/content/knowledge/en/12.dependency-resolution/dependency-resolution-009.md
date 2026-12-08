# Distinguishing the Declared Graph from the Actual Loaded Files

When declaring a dependency in Gradle, we commonly write library coordinates such as `org.example:service-client:2.0`. Yet coordinates are not a JAR file, and the list of dependencies in a build script is not yet the list of files that a task or JVM actually uses.

To understand a project's dependencies accurately, you must distinguish several layers: **dependency declarations**, **the dependency graph after Gradle resolution**, **resolved artifacts/files**, **the classpath supplied to a task**, and **the classes the JVM actually loads at runtime**. These layers are related, not equivalent. Confusing them easily leads to wrong conclusions when debugging missing classes, version conflicts, artifact size, or runtime behavior.

## 1. Five layers to distinguish

You can trace dependencies through this general flow:

~~~text
dependencies { ... }
Direct declarations and dependency rules
              |
              v
Dependency resolution
Select components, versions, and variants
              |
              v
Resolved dependency graph
Nodes and edges after resolution
              |
              v
Resolved artifacts / files
JARs, ZIPs, directories, or transformed files
              |
              v
Task classpath / packaged artifact
Set of files consumed by task or packaged
              |
              v
Runtime classloader
Loads classes/resources when needed by program
~~~

| Layer | Question answered | Example |
|---|---|---|
| Declaration | Which dependencies does the project request? | `implementation 'org.example:client:2.0'` |
| Resolved graph | Which components and versions did Gradle select, and by what relationships? | `client:2.0` pulls in `http-core:5.1` |
| Artifact/file | Which concrete artifacts were resolved? | `client-2.0.jar`, `http-core-5.1.jar` |
| Classpath/packaging | Which files are supplied to a task or application? | `runtimeClasspath` or `bootJar` contents |
| Class loading | Which classes/resources does the JVM actually load during execution? | `Client.class` is loaded when code invokes it |

The key takeaway is that a declared dependency does not necessarily correspond to a single file; a component in the graph might provide no runtime file; a single artifact can contain thousands of classes; and the JVM normally loads only a fraction of the classes available on the classpath.

## 2. Dependency declarations are not yet the resolved dependency graph

The `dependencies` block describes the project's requests. For example:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.example:service-client:2.0'
    runtimeOnly 'org.example:database-driver:4.1'
    testImplementation 'org.example:test-fixtures:1.3'
}
~~~

These are the directly declared dependencies. Reading this snippet tells us the project requests:

- Service client for compile and runtime via `implementation`.
- Database driver on the runtime classpath only via `runtimeOnly`.
- Test fixtures for testing via `testImplementation`.

However, this declaration block does not reveal every transitive dependency Gradle will select. `service-client` might depend on an HTTP client, logging API, or serialization library. Those dependencies can appear in the graph even though they are not written directly in the `dependencies` block.

Declarations may also be accompanied by constraints, platforms, exclusions, substitutions, dependency locking, and attributes. Those rules influence resolution outcomes.

### Direct dependencies and transitive dependencies

A **direct dependency** is a dependency explicitly declared by the project. A **transitive dependency** is a dependency requested by another dependency through module metadata or project relationships.

For example:

~~~text
Application
  |
  +--> service-client:2.0
          |
          +--> http-core:5.1
          |
          +--> logging-api:2.0
~~~

The project declares only `service-client:2.0`, yet the graph can also include `http-core` and `logging-api`. This is why the coordinate list in the build script is usually shorter than the resolved dependency graph.

Transitive dependencies are determined from metadata provided by modules, such as Gradle Module Metadata or a Maven POM. If metadata is declared inaccurately, the constructed graph may not fully reflect the libraries the code actually requires.

### A declaration can be altered during resolution

A version request in the build script is not always the final selected version. For example, multiple branches may request different versions of the same module:

~~~text
Application
  |
  +--> feature-a
  |      |
  |      +--> shared-core:1.8
  |
  +--> feature-b
         |
         +--> shared-core:2.1
~~~

Gradle applies version selection rules, constraints, and metadata to pick a suitable version. Under ordinary default rules for the same module, the higher version may be chosen; however, rich version constraints, platforms, strict constraints, capabilities, or resolution rules can produce a different outcome.

Therefore, distinguish **requested version** from **selected version**. Reading coordinates in the build script tells you only the request; the dependency report shows the resolution outcome.

## 3. The resolved dependency graph represents components and relationships

Once a configuration is resolved, Gradle holds a dependency graph showing selected components and relationships among them.

A node in the graph can represent:

- An external module dependency fetched from a repository.
- A project dependency pointing to another project in the build.
- A directly declared file dependency.
- A platform or component participating in version/variant management.
- A component selected after substitution or a resolution rule.

An edge represents a dependency relationship between a requesting component and a selected component. The graph can also reflect excluded dependencies, constraints, version conflicts, or variant selections through metadata and resolution reports.

### The graph is not a list of file paths

Graph example:

~~~text
:app
  |
  +--> org.example:service-client:2.0
  |       |
  |       +--> org.example:http-core:5.1
  |       |
  |       +--> org.example:logging-api:2.0
  |
  +--> org.example:json-api:1.4
~~~

The graph tells you which components link to which components. It does not directly tell you which cache path holds the files, how those files were transformed, or which classes the JVM loaded.

One component can have multiple artifacts. Conversely, one artifact can hold many packages/classes. A platform/BOM can participate in the graph to supply constraints without necessarily producing a corresponding runtime JAR.

### Variant selection is part of resolution

A module can provide multiple variants, such as variants for compile and runtime or for different JVM versions. Gradle matches consumer configuration attributes against producer variants to select the appropriate one.

For instance, `compileClasspath` typically requests compile usage, whereas `runtimeClasspath` requests runtime usage. The same module can be resolved via different variants, and final artifacts can differ by variant.

Consequently, two configurations can resolve similar graphs yet retrieve different artifacts. To understand the result, examine both the dependency graph and variant/artifact selection.

## 4. Artifacts are the files provided by components

An **artifact** is the file content or output supplied by a component to a consumer. In Java builds, an artifact is usually a JAR, though not always just one JAR.

A component can provide:

- A primary JAR.
- Multiple artifacts, such as a primary JAR and an auxiliary artifact.
- Artifacts with classifiers such as `sources` or `javadoc`.
- A directory or a file transformed according to artifact type/attributes.
- Metadata/variants that provide no runtime artifact like a typical Java library.

Artifact selection depends on configuration, variants, attributes, artifact types, and consumer requirements.

### One component does not always correspond to one file

For example, a single module may have multiple artifacts:

~~~text
org.example:compiler-tools:3.0
    |
    +--> compiler-tools-3.0.jar
    |
    +--> compiler-tools-3.0-model.jar
    |
    +--> compiler-tools-3.0-sources.jar
~~~

Depending on configuration and requirements, Gradle resolves the matching artifacts. Do not count nodes in the graph and conclude that is the final number of JAR files.

A platform/BOM can appear in the graph whose role is providing version constraints. It does not necessarily show up as a JAR on the runtime classpath. A dependency can be selected yet have no artifact suitable for runtime use if metadata/variants provide no corresponding file.

### Artifact transforms can produce files different from downloaded files

Gradle supports artifact transforms to convert artifacts from one form to another per consumer requirements. For example, a plugin or build may request an extracted or transformed artifact format.

In that case, distinguish:

- Original files downloaded from a repository and stored in the dependency cache.
- Outputs generated by an artifact transform.
- Files ultimately received by the task on its classpath or file collection.

The file used by a task may be a transform output inside the Gradle cache rather than the path to the original downloaded archive.

## 5. Dependency cache, artifact files, and project outputs

Three file areas are frequently confused:

| Area | What does it contain? | Example |
|---|---|---|
| Gradle dependency cache | Metadata and artifacts downloaded from repositories; may also hold transform data | Gradle User Home |
| Project build directory | Outputs produced by the project's tasks | `build/classes`, `build/libs` |
| Runtime/package directory | Files or archives deployed or executed | `app.jar`, distribution directory |

A downloaded dependency is not necessarily packaged into the application's artifact. It might be used only in the compile classpath, test classpath, or a separate build task.

Similarly, a JAR in `build/libs` may be an artifact built by the project itself, not a downloaded external dependency.

### A file in the cache does not mean the file is currently used

Gradle can keep multiple versions of the same module in its cache because different builds require different versions. Finding a JAR file in Gradle User Home does not mean the current configuration resolved it or the task is using it.

To find which files belong to a specific configuration, inspect that configuration's file collection or artifact results. Never rely on finding a file in the cache as sole proof of classpath membership.

## 6. The classpath is a set of files that can supply classes/resources

A **classpath** is the list of locations where the compiler or JVM can search for classes and resources. In Java builds, Gradle typically constructs compile and runtime classpaths per source set.

- The compile classpath supplies classes needed by the compiler.
- The runtime classpath supplies classes/resources to the application or tests when running.
- The annotation processor path supplies processors to the compiler; this is a separate environment and should not be equated with the application's runtime classpath.
- Plugins/build logic have their own classpaths serving Gradle.

For example, `runtimeClasspath` might contain:

~~~text
build/classes/java/main/
build/resources/main/
~/.gradle/caches/.../service-client-2.0.jar
~/.gradle/caches/.../http-core-5.1.jar
~/.gradle/caches/.../logging-api-2.0.jar
~/.gradle/caches/.../database-driver-4.1.jar
~~~

This is an illustrative example. Actual paths depend on OS, Gradle User Home, versions, artifact transforms, and project configuration.

A classpath can include project output directories, not only JARs. Therefore, filtering only for files with the `.jar` extension can miss classes provided by output directories or directory dependencies.

### Compile classpath and runtime classpath differ

For example:

~~~groovy
dependencies {
    implementation 'org.example:core-api:1.0'
    compileOnly 'org.example:container-api:1.0'
    runtimeOnly 'org.example:database-driver:1.0'
}
~~~

The compile classpath can see `core-api` and `container-api`. The typical runtime classpath has `core-api` and `database-driver`; `container-api` is expected to be provided by the runtime environment if the application needs it.

Thus, a file present on the compile classpath is not necessarily on the runtime classpath. Likewise, a file present on the runtime classpath is not necessarily visible to the compiler.

## 7. Classpath membership does not mean classes are actually loaded by the JVM

This is a critical boundary.

If a JAR is on the runtime classpath, the JVM can locate classes inside that JAR. This does not mean every class inside the JAR is read or loaded as soon as the program starts.

The JVM and classloaders generally load classes when code needs them. Unused classes may never be loaded during that execution. Resources are similarly read only when the application or framework requests them.

~~~text
runtimeClasspath
  |
  +--> library-a.jar
  |       +--> A.class
  |       +--> B.class
  |       +--> C.class
  |
  +--> library-b.jar
          +--> D.class
          +--> E.class

Application execution:
  - A.class is referenced -> may be loaded
  - B.class is unused -> may never be loaded
  - C.class used only in rare branch -> loaded only if that branch runs
  - D.class discovered by framework -> may be loaded
  - E.class unreferenced -> may never be loaded
~~~

Therefore, use precise terminology:

- **Resolved/downloaded:** Gradle resolved or retrieved the artifact.
- **On classpath:** file/directory is available to the compiler or classloader.
- **Packaged:** contents were included in the distribution artifact.
- **Loaded:** the JVM loaded the class into a classloader.
- **Initialized:** the class underwent initialization according to JVM rules.
- **Executed:** a specific method or code path was executed.

These states are not interchangeable.

### Classloaders affect which classes are loaded

A Java application can use multiple classloaders, such as an application classloader, plugin framework, application server, or module system. Two classes with the same fully qualified name loaded by two different classloaders can be treated by the JVM as two distinct types.

Thus, knowing a JAR is on the classpath does not necessarily explain everything about class loading if the application uses custom classloaders, module layers, or containers.

When investigating `ClassNotFoundException`, `NoClassDefFoundError`, or `ClassCastException`, inspect the classpath, classloaders, and the moment code accesses the class—not just the dependency graph.

## 8. Example: graph contains more dependencies than declared

Suppose an application declares:

~~~groovy
dependencies {
    implementation 'org.example:order-client:3.0'
}
~~~

Module metadata shows:

~~~text
order-client:3.0
  +--> json-core:2.2
  +--> http-transport:4.0
          +--> logging-api:2.1
~~~

The resolved graph may be:

~~~text
:app
  |
  +--> order-client:3.0
          |
          +--> json-core:2.2
          |
          +--> http-transport:4.0
                  |
                  +--> logging-api:2.1
~~~

Corresponding runtime artifacts may include:

~~~text
order-client-3.0.jar
json-core-2.2.jar
http-transport-4.0.jar
logging-api-2.1.jar
~~~

The build script declares only one direct dependency, yet the runtime classpath contains multiple files due to transitive dependencies.

If `http-transport` simultaneously pulls in a different version of `logging-api`, Gradle resolves the conflict according to rules and constraints. The final file on the runtime classpath is the artifact of the selected version, not every originally requested version.

## 9. Example: graph contains a component that does not become a runtime JAR

A project may declare a platform:

~~~groovy
dependencies {
    implementation platform('org.example:service-bom:5.0')
    implementation 'org.example:service-api'
    implementation 'org.example:service-json'
}
~~~

The BOM provides constraints to manage versions for related modules. It participates in resolution and can appear in graph reports, yet does not necessarily become a JAR that the application loads at runtime.

The `service-api` and `service-json` modules are the dependencies that actually supply artifacts for compile/runtime according to their variants.

This illustrates that the number of components in the graph and the number of files on the classpath do not necessarily match.

## 10. Exclusions, constraints, and substitutions make the graph differ from initial declarations

Dependency declarations are not always kept verbatim as originally written. Several mechanisms can reshape the graph.

### Exclusion

A transitive dependency can be excluded from a branch:

~~~groovy
dependencies {
    implementation('org.example:legacy-client:1.0') {
        exclude group: 'org.example', module: 'old-logging'
    }
}
~~~

The exclusion affects the graph built from that dependency. However, if another branch still requests the same module, the module can continue to appear in the graph through that other branch.

Do not use exclusions merely to hide a version conflict error before understanding which components require the excluded module.

### Dependency constraint

A constraint can influence the selected version without adding a new dependency as a direct request:

~~~groovy
dependencies {
    constraints {
        implementation('org.example:shared-core:2.4') {
            because 'Use the version validated by the application'
        }
    }
}
~~~

Constraints participate in version resolution. They can upgrade, restrict, or require versions depending on constraint type and declaration.

### Dependency substitution

Resolution rules or composite builds can replace a module dependency with a project dependency or another component. In that case, the originally declared coordinates no longer point directly to the final artifact.

For example, during development, an external module can be substituted with a local project. The dependency graph will reflect the component chosen after substitution.

### Version conflicts and dynamic versions

If dynamic versions such as `2.+` or changing versions are declared, resolution outcomes can vary with metadata/repository state across runs. Dependency locking and version catalogs help manage versions more clearly, though a version catalog by itself does not lock the entire graph.

When build reproducibility matters, inspect selected versions and consider appropriate dependency locking/verification.

## 11. Inspecting the dependency graph with Gradle

Gradle has tasks to report the dependency graph.

### Inspecting the runtime classpath graph

~~~shell
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

The report displays direct and transitive dependencies resolved for the `app` project's runtime classpath. Symbols in the report indicate conflicted, substituted, or specially handled dependencies.

### Inspecting the compile classpath graph

~~~shell
./gradlew :app:dependencies --configuration compileClasspath
~~~

Comparing compile and runtime helps identify which dependencies are compile-only and which are present at runtime.

### Seeing why a version was selected

~~~shell
./gradlew :app:dependencyInsight --dependency logging-api --configuration runtimeClasspath
~~~

`dependencyInsight` focuses on one module, showing the paths requesting it and why Gradle chose that version/variant. It is useful when suspecting a version conflict or unwanted transitive dependency.

### Viewing configurations

~~~shell
./gradlew :app:dependencies
~~~

This command reports dependency configurations of the project. In large projects, specify the configuration to investigate so output stays concise and readable.

## 12. Inspecting actual resolved artifacts and files

The graph tells you components and relationships; when you need actual files, inspect the configuration's artifacts or file collection.

Simple Groovy build script example:

~~~groovy
tasks.register('printRuntimeFiles') {
    doLast {
        configurations.runtimeClasspath.files
            .sort { it.absolutePath }
            .each { file ->
                println file.absolutePath
            }
    }
}
~~~

Running this task resolves `runtimeClasspath` and prints files in its file collection. Output can include JARs, files, or directories depending on dependencies and variants.

This example is for observation. In production task types, declare classpaths using proper properties such as `@Classpath` or `ConfigurableFileCollection` so Gradle manages inputs and dependencies properly; avoid resolving configurations eagerly during the configuration phase.

### Inspecting artifact results and component identity

Gradle APIs also allow inspecting artifact results of a configuration:

~~~groovy
tasks.register('printResolvedArtifacts') {
    doLast {
        configurations.runtimeClasspath.incoming.artifacts.artifacts.each { artifact ->
            println artifact.id.componentIdentifier.displayName +
                ' -> ' + artifact.file.absolutePath
        }
    }
}
~~~

This connects component information to the artifact file Gradle supplies. For deeper investigation, you can inspect variant and artifact identifiers from the corresponding APIs.

### Inspecting the graph with ResolutionResult

You can read components and dependency relationships from `ResolutionResult`:

~~~groovy
import org.gradle.api.artifacts.result.ResolvedDependencyResult

tasks.register('printResolvedGraph') {
    doLast {
        def result = configurations.runtimeClasspath.incoming.resolutionResult

        result.allComponents.each { component ->
            println component.id.displayName

            component.dependencies.each { dependency ->
                if (dependency instanceof ResolvedDependencyResult) {
                    println '  -> ' + dependency.selected.id.displayName
                }
            }
        }
    }
}
~~~

This example observes the graph at the component level. It does not print file paths; to see files, inspect artifact results or file collections as shown previously.

In real build logic, keep in mind that accessing `resolutionResult` or a file collection triggers configuration resolution. Resolve configurations intentionally—typically during task execution or where APIs allow—and avoid accessing configurations not meant for resolution.

## 13. Comparing graph, artifacts, and runtime class loading when debugging

Each error type calls for checking the right layer.

| Symptom | First layer to check | Tools/inspection direction |
|---|---|---|
| Dependency not found in repository | Repository and resolution | `--info` logs, repositories/credentials |
| Wrong version selected | Resolved graph | `dependencies`, `dependencyInsight` |
| Graph has module yet expected file is missing | Variant and artifact selection | Dependency report, artifact results, attributes |
| Compiler cannot find class | Compile classpath | `compileClasspath`, compile task logs |
| Application missing class at runtime | Runtime classpath/packaged artifact | `runtimeClasspath`, artifact contents, classloader |
| Tests missing class when running | Test runtime classpath | `testRuntimeClasspath`, test worker logs |
| File on classpath yet class still fails to load | Class name, classloader, module access, runtime path | JVM diagnostics, classloader logging |
| Multiple JARs contain the same class | Classpath order, shading, duplicate classes | Inspect JAR contents and classloaders |
| Deployed artifact missing dependency | Packaging/distribution | Inspect actual JAR/WAR/distribution |

### Compile succeeds yet runtime fails

For instance, a project declares a dependency with `compileOnly`. The compiler finds the class so compilation succeeds, yet the runtime environment does not provide that class. When code needs the class, the JVM can throw `ClassNotFoundException` or `NoClassDefFoundError`.

The compile graph contains that dependency while the runtime classpath does not. Checking only the compile graph will miss this deployment issue.

### Dependency is on the runtime classpath yet missing from the application JAR

When building a plain JAR with the Java plugin, the `jar` task normally packages only the project's classes/resources and does not automatically bundle all dependencies into a single JAR. Dependencies still live separately on the runtime classpath and must be supplied at launch.

With executable/fat JARs or distribution plugins, packaging differs. For instance, the Spring Boot plugin has a `bootJar` task that packages the application together with dependencies in an executable archive layout. Always inspect the actual generated artifact rather than inferring from the runtime graph.

### File is on classpath yet the JVM does not load a class

A JAR can contain thousands of classes while a given execution uses only a small subset. If a class is never referenced, not scanned by a framework, or sits on an unexecuted code branch, the JVM may never load that class.

Therefore, the runtime classpath file list is not proof of which classes were loaded. To know which classes were actually loaded, use JVM runtime diagnostics or class-loading inspection tools.

## 14. Inspecting files inside packaged artifacts

If issues appear after deployment, inspect the output artifact rather than only dependency reports.

For a regular JAR, you can list contents:

~~~shell
jar tf build/libs/app.jar
~~~

For a ZIP:

~~~shell
unzip -l build/distributions/app.zip
~~~

Exact commands depend on tools available on your OS. On Windows, you can use JDK tools or appropriate archive utilities.

Inspecting the artifact confirms:

- Whether project classes were packaged.
- Whether resources are present.
- Whether dependencies were bundled, if the archive type is configured to do so.
- Whether metadata such as the manifest is correct.
- Whether an old artifact or stale files from a previous build were picked up by mistake.

A regular JAR may not contain external dependencies. If the application is deployed with a separate `lib` directory or container-provided classpath, inspect both the distribution layout and launch command.

## 15. Why do dependency counts and file counts not match?

There are many reasons:

1. One directly declared dependency can pull in many transitive dependencies.
2. Multiple branches may request the same module; the graph may have multiple edges while selecting only one matching component/version.
3. One component can supply multiple artifacts or classifier artifacts.
4. A platform/BOM can participate in the graph without producing a runtime JAR.
5. An artifact transform can create new files from an original artifact.
6. A project dependency can supply an output directory or multiple artifacts.
7. A file collection can contain directories, not just archives.
8. Some files on the classpath are never loaded by the JVM during a run.
9. One JAR file can contain many classes and resources.
10. An application archive can bundle many dependencies into a single distribution file.

Therefore, never treat line counts in a dependency tree, file counts in the Gradle cache, JAR counts on the classpath, or loaded class counts as interchangeable numbers.

## 16. A layer-by-layer investigation workflow from declaration to actual files

When determining whether a library is genuinely used, step through the layers:

**Step 1 — Locate direct declarations**

Inspect the `dependencies` block, version catalog, platforms, and applied configurations. Identify which project/source set declares the dependency directly.

**Step 2 — Inspect the resolved graph**

Run `dependencies` for the exact configuration. Identify transitive modules, selected versions, dependency paths, and indicators of conflicts/substitutions.

**Step 3 — Check module selection reasons**

Use `dependencyInsight` to understand why a version was selected, where the dependency came from, and which constraints took effect.

**Step 4 — Inspect artifacts/files**

Inspect `configuration.incoming.artifacts` or the corresponding file collection. Identify which files were resolved, whether any were transformed, and whether any are directory dependencies.

**Step 5 — Inspect the task's classpath**

Check which configuration the compile, test, or run task uses. Do not assume every task uses `runtimeClasspath`; individual tasks can have their own classpaths.

**Step 6 — Inspect packaged artifacts**

List contents of the JAR/WAR/ZIP or distribution. Determine whether dependencies are bundled, placed in a separate folder, or provided by the runtime environment.

**Step 7 — Inspect runtime class loading**

If the file is already on the classpath yet errors persist, investigate classloaders, module access, class names, classpath ordering, and class loading timing. When needed, enable JVM logging/diagnostics suitable for the environment.

## 17. Common misconceptions

| Easily confused | Correct understanding |
|---|---|
| One dependency line corresponds to one JAR file | A dependency may pull in multiple transitive components or supply no runtime JAR |
| The dependency tree is a list of files on disk | The tree represents components and relationships after resolution |
| The version in the build script is always the version used | Gradle may pick another version due to conflicts, constraints, and resolution rules |
| A component in the graph definitely has a file on the runtime classpath | Platforms/constraints or variants may not supply a runtime JAR |
| A file in the Gradle cache is definitely being used | The cache can hold multiple versions/artifacts from other builds |
| A file on the classpath means the JVM loaded every class inside it | The JVM typically loads classes on demand |
| Runtime classpath equals the contents of the application JAR | Archive plugins govern packaging; a plain JAR usually does not bundle dependencies |
| Compile classpath and runtime classpath are identical | `compileOnly`, `runtimeOnly`, variants, and plugins create differences |
| One module has only one artifact | A component can provide multiple artifacts or variants |
| Downloaded files are always the exact files tasks consume | Artifact transforms can produce different outputs for consumers |

## 18. Quick lookup table

| Want to know... | Where to look |
|---|---|
| Which dependencies does the project declare? | `dependencies { }` and version catalog |
| Which transitive dependencies were selected? | `dependencies --configuration ...` |
| Why was a version selected? | `dependencyInsight` |
| Which components belong to the resolved graph? | `ResolutionResult` |
| Which artifact files were resolved? | `incoming.artifacts` |
| Which files/directories are on the classpath? | File collection of the configuration/task |
| What does the application artifact contain? | List contents of JAR/WAR/ZIP/distribution |
| Which classes did the JVM actually load? | JVM class-loading diagnostics or runtime tools |

When investigating dependencies, always state explicitly whether you are referring to declarations, the resolved graph, artifacts/files, the classpath, or classes loaded by the JVM. Precise terminology helps you pick the right tool and avoid mistaking a component in the dependency tree for a physical file or an executed class in the application.
