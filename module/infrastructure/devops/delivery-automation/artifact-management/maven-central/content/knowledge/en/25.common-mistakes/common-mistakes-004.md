# Inspecting Only the Main JAR While Ignoring the POM and Transitive Dependencies

A JVM library can produce a complete JAR, pass unit tests, and be accepted by the Central Publisher Portal, yet still cause users to fail to compile or run their applications. The cause often lies in the POM: missing dependencies, wrong scopes, incompatible versions, or transitive dependencies that cannot be resolved.

The JAR contains the bytecode and resources of the component itself. The POM describes coordinates, metadata, and the dependencies that the consumer's build tool needs to resolve. If you only open the JAR to inspect classes, verify checksums, or run an internal test, the release team has only verified part of the distribution contract.

This lesson belongs to the **Common Mistakes** chapter, focusing on inspecting both the artifact and the dependency graph together. Topics include the role of the POM, how Maven propagates transitive dependencies, the impact of scope and version mediation, how Gradle generates POMs, how to detect missing dependencies, and how to test using an independent consumer project.

## 1. Why the main JAR alone is not enough to prove a release works

Suppose library `order-client:2.1.0` has public classes such as:

~~~java
package org.example.orders;

import com.fasterxml.jackson.databind.JsonNode;

public interface OrderClient {
    JsonNode findOrder(String orderId);
}
~~~

The JAR may contain `OrderClient.class` in full. However, the type `JsonNode` comes from Jackson. If the POM does not declare the corresponding dependency, a Maven consumer only downloads `order-client` and lacks Jackson on the compile classpath. The consumer may encounter `package com.fasterxml.jackson.databind does not exist` or `class file for ... not found`.

Another case: the public API only uses the library's own types, but the implementation calls a class from an HTTP client at runtime. If the POM does not declare the runtime dependency, the consumer may compile successfully and then hit `NoClassDefFoundError` when invoking the method.

These are two different failures:

- **Compile-time failure:** a dependency needed to compile consumer code or analyze the public API is missing from the compile classpath.
- **Runtime failure:** a dependency needed to execute the library's code is missing from the runtime classpath.

A check that only runs `jar tf` or only verifies the JAR exists will not catch these errors.

### 1.1. A release is a collection of files and metadata

For a JAR library published to Maven Central, at minimum consider:

| Component | Role | Error if omitted |
|---|---|---|
| Main JAR | Library bytecode and resources | Missing classes, resources, or service descriptors |
| POM | GAV, metadata, and dependency graph | Consumers cannot resolve dependencies properly |
| Sources JAR | Source code for IDE navigation and reading | Missing or mismatched with binary |
| Javadoc JAR | API documentation | IDEs and consumers lack API documentation |
| GPG/PGP signature | Verifies provenance and integrity | Deployment missing signatures |
| Checksum | Detects altered files or transfer errors | Bundle missing required checksums |

Sonatype requires a POM in deployments and strongly recommends declaring dependencies accurately so build tools can resolve transitive dependencies. For components with packaging other than `pom`, Central requires sources and Javadoc JARs; deployed files must have GPG/PGP signatures and checksums per current requirements. Review Sonatype's Requirements documentation before every release process change.

### 1.2. Inspecting the bundle differs from testing usability

Two questions must be answered separately:

1. Does the bundle have the right files, GAV, POM, sources/Javadoc, signatures, and checksums?
2. Can a consumer declaring only the public dependency compile and run?

The first question verifies the completeness of the publication. The second question verifies the contract that users actually receive. You cannot use the result of the first question to replace the second.

## 2. The POM is the dependency contract with consumers

When a consumer declares a Maven dependency, Maven reads the artifact's POM to learn which dependencies that artifact requires. This process repeats across dependent POMs to form the dependency graph.

For example, the consumer only declares:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
</dependency>
~~~

If `order-client`'s POM declares dependencies accurately, Maven automatically resolves the required libraries. The consumer does not have to guess which Jackson, HTTP client, or logging API `order-client` needs.

If the POM lacks dependencies, the JAR cannot tell Maven which artifacts to download on its own. Bytecode may reference external classes, but build tools do not inspect bytecode to infer the entire dependency contract.

### 2.1. Declare dependencies directly used by the source

A library should directly declare dependencies that its code uses directly, even if that dependency is currently pulled in transitively by another dependency.

