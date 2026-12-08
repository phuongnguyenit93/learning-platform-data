# Fat JAR or Uber JAR and Library Merging Principles

A standard Java JAR usually contains only the classes and resources of the project itself. When an application also depends on external libraries, the JVM must locate those libraries via the classpath or module path at runtime. A **Fat JAR** (also called an **uber JAR**) is a packaging approach in which the application's classes and resources, along with required contents from runtime dependencies, are placed into a single larger JAR.

Bundling everything into one file simplifies distribution and launching, but merging multiple JARs requires careful handling of colliding class names, resources, service providers, manifests, signatures, and special metadata. Producing a JAR does not guarantee it will run properly: choosing the wrong library version or losing metadata during merging can cause the application to fail on startup or only when a specific feature is invoked.

## 1. Plain JAR, Executable JAR, and Fat JAR

These concepts are related but not synonymous.

### Plain JAR

A JAR is an archive file containing classes, resources, and metadata of a library or application. JARs are created by the Java `jar` tool or by Gradle's `jar` task.

With the Java plugin, the `jar` task normally packages the output of the `main` source set. If the application depends on external libraries, those libraries are normally not copied automatically into a plain JAR.

Example:

~~~text
app.jar
├── META-INF/
└── com/example/app/
    └── Main.class
~~~

If `Main` uses a class from the Gson library, the JVM still needs to find the Gson JAR at runtime.

### Executable JAR

An Executable JAR is a JAR declaring a startup class in its manifest, typically via the `Main-Class` attribute.

Example `MANIFEST.MF`:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main

~~~

Then you can run:

~~~bash
java -jar app.jar
~~~

An Executable JAR is not necessarily a Fat JAR. It may contain only application classes and point to external libraries via the manifest `Class-Path` attribute or rely on a launch script that configures the classpath.

### Fat JAR or Uber JAR

A Fat JAR is a JAR that packages both the application's classes/resources and selected runtime dependencies. For the example above, the contents might look like:

~~~text
app-all.jar
├── META-INF/
├── com/example/app/
│   └── Main.class
└── com/google/gson/
    └── Gson.class
~~~

Libraries are unpacked and their contents are placed into the same archive. Typically, a Fat JAR is also configured with `Main-Class` so it can be launched with `java -jar`.

The names **fat JAR** and **uber JAR** are often used interchangeably. This is a packaging convention, not a distinct Java file format.

| Concept | Contains App Classes | Contains Runtime Dependencies | Runnable via `java -jar` |
|---|---:|---:|---:|
| Standard library JAR | May contain | Not necessarily | Usually lacks `Main-Class` |
| Thin executable JAR | Yes | Not necessarily | Yes, if manifest and dependencies are provided |
| Fat/uber JAR | Yes | Yes, merged into the archive | Usually yes |
| Distribution with `lib` directory | Inside app JAR | Separate JARs | Usually launched via script |

## 2. Why Merge Libraries?

Suppose an application uses an HTTP client, a JSON parser, and a logging implementation. If only the application JAR is released, the deployer must also receive the dependency JARs and configure the classpath properly.

For a small application, that might be run with:

~~~bash
java -cp "app.jar:lib/*" com.example.app.Main
~~~

On Windows, the classpath separator is a semicolon:

~~~powershell
java -cp "app.jar;lib/*" com.example.app.Main
~~~

A Fat JAR consolidates the required contents into a single file:

~~~bash
java -jar app-all.jar
~~~

Several benefits:

- Distributes a single artifact.
- Simple launch command.
- Reduces the risk of forgetting a dependency during deployment.
- Fits certain container, job, or command-line application environments.
- Packages the exact dependency versions selected during the build.

However, a Fat JAR does not automatically solve all dependency problems. If two libraries require incompatible versions of the same module, the build still has to select a compatible version. If resources are overwritten or metadata is lost during merging, the application may behave incorrectly.

## 3. Gradle `jar` Task and `runtimeClasspath`

With the Java plugin, the `jar` task builds a JAR from application outputs. Runtime dependencies are normally not merged in this task.

Gradle distinguishes configurations such as:

- **`implementation`:** dependencies needed for compiling and running the main source set.
- **`runtimeOnly`:** dependencies needed only at runtime.
- **`compileOnly`:** dependencies needed only at compile time and not automatically present at runtime.
- **`testImplementation` and `testRuntimeOnly`:** dependencies for testing.

