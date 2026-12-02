# Direct Dependencies, Transitive Dependencies, and the Role of Metadata

When a Maven application declares a JVM library, it often needs more than just that library's JAR file. The library may use other libraries for logging, HTTP handling, encryption, or data parsing. Maven needs to know **these dependency relationships** to build the classpath, select versions, and download all appropriate artifacts. That information resides primarily in the **POM metadata** published alongside the release.

For example, an application declares only the dependency `com.example.sdk:order-client:2.0.0`, yet during the build Maven also downloads `com.example.sdk:http-core:2.0.0` and `com.example.common:codec:1.4.0`. This is not necessarily an error or redundant libraries: the latter two modules may be **transitive dependencies** described in the POMs of the libraries the application uses.

This lesson belongs to the **Dependencies and Metadata** chapter, focusing on how to read the dependency graph, distinguish direct from transitive dependencies, understand the fields in a POM, and control library distribution across Maven Central, Maven, Gradle, and CI/CD.

## 1. What Is a Direct Dependency?

A **direct dependency** is a module that the project declares in the `<dependencies>` section of its own POM (after considering the effective POM, including content that may be inherited).

For example, the `checkout-service` application declares:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.sdk</groupId>
        <artifactId>order-client</artifactId>
        <version>2.0.0</version>
    </dependency>
</dependencies>
~~~

The example coordinate `com.example.sdk:order-client:2.0.0` consists of `groupId`, `artifactId`, and `version`, commonly abbreviated as **GAV**. The GAV identifies the specific release that Maven needs to resolve. The `com.example.*` coordinates in this article are for illustration only; they are not claimed to be real artifacts on Maven Central.

If the `checkout-service` source code directly calls classes belonging to `order-client`, declaring this dependency indicates that the application needs that library. However, declaring a dependency **does not guarantee** that every class it uses resides in that JAR; some classes may belong to other dependencies required by `order-client`.

### Key Points When Reading a POM

- `<dependencies>` declares the dependencies that the module participates in using; they can have `version`, `scope`, `optional`, and `exclusions`.
- `<dependencyManagement>` primarily **manages values** (such as version/scope/exclusions) for dependencies that are declared or appropriately resolved, but **does not itself add a dependency** to the classpath.
- `<repositories>` specifies where Maven can look for artifacts; it is not a list of modules to download.
- `<distributionManagement>` serves as the publishing destination for artifacts under the traditional Maven deploy workflow and does not create dependencies for consumers.

Do not infer that seeing a coordinate in a POM means it is always a direct dependency. The location and the inheritance/management mechanism of that coordinate determine its meaning.

## 2. What Is a Transitive Dependency?

A **transitive dependency** is a module that Maven brings into the project's graph through the dependency declaration of another module, according to scope rules and resolution mechanisms.

Suppose the related POMs describe:

- `checkout-service` directly declares `order-client:2.0.0`.
- `order-client:2.0.0` declares `http-core:2.0.0`.
- `http-core:2.0.0` declares `codec:1.4.0`.

~~~mermaid
flowchart TD
    A["checkout-service<br/>consumer application"]
    B["order-client:2.0.0<br/>direct dependency"]
    C["http-core:2.0.0<br/>level-1 transitive dependency"]
    D["codec:1.4.0<br/>level-2 transitive dependency"]
    A -->|"declared in application POM"| B
    B -->|"declared in order-client POM"| C
    C -->|"declared in http-core POM"| D
~~~

From the perspective of `checkout-service`, only `order-client` is a direct dependency; `http-core` and `codec` are transitive dependencies. Maven uses the metadata of the successively downloaded modules to determine the subsequent edges of the graph.

This model is beneficial because a library describes its own necessary requirements. If `order-client` truly needs `http-core` at runtime, the publisher should declare the proper dependency in the published POM, rather than requiring every consumer to remember to add it manually.

However, **not every dependency declared in a library's POM is automatically propagated to every consumer**. `scope`, `optional`, `exclusions`, and version selection rules affect the resulting graph.

### Example POM on the Library Side

