# Publishing Accurate Transitive Dependencies for Released Libraries

When releasing a Java library, the JAR artifact contains only bytecode and resources. For consumers to use the library properly, the metadata published alongside the JAR must also accurately describe the dependencies the library requires. Those dependencies may in turn bring other modules into the application's dependency graph; they are called **transitive dependencies**.

If metadata is published incorrectly, consumers may miss classes at compile time, miss implementations at runtime, receive unnecessary internal libraries, or select incompatible versions. Therefore, publishers must separate dependencies belonging to the public API from dependencies used only for implementation, declare the right configurations in Gradle, and verify the actual metadata that consumers will read.

For libraries using the Gradle Java Library plugin, configurations such as **api**, **implementation**, **compileOnly**, **compileOnlyApi**, and **runtimeOnly** express a dependency's role on each classpath. When publishing, Gradle can generate both a Maven POM and Gradle Module Metadata. These two formats have different expressive capabilities, so you need to inspect how both Gradle consumers and Maven consumers see the library.

## 1. Transitive Dependencies in Released Libraries

Suppose a library named **order-client** uses **json-core** and **http-transport**:

~~~text
Consumer application
└── order-client
    ├── json-core
    └── http-transport
~~~

The application declares only order-client directly. Gradle or Maven reads order-client's metadata to learn which modules this library needs, and then brings them into the dependency graph according to the corresponding scopes and resolution rules.

In this example:

- **order-client** is a direct dependency of the application.
- **json-core** and **http-transport** are transitive dependencies from the application's perspective.
- Dependencies of json-core or http-transport can continue adding edges to the graph.

A properly published library must describe all dependencies needed for consumers to compile and run. It must also avoid exposing unnecessary internal dependencies onto the consumer's compile classpath.

### Why Does Accurate Metadata Matter?

Incorrect metadata can cause several issues:

- Consumers fail to compile because a type appearing in the public API is missing from the compile classpath.
- Applications compile successfully yet fail at runtime due to missing implementations.
- Consumers pull in unnecessary test libraries or build tools.
- Internal dependencies are exposed as API, increasing coupling.
- Two dependencies request incompatible versions, forcing Gradle to resolve conflicts.
- Maven and Gradle consumers receive different graphs because the two metadata formats do not represent everything identically.

A JAR can still be built successfully even when metadata is wrong. Therefore, artifact verification must include both the JAR file and publication metadata.

## 2. Public API Determines Which Dependencies Must Be Exposed

When designing a library, check whether dependency types appear in the API visible to consumers.

For example, the library exposes the class:

~~~java
package com.example.orders;

import com.example.json.JsonDocument;

public class OrderClient {
    public JsonDocument getOrder(String id) {
        // ...
        return null;
    }
}
~~~

The **JsonDocument** type appears in the return type of a public method. Consumers compiling code calling this API need JsonDocument on their compile classpath.

If order-client declares json-core as an internal-only dependency, Gradle consumers may not receive json-core on their compile classpath. When a consumer invokes or handles the JsonDocument type, compilation may fail.

Conversely, if the library only uses json-core inside an implementation detail and the public API does not expose its types, consumers usually do not need that dependency on their compile classpath.

### Places That Commonly Make a Dependency Part of the API

Check whether a dependency appears in:

- Parameter types of `public` or `protected` methods.
- Return types of `public` or `protected` methods.
- Generic types in public signatures.
- Superclasses or interfaces that a `public` class extends or implements.
- Types of fields or properties exposed through the API.
- Annotations or data types that consumers need to compile and use the API.
- `public` interfaces or abstract classes that consumers must implement.

Not every class import in source code means a dependency must be an API dependency. What matters is whether the dependency becomes part of the contract that consumers must see at compile time.

## 3. Using the Java Library Plugin to Model API and Implementation

The Gradle Java plugin provides basic Java configuration. For libraries released to consumers, the **Java Library plugin** adds a clearer API/implementation model.

Kotlin DSL:

~~~kotlin
plugins {
    id("java-library")
}
~~~

Groovy DSL:

~~~groovy
plugins {
    id 'java-library'
}
~~~

The Java Library plugin creates configurations to separate the library's own dependencies from dependencies exported to consumers. The two most important configurations are **api** and **implementation**.

### api

Dependencies declared in `api` are part of the library's public API. They are used when compiling and running the library, and are exported to consumers on the appropriate compile and runtime classpaths.