When building a Fat JAR, the right runtime dependencies must be included in the archive. Packaging tools normally use `runtimeClasspath` as the dependency source because it holds the artifacts needed when the application runs.

Do not bundle dependencies from every configuration. Including test frameworks, compiler helpers, or compile-only dependencies in a Fat JAR inflates file size and may introduce unwanted components.

One point to remember: a Fat JAR only contains dependencies that Gradle resolved. If a dependency is missing from metadata, accidentally excluded, or placed in a different configuration, merging cannot automatically detect and add it.

## 4. Creating a Fat JAR with the Gradle Shadow Plugin

The Gradle Java plugin does not provide a general-purpose Fat JAR task that handles all library merging rules automatically. A popular choice is the **Shadow plugin**, which supports creating uber JARs, handling resources, and package relocation.

The plugin is currently used under the ID `com.gradleup.shadow`. Choose and pin a version compatible with your project's Gradle Wrapper and JDK; the version placeholder below should be replaced with your chosen version.

Groovy DSL `build.gradle` example:

~~~groovy
plugins {
    id 'java'
    id 'application'
    id 'com.gradleup.shadow' version '<shadow-plugin-version>'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.google.code.gson:gson:2.11.0'
}

application {
    mainClass = 'com.example.app.Main'
}

tasks.named('shadowJar') {
    archiveClassifier = 'all'

    manifest {
        attributes 'Main-Class': application.mainClass.get()
    }

    mergeServiceFiles()
}

tasks.named('build') {
    dependsOn tasks.named('shadowJar')
}
~~~

Kotlin DSL example:

~~~kotlin
import com.github.jengelman.gradle.plugins.shadow.tasks.ShadowJar

plugins {
    java
    application
    id("com.gradleup.shadow") version "<shadow-plugin-version>"
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.google.code.gson:gson:2.11.0")
}

application {
    mainClass.set("com.example.app.Main")
}

tasks.named<ShadowJar>("shadowJar") {
    archiveClassifier.set("all")

    manifest {
        attributes["Main-Class"] = application.mainClass.get()
    }

    mergeServiceFiles()
}

tasks.named("build") {
    dependsOn("shadowJar")
}
~~~

In this example, `shadowJar` is the task creating the Fat JAR. `archiveClassifier` sets the `all` suffix to distinguish the merged artifact from the plain JAR. `Main-Class` designates the class with the `main` method, while `mergeServiceFiles()` handles Java `ServiceLoader` descriptors.

After building:

~~~bash
./gradlew clean build
~~~

you may get two artifacts, with exact names depending on version and archive naming configuration:

~~~text
build/libs/
├── app-1.0.jar
└── app-1.0-all.jar
~~~

Run the Fat JAR:

~~~bash
java -jar build/libs/app-1.0-all.jar
~~~

**Note:** The example uses a placeholder for the plugin version to avoid pinning a version incompatible with your project's Gradle Wrapper. Replace the placeholder with a compatible released version before use. Plugin configuration APIs should also be verified against the pinned version.

## 5. Class Merging Principles and Handling Duplicate Classes

When unpacking multiple JARs into one archive, two libraries may contain the exact same class path, for example:

~~~text
org/example/Utils.class
~~~

One JAR contains version A, and another contains version B. Two classes with the same name cannot have their bytecode merged into a single valid class by concatenating files.

You must decide which class gets used:

- Select a single compatible dependency version.
- Exclude an unnecessary dependency from the graph.
- Use relocation if two libraries must keep separate namespaces and can be relocated safely.
- Replace a conflicting library with a compatible implementation.

Do not resolve duplicate classes by arbitrarily taking the first or last file. The outcome can depend on dependency ordering and cause `NoSuchMethodError`, `NoClassDefFoundError`, or wrong runtime behavior.

Before packaging, you can inspect the graph:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

To trace the origin of a module:

~~~bash
./gradlew dependencyInsight --dependency gson --configuration runtimeClasspath
~~~

Gradle resolves dependency versions before Shadow packages them. A Fat JAR normally contains the single version selected in `runtimeClasspath`, rather than retaining multiple versions of the same module for the JVM to pick per calling library.