In `order-client`'s `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.sdk</groupId>
    <artifactId>order-client</artifactId>
    <version>2.0.0</version>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.sdk</groupId>
            <artifactId>http-core</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

A complete POM for publishing to Maven Central also requires project metadata, license, SCM, developer information, and other elements as required by the publishing process. The snippet above only illustrates the dependency relationship.

If `http-core` also declares `codec` in a transitive scope, the consumer `checkout-service` can resolve all three JARs without adding the latter two coordinates to the application's POM.

## 3. How Does Maven Use POM Metadata to Build the Graph?

A release typically has a main JAR and a corresponding POM at a path derived from the GAV:

~~~text
com/example/sdk/order-client/2.0.0/
  order-client-2.0.0.pom
  order-client-2.0.0.jar
  order-client-2.0.0-sources.jar
  order-client-2.0.0-javadoc.jar
  ... related signature/verification files
~~~

The JAR contains bytecode and resources. **The POM describes what the artifact is, what it depends on, and related project information**. When Maven resolves `order-client:2.0.0`, it can read the POM to learn that `http-core:2.0.0` is also needed, and then continue reading `http-core`'s POM.

A simplified model:

~~~mermaid
flowchart LR
    A["Application<br/>declares GAV"] --> B["Maven resolver"]
    B --> C{"Already in local<br/>repository?"}
    C -->|"Sufficient and usable"| D["Read artifact/POM"]
    C -->|"Needs download"| E["Remote repository<br/>e.g., Maven Central"]
    E --> D
    D --> F["Read POM dependencies,<br/>scope, and version"]
    F --> G["Resolve dependency graph"]
    G --> H["Appropriate classpath<br/>compile/test/runtime"]
~~~

Maven must also consider parent POMs, `dependencyManagement`, transitive dependencies, repositories/mirrors, and related rules. Therefore, the actual graph does not necessarily equal the simple union of all `<dependency>` tags visible in each POM.

### Role of Metadata Groups

| Metadata Group | Example POM Fields | Purpose |
|---|---|---|
| **Identification** | `groupId`, `artifactId`, `version`, `packaging` | Tells Maven/Gradle the module and artifact type to resolve |
| **Dependency relationships** | `dependencies`, `scope`, `optional`, `exclusions` | Specifies which related modules can enter the consumer graph |
| **Version management** | `dependencyManagement`, BOM import, `properties` | Helps manage/align versions and related properties |
| **Project description** | `name`, `description`, `url` | Helps users understand the library and project source |
| **License and ownership** | `licenses`, `developers`, `organization` | Supports evaluating responsibility and terms of use |
| **Source code** | `scm` | Links the release to the source location and change history |
| **Distribution** | `distributionManagement` | Can specify where to upload artifacts under the traditional Maven deploy model |

A library with a valid JAR but an incorrect POM can still cause the consumer to fail. For instance, the JAR calls a class from `http-core` at runtime, but the publisher forgot that dependency in the POM. An application might compile in an environment that accidentally already had `http-core` available, and then encounter a `NoClassDefFoundError` in another environment.

## 4. `scope` Determines How a Dependency Is Used and Propagated

In Maven, `scope` describes the usage context of a dependency and affects its transitivity. Common scopes:

| Scope | Main Meaning When Declared Directly | Notable Impact on Consumer |
|---|---|---|
| `compile` (default) | Present on compile, test, and runtime classpaths | Usually propagates transitively |
| `runtime` | Needed at runtime or test; not needed on the main compile classpath of the declaring module | Can propagate to the consumer's runtime/test classpath according to Maven rules |
| `provided` | Needed for compiling/testing, but expected to be provided by the environment at runtime | Does not propagate like a regular compile dependency to the consumer |
| `test` | Only needed during testing of the declaring module | Not included in the consumer's regular transitive dependencies |
| `system` | File specified by a local path | Not recommended for distributed libraries; hurts reproducibility and does not fit standard repository mechanisms |
| `import` | Used only with `pom`-type dependencies inside `dependencyManagement` | Imports dependency management declarations from a BOM; does not itself add a JAR to the classpath |

For example, the `order-client` library uses JUnit to run tests:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.10.2</version>
    <scope>test</scope>