Example:

~~~kotlin
dependencies {
    api("com.example:json-core:2.4.0")
}
~~~

Use `api` when the library's public signatures require consumers to see types from json-core.

### implementation

Dependencies declared in `implementation` are used to compile and run the library itself. Consumers still receive the needed dependency at runtime, but that dependency is not automatically placed onto the consumer's compile classpath merely because the library uses it.

Example:

~~~kotlin
dependencies {
    implementation("com.example:http-transport:3.1.0")
}
~~~

If http-transport is used only inside OrderClient and does not appear in the public API, `implementation` is usually appropriate.

### Classpath Diagram

~~~text
Library order-client
    api: json-core
    implementation: http-transport

Consumer compile classpath:
    order-client
    json-core

Consumer runtime classpath:
    order-client
    json-core
    http-transport
~~~

This diagram illustrates the general model with the Java Library plugin. The published variants and metadata determine which classpath consumers actually receive each dependency on.

## 4. Distinguishing Dependency Configurations in the Java Library Plugin

Common configurations:

| Configuration | When the library needs it | Consumer receives at compile? | Consumer receives at runtime? |
|---|---|---:|---:|
| **api** | Library compile and runtime; part of public API | Yes | Yes |
| **implementation** | Library compile and runtime; internal dependency | No | Yes |
| **compileOnly** | Needed only to compile the library | No | No |
| **compileOnlyApi** | Needed to compile library and consumer API | Yes in matching Gradle variant | No |
| **runtimeOnly** | Needed only when running the library | No | Yes |
| **testImplementation** | Used only to compile library tests | No | No |
| **testRuntimeOnly** | Used only to run library tests | No | No |

This table describes the intent of each configuration and variant behavior in Gradle. When publishing to another format such as a Maven POM, some semantics cannot be represented as precisely as in Gradle Module Metadata; inspect the generated metadata.

### compileOnly

Use when a dependency is needed to compile the library itself, but is not a runtime dependency the library wants to supply to consumers.

Example of an API provided by a container or deployment environment:

~~~kotlin
dependencies {
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")
}
~~~

The library can compile against the Servlet API, while applications running in a servlet container are expected to receive that API from the environment. A `compileOnly` dependency should not be treated as a regular transitive runtime library.

### compileOnlyApi

Use when a dependency's types appear in the public API so consumers need it at compile time, yet the dependency is provided by the runtime environment or does not belong in the library's runtime graph.

~~~kotlin
dependencies {
    compileOnlyApi("jakarta.servlet:jakarta.servlet-api:6.0.0")
}
~~~

Gradle Module Metadata can explicitly represent compile and runtime variants. Maven POM does not have a variant model like Gradle to accurately express every case that is compile-only yet still propagated to the consumer's compile classpath. Therefore, inspect the generated POM and verify how Maven consumers must declare this API; do not assume POM and Gradle Module Metadata always preserve identical semantics.

### runtimeOnly

Use when the library needs an implementation at runtime but does not need it to compile main source code.

~~~kotlin
dependencies {
    runtimeOnly("org.postgresql:postgresql:42.7.3")
}
~~~

This example applies when a library or application needs the PostgreSQL driver loaded at runtime. If the public API does not expose types from the driver, consumers do not need the driver on their compile classpath.

### testImplementation and testRuntimeOnly

Dependencies used solely for testing must be declared in the corresponding test configurations:

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
~~~

Test dependencies must not be published as runtime or compile dependencies of the library. Consumers do not need to pull in the library's own JUnit simply because the library uses JUnit for testing.

## 5. Why Shouldn't You Use `implementation` for Every Dependency?

If you use `implementation` for all dependencies, consumers get a cleaner compile classpath, yet they may lack types needed to compile against the public API.

Example:

~~~kotlin
dependencies {
    implementation("com.example:json-core:2.4.0")
}
~~~

While the public API has the method:

~~~java
public JsonDocument getOrder(String id) {
    // ...
    return null;
}
~~~

Gradle consumers can see OrderClient, but will not have JsonDocument on their compile classpath. When a consumer uses that method or type, the compiler cannot resolve the type.

A more appropriate declaration:

~~~kotlin
dependencies {
    api("com.example:json-core:2.4.0")
}
~~~