For example, `order-client` directly calls `jackson-databind` APIs, yet only declares `http-transport` because the current version of `http-transport` happens to depend on Jackson. If a future version of `http-transport` drops Jackson or changes its dependency graph, `order-client` may fail to compile or run.

Declaring direct dependencies helps:

- The POM accurately reflect the component's needs.
- The dependency graph rely less on implementation details of other libraries.
- Dependency upgrades become easier to review.
- `mvn dependency:tree` and the POM serve as useful documentation for consumers.

Do not rely on transitive dependencies as an implicit declaration for libraries your own code calls directly.

### 2.2. Dependencies in the POM must reflect the published artifact

If the library has shaded a dependency into the JAR, the POM may not need to declare that dependency again as a separate runtime artifact. Conversely, if the JAR only references external classes without packaging them, the POM needs to describe the dependency so consumers can download it.

Inspect the POM and JAR contents together. You cannot determine dependencies solely by looking at `pom.xml` or solely by checking the class list inside the JAR.

## 3. Understanding transitive dependencies through an example

Suppose the dependency graph of `order-client` is as follows:

~~~text
consumer-app
  |
  +-- org.example:order-client:2.1.0
        |
        +-- org.example:order-api:2.1.0
        |
        +-- com.example.http:http-transport:4.3.0
              |
              +-- com.fasterxml.jackson.core:jackson-core:2.17.0
              |
              +-- org.slf4j:slf4j-api:2.0.13
~~~

The consumer only declares `order-client`. Maven reads `order-client`'s POM, then reads `http-transport`'s POM, and continues resolving its dependencies.

If `order-client`'s POM is missing `http-transport`, downstream dependencies will not appear just because the JAR's bytecode references them.

If `http-transport`'s POM declares the wrong dependency or wrong version, errors can surface deeper in the graph. Therefore, both direct and transitive dependencies must be checked.

### 3.1. Dependency graphs can have multiple branches

A dependency can be pulled in through multiple paths:

~~~text
order-client
  |
  +-- http-transport
  |     |
  |     +-- jackson-core:2.16.1
  |
  +-- json-support
        |
        +-- jackson-core:2.17.0
~~~

Maven must pick one version when the same coordinates appear multiple times. If the team only checks that `jackson-core` is present in the JAR or local repository, they may miss which version consumers actually receive.

## 4. Do not confuse dependencyManagement with dependencies

A common POM mistake is putting coordinates in `dependencyManagement` and thinking the dependency has been added to the consumer's classpath.

`dependencyManagement` manages dependency information such as version and scope when a dependency is declared. It does not automatically add every artifact in the list to the dependency graph.

Example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The snippet above only manages the version for the dependency when it is declared in an appropriate place. If the library actually needs Jackson, the dependency must be present in `<dependencies>`:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.0</version>
    </dependency>
</dependencies>
~~~

### 4.1. A BOM also does not automatically put dependencies on the classpath

A consumer can import a BOM to use consistent versions:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>order-platform-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Afterward, the consumer still declares the library it needs:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example</groupId>
        <artifactId>order-client</artifactId>
    </dependency>
</dependencies>
~~~

If a BOM manages a dependency's version but the library POM does not declare that dependency, importing the BOM does not make the dependency appear automatically.

## 5. Choosing the right scope so consumers get the right classpath

Scope affects the classpath and whether a dependency is propagated to projects using the library.

| Scope | Primary meaning | Effect on consumers |
|---|---|---|
| `compile` | Needed when compiling and using the project | Propagated along the dependency graph; present on compile/runtime classpath per Maven rules |
| `runtime` | Not needed to compile the library source, but needed at runtime | Propagated to the consumer's runtime; not on compile classpath |
| `provided` | Available at compile/test, but the runtime environment is expected to supply it | Not propagated as a normal dependency to consumers |
| `test` | Only for the project's own tests | Not propagated as a consumer dependency |
| `system` | Takes a JAR from a local file path | Not downloaded from a repository and unsuitable for reproducible public libraries |

`optional` is a dependency attribute, not a separate scope. `import` is only used with dependency type `pom` inside `dependencyManagement`.

### 5.1. Compile dependencies and runtime dependencies

If a library's public method accepts or returns a class from another dependency, consumers generally need that dependency on the compile classpath.