</dependency>
~~~

An application declaring `order-client` does not automatically receive JUnit as a regular runtime dependency because of this. Conversely, if `order-client` actually uses `http-core` in its API and at runtime, the `compile` scope is usually more appropriate.

### Transitive Dependencies Do Not Have the Exact Same Scope in Every Context

For chained edges, Maven combines the scope of the parent edge and the child edge to determine whether a dependency is placed on the consumer's classpath. For example, a `compile` dependency of the application in turn needs a `runtime` dependency; that runtime module is typically present when the application runs, but not necessarily present on the application's compile classpath.

To confirm the graph calculated by Maven, run `mvn dependency:tree` in the consumer project itself. Do not just read a single POM and guess the entire result.

## 5. `optional`: A Library Supports Secondary Features Without Imposing Them on Consumers

A library may support integrations with multiple technologies without wanting every consumer to download all of those technologies. For example, `order-client` has an adapter supporting an advanced JSON library, yet does not need it in every case.

The publisher can declare:

~~~xml
<dependency>
    <groupId>com.example.integrations</groupId>
    <artifactId>advanced-json</artifactId>
    <version>1.0.0</version>
    <optional>true</optional>
</dependency>
~~~

For **the declaring module itself**, Maven can still use this dependency to build according to its scope. However, when another project depends on `order-client`, a dependency marked `optional` **does not automatically propagate along the normal transitive path**. If a consumer wants to use the feature requiring `advanced-json`, the consumer needs to declare the appropriate dependency.

The important point is that `optional` does not automatically make a feature safe when the library is missing. The publisher must design execution paths/APIs so that consumers not using that feature do not encounter missing-class errors, or must clearly document the additional modules that need to be declared.

## 6. Version Conflicts and How Maven Picks One Version

A transitive graph can have multiple branches requiring **the same GA** with **different versions**. This is the **version mediation** problem.

For example:

~~~text
checkout-service
├── order-client:2.0.0
│   └── auth-core:1.4.0
│       └── codec:3.1.0
└── metrics-client:1.2.0
    └── codec:2.9.0
~~~

Suppose the respective artifacts all share the same `groupId:artifactId` for `codec`. Under Maven's standard **nearest definition** mechanism, the branch requiring `codec:2.9.0` is closer to the root project (2 edges versus 3 edges), so that version may be selected. If two candidates are an equal number of edges away from the root, the declaration order of the related dependencies can decide the outcome.

This is **not a "pick the newest version" algorithm**. An older version can win because it is closer. Nor does Maven by default prove that the selected versions are compatible with all libraries in the graph.

### 6.1. Observing the Actual Graph

In the consumer project, run:

~~~bash
# View the dependency tree
mvn dependency:tree

# Filter the tree to modules with the groupId/artifactId to investigate
mvn dependency:tree -Dincludes=com.example.common:codec

# View the effective POM after inheritance/profiles are processed
mvn help:effective-pom
~~~

The output of `dependency:tree` shows which dependencies are being resolved and their corresponding final scope/version. When investigating conflicts, additional information from plugins or the specific build tool version regarding omitted branches may be needed; avoid drawing conclusions from a truncated log snippet alone.

### 6.2. Proactively Managing Versions with `dependencyManagement`

If the consumer has tested and decided to use `codec:3.1.0`, they can manage that version:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.common</groupId>
            <artifactId>codec</artifactId>
            <version>3.1.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This management declaration **does not itself put `codec` on the classpath**. If a matching dependency branch requires `codec`, Maven can use the managed version according to dependency management rules. If the application directly uses `codec`'s API, declaring it as a direct dependency should also be considered.

Version management does not replace compatibility testing: forcing `codec:3.1.0` can break `metrics-client` if it is only compatible with `2.9.0`. In practice, compile, test, and runtime must all be verified, especially when there are major changes in API or binary compatibility.

### 6.3. BOM (Bill of Materials) for Managing a Set of Versions

When multiple modules in the same ecosystem must use compatible versions, the publisher can provide a **POM-based BOM** containing `dependencyManagement`. The consumer imports the BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>order-client</artifactId>
    </dependency>