The opposite mistake can also happen: using `api` for every dependency leaks implementation details onto the consumer's compile classpath. This:

- Enlarges the compile classpath.
- Increases coupling between projects.
- Allows consumers to accidentally depend on internal libraries.
- Causes implementation changes to have wider blast radius.
- Makes the public dependency graph harder to manage.

Choosing `api` versus `implementation` should be based on the public contract, not on how important the dependency is to the library.

## 6. Example `build.gradle.kts` for a Library

An `order-client` library can be configured as:

~~~kotlin
plugins {
    id("java-library")
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    // The JsonDocument type appears in the public API.
    api("com.example:json-core:2.4.0")

    // HTTP transport is used only inside the implementation.
    implementation("com.example:http-transport:3.1.0")

    // Driver is needed only at runtime.
    runtimeOnly("org.postgresql:postgresql:42.7.3")

    // Servlet API is needed at compile time but provided by the container.
    compileOnlyApi("jakarta.servlet:jakarta.servlet-api:6.0.0")

    // Only for the library's own tests.
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

This model partitions dependencies by purpose:

- json-core belongs to the public API.
- http-transport is an implementation detail.
- The PostgreSQL driver is needed only at runtime.
- The Servlet API is needed for compiling the library and compiling consumers if the public API uses its types, while runtime is provided by the environment.
- JUnit is reserved for the library's tests.

Not every project needs all of these configurations. Declare only the dependencies actually used and select configurations matching the contract.

## 7. Outgoing Variants: How Gradle Exposes API and Runtime

Gradle does not publish just a single JAR file. With the Java Library plugin, the Java component exposes **outgoing variants** so consumers can choose according to their usage.

Two key variants:

- **apiElements**: variant used for the consumer's compile classpath.
- **runtimeElements**: variant used for the consumer's runtime classpath.

Conceptually:

~~~text
                 java component
                       |
             +---------+---------+
             |                   |
         apiElements        runtimeElements
             |                   |
       API dependencies     Runtime dependencies
       compile usage        runtime usage
             |                   |
       Consumer compile     Consumer runtime
          classpath            classpath
~~~

Variants carry attributes such as usage, category, library elements, and other compatibility information. When a consumer declares a dependency on the library, Gradle selects the variant matching the configuration being resolved.

Example:

~~~kotlin
dependencies {
    implementation("com.example:order-client:1.0.0")
}
~~~

When Gradle resolves the compile classpath, it selects the matching API variant. When resolving the runtime classpath, it selects the runtime variant.

This is a major reason to publish from the Java component rather than attaching a JAR manually: the component carries the required dependency and variant information.

## 8. How Maven POM Represents Transitive Dependencies

Maven POM uses dependency scopes to describe dependency reach. When publishing a Java library to a Maven repository, Gradle generates the POM from the component publication.

Common scopes:

| Maven scope | General role |
|---|---|
| **compile** | Dependency needed for consumer compile and runtime in the Maven model |
| **runtime** | Dependency needed at runtime, not needed for main compilation |
| **provided** | Dependency needed at compile/test time, expected to be supplied by the deployment environment |
| **test** | Used only for tests of the declaring project |
| **system** | Dependency tied to a local path; unsuitable for normal library publishing |

In a standard Java Library publication, Gradle maps API and implementation dependencies into the POM according to Maven semantics:

- **api** dependencies are normally published with scope `compile`.
- **implementation** dependencies are normally published with scope `runtime`.
- **runtimeOnly** dependencies are published with scope `runtime`.
- Test dependencies are not published as consumer dependencies.
- `compileOnly` dependencies are generally not published as normal runtime/compile dependencies.

For **compileOnlyApi**, a POM cannot represent the exact same semantics as a Gradle variant: the consumer needs the dependency at compile time but not at runtime. Inspect the generated POM and test with a Maven consumer if the library must support this case. Gradle Module Metadata preserves richer variant semantics.

### Abbreviated POM Example

Suppose the library declares `api` for json-core and `implementation` for http-transport. The POM may contain something like:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>json-core</artifactId>
        <version>2.4.0</version>
        <scope>compile</scope>
    </dependency>

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>http-transport</artifactId>
        <version>3.1.0</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

When a Maven consumer reads the POM, the scope affects which classpath the dependency enters. Because Maven and Gradle have their own resolution rules, do not assume every outcome will be identical solely from configuration names.

## 9. Differences Between Gradle Module Metadata and Maven POM

Gradle has its own metadata format called **Gradle Module Metadata**. This file usually has the `.module` extension and is published alongside the artifact when using appropriate Gradle publishing configuration.

| Capability | Maven POM | Gradle Module Metadata |
|---|---|---|
| Format | XML | JSON |
| Dependency scopes | Yes | Expressed via variants and dependencies |
| API/runtime variants | Limited, inferred from scope | Explicitly represented |
| Attributes | No equivalent variant model | Yes |
| Rich version constraints | Limited | Richer support |
| Capabilities | Not fully expressible | Yes |
| Compile-only API variant | Cannot be fully expressed | Can be represented |
| Dependency constraints / platform semantics | Partial via dependencyManagement/BOM | More direct support |

When a Gradle consumer reads a module published by Gradle, Gradle can use Gradle Module Metadata to choose the right variant. Maven consumers read only the POM and artifacts according to the Maven model.

Therefore, a library may work properly for Gradle consumers yet require extra verification for Maven consumers, especially when using `compileOnlyApi`, rich version constraints, capabilities, or custom variants.

### Do Not Inspect Only the POM

If a publication has both POM and `.module`, inspect both. The POM confirms compatibility with the Maven ecosystem; module metadata confirms Gradle consumers receive the right variants and dependencies.

When you need to simulate a consumer reading only the POM, you can configure the repository in a test build:

~~~kotlin
repositories {
    maven {
        url = uri("../producer/build/repo")

        metadataSources {
            mavenPom()
        }
    }
}
~~~

This configuration restricts metadata sources to Maven POMs in the specified repository. It is useful for testing Gradle's POM fallback, though it does not replace running a real Maven consumer if the library commits to supporting Maven.

## 10. Publishing the Component Instead of Only Publishing the JAR

When using the Maven Publish plugin, publish the Java component so dependency metadata and variants are included in the publication.

Kotlin DSL example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.0.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "order-client"
        }
    }

    repositories {
        maven {
            name = "localTest"
            url = uri(layout.buildDirectory.dir("test-repository"))
        }
    }
}
~~~

