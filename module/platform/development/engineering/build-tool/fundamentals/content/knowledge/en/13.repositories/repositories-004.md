# POM Metadata and Its Role in Transitive Dependency Resolution

When Gradle retrieves a library from a Maven repository, it needs more information than just a JAR filename. It must determine what the module is, which version was published, which dependencies accompany it, which dependencies apply only within a specific scope, and which rules affect resolution.

A common source of this information is the **POM** (Project Object Model) file in Maven format. A POM is XML metadata describing an artifact and its relationships with other artifacts. Gradle can read POMs from a Maven repository to determine the transitive dependencies that need to be considered when building classpaths for compile, runtime, or test.

Understanding POMs helps explain why declaring a single library in a build script causes Gradle to download multiple JARs, why a dependency is present at runtime but absent from the compile classpath, and why a dependency marked optional or excluded may not appear in the graph.

## 1. What is a POM?

A POM is an XML file describing a Maven project or artifact. For a published library, the POM is typically stored alongside the JAR in a Maven repository.

An artifact can have coordinates:

~~~text
groupId:artifactId:version
~~~

Example:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

Where:

- **groupId:** the group publishing the artifact.
- **artifactId:** the artifact name.
- **version:** the artifact version.

In a Maven repository, components are usually arranged by group, artifact, and version:

~~~text
repository/
└── org/
    └── apache/
        └── commons/
            └── commons-lang3/
                └── 3.14.0/
                    ├── commons-lang3-3.14.0.pom
                    └── commons-lang3-3.14.0.jar
~~~

The **commons-lang3-3.14.0.pom** file describes the metadata of version 3.14.0. The **commons-lang3-3.14.0.jar** file contains the library's bytecode and resources.

A POM is neither the library itself nor a JAR file. It is data for the build tool to understand how to use the artifact and which modules the artifact requires.

## 2. Basic Structure of a POM

A simple POM might look like this:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>report-client</artifactId>
    <version>2.1.0</version>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>json-core</artifactId>
            <version>1.5.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Key elements:

- **modelVersion:** the POM model version; for modern Maven POMs this is typically **4.0.0**.
- **groupId:** the group publishing the artifact.
- **artifactId:** the artifact name.
- **version:** the artifact version.
- **packaging:** the packaged artifact type, such as **jar** or **pom**.
- **dependencies:** the dependencies declared by the project.

The **dependencies** section is especially important for transitive dependency resolution. When an application declares **report-client:2.1.0**, Gradle reads report-client's metadata. If the POM states it depends on **json-core:1.5.0**, Gradle can add json-core to the appropriate graph.

Example declaration in Gradle Kotlin DSL:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example:report-client:2.1.0")
}
~~~

If the repository provides a valid POM, Gradle can use that metadata to locate report-client's dependencies without the build script author having to declare every individual JAR.

## 3. How Does a POM Describe Transitive Dependencies?

A dependency in a POM is typically declared using these fields:

- **groupId**
- **artifactId**
- **version**
- **scope**
- **optional**
- **exclusions**

Example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>json-core</artifactId>
        <version>1.5.0</version>
    </dependency>

    <dependency>
        <groupId>org.example</groupId>
        <artifactId>logging-api</artifactId>
        <version>2.0.0</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

Suppose an application uses report-client. When Gradle resolves report-client, it reads these two declarations and evaluates the corresponding modules according to scope. json-core can participate in compile and runtime classpaths; logging-api is declared with runtime scope, so it is used for runtime rather than the regular compile classpath of that dependency.

Conceptual graph:

~~~text
Application
└── report-client
    ├── json-core       (compile)
    └── logging-api    (runtime)
~~~

A POM therefore acts as a descriptor of dependency relationships published alongside the artifact. It tells Gradle which modules the library needs to function, and scope information determines which classpath those modules belong to.

## 4. Maven Scopes and How Gradle Interprets Them

Maven uses **scope** to describe the usage boundary of a dependency. When Gradle reads a Maven POM, it must map scopes onto Gradle configurations or variants.