</dependencies>
~~~

The example is only valid if the BOM `platform-bom:2.4.0` **actually manages the version** of `order-client`. Otherwise, the consumer still needs to declare the version through another mechanism.

A BOM helps manage versions as a set; it **does not automatically add the modules listed in the BOM to the application**. Nor does a BOM prove that all dependencies can be safely combined if the publisher has not tested that combination.

## 7. `exclusions`: Removing a Dependency Edge with Clear Justification

Sometimes a transitive dependency is unsuitable for the application, causes a conflict, or is replaced by another solution. The consumer can configure `<exclusions>` on the dependency edge:

~~~xml
<dependency>
    <groupId>com.example.sdk</groupId>
    <artifactId>order-client</artifactId>
    <version>2.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>com.example.common</groupId>
            <artifactId>codec</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

In essence, an exclusion applies to **the transitive path through the declared dependency**. It is not a global ban rule for the module across every branch: if another dependency also pulls in `codec`, that artifact can still appear.

If `order-client`'s code actually needs `codec` at runtime, removing `codec` without a replacement can cause `ClassNotFoundException`, `NoClassDefFoundError`, or runtime errors. Therefore, inspect the graph before and after applying the exclusion, then test the relevant functionality.

### Difference Between `optional` and `exclusions`

| Mechanism | Who Usually Decides? | Meaning |
|---|---|---|
| `optional=true` | **Publisher** of the declaring module | States that the dependency does not automatically propagate to consumers as a default transitive dependency |
| `exclusions` | **Consumer** at a specific dependency edge (or publisher's POM for its own relationships) | Excludes a GA from the transitive paths passing through the configured edge |
| `dependencyManagement` | Parent/BOM/consumer or publisher depending on the model | Selects/manages dependency parameters; does not itself add modules |
| Direct dependency | Consumer/publisher for their own module | Expresses that the module actually needs an artifact in its own build |

A good configuration makes clear why a dependency exists and who is responsible for managing it. Stripping out many dependencies just to "make the tree cleaner" without understanding their functionality often creates hard-to-detect bugs.

## 8. Metadata Affects Both the Build and Release Quality

### 8.1. The POM Is the Contract for Consumers to Resolve Dependencies

A library `order-client:2.0.0` published to Maven Central whose POM is missing the `http-core` dependency can cause the following phenomenon:

- The library project builds successfully because the producer environment has the dependency in the reactor or classpath due to another configuration.
- The consumer project downloads the main JAR, but does not download `http-core` due to the missing declaration in the POM.
- Errors occur at compile time or runtime depending on where the class is used.

Therefore, **the right JAR with the wrong POM is still a problematic release**. When releasing a JVM library, check the **generated and published POM**, not just the original `pom.xml` in the repository. Parent POM inheritance, profiles, and plugin configurations can affect the final information.

### 8.2. Descriptive Metadata and Provenance Verification

Beyond the dependency graph, the POM also contains information that helps users evaluate the library:

~~~xml
<name>Order Client</name>
<description>JVM client for order service APIs</description>
<url>https://example.org/order-client</url>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0</url>
    </license>
</licenses>

<developers>
    <developer>
        <id>example-team</id>
        <name>Example Team</name>
    </developer>
</developers>

<scm>
    <connection>scm:git:https://example.org/order-client.git</connection>
    <developerConnection>scm:git:https://example.org/order-client.git</developerConnection>
    <url>https://example.org/order-client</url>
</scm>
~~~

The URLs, names, and license here only illustrate how to declare them. Publishers must record **information accurate to the actual project and usage rights**, rather than arbitrarily copying a license from an example.

Maven Central requires appropriate project metadata and signatures in the publishing workflow being used. Publishers must also verify namespace ownership, generate the proper set of artifacts, and monitor release status via tools compatible with the Central Publishing Portal.

**POM metadata is a declaration by the publisher.** Metadata is useful for traceability and automated tools, but the presence of a `<license>` or `<scm>` field does not by itself prove that every claim is accurate. Signatures/checksums support verifying integrity and the signing party under an appropriate trust model; they do not replace source code review, testing, and vulnerability assessment.

### 8.3. Why Does Maven Central Keep Releases Immutable?

When a consumer declares `com.example.sdk:order-client:2.0.0`, they expect the same GAV to lead to the same artifact content and published metadata. If a publisher silently edits the POM to add a new dependency without changing the version, two environments with different caches could build different graphs.

Therefore, if a published release POM is found to have incorrect dependencies, the standard handling is to **fix the configuration, test, and release a new version**, such as `2.0.1`, and then notify users to upgrade. Do not plan to overwrite an old release JAR/POM on Maven Central.

## 9. How Do Maven and Gradle Consume Metadata?

### Maven Consumer

In a Maven application:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.sdk</groupId>
        <artifactId>order-client</artifactId>
        <version>2.0.0</version>
    </dependency>
</dependencies>
~~~

Maven relies on the POM of the downloaded artifact to resolve transitive dependencies and relevant information. If a publisher has published a JAR without a valid POM or with the wrong scope, consumers cannot rely on Maven to guess all necessary dependencies.

### Gradle Consumer

In `build.gradle.kts`:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.sdk:order-client:2.0.0")
}
~~~