In this example:

- The Java Library plugin creates the Java component.
- The Maven Publish plugin provides publications and repositories.
- `from(components["java"])` pulls artifacts and metadata from the component.
- `artifactId` sets the published module name.
- A local repository in the build directory is used to verify the publication.

You can add POM information:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "order-client"

            pom {
                name.set("Order Client")
                description.set("Client library for order services")
                url.set("https://example.com/order-client")

                licenses {
                    license {
                        name.set("The Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }
            }
        }
    }
}
~~~

Information such as `name`, `description`, `licenses`, `developers`, and `scm` helps consumers understand the artifact and its origin. Dependency metadata is still derived from the component.

### Why Not Just Use `artifact(tasks.jar)`?

If a publication only attaches the JAR manually without pulling the component, Gradle may lack outgoing variant and dependency information needed to generate accurate metadata.

Publishing the component:

~~~kotlin
from(components["java"])
~~~

is generally more appropriate for a Java library that needs to declare transitive dependencies.

If you need extra artifacts like a sources JAR or Javadoc JAR, configure those artifacts on the publication while keeping the Java component as the primary metadata source.

## 11. Configuring the Publication and Inspecting the Local Repository

After declaring the publication, Gradle generates the corresponding publish task. You can publish to a local test repository:

~~~bash
./gradlew publishMavenJavaPublicationToLocalTestRepository
~~~

The task name depends on the publication name and repository name. You can list tasks with:

~~~bash
./gradlew tasks --all
~~~

The example repository will have a layout similar to:

~~~text
build/test-repository/
└── com/example/order-client/1.0.0/
    ├── order-client-1.0.0.jar
    ├── order-client-1.0.0.pom
    └── order-client-1.0.0.module
~~~

File names and metadata presence depend on publication configuration and Gradle version. The goal of inspection is to confirm that the artifact, POM, and Gradle Module Metadata were generated at the right coordinates.

Do not inspect only the JAR file. Open the POM and module metadata to see which dependencies are published, which scopes/variants contain them, and which versions are recorded.

## 12. Reading the Published POM and Gradle Module Metadata

The POM is XML, where you can check:

- `groupId`, `artifactId`, and `version`.
- `packaging`.
- `dependencies`.
- `scope`.
- `exclusions`.
- `optional`.
- `dependencyManagement` if present.