Common scopes:

| Maven Scope | Meaning in Maven | Interpretation When Gradle Reads POM |
|---|---|---|
| **compile** | Available for compile, test, and runtime of the Maven project | Typically participates in consumer compile and runtime classpaths |
| **runtime** | Needed at runtime and testing, not needed to compile the declaring project's main source | Primarily participates in runtime classpath; not the main compile classpath |
| **provided** | Needed for compile and test, but expected to be provided by the runtime environment | Has distinct semantics; typically not a regular runtime dependency of consumers |
| **test** | Used only during testing of the declaring project itself | Not propagated as a regular dependency to consumers |
| **system** | Uses an artifact from a local path instead of a repository | Unsuitable for standard repository dependency models and has limitations when consumed via POM |
| **import** | Used inside dependencyManagement to import a BOM | Used to import dependency constraints from a BOM, not a regular runtime library |

Exact mapping details can depend on the Gradle version, metadata, and the type of configuration being resolved. Do not infer that Maven scope names and Gradle configuration names correspond one-to-one identically.

### compile

This is the default scope if the POM does not specify a scope. A compile dependency is typically required for compiling and running the application.

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>json-core</artifactId>
    <version>1.5.0</version>
    <scope>compile</scope>
</dependency>
~~~

If report-client exposes types from json-core in its public API, compile scope is usually the appropriate choice in report-client's POM.

### runtime

A runtime dependency is needed when running, but not necessarily to compile the main source code of the module declaring it.

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>logging-impl</artifactId>
    <version>2.0.0</version>
    <scope>runtime</scope>
</dependency>
~~~

For example, a library may use a logging implementation through a runtime provider-loading mechanism. The consumer needs the implementation on the runtime classpath without needing to import that implementation's API in its own compiled source code.

### provided

In Maven, provided typically indicates a dependency needed for compile/test that is expected to be supplied by the runtime environment, such as an API provided by an application server.

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

When consuming a POM from Gradle, understand that provided scope has distinct semantics. It is not simply equivalent to a regular implementation dependency. Verify the actual compile and runtime classpaths if your project depends on container-provided APIs.

### test

A test dependency is intended solely for testing the project publishing the POM. Normal consumers do not receive that test dependency as a transitive dependency.

~~~xml
<dependency>
    <groupId>junit</groupId>
    <artifactId>junit</artifactId>
    <version>4.13.2</version>
    <scope>test</scope>
</dependency>
~~~

This prevents a library from forcing every application that uses it to pull in the library's own testing framework.

## 5. Optional Dependencies

A POM can mark a dependency as **optional**:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>xml-adapter</artifactId>
    <version>1.2.0</version>
    <optional>true</optional>
</dependency>
~~~

An optional dependency typically means the publishing module can use that additional feature, but does not want to force every consumer to inherit this dependency transitively.

For example, report-client supports JSON and XML. XML handling may require xml-adapter, while an application only uses JSON. The publisher can mark xml-adapter as optional so consumers decide whether to add it.

When Gradle reads a POM, optional dependencies are not propagated transitively to consumers like regular dependencies. If the application needs the XML feature, it may have to declare the corresponding dependency directly:

~~~kotlin
dependencies {
    implementation("com.example:report-client:2.1.0")
    implementation("org.example:xml-adapter:1.2.0")
}
~~~

Do not interpret optional as meaning the dependency is never used. It may be required for a specific feature; responsibility for selecting the dependency is shifted to the consumer.

## 6. Exclusions in a POM

A POM allows a dependency to exclude another transitive dependency via the **exclusions** section.

Example:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>report-client</artifactId>
    <version>2.1.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.example</groupId>
            <artifactId>legacy-adapter</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

When Gradle reads this POM, the exclusion rule becomes part of the metadata for the report-client dependency. It affects the branch that report-client brings into the graph.