## 6. Handling Duplicate Resources

Classes are not the only thing that can collide. Multiple JARs may contain resources at identical paths, such as:

- `META-INF/services/...`
- `META-INF/MANIFEST.MF`
- `application.properties`
- `reference.conf`
- Logging configuration files.
- Schema, XML, or framework metadata files.

When two archives share the same resource path, the packaging tool must decide whether to keep one copy, drop copies, or merge contents.

Three common scenarios exist:

1. **Only one copy is needed:** select the right copy and drop the others.
2. **Contents must be combined:** use a transformer to append or merge according to format.
3. **Semantically conflicting resources:** investigate which library owns the resource and choose configuration deliberately.

No single universal strategy is safe for every resource. For instance, concatenating two XML configuration files is not guaranteed to yield valid XML; keeping only the first file can drop declarations from another library.

## 7. `ServiceLoader` and `META-INF/services`

Java `ServiceLoader` discovers implementations via descriptors located at:

~~~text
META-INF/services/<interface-name>
~~~

For example, one library has:

~~~text
META-INF/services/com.example.spi.Formatter
~~~

with contents:

~~~text
com.example.json.JsonFormatter
~~~

Another library may provide:

~~~text
com.example.xml.XmlFormatter
~~~

If the Fat JAR retains only one service descriptor file, the other provider can disappear. The application then fails to discover all implementations even though the provider's classes are present in the archive.

With the Shadow plugin, you can use:

~~~groovy
tasks.named('shadowJar') {
    mergeServiceFiles()
}
~~~

In Kotlin DSL, call `mergeServiceFiles()` inside the corresponding `ShadowJar` task configuration.

This transformer merges service descriptor files to preserve the list of providers. When configuring duplicate resource strategies, ensure `META-INF/services/**` files reach the transformer rather than being excluded before merging. Exact syntax depends on the Shadow plugin version.

For example, a merged service descriptor may contain both providers:

~~~text
com.example.json.JsonFormatter
com.example.xml.XmlFormatter
~~~

Inspect the file contents inside the archive after building and run a test exercising `ServiceLoader` to confirm all providers are still discovered.

## 8. Framework Metadata and Resources Needing Custom Transformers

Some frameworks use resources in `META-INF` or configuration files to discover plugins, auto-configurations, schemas, or extensions.

Examples:

- Spring has metadata for handlers, schemas, and auto-configurations.
- Groovy has metadata for extension modules.
- Some configuration libraries use `reference.conf`.
- Logging frameworks have their own metadata or plugin registries.

If these files are overwritten, the application may start without discovering all integrations. Therefore, consult the framework's packaging documentation and configure the appropriate transformers.

Shadow provides transformers for several formats. For text resources whose contents can be concatenated, you can use `append` on the exact paths, for example:

~~~groovy
tasks.named('shadowJar') {
    append('META-INF/spring.handlers')
    append('META-INF/spring.schemas')
}
~~~

This is merely an example for resources specified by a framework as appendable. Do not apply `append` blindly to arbitrary XML, JSON, properties, or binary resources. Each type requires format-appropriate merging rules.

Across newer framework versions, metadata paths may change. Inspect the actual resources inside your dependencies and consult documentation for the exact framework version in use.

## 9. Manifest and `Main-Class`

A JAR's manifest holds descriptive metadata about the archive. To launch a Fat JAR with `java -jar`, a valid `Main-Class` is required:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main

~~~

Without `Main-Class`, the JVM may report:

~~~text
no main manifest attribute, in app-all.jar
~~~

If the class name is wrong, the JVM may report that it could not find or load the main class.

In a Fat JAR, dependencies are already merged into the archive, so `Class-Path` for individual external libraries is usually unnecessary. `Main-Class` is still required if running via `java -jar`.

Some libraries have their own manifests with special attributes. Do not copy a dependency's manifest as the main manifest for the entire application. Generate a manifest tailored to the application and retain only attributes truly needed.

## 10. Digital Signatures and Files in `META-INF`

A JAR can be digitally signed. Signatures typically involve files in `META-INF`, such as:

~~~text
META-INF/NAME.SF
META-INF/NAME.RSA
META-INF/NAME.DSA
META-INF/NAME.EC
~~~