Gradle also resolves transitive dependencies from the metadata of modules in a Maven repository. When **Gradle Module Metadata** is present alongside the POM, Gradle can receive additional information about variants and specific attributes; Maven typically uses the POM. Therefore, publishers using Gradle's `maven-publish` need to verify that **the POM received by Maven consumers** still declares dependencies accurately, alongside any Gradle metadata that may be published.

Do not conclude that the publishing configuration is fine simply because a Gradle consumer project builds successfully; test both Maven and Gradle if the library targets both ecosystems.

## 10. Checking Dependencies and Metadata in CI/CD

A JVM library release pipeline can check the following layers:

| Stage | Check | Reason |
|---|---|---|
| Pre-build | Review GAV, scope, BOM, optional/exclusions | Reduces risk of missing or redundant dependency declarations |
| During build | Compile, unit tests, appropriate integration tests | Detects class usage not accurately described by the POM |
| Pre-publish | Inspect the generated/effective POM and artifact contents | Confirms metadata reflects the release's actual dependencies |
| Publish | Verify namespace, POM, accompanying artifacts, signatures, and Central status | Ensures the release is accepted under the appropriate workflow |
| Post-publish | Maven and Gradle consumer projects using fixed GAV from the target repository | Proves transitive dependencies can be resolved in an independent environment |
| Operations/maintenance | Inventory versions, vulnerability updates, licenses, and provenance | Manages risk across both direct and transitive branches |

Some useful Maven commands in a verification environment:

~~~bash
# Read the dependency tree of the consumer project
mvn dependency:tree

# Analyze some cases of dependencies used but not directly declared
mvn dependency:analyze

# View the effective POM
mvn help:effective-pom

# Test building the consumer with an isolated local repository
mvn -Dmaven.repo.local=./.m2-check clean verify
~~~

`dependency:analyze` is useful for finding unused direct dependencies or classes used without being properly declared, though results depend on how the plugin analyzes bytecode; reflection, code generation, service loading, and dynamic mechanisms can produce incomplete warnings. Evaluate according to program behavior.

When running tests from an isolated local repository, the runner needs remote repository configuration and valid credentials. Do not let success from `mvn install` on the publisher's machine obscure the fact that the release is not actually available on Maven Central.

### Consumer Testing for a Public Library

A minimal reliable test can be performed as follows:

1. The publisher builds the JAR, POM, sources/Javadoc, and signatures as required by the release process.
2. The pipeline uses a tool compatible with the Central Publishing Portal to submit and publish the bundle.
3. Wait for release confirmation and accessibility via Maven Central.
4. Create an independent Maven consumer project, declare the exact GAV, and run `mvn dependency:tree` and `mvn verify` in an environment that does not contain a locally `install`ed copy of the library.
5. Also test a Gradle consumer if the project claims to support both tools.
6. Record the commit/tag, GAV, publish status, and test results for traceability.

If a dependency only exists in an internal repository, the consumer must be configured with the corresponding repository; `mavenCentral()` or Maven Central by default does not automatically know about a company's private repository.