Example:

~~~java
public interface OrderClient {
    com.fasterxml.jackson.databind.JsonNode find(String orderId);
}
~~~

If `jackson-databind` is declared with `runtime` scope, consumers can download the dependency at runtime, but will not have the class on the compile classpath to compile code using the API above. This case usually requires `compile` scope.

Conversely, if the dependency is only used inside method bodies and does not appear in the public API, `runtime` may be suitable if consumers do not need to compile against that dependency's types.

### 5.2. Do not use provided to hide necessary dependencies

`provided` is appropriate when the environment genuinely provides the dependency, such as a container or runtime platform. If consumers must download the dependency themselves yet the publisher declares `provided`, applications may compile but lack classes at runtime.

Only use this scope when the library's documentation clearly states who supplies the classes and how to configure the environment.

### 5.3. Test dependencies are not propagated to consumers

JUnit, Mockito, and testing libraries usually belong in `test` scope. Do not set a test-only dependency to `compile` or `runtime` just because internal tests happen to run.

Conversely, do not switch a production dependency to `test` just to make the POM's dependency graph shorter. If code inside the JAR needs the dependency when consumers run, `test` scope will drop that dependency on the user's side.

## 6. Checking version mediation and dependency conflicts

When the same artifact appears across multiple branches, Maven uses dependency mediation to pick a version. The common rule is **nearest definition**: the version on the path closest to the consumer project is chosen. If two versions are at the same depth, the dependency declared first wins.

Example:

~~~text
consumer
  |
  +-- order-client
  |     |
  |     +-- jackson-core:2.16.1
  |
  +-- reporting-sdk
        |
        +-- jackson-core:2.17.0
~~~

If two dependencies are at the same depth, declaration order can affect the chosen version. When a direct dependency is declared in the consumer POM, it usually has higher proximity than a transitive dependency.

Do not only check the version that the publisher module uses in its own build. Consumers may select a different version due to the application's dependency graph.

### 6.1. Using dependencyManagement for intentional version control

If a library or platform needs to manage versions of transitive dependencies, `dependencyManagement` or a BOM can be used. Compatibility must be verified rather than forcing a version merely to silence warnings.

A selected version may exist on Central yet be binary-incompatible with the library's code. The build may resolve successfully while runtime throws `NoSuchMethodError`, `AbstractMethodError`, or other linkage errors.

### 6.2. Reading the verbose dependency tree

The following command helps view the dependency graph and versions omitted due to mediation:

~~~bash
mvn -pl :order-client dependency:tree -Dverbose
~~~

To focus on runtime dependencies:

~~~bash
mvn -pl :order-client dependency:tree -Dscope=runtime
~~~

When multiple versions of the same artifact are detected, identify the final version and verify it against the APIs the library actually calls. Do not exclude dependencies just to make the tree look cleaner.

## 7. Being careful with optional and exclusions

`optional` and `exclusions` can reduce propagated dependencies, but misusing them will leave consumers missing necessary libraries.

### 7.1. Optional dependencies

An optional dependency is not automatically propagated to downstream projects. This is appropriate when a library has an optional feature requiring a separate adapter or integration.

For example, `order-client` might support a JSON extension if the consumer wants to use that feature. If the extension dependency is marked optional, consumers using that feature must declare the corresponding dependency.

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>order-json-extension</artifactId>
    <version>1.4.0</version>
    <optional>true</optional>
</dependency>
~~~

Do not mark a dependency optional if every normal usage flow needs it. Doing so may leave consumers with the JAR but without required classes at runtime.

### 7.2. Exclusions

An exclusion is declared on a specific dependency to remove a transitive dependency from that branch. It is not a global removal rule across every path in the graph.

Example of a consumer excluding a logging binding managed by the application itself:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-simple</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

Only exclude a dependency when the consumer has a clear replacement. If the library needs the excluded class at runtime, the application may fail as soon as the corresponding feature runs.

## 8. If using shading or a fat JAR, inspect the POM differently

Some libraries package dependencies into the JAR itself using the Maven Shade Plugin or an equivalent tool. In that case, the JAR may contain the dependency's classes, so reducing dependencies in the POM can be an intentional choice.

However, all conditions must be verified:

- Required classes and resources are actually inside the published artifact.
- Package relocation does not break reflection, service loaders, or resource lookups.
- The final POM no longer declares embedded dependencies in a way that causes consumers to download duplicates or hit conflicts.
- Licenses and distribution obligations of embedded dependencies have been handled.
- Dependencies that are not embedded yet still needed at runtime remain properly declared in the POM.

If using the Shade Plugin, inspect the post-shading JAR and the dependency-reduced POM. Do not assume that merely configuring the plugin means every dependency has been handled properly.

## 9. Checking dependencies in Maven before publishing

Do not only run `mvn package`. Use multiple views to catch missing dependencies or wrong scopes.

### 9.1. Viewing the dependency tree

~~~bash
# Full dependency tree
mvn -pl :order-client dependency:tree

# Also show dependencies omitted due to conflict/mediation
mvn -pl :order-client dependency:tree -Dverbose

# View runtime graph only
mvn -pl :order-client dependency:tree -Dscope=runtime

# Focus on a specific dependency
mvn -pl :order-client dependency:tree -Dincludes=com.fasterxml.jackson.core:*
~~~

Compare the compile and runtime graphs. Check which dependencies are present at compile time but missing at runtime, or vice versa.

### 9.2. Analyzing declared and used dependencies

~~~bash
mvn -pl :order-client dependency:analyze
~~~

This goal can point out dependencies declared but not directly used, or dependencies used directly without being directly declared.

Static analysis results must be reviewed. Reflection, service loaders, annotation processing, generated code, dependencies loaded by class name, and framework plugins may not be accurately detected by the tool. Do not automatically delete dependencies based solely on a warning.

### 9.3. Inspecting the effective POM

~~~bash
mvn -pl :order-client help:effective-pom -Doutput=target/order-client-effective-pom.xml
~~~

The effective POM helps inspect dependencies inherited from parents, profiles, and dependency management after Maven interpolates the configuration.

However, the effective POM is not necessarily the final POM uploaded if the project uses a flatten plugin or another plugin that generates publications. Inspect the POM in the staging directory or deployment bundle.

## 10. Inspecting publications generated by Gradle

With Gradle, distinguish dependencies used to compile the module itself, dependencies required by the public API, and dependencies needed when consumers run.

When using `java-library`:

| Configuration | Meaning for publication |
|---|---|
| `api` | Dependency exposed by the public API; enters the consumer's compile contract |
| `implementation` | Internal dependency of the library; still needed for consumer runtime |
| `compileOnly` | Only needed to compile the library; normally not propagated as a runtime dependency |
| `runtimeOnly` | Only needed at runtime |
| `testImplementation` | Only used to compile/run the project's tests |

Example:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