Example dependency entry:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>http-transport</artifactId>
    <version>3.1.0</version>
    <scope>runtime</scope>
</dependency>
~~~

If http-transport is an implementation detail, scope `runtime` is typically the expected result in the POM.

Gradle Module Metadata contains variants and per-variant dependencies. Check:

- Are API and runtime variants created?
- Which dependencies are in the compile/API variant?
- Which dependencies exist only in the runtime variant?
- Do attributes match what consumers expect?
- Are constraints and capabilities preserved?
- Which artifact files are attached to each variant?

Do not patch the generated POM as a first resort if the component model is wrong. Fix the dependency configurations or publication model so metadata is generated accurately. If using POM XML customization, watch for the risk of the POM and `.module` falling out of sync.

## 13. Gradle Consumer Checking Transitive Dependencies

Create a separate consumer project, declare the local repository and published dependency:

~~~kotlin
repositories {
    maven {
        url = uri("../producer/build/test-repository")
    }
    mavenCentral()
}

dependencies {
    implementation("com.example:order-client:1.0.0")
}
~~~

Then inspect the compile classpath:

~~~bash
./gradlew dependencies --configuration compileClasspath
~~~

Inspect the runtime classpath:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

To see why a module appears:

~~~bash
./gradlew dependencyInsight --dependency json-core --configuration compileClasspath
~~~

~~~bash
./gradlew dependencyInsight --dependency http-transport --configuration runtimeClasspath
~~~

Consumer tests should verify:

- Types used in the public API are present on the compile classpath.
- Implementation dependencies are not unnecessarily leaked onto the compile classpath.
- Runtime dependencies are present when running.
- Producer test dependencies are not propagated to consumers.
- Selected versions obey constraints and other dependencies in the graph.

## 14. Maven Consumer Checking the POM

If the library supports Maven consumers, create an independent Maven test project and declare the dependency:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>order-client</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

Configure a Maven local repository pointing to the producer's publication directory or install the artifact into an appropriate test repository.

Inspect the dependency graph with:

~~~bash
mvn dependency:tree
~~~

You can check compile and runtime classpaths across the Maven lifecycle. What matters is that the consumer actually compiles and runs with the published POM, not merely that the POM looks reasonable.

If Maven consumers need a compile-only API dependency that the POM cannot propagate cleanly, the library documentation must state the environment dependency consumers need to supply, or the publication/API must be designed to better suit both ecosystems.

## 15. Exclusions and Optional Dependencies

A dependency may pull in unnecessary or incompatible modules. Gradle allows declaring exclusions on a dependency:

~~~kotlin
dependencies {
    implementation("com.example:http-transport:3.1.0") {
        exclude(
            group = "org.example",
            module = "legacy-adapter"
        )
    }
}
~~~

An exclusion affects that specific dependency branch. If another dependency also requires legacy-adapter, that module can still appear through the other path.

When publishing, exclusions are part of the metadata that must be inspected. Do not exclude a dependency simply because it is not directly imported in source; determine whether the implementation needs it at runtime.

### Optional Dependencies

An optional dependency serves an add-on feature that not every consumer needs. Maven POM has an `optional` flag, though Maven's optional semantics are not identical to `api`/`implementation` in Gradle.

If the library has optional features, consider:

- Splitting the feature into a separate module.
- Using Java Library feature variants when Gradle consumers need to opt into features.
- Publishing appropriate optional dependencies for Maven consumers.
- Documenting the dependencies consumers must add when using the feature.
- Testing both with the feature enabled and disabled.

Do not mark a dependency as optional if the library needs it for core functionality. Consumers will hit runtime errors when using features whose required dependencies are omitted from metadata.

## 16. Version Constraints, Platforms, and BOMs

A library may depend on multiple modules that must stay on the same version line. Declaring versions on individual dependencies alone is sometimes insufficient to keep modules compatible inside a larger consumer graph.

Gradle supports dependency constraints and platforms to express version rules.

Constraint example:

~~~kotlin
dependencies {
    constraints {
        api("com.example:json-core:2.4.0") {
            because("Public API is compiled against this version line")
        }
    }
}
~~~

A constraint does not add a module to the graph unless a dependency requests that module. It influences the version chosen when the module appears in the graph.