If another module also requests **legacy-adapter**, that module may still appear in the dependency graph. An exclusion does not necessarily remove a module from every dependency path.

In a Gradle build script, you can declare an exclusion similarly:

~~~kotlin
dependencies {
    implementation("com.example:report-client:2.1.0") {
        exclude(
            group = "org.example",
            module = "legacy-adapter"
        )
    }
}
~~~

Both POM exclusions and Gradle excludes must be understood in the context of the dependency graph. If a module still appears after an exclusion, look for other dependency paths rather than assuming metadata was ignored.

## 7. dependencyManagement: Managing Versions Does Not Mean Adding Dependencies

A POM has a **dependencyManagement** section to define versions or dependency management attributes for other dependency declarations within its management scope.

Example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>json-core</artifactId>
            <version>1.5.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This snippet manages the version of json-core. It does not mean json-core automatically becomes a dependency of the project simply by appearing in dependencyManagement.

An actual dependency can reference the managed version:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>json-core</artifactId>
    </dependency>
</dependencies>
~~~

When Maven builds the model, dependencyManagement can supply the missing version for a dependency declared in dependencies. When Gradle consumes a POM, dependency management information is interpreted as metadata or constraints according to Gradle's supported mechanisms.

Keep these distinct:

| POM Section | Role |
|---|---|
| **dependencies** | Declares dependencies required by the project |
| **dependencyManagement** | Manages versions and dependency attributes for related declarations |
| **exclusions** | Excludes transitive dependencies from a dependency branch |
| **properties** | Defines values that can be referenced within the POM |
| **profiles** | Adjusts the Maven model based on activation conditions |

Do not read dependencyManagement and conclude that every module listed there will be downloaded. Only dependencies actually brought into the graph need to be resolved.

## 8. BOMs and the import Scope

A BOM (Bill of Materials) is a POM used to centrally manage the versions of multiple related dependencies. A BOM typically declares dependencies within dependencyManagement.

Example consumer POM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>example-bom</artifactId>
            <version>2026.1</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

After importing a BOM, a project can declare dependencies without repeating versions if the BOM manages those versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>example-client</artifactId>
    </dependency>
</dependencies>
~~~

In Gradle Kotlin DSL, you can use platform:

~~~kotlin
dependencies {
    implementation(platform("com.example:example-bom:2026.1"))
    implementation("com.example:example-client")
}
~~~

If you want the platform's constraints to be applied more strictly according to Gradle semantics, you can use **enforcedPlatform**:

~~~kotlin
dependencies {
    implementation(enforcedPlatform("com.example:example-bom:2026.1"))
    implementation("com.example:example-client")
}
~~~

Be cautious with enforced platforms because their version constraints can strongly affect other consumers or dependencies. For libraries published for consumption by many applications, a standard platform is usually easier to compose; choose enforced platform only when version policy truly requires enforcement.

## 9. Properties and Parent POMs

A POM can use properties to avoid repeating version strings:

~~~xml
<properties>
    <json-core.version>1.5.0</json-core.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>json-core</artifactId>
        <version>${json-core.version}</version>
    </dependency>
</dependencies>
~~~

When reading a POM, recognize that a version may not be written directly inside the version tag, but instead referenced via a property.

A POM can also inherit from a **parent POM**:

~~~xml
<parent>
    <groupId>com.example</groupId>
    <artifactId>company-parent</artifactId>
    <version>5.0.0</version>
</parent>
~~~

A parent can supply properties, dependency management, and certain inherited configurations. Maven builds the effective POM from the current POM combined with its parent and related configurations.

When investigating an artifact's metadata, do not look at only a few dependency lines in a child POM and assume that is the entire model. Versions or dependency management may come from a parent POM or an imported BOM.

## 10. Maven Profiles and Limitations When Consuming POMs

Maven POMs support **profiles** to alter the model based on activation conditions such as properties, JDK, or environment. For example, a profile might add a dependency for a particular environment.