dependencies {
    api("org.example:order-api:2.1.0")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.0")
    runtimeOnly("org.slf4j:slf4j-api:2.0.13")
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
~~~

In the Maven POM generated by Gradle, `api` dependencies map to `compile` scope; `implementation` dependencies map to `runtime` scope. `testImplementation` is not a consumer dependency.

If a public method or type of the library exposes classes from a dependency yet that dependency is declared `implementation`, Maven consumers may lack the class on the compile classpath. In that case, review the API boundary and `api` configuration.

### 10.1. Inspecting both POM and Gradle Module Metadata

The Gradle Maven Publish Plugin can generate the POM at:

~~~text
build/publications/mavenJava/pom-default.xml
~~~

Task to generate the POM:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

Gradle can also publish Gradle Module Metadata (`.module`) alongside the POM. This metadata represents richer variants and dependency models, yet does not replace the POM. Maven consumers primarily read the POM, so inspecting `.module` while ignoring the POM can still miss errors for Maven users.

Cross-check:

- Does the POM have the right compile/runtime dependencies?
- Does `.module` have the right variants and dependencies?
- Does the main JAR have the right artifact/classifier?
- Do sources/Javadoc publications have the right versions and coordinates?

## 11. Inspecting the POM and actual files in the deployment bundle

Before uploading, list the files by GAV. For example:

~~~text
order-client-2.1.0.jar
order-client-2.1.0.pom
order-client-2.1.0-sources.jar
order-client-2.1.0-javadoc.jar
order-client-2.1.0.jar.asc
order-client-2.1.0.pom.asc
order-client-2.1.0-sources.jar.asc
order-client-2.1.0-javadoc.jar.asc
~~~

This is an illustrative list; the actual bundle also has corresponding checksums and may have other artifacts/classifiers depending on the publication. Verify against current Central requirements and plugin configuration.

### 11.1. Reading the POM in the bundle

Open the exact POM sharing the GAV with the JAR. Verify:

- `groupId`, `artifactId`, `version` match the filenames and release tag.
- Direct dependencies are fully declared.
- Scopes `compile`/`runtime`/`provided`/`test` match their purpose.
- No dependencies point to internal repositories inaccessible to public consumers.
- Referenced parent POMs or BOMs can be resolved.
- No SNAPSHOT versions, placeholders, or empty properties.
- Optional dependencies and exclusions accurately reflect features.
- `dependencyManagement` is not confused with added dependencies.

If using Gradle, inspect the POM generated from the publication; if using Maven, inspect the POM flattened or transformed by plugins before submission.

### 11.2. Checking that dependencies are actually distributed

A dependency may appear in the POM, yet that artifact may not exist on public repositories or may only reside in an internal repository.

For each direct dependency and key transitive dependency:

1. Confirm the exact GAV.
2. Confirm the release version has been published.
3. Verify the public repository has the POM/JAR.
4. Confirm the dependency's parent POM or BOM also resolves.
5. Verify there is no reliance on `mavenLocal()` or a publisher's private cache.

A passing internal build can be masked by a local repository containing an unpublished artifact. A clean consumer helps detect this case.

## 12. Testing with an independent consumer project

This is the strongest verification step proving the publication can be used the exact way users will use it.

Create a new project outside the reactor and declare only the public artifact:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.validation</groupId>
    <artifactId>order-client-consumer-check</artifactId>
    <version>1.0.0</version>

    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>order-client</artifactId>
            <version>2.1.0</version>
        </dependency>
    </dependencies>
</project>
~~~

Do not manually add Jackson, the HTTP client, or other dependencies that `order-client`'s POM is supposed to declare. If the consumer needs to manually add a dependency to compile or run the normal API, determine whether it is a documented optional integration or a missing dependency in the publication.

### 12.1. Using a fresh local repository

With Maven, you can run the consumer using a separate local repository:

~~~bash
mvn -f consumer-check/pom.xml -Dmaven.repo.local=consumer-check/target/m2-repository clean verify
~~~

This prevents artifacts manually installed in `~/.m2/repository` from causing a false pass. The consumer should resolve from Maven Central or the public repository actual users will use.

Do not install the JAR using `mvn install:install-file` into the fresh local repository before running the check, as doing so can mask a missing POM or missing dependencies.

### 12.2. Testing compile and runtime separately

The consumer test should have at least two steps:

- Compile code using the library's public API.
- Run a smoke test exercising a path that requires runtime dependencies.

If the library has multiple optional features, write separate tests for each feature and declare optional dependencies exactly as documented. A simple test that only instantiates the main class may not hit failing runtime branches.

### 12.3. Test both Maven and Gradle if both are supported

If the library advertises consumption with Maven and Gradle, test at least one consumer project for each build tool. Maven checks the POM; Gradle can read either the POM or Gradle Module Metadata depending on the repository and publication.

This is especially important when the publication generates metadata from Gradle while users may use Maven.

## 13. Common symptoms when only inspecting the JAR

| Symptom at consumer | Common cause | How to verify |
|---|---|---|
| package ... does not exist | Public API dependency missing or wrong scope | Check POM and compile dependency tree |
| ClassNotFoundException | Runtime dependency missing or optional not declared | Check runtime graph and invoked feature |
| NoClassDefFoundError | Class present in internal build but missing from consumer runtime classpath | Run smoke test from clean consumer |
| NoSuchMethodError | Version mediation chose an incompatible dependency | Use verbose dependency tree and dependencyInsight |
| NoSuchFieldError | Binary incompatibility between dependency versions | Check actual version and compatibility |
| Consumer must manually add many dependencies | POM missing dependencies or wrong scopes | Compare POM with code and generated POM |
| Works in Maven but fails in Gradle | POM and Gradle Module Metadata/variants are inconsistent | Inspect both `.pom` and `.module` |
| Internal build passes but clean consumer fails | Local repository or reactor masked unpublished artifacts | Test with a fresh local repository |
| JAR runs but integration feature missing | Optional dependency not declared/documented | Check optional features and consumer guide |

Do not fix every error by putting all dependencies into `compile` scope. That can bloat the consumer classpath, create conflicts, and leak implementation details. Determine whether a dependency is needed for compile, runtime, or an optional feature before fixing.

## 14. Pre-release checklist

**Artifact and POM**

- [ ] Main JAR contains the right classes/resources and version.
- [ ] POM shares the same GAV as the JAR.
- [ ] POM accurately describes direct dependencies.
- [ ] Key transitive dependencies can be resolved from public repositories.
- [ ] `compile`/`runtime`/`provided`/`test` scopes are chosen properly.
- [ ] `dependencyManagement` is not used in place of `dependencies`.
- [ ] Parent POM and BOM can be resolved.
- [ ] `optional` and `exclusions` have clear justification and documentation.
- [ ] Final POM in the bundle has been inspected.

**Dependency graph**

- [ ] Read `mvn dependency:tree -Dverbose`.
- [ ] Checked compile and runtime graphs.
- [ ] Reviewed version conflicts and mediation.
- [ ] Reviewed `dependency:analyze` output.
- [ ] Dependencies exposed by the public API are present on the consumer compile classpath.
- [ ] Dependencies required for runtime are present on the runtime classpath.
- [ ] No reliance on artifacts existing only in Maven local or internal repositories.

**Consumer verification**

- [ ] Consumer project is outside the reactor.
- [ ] Test uses a fresh local repository or clean cache.
- [ ] Consumer declares only the public dependencies it uses.
- [ ] Compile smoke test succeeds.
- [ ] Runtime smoke test succeeds.
- [ ] Maven consumer resolves the POM properly.
- [ ] Gradle consumer tested if the project supports Gradle.
- [ ] Sources/Javadoc, signatures, and checksums are in the bundle per Central requirements.

## 15. Hands-on exercise

A library has GAV `org.example:order-client:2.1.0`. The JAR contains class `OrderClient` and a method returning `JsonNode`. The publisher's build succeeds because `jackson-databind` is pulled in via `http-transport`.

The current POM only has:

~~~xml
<dependencies>
    <dependency>
        <groupId>com.example.http</groupId>
        <artifactId>http-transport</artifactId>
        <version>4.3.0</version>
    </dependency>
</dependencies>
~~~

The release team only inspected the JAR and signed files without running a consumer test. After publishing, Maven users hit a compile error because `JsonNode` cannot be found.

Determine:

1. Why did the internal build succeed while consumer compilation failed?
2. Does `jackson-databind` need to be declared directly in `order-client`'s POM?
3. If `JsonNode` appears in a public method signature, which scope is appropriate?
4. Is `dependencyManagement` enough to put Jackson on the classpath?
5. Which Maven command should be used to inspect the dependency tree and version mediation?
6. If using Gradle `java-library`, should this dependency be in `api` or `implementation`?
7. How should a consumer project be designed to catch errors before uploading?
8. Besides the main JAR, which files in the publication should be inspected?

**Hint:** `order-client` directly uses and exposes `JsonNode`, so the corresponding dependency must be declared in the publication. If a dependency is in the public API, consumers need it on the compile classpath; in Maven this is usually `compile`, and in Gradle Java Library it is usually `api`. Run the dependency tree, inspect the final POM, and then test a clean consumer declaring only `order-client`.

A good release does not just prove the main JAR exists and can be opened. It must provide a POM that accurately reflects the dependency contract, transitive dependencies that resolve, compatible selected versions, and a consumer that can both compile and run from an independent environment. **Inspect the JAR together with the POM and dependency graph, then confirm with a clean consumer project before publishing the version.**

## Official References

- [Sonatype — Requirements for Publishing](https://central.sonatype.org/publish/requirements/) — POM, dependency metadata, sources/Javadoc, signatures, and checksums.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — transitive dependencies, scopes, mediation, optional, and dependency management.
- [Apache Maven — Optional and Excludes Dependencies](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies) — how to use optional and exclusions.
- [Apache Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/) — dependency tree, analyze, and dependency inspection goals.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — distinguishing API and implementation dependencies.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — POM publication and dependency mapping.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html) — Gradle metadata published alongside the POM and differences between the two formats.