When modifying JAR contents by unpacking and merging classes/resources, original signatures no longer validate the new contents. Keeping signature files from source JARs can cause signature verification to fail.

Principles:

- Do not carry old dependency signatures into a Fat JAR as if they still authenticate the new archive.
- Strip stale signature metadata when repackaging.
- If your organization requires signing release artifacts, sign the **final Fat JAR** after all contents have been merged.
- Retain build evidence and signing procedures per release policy.

You can use exclude patterns in Shadow configuration if appropriate for your plugin and project policy:

~~~groovy
tasks.named('shadowJar') {
    exclude 'META-INF/*.SF'
    exclude 'META-INF/*.DSA'
    exclude 'META-INF/*.RSA'
    exclude 'META-INF/*.EC'
}
~~~

Do not blindly exclude the entire `META-INF` directory, because it also holds service descriptors, licenses, notices, and other essential metadata.

## 11. Relocation: Renaming Packages to Avoid Conflicts

**Relocation** is the technique of renaming a class's package when building a Fat JAR. It is often referred to as shading.

For example, suppose an application wants to bundle its own version of a library under package `org.example.legacy`. You can move that package into an internal namespace:

~~~groovy
tasks.named('shadowJar') {
    relocate 'org.example.legacy', 'com.example.app.internal.shaded.legacy'
}
~~~

The classes are then packaged under the new namespace, reducing collision risk with another library using the same package.

Relocation can help when:

- Two dependencies require incompatible versions of the same library.
- An application distributes an internal library and wants to avoid conflicts with another application's dependencies.
- An embedded library needs a private namespace to avoid classpath collisions.

However, relocation carries risks:

- Reflection looking up classes by string name may not be updated.
- Configuration files, service descriptors, or metadata may contain old class names.
- Serialization or class names persisted in data or external config may break.
- Native methods and native libraries may depend on class/package names.
- If a relocated package appears in a public API, consumers may become incompatible.
- Source archive digital signatures become invalid after transformation.

Relocation is not a substitute for conflict resolution. Only use it when you clearly understand which dependency needs moving, all name-based references, and how to test after packaging.

## 12. Multi-Release JARs and Special Resources

Some JARs contain multiple bytecode versions inside directories:

~~~text
META-INF/versions/9/
META-INF/versions/17/
~~~

This is a **multi-release JAR**. The JVM can select an implementation matching the running Java version if the manifest includes:

~~~text
Multi-Release: true
~~~

When merging contents of a multi-release JAR into a Fat JAR, preserve the `META-INF/versions/` layout and appropriate manifest attribute. If `Multi-Release: true` is lost, the JVM may not use the version-specific classes as expected.

Additionally, some dependencies contain native libraries or OS/architecture-specific resources. Merging everything into one archive does not automatically make them cross-platform libraries. The application still needs a mechanism to select and load the proper native artifact for the runtime environment.

## 13. Module Descriptors and JPMS

A modular JAR can contain `module-info.class`. A flat Fat JAR merging multiple JARs into one archive cannot simply retain every dependency's module descriptor.

Source modules may export packages, require other modules, and define explicit boundaries. Once all classes are unpacked into a single JAR, those module boundaries are no longer represented as before.

Therefore:

- Flat Fat JARs are normally used as classpath archives; their classes belong to the unnamed module.
- If a Fat JAR is placed on the module path, the archive may be treated as a single module if it has a valid descriptor, or as an automatic module if no suitable descriptor exists.
- Multiple `module-info.class` files cannot be merged into one shared descriptor by concatenating files.
- If the application requires strict JPMS, keep separate modules on the module path or design a release module with an appropriate descriptor.
- For applications needing a custom runtime image, consider `jlink` instead of flattening all dependencies into one JAR.

Do not treat a Fat JAR that runs with `java -jar` as proof that the dependencies' module boundaries were preserved.

## 14. Licenses, NOTICE, and Dependency Provenance

Each dependency may carry its own license, copyright notice, and `NOTICE` file. When merging JARs, identically named files can collide.

If only one `LICENSE` or `NOTICE` file is retained, attributions for other dependencies can be lost. Excluding all of `META-INF` can strip legal information or required metadata.

A release workflow should:

- Identify licenses of both direct and transitive dependencies.
- Collect licenses and notices per organizational policy.
- Merge or retain legal files in a way that preserves attribution.
- Check the distribution terms of each library.
- Save a dependency report or SBOM so you know which artifacts built the Fat JAR.

A Fat JAR makes distributing the artifact easier, but it also makes identifying which library supplied a specific class harder without accompanying build metadata.

## 15. Version Conflicts and Dependency Ordering

A Fat JAR has only one path per class in the archive. If two dependencies contain classes at the same path, both versions cannot be kept unmodified under the same class name.

Example:

~~~text
library-a -> commons-library:1.0
library-b -> commons-library:2.0
~~~

If both versions contain identically named classes, merging requires an explicit decision. Gradle usually resolves version conflicts in the dependency graph before the packaging plugin runs. Inspect the result:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

And trace a specific module:

~~~bash
./gradlew dependencyInsight --dependency commons-library --configuration runtimeClasspath
~~~

If library A is incompatible with the chosen version, Fat JAR creation may still succeed, yet the application may fail when invoking A's functionality.

Resolution options:

- Upgrade A to support the unified version.
- Downgrade or upgrade direct dependencies to a compatible version.
- Use constraints or a platform to align versions.
- Exclude an unneeded transitive dependency and declare a compatible replacement version.
- Relocate a dependency if both must coexist and name references can be handled.

## 16. Packaging Alternatives to Fat JARs

A Fat JAR is not the only way to distribute an application with dependencies.

### Application Plugin and `lib` Directory

The Gradle Application plugin can produce a distribution containing the application JAR, separate dependencies in a `lib` directory, and launch scripts.

Example:

~~~kotlin
plugins {
    application
}

application {
    mainClass.set("com.example.app.Main")
}
~~~

Create the distribution:

~~~bash
./gradlew installDist
~~~

Typical layout:

~~~text
build/install/app/
├── bin/
│   ├── app
│   └── app.bat
└── lib/
    ├── app.jar
    ├── gson-2.11.0.jar
    └── other-library.jar
~~~

Gradle-generated scripts configure the classpath for JARs inside `lib`. This avoids merging resources and classes of all dependencies into one archive.

### Spring Boot Executable JAR

Spring Boot's executable JAR normally packages dependencies as nested JARs inside the archive, such as under `BOOT-INF/lib`, with application classes under `BOOT-INF/classes`.

This is an executable archive layout with its own loader, not a flat uber JAR where all dependency classes are unpacked into one shared namespace.

Do not confuse Spring Boot's executable JAR structure with a Fat JAR created by Shadow. Both can run via `java -jar`, but their dependency-loading mechanisms differ.

### Container Image

An application can be packaged inside a container image along with the runtime, JAR, and environment configuration. This fits deployment systems already using container orchestration. However, containers do not automatically resolve dependency conflicts or missing metadata inside a JAR.

### Comparison

| Option | How Dependencies Are Stored | Advantages | Considerations |
|---|---|---|---|
| Fat/uber JAR | Merges classes and resources into one JAR | Single easy-to-distribute file | Must handle colliding classes/resources, service metadata, signatures |
| Application distribution | Separate JARs in `lib` | Preserves archive boundaries, easy to inspect | Must distribute full directory and scripts |
| Spring Boot executable JAR | Nested dependency JARs | Loader supports nested archives | Depends on Spring Boot structure and loader |
| Container image | JAR or distribution inside image | Bundles runtime and deployment environment | Must manage image, configuration, and container security |

## 17. Inspecting a Fat JAR After Creation

After running the packaging task, inspect the actual artifact rather than relying solely on a successful build status.

### Listing Contents

~~~bash
jar tf build/libs/app-1.0-all.jar
~~~

Verify key items:

- Application classes exist in the archive.
- Required dependency classes exist in the archive.
- Service descriptors were merged.
- Required configuration resources remain present.
- Old signature metadata was handled.
- Licenses and `NOTICE` files are retained per policy.
- The manifest has the correct `Main-Class`.

### Inspecting the Manifest

You can extract or use archive tools to read:

~~~text
META-INF/MANIFEST.MF
~~~

Confirm `Main-Class` matches the full class name including package.

### Testing with the Exact Runtime

~~~bash
java -jar build/libs/app-1.0-all.jar
~~~