## 11. Common Errors and How to Diagnose Causes

### Error 1: JAR Downloaded, but Class Missing at Runtime

The application reports `NoClassDefFoundError` for a class belonging to `codec`. Check whether the published POM of `order-client` and intermediate libraries adequately describe compile/runtime dependencies; whether any `optional` or `exclusions` prevent `codec` from entering the graph; and whether there is a version conflict.

Do not patch it temporarily by manually copying the JAR into a directory without clarifying the dependency relationship. If the application code **directly uses the API of `codec`**, consider declaring it as a direct dependency; if this is an omission by the publisher, fix the POM and release a new library version.

### Error 2: Two Libraries Need Two Different Versions of the Same GA

Check `mvn dependency:tree`, identify the path from the consumer to each version, and apply the nearest definition / dependency management rules. Choose a compatible version after testing; do not assume the highest version is the safest one.

### Error 3: Added a BOM, but Maven Still Reports Missing Version

A `BOM` in `dependencyManagement` only manages versions for the modules it actually declares. Check whether the BOM contains the required GA, whether the BOM version is correct, and whether the import XML has `<type>pom</type>` and `<scope>import</scope>` inside `dependencyManagement`.

### Error 4: Maven Consumer Differs from Gradle Consumer

The publisher may have published both POM and Gradle Module Metadata, or the mapping configuration from Gradle variants to Maven scopes may be inappropriate. Check the uploaded POM, dependencies in `compile`/`runtime`, optional dependencies, and how Gradle reads metadata. Do not test only inside the publisher's project.

### Error 5: Transitive Dependency Has a Vulnerability or Unsuitable License

Even if the consumer did not declare it directly, a transitive library can still enter the runtime classpath and increase risk. The responsible team needs to inventory the actual dependency tree, check patches and license information, and test upgrading the version or swapping libraries according to the testing process. SBOM tools, vulnerability scanning, and library control policies can be used with appropriate confidence; do not treat a version name or isolated metadata as proof of safety.

## 12. Practice Exercise

Suppose the module POMs describe:

~~~text
billing-service
├── com.example.billing:invoice-client:2.3.0       [direct, compile]
│   ├── com.example.net:http-core:4.0.0             [transitive, compile]
│   │   └── com.example.common:codec:3.1.0          [transitive, compile]
│   └── com.example.test:stub-engine:1.0.0          [test]
└── com.example.monitor:metrics-client:1.5.0       [direct, compile]
    └── com.example.common:codec:2.9.0              [transitive, compile]
~~~

Answer the following:

1. Which modules are **direct dependencies** of `billing-service`? Why are `http-core` and `codec` transitive?
2. Why does `stub-engine`, declared as `test` in `invoice-client`'s POM, normally not become a runtime dependency of `billing-service`?
3. Without other dependency management, which version of `codec` would likely be chosen under nearest definition? Why?
4. If `billing-service` needs `codec:3.1.0`, how can the version be managed, and why must compatibility with `metrics-client` still be tested?
5. What happens if the publisher forgets to include `http-core` in the POM uploaded to Maven Central, even though the `invoice-client` JAR still calls classes from that module?
6. After publishing an incorrect POM at version `2.3.0`, should the team edit the existing release's POM or create a new version?

**Answer Hint:** `invoice-client` and `metrics-client` are direct. The remaining modules are reached through declarations of other dependencies and are governed by scope. `test` on an intermediate dependency is normally not propagated as a runtime dependency. The `metrics-client → codec:2.9.0` branch is fewer edges from the root, so it can win; to select `3.1.0`, the version can be managed with `dependencyManagement` and then tested. A POM missing `http-core` can lead to missing classes in the consumer; an already published release needs to be fixed with a **new version**, while maintaining traceability for the old release.

For library **consumers**, it is necessary to read and control the actual dependency graph, including modules not directly declared. For library **publishers** releasing to Maven Central, the POM must accurately describe dependency relationships, versions, scopes, and artifact provenance so that Maven/Gradle consumers can download releases reproducibly and reliably. A successful release requires both the **right JAR** and the **right metadata**.