A BOM (Bill of Materials) manages versions centrally. Gradle consumers can use `platform`:

~~~kotlin
dependencies {
    implementation(platform("com.example:example-bom:1.0.0"))
    implementation("com.example:order-client")
}
~~~

If the library needs version constraints propagated to consumers as part of its dependency contract, choose the appropriate configurations and publication model. Gradle Module Metadata represents rich constraints and variants better than POM.

### Publishing a BOM with the Java Platform Plugin

A BOM project can use the Java Platform plugin:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.example"
version = "1.0.0"

dependencies {
    constraints {
        api("com.example:order-client:1.0.0")
        api("com.example:json-core:2.4.0")
        api("com.example:http-transport:3.1.0")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
            artifactId = "example-bom"
        }
    }
}
~~~

A BOM publication generates a POM with `dependencyManagement` for Maven consumers to import the BOM, and can also include Gradle metadata for Gradle consumers. A BOM manages versions; it does not mean every module listed in the BOM automatically becomes an application dependency.

Do not force versions arbitrarily inside a library. Prefer suitable constraints or platforms and inspect their effect on consumer graphs.

## 17. Avoiding Dynamic Versions in Release Metadata

Dynamic versions such as:

~~~kotlin
dependencies {
    implementation("com.example:json-core:2.+")
}
~~~

can cause resolution outcomes to change over time as newer versions appear in repositories. This hurts build reproducibility and gives consumers different graphs across resolution runs.

For released libraries, use explicit versions or intentional constraint rules. If using version ranges or rich constraints, check how they are represented in Gradle Module Metadata and Maven POM.

A good publication helps consumers understand which dependencies are required and which versions may be chosen. Avoid leaving unstable versions in metadata without justification.

## 18. Exposed API and Binary Compatibility

Public dependencies are part of a library's contract. Changing an API dependency can affect consumers even if the library's own source code barely changes.

For example, a new library version changes a method's return type from JsonDocument to JsonTree. Consumers compiled against the old API may become source- or binary-incompatible depending on the change.

Points to consider:

- Dependencies appearing in public signatures make consumers depend on types from those dependencies.
- Upgrading a dependency version can change methods, interfaces, or annotations.
- Moving a dependency from `api` to `implementation` can break consumer compilation if they use those types.
- Moving from `implementation` to `api` widens the consumer's compile classpath and may inadvertently expand the public contract.
- Changing runtime dependencies can cause failures if service providers or implementations become incompatible.

When releasing a new version, review API compatibility and dependency compatibility together. Do not compare only the library's own source code.

## 19. Do Not Rely on Accidental Transitive Dependencies

A common mistake is library source using a module where the build still compiles because that module happens to arrive via another dependency.

Example:

~~~text
order-client
└── http-transport
    └── json-core
~~~

If order-client code directly imports JsonDocument while declaring only http-transport, the build may succeed because json-core arrives transitively. However, order-client's metadata does not directly reflect the dependency its source uses.

This makes the build fragile when http-transport changes its dependencies or drops json-core from the graph.

Principles:

- Directly declare modules that the project's source directly uses.
- Choose `api` if the module belongs to the public API.
- Choose `implementation` if the module is internal only.
- Do not treat another dependency's transitive dependency as an implicit declaration.
- Use `dependencyInsight` to locate a module's origin when needed.

Declaring direct dependencies makes publication metadata clearer and more stable.

## 20. Inspecting a Publication Before Release

A publication verification process should cover both metadata and consumers.

### Inspecting Coordinates and Artifacts

Verify:

- `group`, `artifactId`, and `version` are correct.
- JAR has the right version.
- Sources/Javadoc artifacts are present if required by the project.
- POM and Gradle Module Metadata are published.
- Repository URL and layout are correct.

### Inspecting Dependency Metadata

Open the POM and `.module`, and check:

- API dependencies sit in the right variants/scopes.
- Implementation dependencies are not unexpectedly exported to the compile classpath.
- Runtime dependencies are published.
- Compile-only and test dependencies are not published erroneously.
- Exclusions, constraints, and platforms are represented as intended.
- Version requests are stable.

### Inspecting with a Consumer

Create a consumer project using the exact publication coordinates from a test repository. Run compile, tests, and runtime checks. If both Gradle and Maven are supported, test with both tools.

### Inspecting the Dependency Graph

Use:

~~~bash
./gradlew dependencies --configuration compileClasspath
~~~

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

And `dependencyInsight` for each module needing verification.

Do not conclude a publication is accurate merely because the publish task succeeded. The publish task only confirms that artifacts and metadata were generated/uploaded per configuration; it does not prove consumers receive the right graph.

## 21. Common Errors When Publishing Dependencies

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Consumer fails to compile against a type in public API | Dependency declared as `implementation` instead of `api` | Review public signatures and use `api` if appropriate |
| Consumer compiles but lacks implementation at runtime | Runtime dependency undeclared or missing from published metadata | Check `runtimeElements`, POM scope `runtime`, and `runtimeClasspath` |
| Consumer sees internal dependency on compile classpath | `api` used too broadly | Switch to `implementation` if dependency is not part of public API |
| Test framework pulled into consumer | Test dependency declared in the wrong configuration | Move to `testImplementation`/`testRuntimeOnly` |
| Maven and Gradle receive different graphs | POM and Gradle Module Metadata have different expressive capabilities | Inspect both metadata files and test with real consumers |
| Compile-only API missing for Maven consumer | POM cannot express Gradle's compile-only variant accurately | Inspect generated POM, document environment dependency, or adjust API/publication |
| Consumer receives unexpected version | Conflict, constraint, or BOM not designed accurately | Use `dependencyInsight` and check version alignment |
| Dependency missing despite being declared | Wrong configuration, component publication, or dependency outside chosen variant | Inspect outgoing variants and publication metadata |
| JAR publishes but dependencies are missing | Publication attached JAR manually instead of component metadata | Publish from `components["java"]` |
| Producer build succeeds but consumer fails | Publication not tested in an independent consumer project | Create a consumer test and verify compile/runtime |

## 22. Workflow for Publishing Accurate Transitive Dependencies

You can follow this sequence for a library:

1. Identify the public API and dependency types appearing in signatures.
2. List direct dependencies that the library's source actually uses.
3. Classify each dependency as `api`, `implementation`, `compileOnly`, `compileOnlyApi`, or `runtimeOnly`.
4. Place test dependencies in `testImplementation`/`testRuntimeOnly`.
5. Use the Java Library plugin to produce API/runtime variants.
6. Declare concrete versions or intentional constraints; avoid unnecessary dynamic versions.
7. Use a platform/BOM when multiple modules require version alignment.
8. Publish the Java component via the Maven Publish plugin using `from(components["java"])`.
9. Inspect the generated POM and Gradle Module Metadata.
10. Verify a Gradle consumer on `compileClasspath` and `runtimeClasspath`.
11. If Maven is supported, test the POM with a real Maven consumer.
12. Confirm exclusions, optional features, constraints, and compile-only APIs introduce no unexpected differences.
13. Run tests against the published artifact from a test repository.
14. Release only once consumers can use the API and runtime dependencies according to contract.

## 23. Principles to Remember

- Publication metadata determines the transitive dependencies consumers see; a standalone JAR does not describe the full graph.
- Use the Java Library plugin for libraries that need to separate API from implementation.
- **api** is for dependencies appearing in the public contract; **implementation** is for internal dependencies.
- **compileOnly** and **runtimeOnly** describe the library's needs on separate classpaths; **testImplementation** and **testRuntimeOnly** serve tests only.
- **compileOnlyApi** carries compile-only semantics for consumers; inspect the POM since Maven lacks a full equivalent variant model.
- Gradle creates outgoing variants such as `apiElements` and `runtimeElements` so consumers select the matching classpath.
- Publish from **components["java"]** so dependency and variant metadata are included in the publication.
- Maven POM uses `compile`/`runtime`/`provided` scopes; Gradle Module Metadata can represent richer variants and constraints.
- Inspect both POM and `.module` if the library supports Gradle and Maven consumers.
- Directly declare dependencies used by source code; do not rely on accidental transitive dependencies.
- Use constraints or BOMs to manage version alignment; avoid dynamic versions in publications unless intentional.
- Independent consumer testing is how you verify that metadata actually works after publishing.

A well-released library publishes the exact contract consumers need: which dependencies are required to compile the API, which are needed only at runtime, and which exist solely for developing or testing the library. When Gradle configurations accurately reflect those roles and publications are verified with real consumers, the transitive dependency graph becomes clear, stable, and predictable for applications using the library.