However, when another tool such as Gradle consumes a Maven POM from a repository, do not assume it will activate and process every Maven profile identically to a Maven run in the original project. Published metadata generally needs to represent dependencies stably for consumers.

If a dependency only appears when a Maven profile is activated in the publishing project, inspect the actual published POM and the metadata Gradle reads. Do not infer a dependency graph from a Maven command run inside the source project if consumers fetch the artifact from a repository with different metadata.

## 11. How Does Gradle Locate and Read POMs from a Repository?

Gradle needs to know which repositories may contain the artifact:

~~~kotlin
repositories {
    mavenCentral()

    maven {
        url = uri("https://repo.example.com/releases")
    }
}
~~~

When declaring:

~~~kotlin
dependencies {
    implementation("com.example:report-client:2.1.0")
}
~~~

Gradle searches for the module by group, artifact, and version across the configured repositories. For a Maven repository, the path is usually constructed from the group ID (turning dots into directories), artifact ID, and version.

For the example coordinates, Gradle may look for:

~~~text
com/example/report-client/2.1.0/report-client-2.1.0.pom
com/example/report-client/2.1.0/report-client-2.1.0.jar
~~~

The POM supplies metadata for Gradle to understand dependencies and related rules. The JAR supplies the binary contents used by the application.

If the POM does not exist, has incorrect coordinates, or the repository lacks the requested version, Gradle may report a module not found error or fail to resolve the dependency.

## 12. POM vs. Gradle Module Metadata

POM is a ubiquitous Maven metadata format, while Gradle also supports its own format called **Gradle Module Metadata** (**.module** files).

The two formats differ in what information they can express:

| Characteristic | Maven POM | Gradle Module Metadata |
|---|---|---|
| Format | XML | JSON |
| Primary model | Maven project, dependencies, and scopes | Modules, variants, attributes, capabilities, and dependencies |
| Compile/runtime boundaries | Represented via scopes | Can represent variants explicitly |
| Attribute-based variants | Limited | Directly supported |
| Gradle-specific data | Not the primary goal | Expresses many Gradle-specific semantics |

A module published by Gradle may have both a POM and a **.module** file. When repositories and metadata are configured with defaults, Gradle prefers Gradle Module Metadata if present; the POM serves as a key metadata source when **.module** is absent or unused per configuration.

This means the same module coordinates may be interpreted by Gradle from **.module** rather than the POM. If the dependency graph differs from what you predicted from the POM, check the actual metadata source Gradle used.

Metadata sources for a Maven repository can be configured:

~~~kotlin
repositories {
    maven {
        url = uri("https://repo.example.com/releases")

        metadataSources {
            gradleMetadata()
            mavenPom()
            artifact()
        }
    }
}
~~~

This configuration shows the metadata sources Gradle can consider. The order and choice of metadata sources affect how Gradle obtains module information. Do not overlook Gradle Module Metadata when investigating a library published by Gradle.

### Why Can't a POM Represent Every Gradle Variant?

A POM focuses on Maven scopes and the Maven dependency model. Gradle may need multiple variants of the same module, such as an API variant and a runtime variant, or artifacts targeting different platform attributes.

Gradle Module Metadata describes variants and attributes in finer detail. When only a POM exists, Gradle must translate Maven information into the configuration/variant model it supports. Consequently, certain variant distinctions or Gradle-specific semantics may not be fully represented in a POM.

## 13. Diagnosing a Dependency Graph Built from a POM

When a library pulls in unexpected dependencies, inspect the actual graph of the configuration under investigation.

View the runtime classpath:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

View the compile classpath:

~~~bash
./gradlew :app:dependencies --configuration compileClasspath
~~~

Find the path to a specific module:

~~~bash
./gradlew :app:dependencyInsight --dependency json-core --configuration runtimeClasspath
~~~

These commands help identify:

- Which module is being requested.
- Which direct or transitive dependency pulls the module into the graph.
- Which version was chosen after conflict resolution.
- Whether a dependency was excluded or affected by constraints.
- Whether the module appears in compile, runtime, or test configurations.