If the application has multiple features, run smoke tests covering paths that use transitive dependencies, `ServiceLoader`, reflection, resources, and native libraries. One successful startup does not prove every provider or feature works.

### Checking Dependencies and Modules

Before packaging:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

If the application uses JPMS, inspect the artifact's module descriptor:

~~~bash
jar --describe-module --file build/libs/app-1.0-all.jar
~~~

Interpret results according to actual packaging. Flat Fat JARs usually do not preserve module descriptors of all dependencies like separate modules do.

## 18. Controlled Fat JAR Build Workflow

A workflow you can apply in a project:

1. Identify the main class and which dependencies are truly needed at runtime.
2. Check `runtimeClasspath`, version conflicts, and excluded dependencies.
3. Choose a packaging plugin compatible with your Gradle Wrapper and JDK.
4. Configure `Main-Class` and artifact naming.
5. Define strategies for handling duplicate classes and resources.
6. Merge `ServiceLoader` descriptors and framework metadata using suitable transformers.
7. Handle signature metadata, manifest, multi-release JARs, and module descriptors.
8. Retain licenses, `NOTICE` files, and dependency provenance information.
9. Build the artifact and inspect contents with `jar tf`.
10. Run `java -jar` and smoke/integration tests against the packaged artifact.
11. Scan dependencies and the final artifact per project security policy.
12. Sign the final Fat JAR if required by release policy.

Test the actual release artifact. Running tests on Gradle's classpath is not entirely equivalent to running the Fat JAR, because merging can alter resources, service metadata, the manifest, and class resolution.

## 19. Common Errors When Building or Running a Fat JAR

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `no main manifest attribute` | Manifest lacks `Main-Class` | Configure main class on the archive |
| `Could not find or load main class` | Wrong class name or class absent from archive | Check manifest and `jar tf` |
| `NoClassDefFoundError` | Runtime dependency was not packaged or was excluded | Check `runtimeClasspath` and JAR contents |
| `NoSuchMethodError` | Incompatible dependency class version was selected during merge | Use `dependencyInsight`, align versions, and run tests |
| `ServiceLoader` finds no providers | `META-INF/services` file was overwritten or lost | Use service file transformer and inspect archive |
| Framework misses plugins or auto-configurations | Framework metadata was overwritten or not merged | Configure transformers per framework guidelines |
| `SecurityException: Invalid signature file digest` | Stale signature metadata remained in archive after contents changed | Strip old signatures and re-sign final artifact if needed |
| Configuration resource missing | Duplicate strategy kept the wrong copy or excluded the file | Define explicit merge rules per resource |
| Module or split-package errors | Module descriptors or package boundaries incompatible with flat archive | Keep separate modules on module path or choose another packaging option |
| Fat JAR works on one machine but fails on another | Different JDK, OS, native libraries, or environment config | Check target runtime, platform, and native dependencies |

## 20. Principles to Remember

- A standard JAR does not automatically include all runtime dependencies; an executable JAR only needs an entry point and is not necessarily a Fat JAR.
- A Fat/uber JAR merges application classes and resources together with runtime dependencies into a single archive.
- The Gradle Shadow plugin is a popular choice for creating Fat JARs; pin a version compatible with your Gradle Wrapper.
- Colliding classes cannot have their bytecode arbitrarily combined; resolve version conflicts or use controlled relocation.
- Colliding resources require format-aware handling rules; no single duplicate strategy fits every file.
- `META-INF/services` must be merged so `ServiceLoader` discovers all providers.
- The manifest needs a valid `Main-Class` to run via `java -jar`.
- Source JAR signatures no longer authenticate contents after merging; sign the final artifact if required.
- Retain framework metadata, multi-release resources, licenses, and `NOTICE` files per policy.
- Flat Fat JARs do not automatically preserve JPMS boundaries across dependencies.
- Inspect `runtimeClasspath`, archive contents, and run tests against the generated artifact itself.
- If a single file is not required, an Application distribution or container can keep JARs separate and reduce merging complexity.

Fat JARs simplify Java application distribution by consolidating runtime dependencies into one archive. Artifact quality depends on how version conflicts are resolved and how classes, resources, service metadata, manifests, signatures, and legal notices are handled. Selecting a packaging strategy based on your deployment environment and testing the final artifact directly prevents failures that otherwise surface only after release.