If you want to see where the POM is being downloaded from, run with more verbose logging:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath --info
~~~

When necessary, inspect the Gradle cache or open the artifact metadata in the internal repository at the exact module coordinates. Locate the POM or **.module** corresponding to the exact version being resolved.

## 14. Common Errors When POMs Affect Resolution

| Symptom | Possible Cause | Investigation Approach |
|---|---|---|
| Module not found | Wrong group/artifact/version or repository lacks the artifact | Check coordinates, repositories, and POM/JAR path |
| Missing class at compile time | Dependency has runtime scope only, is optional, or is excluded from compile graph | Check scope in POM and compileClasspath |
| Missing class at runtime | POM omits a needed dependency, dependency is excluded, or published metadata is incomplete | Inspect runtimeClasspath and dependencyInsight |
| Version differs from expected POM | Conflict, dependencyManagement, BOM, or constraint present | Use dependencyInsight to see version selection reason |
| Dependency does not appear | Optional, test scope, exclusion, or different metadata source | Open POM and inspect .module if present |
| Differences between Maven and Gradle | The two tools have different semantics and resolution rules; metadata or variants may differ | Compare effective POM, published metadata, and Gradle graph |
| Module still appears after exclusion | Another dependency path still requires the module | View all paths using dependencyInsight |

## 15. Step-by-Step Workflow for Reading a POM When Adding a Dependency

Suppose an application declares **com.example:report-client:2.1.0** and unexpectedly gains the JAR **org.example:logging-api**.

You can investigate in order:

1. Confirm the direct dependency coordinates in the build script.
2. Identify the repository and metadata source Gradle uses.
3. Open the POM of report-client for the exact version 2.1.0.
4. Locate the dependencies section and inspect groupId, artifactId, version, scope, optional, and exclusions.
5. If the POM uses properties or a parent, determine the inherited values and metadata.
6. If a BOM or dependencyManagement exists, check which versions it manages and which dependencies are actually declared.
7. Run dependencyInsight for logging-api to verify the dependency path and final version.
8. Compare compileClasspath and runtimeClasspath to understand scope.
9. If the graph differs from the POM, inspect Gradle Module Metadata and repository metadata configuration.
10. If changes are needed, choose among exclude, dependency constraints, platform, or updating publisher-supplied metadata.

For example, if the POM contains:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>logging-api</artifactId>
    <version>2.0.0</version>
    <scope>runtime</scope>
</dependency>
~~~

then logging-api appearing on the runtime classpath may be intended behavior. Do not remove it merely because it does not appear on the compile classpath. Check whether report-client requires that provider at runtime.

## 16. Principles to Remember

- A POM is XML metadata describing an artifact and the dependencies that artifact declares.
- Gradle reads POMs in Maven repositories to determine transitive dependencies, scopes, optionals, and exclusions.
- Maven scopes affect which configuration/classpath a dependency participates in; compile, runtime, provided, and test carry distinct meanings.
- Optional dependencies are generally not propagated transitively to consumers; consumers must declare them if using that feature.
- An exclusion in a POM affects the associated dependency branch; a module may still enter via another path.
- dependencyManagement manages versions and attributes; it does not automatically add all listed modules to the dependency graph.
- BOMs with import scope enable centralized version management; in Gradle they can be consumed via platform.
- Properties and parent POMs can supply versions or dependency management not directly visible inside a single dependency declaration.
- Gradle Module Metadata can provide richer variants and semantics than a POM; always check the actual metadata source.
- Use **dependencies** and **dependencyInsight** to trace the dependency graph rather than guessing from the build script.
- When suspecting incorrect published metadata, inspect the exact POM and **.module** of the exact version in the repository.

A POM is the bridge between a published artifact and the dependency graph Gradle constructs. Being able to read this metadata helps explain the origin of transitive dependencies, understand why a module participates in compile or runtime classpaths, and select the right fix when the graph does not fit the application's needs.
