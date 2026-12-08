# Pre-Release Verification Using an Independent Consumer Project

A Gradle library can compile successfully, pass unit tests, and produce a JAR yet still release a package that other projects cannot use. Causes may lie in publication metadata, artifact coordinates, transitive dependencies, variants, missing files inside the package, or repository configuration.

Verification with an **independent consumer project** tests the product from a library user's perspective. The consumer project knows only the published dependency coordinates and repository; it does not reference the producer's source project, internal tasks, or build paths.

This is a critical step before releasing a shared library, plugin, platform, or package. It confirms the published artifact can be discovered, resolved, compiled, executed, and used according to the contract promised by the publisher.

## 1. Why Is an Independent Consumer Needed?

Within the same Gradle multi-project build, a consumer may declare:

~~~groovy
dependencies {
    implementation project(':orders-client')
}
~~~

Gradle uses the producer's project component to supply matching variants and artifacts. This works well for developing multiple modules in the same build, yet does not fully test what external users will receive after publishing.

A publication can suffer issues that project dependencies do not reveal:

- The published JAR is missing required classes or resources.
- The POM does not declare transitive dependencies accurately.
- Gradle Module Metadata describes incorrect variants or dependencies.
- Group, artifact, or version coordinates differ from documentation.
- Artifact classifiers or packaging are wrong.
- The public API uses types from a dependency that was not published with the right scope.
- Plugin markers or plugin implementations are not published completely.
- Module descriptors are absent from the JAR or declare the wrong module name.
- Consumers need an undocumented repository or credential setup.
- The publication works only on the producer's machine because the consumer accidentally used a project path or stale artifact in the local repository.

An independent consumer removes those shortcuts. It consumes only published artifacts and configured repositories, just like a real user.

~~~text
Producer project
      |
      v
Build and test
      |
      v
Create publication
      |
      v
Publish to staging repository
      |
      v
Published files + metadata
      |
      v
Independent consumer project
      |
      +--> Resolve coordinates
      |
      +--> Compile against public API
      |
      +--> Run tests/application
      |
      +--> Inspect runtime/transitive dependencies
      |
      v
Release decision
~~~

This testing does not replace the producer's unit or integration tests. It adds another perspective: whether the artifact actually provided by the repository works as an independent dependency.

## 2. Distinguishing Project Dependencies from Published Dependencies

These two declarations have different meanings:

~~~groovy
// Same Gradle build
dependencies {
    implementation project(':orders-client')
}
~~~

~~~groovy
// An independent build consuming a published artifact
dependencies {
    implementation 'com.example.orders:orders-client:1.4.0-rc.1'
}
~~~

In the first form, Gradle knows the producer project and can pull components from the project model. In the second form, Gradle must resolve the module by coordinates from a repository.

| Aspect | Project dependency | Published dependency |
|---|---|---|
| Component source | Project in the same build | Repository |
| Identifier | Project path, e.g., `:orders-client` | Group, artifact, version |
| Metadata | Project components/variants | Gradle Module Metadata, POM, or repository metadata |
| Files used | Project component outputs | Published artifacts |
| Tests publication | Not completely | Yes |
| Depends on multi-project layout | Yes | No |
| Mirrors library user experience | Partially | Yes |

An independent consumer must not contain a project dependency on the producer, must not include the producer via composite build, and must not read JARs from the producer's build directory. Doing any of those means the test no longer proves the publication can be consumed via a repository.

## 3. Components to Verify in a Publication

A publication is not merely a JAR file. It is a set of artifacts and metadata attached to module coordinates.

For a Java library using the Maven Publish plugin, the repository typically has the structure:

~~~text
staging-repository/
  com/
    example/
      orders/
        orders-client/
          1.4.0-rc.1/
            orders-client-1.4.0-rc.1.jar
            orders-client-1.4.0-rc.1.pom
            orders-client-1.4.0-rc.1.module
            orders-client-1.4.0-rc.1-sources.jar
            orders-client-1.4.0-rc.1-javadoc.jar
~~~

The exact file set depends on the publication and configuration. For instance, sources JARs and Javadoc JARs appear only if the producer requested creating and publishing them.

| Component | Verification purpose |
|---|---|
| Main artifact | Does it contain the right binary and distributable contents? |
| POM | Do Maven consumers receive accurate coordinates, dependencies, and metadata? |
| Gradle Module Metadata | Do Gradle consumers receive accurate variants, attributes, and dependencies? |
| Sources JAR | Does published source code match the binary/API? |
| Javadoc JAR | Is the documentation artifact generated and published? |
| Checksums/signatures | Can files be verified for integrity and origin? |
| Plugin marker | For Gradle plugins, can the plugin ID be resolved via the plugin DSL? |

Not every publication type requires every file. Verify according to the product's contract and the consumers your organization supports.

## 4. Choosing a Staging Repository to Test Publications

Publish test builds to a dedicated, easily removable repository that does not affect released versions. A directory-backed Maven repository locally is a convenient option for testing before pushing to a remote repository.

Example workspace structure:

~~~text
workspace/
  orders-client/
    settings.gradle
    build.gradle
    src/
    build/
      staging-repository/
  consumer-smoke/
    settings.gradle
    build.gradle
    src/
~~~

The two projects are two separate Gradle builds. The consumer must not include the producer in its settings.

Placing the staging repository under the producer's `build` directory keeps test outputs managed alongside the build and removable via `clean`. In CI, if the consumer runs in another job or runner, upload the staging repository or publication bundle as a CI artifact so the consumer job can download it.

### Why Shouldn't You Default to `mavenLocal`?

You can publish using:

~~~shell
./gradlew publishToMavenLocal
~~~

and add:

~~~groovy
repositories {
    mavenLocal()
}
~~~

This is convenient for quick experiments, yet the Maven local repository is usually shared across many projects and builds on the same machine. It may contain old versions, publications from other branches, or manually installed files. A consumer could resolve successfully from a stale artifact and produce misleading results.

A dedicated staging repository offers advantages:

- Path and contents are controlled for that specific test run.
- No need to wipe the entire Maven local repository.
- Module resolution can be scoped strictly to staging.
- Easy to archive and pass to another CI job.
- Prevents collisions with artifacts published by other projects under the same coordinates.

If you still use `mavenLocal`, use a distinct test version, verify exact installed files, and ensure the consumer does not accidentally resolve from another repository.

## 5. Configuring the Producer to Publish to a Staging Repository

Suppose the producer is a Java library:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.orders'
version = '1.4.0-rc.1'

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            groupId = 'com.example.orders'
            artifactId = 'orders-client'
            version = project.version.toString()
        }
    }

    repositories {
        maven {
            name = 'staging'
            url = uri(layout.buildDirectory.dir('staging-repository'))
        }
    }
}
~~~

This example uses Groovy DSL. With Kotlin DSL, plugin, publication, and property syntax will differ.

Key parts:

- Java Library plugin provides the Java component with compile/runtime variants.
- Maven Publish plugin builds a publication from the component.
- Group, artifact, and version establish module coordinates.
- Sources/Javadoc JARs are requested so they can be included in the publication.
- The repository named `staging` points to a dedicated directory on the producer.

With publication named `mavenJava` and repository named `staging`, Gradle creates the corresponding publish task, typically named:

~~~shell
./gradlew publishMavenJavaPublicationToStagingRepository
~~~

You can view registered tasks with:

~~~shell
./gradlew tasks --all
~~~

Actual task names depend on publication and repository names. Do not guess task names if a project has multiple publications.

### Use Distinct Test Versions

Example version:

~~~text
1.4.0-rc.1
~~~

This version indicates a release candidate. Distinct versions can be used per test build if the workflow needs to distinguish multiple candidates. Avoid overwriting identical coordinates on an immutable release repository.

A local staging repository may allow overwriting files, yet that should not become the official release pattern. If artifact contents change, increment the candidate version or create a clean staging repository to keep results traceable.

### Coordinates Must Match

Published coordinates must match the dependency declared by the consumer:

~~~text
groupId:    com.example.orders
artifactId: orders-client
version:    1.4.0-rc.1
~~~

The consumer will use:

~~~groovy
dependencies {
    implementation 'com.example.orders:orders-client:1.4.0-rc.1'
}
~~~

If group/artifact/version in the publication differ even slightly, consumers will not locate the module at the expected coordinates. Inspect the POM and repository structure rather than looking solely at the project name or JAR filename.

## 6. Creating a Truly Independent Consumer Project

The consumer should be a separate Gradle build with its own settings and build script. Example:

~~~text
consumer-smoke/
  settings.gradle
  build.gradle
  src/
    main/
      java/
        com/example/consumer/
          Main.java
    test/
      java/
        com/example/consumer/
          OrdersClientSmokeTest.java
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'orders-client-consumer-smoke'
~~~

The consumer does not include the producer, does not use `project(':orders-client')`, and does not `includeBuild` the producer.

Consumer build script:

~~~groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = 'staging'
                url = uri('../orders-client/build/staging-repository')
            }
        }
        filter {
            includeModule('com.example.orders', 'orders-client')
        }
    }

    mavenCentral()
}

dependencies {
    implementation 'com.example.orders:orders-client:1.4.0-rc.1'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}

application {
    mainClass = 'com.example.consumer.Main'
}

test {
    useJUnitPlatform()
}
~~~

The repository path follows the workspace layout above. Adjust it according to the actual relative location of the two builds.

### Why Use `exclusiveContent`?

This configuration forces the `orders-client` module to be fetched strictly from the specified staging repository. Other dependencies can resolve from Maven Central.

This prevents the consumer from finding the same coordinates in another repository and accidentally testing the wrong artifact. If your project's Gradle version does not support this syntax, use repository content filters or a dedicated test repository with equivalent policy.

If the library has private transitive dependencies located in an internal repository, configure the appropriate repository for those modules as well. Do not restrict staging solely to the main module if required dependencies are also published into that same staging repository.

### Consumer Should Declare Only Public Dependencies

The consumer declares only the library's coordinates. It does not need to know:

- Where the source project lives.
- Which task built the JAR.
- The producer's build directory.
- Internal class names used for packaging.
- Which task produced the publication.

This is the exact perspective that must be verified before release.

## 7. Writing Smoke Tests Using the Public API

The consumer must import and exercise the public API like a real user.

Example consumer source:

~~~java
package com.example.consumer;

import com.example.orders.api.GreetingService;

public class Main {
    public static void main(String[] args) {
        GreetingService service = new GreetingService();
        System.out.println(service.greet("Gradle consumer"));
    }
}
~~~

Example JUnit test:

~~~java
package com.example.consumer;

import com.example.orders.api.GreetingService;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrdersClientSmokeTest {
    @Test
    void publishedLibraryCanBeUsed() {
        GreetingService service = new GreetingService();

        assertEquals(
            "Hello, Gradle consumer",
            service.greet("Gradle consumer")
        );
    }
}
~~~

Class and method names here are illustrative; replace them with the library's actual API.

This test proves several things:

- The consumer can resolve the publication coordinates.
- The compiler finds the public API in the artifact.
- The consumer compiles with the resolved classpath.
- The test runtime can load and use the classes.
- Basic API behavior works when using the published artifact.

Smoke tests should verify points representative of the public contract. There is no need to copy all of the producer's internal unit tests into the consumer.

### Running Compile, Test, and Application

From the consumer directory:

~~~shell
./gradlew clean test
./gradlew run
~~~

The first command compiles main/test sources and runs smoke tests. The second runs the sample application if the application plugin is configured.

If the consumer is purely a test project without a main class, omit the application plugin and use `test` or a small verification task.

## 8. Verifying Transitive Dependencies

A publication may have a valid JAR yet lack required dependencies. Problems often appear only when consumers invoke the API or run real code.

For instance, a library exposes a method returning a type from another dependency:

~~~java
package com.example.orders.api;

import com.example.money.Money;

public interface OrderPrice {
    Money total();
}
~~~

Consumers must be able to compile against the `Money` type when it appears in the public API. With the Java Library plugin, the producer normally needs to declare that dependency with the `api` configuration:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'com.example.money:money-model:2.0'
}
~~~

If the producer declares the dependency as `implementation` while the public API requires its types, consumers may hit compile errors or fail to receive the dependency on the compile API as expected.

### `api` and `implementation` Have Meaning in Publications

| Producer configuration | Meaning for consumer |
|---|---|
| `api` | Compile API dependency published to consumers per Java Library model |
| `implementation` | Implementation/runtime dependency; not exposed as a compile API dependency |
| `runtimeOnly` | Dependency needed only at runtime |
| `compileOnly` | Needed for producer compile, not propagated to runtime in the normal way |
| `annotationProcessor` | Dependency serving annotation processing |

POM and Gradle Module Metadata represent dependencies differently. Gradle consumers may receive additional variant information from Gradle Module Metadata; Maven consumers rely mainly on POM scopes. Therefore, verify the exact format your target users will consume.

### Inspecting the Consumer's Dependency Graph

Run:

~~~shell
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

If a public dependency is missing from `compileClasspath` or a runtime dependency is missing from `runtimeClasspath`, inspect producer configurations and publication metadata.

You can inspect details of a specific dependency:

~~~shell
./gradlew dependencyInsight --dependency money-model --configuration compileClasspath
~~~

This command shows where the dependency came from, which version was selected, and why.

### Do Not Check Only Resolution Success

A dependency graph resolving cleanly does not prove every required API works. Compile consumer sources using public types and run real tests. Only then are both metadata and binaries verified.

## 9. Inspecting POM and Gradle Module Metadata

Gradle publications can normally produce both a POM and Gradle Module Metadata.

**POM** is Maven XML metadata used by Maven and many other tools. It describes module coordinates, packaging, dependencies, and Maven scopes.

**Gradle Module Metadata** is Gradle-specific metadata describing variants, attributes, capabilities, and dependencies in a richer model than POM.

Example paths:

~~~text
com/example/orders/orders-client/1.4.0-rc.1/
  orders-client-1.4.0-rc.1.pom
  orders-client-1.4.0-rc.1.module
~~~

### Why Inspect Both?

Gradle consumers can select Gradle Module Metadata if it is published and served by the repository. Maven consumers do not use `.module` files the way Gradle does; they rely on the POM.

A publication may work for Gradle consumers yet fail for Maven consumers if the POM does not express dependencies/scopes properly or if custom metadata exists only in Gradle Module Metadata.

| Consumer | Commonly used metadata |
|---|---|
| Gradle | Gradle Module Metadata if present and selected; can use POM |
| Maven | POM |
| Other tools supporting Maven repositories | Usually rely on POM and artifacts |
| Consumers needing Gradle-specific variants | Gradle Module Metadata may be essential |

### Inspecting POM Contents

Open the POM file in the staging repository and check:

- `groupId`.
- `artifactId`.
- `version`.
- `packaging`.
- `dependencies`.
- `dependency` scopes.
- `exclusions` if present.
- `dependencyManagement` or related BOMs.
- license, developers, and SCM information if required by the publication.

Do not check only that the POM exists. Cross-check dependencies and scopes against the API/runtime contract.

### Inspecting Gradle Module Metadata

The `.module` file may hold multiple variants. Check:

- API/compile variant.
- Runtime variant.
- Attributes such as Usage, Category, LibraryElements, and target JVM.
- Dependencies and dependency constraints.
- Artifact files and checksum metadata.
- Capabilities if used by the publication.

If a consumer encounters a "no matching variant" error, compare attributes requested by the consumer against variants published by the producer. Do not work around it by adding JAR files directly, as that bypasses the metadata contract being verified.

## 10. Testing with a Maven Consumer When Maven Must Be Supported

If the library publishes for both Gradle and Maven users, an independent Gradle consumer alone is not enough to verify POM behavior.

You can create a small Maven project:

~~~text
maven-consumer/
  pom.xml
  src/main/java/
    com/example/consumer/Main.java
~~~

Illustrative `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.consumer</groupId>
    <artifactId>orders-client-smoke</artifactId>
    <version>1.0.0</version>

    <repositories>
        <repository>
            <id>staging</id>
            <url>file:///path/to/staging-repository</url>
        </repository>
    </repositories>

    <dependencies>
        <dependency>
            <groupId>com.example.orders</groupId>
            <artifactId>orders-client</artifactId>
            <version>1.4.0-rc.1</version>
        </dependency>
    </dependencies>
</project>
~~~

The file repository path must be replaced with a valid path on the machine or CI runner. For remote repositories, use the URL and credentials per policy.

Run:

~~~shell
mvn clean test
~~~

The Maven consumer verifies the POM and dependency scopes the way Maven actually resolves them. If Maven is a supported consumer, this is valuable verification.

### When a Maven Consumer Is Not Needed

If the product commits to supporting only Gradle, an independent Gradle consumer may serve as the primary gate. However, the POM may still be used by other tools or repositories. Clearly state which consumer ecosystems are supported and verify corresponding metadata.

## 11. Inspecting Contents of the Published JAR

A JAR may exist yet lack classes or resources required by the API.

Use JDK tooling:

~~~shell
jar --list --file orders-client-1.4.0-rc.1.jar
~~~

Or:

~~~shell
jar tf orders-client-1.4.0-rc.1.jar
~~~

Check:

- Are public API classes inside the JAR?
- Are package paths correct?
- Are required resources packaged?
- Are service descriptor files included?
- Is the module descriptor inside the JAR if the product uses JPMS?
- Are there any internal files or secrets that should not be released?
- Does the class file target match supported JDKs?

### Inspecting the Module Descriptor If Using JPMS

If the library is an explicit named module:

~~~shell
jar --describe-module --file orders-client-1.4.0-rc.1.jar
~~~

Output should match the expected module name and directives. A named-module consumer can declare:

~~~java
module com.example.consumer {
    requires com.example.orders.client;
}
~~~

The module name in the example must be replaced with the actual module name declared in `module-info.java` or derived via automatic module rules.

A consumer running on the classpath does not check all JPMS readability/exports rules. If the library commits to supporting named modules, maintain a separate modular consumer to compile and run on the module path.

### Inspecting Classifiers and Attached Files

If the publication includes a sources JAR, Javadoc JAR, or other classifier artifacts, verify they were generated and uploaded properly. Some repositories might receive the main JAR while missing secondary artifacts due to publication settings.

Do not assume that resolving the main JAR means all classifiers were published.

## 12. Verifying Variants and Target JVM

A library may publish metadata for a target JVM. Consumers requesting a different target may accept or reject variants depending on attributes and compatibility rules.

Example producer using a Java toolchain:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

If the library is compiled for Java 17, consumers need a matching or higher runtime per bytecode compatibility. A consumer running JDK 11 cannot execute Java 17 class files.

Check:

- JDK used to run Gradle.
- Toolchain used to compile the library.
- Target bytecode/compiler release.
- Target JVM attribute in the publication.
- Consumer JDK and target runtime.
- Whether transitive dependencies require a higher Java version.

Do not look solely at `java -version` on the producer machine. A toolchain can pick a different JDK from the JVM running Gradle.

### Version Matrix Testing

If the library supports multiple Java or Gradle versions, test the consumer across representative environments:

| Consumer environment | Goal |
|---|---|
| Lowest supported JDK | Confirm bytecode and API compatibility |
| Current CI JDK | Verify primary build |
| Minimum supported Gradle version | Verify metadata/plugin compatibility |
| Newer Gradle version | Detect resolution changes or deprecations |
| Supported Maven version | Verify POM interoperability if needed |

There is no need to run every combination if the matrix is huge. Choose combinations based on the product's support commitments.

## 13. Verifying Dependency Locking and Reproducibility

An independent consumer should declare an explicit version for the artifact under test. Transitive dependencies can be managed via version catalogs, constraints, or dependency locking per policy.

Dependency locking helps consumers reproduce resolution outcomes across builds when repositories gain new versions or metadata changes.

Example enabling locking for configurations:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

After resolving dependencies, Gradle can write lock state using the task or options matching the Gradle version/project.

In pre-release smoke testing, it is important to record the actual dependency graph and selected versions. If dynamic versions are used in the library's dependencies, carefully evaluate their impact on reproducibility.

### Checking Dependency Constraints and Platforms

If the library publishes constraints or uses a platform/BOM, the consumer should verify constraints propagate properly. For example:

- Were appropriate dependency versions chosen?
- Did the platform/BOM resolve?
- Did strict version constraints cause unexpected conflicts?
- Did excluded dependencies cause missing classes/runtime components?
- Are optional dependencies documented properly?

Gradle Module Metadata can carry richer information than POM. If Maven users also need to use platforms or constraints, verify how they are represented in the POM.

## 14. Testing a Gradle Plugin with a Separate Consumer Build

If the released product is a Gradle plugin, the independent consumer should apply the plugin using the plugin DSL just as users will.

Example producer:

~~~groovy
plugins {
    id 'java-gradle-plugin'
    id 'maven-publish'
}

group = 'com.example.build'
version = '1.2.0-rc.1'

gradlePlugin {
    plugins {
        qualityPlugin {
            id = 'com.example.quality'
            implementationClass = 'com.example.quality.QualityPlugin'
        }
    }
}
~~~

A plugin project can produce a plugin marker artifact and an implementation artifact. The publication must include the components required for the plugin DSL to resolve by plugin ID/version.

Consumer settings:

~~~groovy
pluginManagement {
    repositories {
        maven {
            url = uri('../quality-plugin/build/staging-repository')
        }
        gradlePluginPortal()
    }
}
~~~

Consumer build:

~~~groovy
plugins {
    id 'com.example.quality' version '1.2.0-rc.1'
}
~~~

The consumer should have a minimal build script applying the plugin and invoking tasks or configurations exposed by the plugin.

### What to Verify

- Does the plugin ID resolve through the plugin DSL?
- Is the plugin marker artifact published?
- Does the marker point to the right implementation module/version?
- Does the plugin implementation resolve?
- Is the plugin compatible with the minimum supported Gradle/JDK?
- Do plugin tasks/configurations work in an independent build?
- Does the plugin avoid relying on files or project paths from the development repository?

Merely adding the implementation JAR to the `buildscript` classpath does not test the full plugin DSL experience. Test the exact usage pattern documented for users.

## 15. Avoiding Consumers Accidentally Using Stale Artifacts

One of the most dangerous mistakes is a smoke test passing because it resolved an old artifact.

Common sources of confusion:

- Maven local repository has an old version.
- Repository cache retains metadata/artifacts from a previous run.
- Consumer still uses a project dependency or composite build.
- Repository order allows fetching the same coordinates from another source.
- Snapshots/changing modules have cached metadata.
- Consumer build is not run from an independent directory as intended.

### Ways to Reduce Risk

1. Use a distinct candidate version for the publication under test.
2. Use a fresh staging repository or clean only the test staging repository.
3. Use `exclusiveContent` to restrict the module coordinates to the staging repository.
4. Confirm the consumer build does not include the producer.
5. Inspect resolved dependency reports and artifact paths.
6. Use `--refresh-dependencies` when re-verifying metadata; do not use it as a substitute for choosing the right repository.
7. Do not rely on files already present in the consumer workspace.

You can inspect the dependency:

~~~shell
./gradlew dependencyInsight --dependency orders-client --configuration runtimeClasspath
~~~

To check exact resolved files, use Gradle dependency reports or a diagnostic task in the consumer that prints artifact file paths. In a release workflow, retain resolution logs to know exact sources and versions.

## 16. Repository Order, Content Filters, and Exclusive Content

Gradle repositories are configured with ordering and content rules. If identical coordinates exist across multiple repositories, resolution behavior may depend on selected repository metadata and caches.

For publication verification, ensure the module under test can come only from the staging repository.

Example:

~~~groovy
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = 'staging'
                url = uri('../orders-client/build/staging-repository')
            }
        }
        filter {
            includeModule('com.example.orders', 'orders-client')
        }
    }

    mavenCentral()
}
~~~

This keeps the main module in the staging repository while allowing other dependencies to come from Maven Central.

If a publication has multiple modules built together in staging, add each module to the filter or use an appropriate repository scope. Do not restrict the repository so tightly that internal transitive dependencies fail to resolve.

### Verify Repositories Are Configured in the Right Scope

- Consumer dependencies: consumer build `repositories` or `dependencyResolutionManagement`.
- Plugin DSL: `pluginManagement.repositories` in settings.
- Legacy buildscript dependencies: `buildscript.repositories`.
- Publishing repository: producer's `publishing.repositories`.

A repository used for publishing does not automatically become a repository used to resolve dependencies. Producer and consumer are two independent configurations.

## 17. Verifying via an Independent CI Job

An independent consumer can be added to the pipeline as a job following producer publishing to staging.

~~~text
Build producer
     |
     v
Publish to staging
     |
     v
Upload staging repository/artifact bundle
     |
     v
Independent consumer job
     |
     +--> Download staging bundle
     |
     +--> Configure staging repository
     |
     +--> Resolve published coordinates
     |
     +--> Compile and test
     |
     v
Release gate
~~~

If producer and consumer run on the same runner in the same job, the consumer can read the repository files via a local path. If they run on two separate runners, the producer's filesystem does not automatically appear on the consumer. Transfer the staging repository or publication bundle via CI artifact storage, a shared repository, or a remote staging repository.

### Consumer Job Should Not Check Out Producer Source to Substitute Dependencies

The consumer job can check out source for the consumer smoke project. It does not need to check out producer source to compile the library from source. If the pipeline checks out the producer and adds it to a composite build, it tests source integration rather than the published artifact.

A consumer job may use its own commit or independently managed source fixtures. What matters is that the library dependency resolves by published coordinates.

### Preserve Build Information Across Jobs

Store publication metadata alongside artifacts:

- Group/artifact/version.
- Producer commit SHA.
- Pipeline run ID.
- Repository/staging identifier.
- Checksums.
- Gradle/JDK versions.
- Publication variants or classifiers if applicable.

The consumer job can use this metadata to confirm the exact candidate package is being tested.

## 18. Verifying the Package Matches the Built Binary

When publishing, confirm the artifact in the repository is the output of the exact candidate build.

You can compare checksums of the JAR in the producer output directory with the published JAR:

~~~shell
sha256sum orders-client-1.4.0-rc.1.jar
~~~

On PowerShell:

~~~powershell
Get-FileHash .\orders-client-1.4.0-rc.1.jar -Algorithm SHA256
~~~

If the publication repository holds signed or transformed artifacts, file checksums may differ as expected by the workflow. In that case, identify which artifact is authoritative and verify corresponding signatures/metadata.

Checksums help detect files altered during copy/upload/download. They do not prove who created the artifact if the checksum source is untrusted.

### Verifying Signatures

If the publication requires signing, the consumer or release verification step must verify signatures against published public keys/trust policies.

Do not check merely for the presence of an `.asc` file. Verify:

- The signature matches the exact artifact and metadata.
- The key fingerprint is correct.
- The key remains trusted per policy.
- Files were not modified after signing.
- Signature metadata was uploaded alongside the publication.

How signing and verification work depends on the repository and release process.

## 19. Checking Sources, Javadoc, and User Documentation

A released library commonly provides additional source/Javadoc artifacts for IDEs and users looking up APIs.

With the Java plugin:

~~~groovy
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

When the publication is built from the Java component, secondary artifacts can be attached to the publication per plugin configuration.

Check:

- Does the sources JAR contain classes corresponding to the binary?
- Did the Javadoc JAR generate successfully?
- Is the public API adequately documented?
- Do deprecated classes/methods carry appropriate notes?
- Do README examples use the exact coordinates and API of the candidate version?
- Does documentation avoid referencing internal project paths or tasks that consumers do not have?

Sources/Javadoc do not replace smoke tests. They are supplementary artifacts helping users understand and integrate the package.

## 20. Checking Backward Compatibility Before Release

A fresh consumer compiling against the candidate version does not by itself prove the library is backward-compatible with previous versions.

If the library commits to semantic versioning, check:

- Have public classes/interfaces been removed or renamed?
- Have method signatures, visibility, or generic types changed?
- Have constructors or overloads changed?
- Have exception behaviors or nullability contracts changed?
- Have dependencies exposed in the public API changed?
- Have module names, exported packages, or service contracts changed?
- Does runtime behavior break existing consumers?

You can maintain a consumer fixture representing usage of the previous version, upgrade the dependency to the candidate, and run compile/test. This catches a class of breaking changes in source/binary contracts.

For critical libraries, use dedicated API compatibility tools and keep baselines. Consumer smoke tests are a practical verification layer, not a replacement for full API compatibility analysis.

## 21. Candidate Versions, Snapshots, and Immutable Releases

Prior to release, multiple version states often exist:

- Snapshot/development version.
- Release candidate.
- Final release.
- Hotfix or patch release.

Snapshot versions may typically change per repository convention. Release candidates should be clearly labeled so consumers know they are not final. Final releases normally require immutable coordinates: identical coordinates must not be overwritten with different contents.

Example:

~~~text
1.4.0-SNAPSHOT
1.4.0-rc.1
1.4.0-rc.2
1.4.0
~~~

Naming and ordering must follow project policy and the published version scheme.

### Do Not Modify Contents Under the Same Release Coordinates

If an artifact has already been published under version `1.4.0` and consumers have used it, swapping files at those coordinates can cause different machines to resolve different contents depending on caches and timing. This breaks reproducibility and hinders traceability.

If fixes are required, create a new version or follow repository procedures that permit modifying snapshots/candidates. Never overwrite a final release.

## 22. Common Errors in Consumer Verification

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Could not find module | Wrong coordinates or repository | Compare dependency against POM and staging path |
| Consumer resolves an old version | `mavenLocal`/cache/another repository | Use a new candidate version and restrict sources |
| Compilation cannot find public class | JAR missing class or package unpublished | Inspect JAR contents and publication component |
| Missing type from API dependency | Producer used `implementation` instead of `api` | Inspect API dependencies and metadata |
| Runtime `NoClassDefFoundError` | Missing runtime dependency or wrong scope | Check `runtimeClasspath` and POM/module metadata |
| Gradle consumer works, Maven consumer fails | POM fails to express expected dependencies | Check Maven scopes and POM |
| No matching variant | Incompatible attributes/target JVM | Inspect consumer attributes and published variants |
| Plugin DSL cannot find plugin | Wrong marker artifact or plugin repository | Inspect plugin marker publication and `pluginManagement` |
| JPMS module not found | Wrong module name or module path | Check `module-info` and JAR descriptor |
| Consumer runs only inside producer repo | Still using project dependency or included build | Separate builds and resolve coordinates from repository |
| Sources/Javadoc fail to download | Secondary artifacts not published | Check `withSourcesJar`/`withJavadocJar` and publication |
| Consumer test uses wrong binary | Stale or different-run artifact downloaded | Check run ID, commit, and checksums |
| Snapshot does not update | Metadata cache or snapshot policy | Check repository snapshot behavior and refresh policy |

## 23. Pre-Release Verification Workflow

A practical workflow can follow this sequence:

1. **Define the contract**: coordinates, public API, runtime requirements, supported Gradle/Maven/Java versions.
2. **Build producer**: build artifacts and run internal tests per pipeline.
3. **Publish candidate**: publish to a dedicated staging repository using a candidate version.
4. **Inspect publication files**: verify JAR, POM, Gradle Module Metadata, and required classifiers.
5. **Create independent consumer**: use a separate build, no project dependency, and no composite include of the producer.
6. **Restrict artifact source**: configure the consumer to resolve the candidate module strictly from staging.
7. **Compile public API**: write code using documented public classes/methods.
8. **Inspect dependency graph**: verify compile/runtime transitive dependencies and versions.
9. **Run tests/runtime**: verify basic behavior and representative use cases.
10. **Verify cross-ecosystem metadata**: run a Maven consumer or modular consumer if supported by the product.
11. **Verify identity/integrity**: confirm version, commit, run ID, checksums, and signatures if applicable.
12. **Record candidate results**: store logs, metadata, and verdicts for the release gate.

Not every library needs Maven, JPMS, and every JDK matrix entry. Select consumer fixtures matching actual support commitments, while always keeping at least one independent consumer for released artifacts.

## 24. Command Example from Producer to Consumer

Suppose the producer has configured a publication named `mavenJava` and a `staging` repository:

~~~shell
cd orders-client
./gradlew clean test publishMavenJavaPublicationToStagingRepository
~~~

After publishing succeeds, switch to the consumer:

~~~shell
cd ../consumer-smoke
./gradlew --refresh-dependencies clean test
./gradlew run
~~~

The consumer commands resolve dependencies by coordinates from the staging repository configured in the build script.

You can inspect the dependency graph:

~~~shell
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
~~~

And inspect a specific module:

~~~shell
./gradlew dependencyInsight --dependency orders-client --configuration runtimeClasspath
~~~

The commands above are examples for Unix-style shells. On Windows PowerShell, invoke the corresponding Wrapper and use `Set-Location` or the appropriate directory-change command.

If the consumer job runs on a different runner, upload the staging repository or artifact bundle from the producer job and download it to the location configured in the consumer build. Do not assume local paths from the producer runner exist on the consumer runner.

## 25. Organizing Reusable Consumer Fixtures

For frequently released libraries, you can maintain one or more consumer fixtures in a separate repository or an independent verification directory.

Example:

~~~text
verification/
  gradle-consumer/
    settings.gradle
    build.gradle
    src/
  maven-consumer/
    pom.xml
    src/
  modular-consumer/
    settings.gradle
    build.gradle
    src/
~~~

Fixtures can represent:

- A Gradle consumer using the primary API.
- A Maven consumer if Maven is supported.
- A JPMS consumer if module support is part of the contract.
- A consumer running on the lowest supported JDK.
- A consumer applying the plugin via the plugin DSL if the product is a Gradle plugin.

### Fixtures Must Consume the Actual Publication

When running fixtures, the pipeline must publish the candidate first and pass the candidate's repository/coordinates into the consumer. Fixtures must not include the producer or compile producer source directly.

Version/repository can be parameterized via Gradle properties:

~~~groovy
def candidateVersion = providers.gradleProperty('candidateVersion')
    .getOrElse('1.4.0-rc.1')

dependencies {
    implementation "com.example.orders:orders-client:" + candidateVersion
}
~~~

If needed, the repository path can also be configured via a property so CI uses the downloaded file repository. Property values must be passed explicitly in pipeline runs and logs for traceability.

## 26. Release Gate: When Is a Candidate Ready?

Consumer verification provides evidence for the release decision. Criteria can include:

| Condition | Evidence |
|---|---|
| Producer build succeeds | Build logs/task results |
| Unit tests pass | Test reports |
| Publication is complete | File listing of staging repository |
| Consumer resolves artifact | Dependency resolution log |
| Public API compiles | Consumer compile/test results |
| Runtime dependencies are complete | Consumer runtime tests |
| Metadata is accurate | POM and `.module` inspection |
| Compatibility holds | JDK/Gradle/Maven consumer matrix |
| Binary matches candidate | Version, commit, run ID, checksums |
| Integrity/trust requirements met | Signature/provenance verification if applicable |

If consumer verification fails, classify the root cause: artifact bug, metadata error, repository issue, consumer environment issue, or fixture bug. Do not promote a candidate to release solely because producer unit tests passed.

Once all required criteria pass, promote the exact verified artifact to the release repository. If the workflow requires rebuilding to sign or generate final metadata, confirm whether the final binary remains identical to the tested binary and repeat appropriate verification steps.

## 27. Common Misconceptions

| Common misconception | Accurate understanding |
|---|---|
| Passing project dependency means publication is valid | Project dependencies use project components and do not fully verify repository metadata |
| Independent consumer only needs to import classes | Must resolve by coordinates, compile, check dependencies, and test runtime |
| Existing JAR means complete package | POM, `.module`, classifiers, and plugin markers may still be missing |
| Passing Gradle consumer means Maven consumer passes | Maven relies on POM; Gradle may use Gradle Module Metadata |
| `mavenLocal` is always a clean staging area | It is a shared repository and may contain stale artifacts |
| Producer build succeeding is sufficient | Users may hit publication/metadata errors after release |
| Cache hit proves the new artifact was published | Caches can restore task outputs; they do not confirm repository contents |
| Consumer fixture can include producer | Doing so bypasses the published dependency path |
| Successful resolution means API is compatible | Source using public API must be compiled and tested |
| Main JAR present means all classifiers are present | Sources/Javadoc/supplementary artifacts must be published separately |
| Same version can be safely overwritten | Release coordinates should be immutable to preserve reproducibility |
| Uploading staging repo in CI needs no metadata | Consumers need exact coordinates, versions, and repository layouts |
| Smoke tests replace full QA | They supplement publication verification, not unit/integration/API compatibility tests |

## 28. Principles for Pre-Release Verification

Test the package from the perspective of someone who will consume it. The producer is responsible for building and publishing artifacts; the independent consumer receives only coordinates and a repository, then resolves, compiles, and runs against the public API.

Use a dedicated staging repository and candidate version to prevent mixing up artifacts. Inspect the JAR together with POM/Gradle Module Metadata, transitive dependencies, variants, and runtime behavior. If the product supports Maven, JPMS, or Gradle plugin DSL, create matching consumers to verify those exact integration paths.

Once the candidate clears the release gate, preserve the verified artifact's identity and promote it per release policy. The goal is to confirm users can consume the actual published package, not merely that the developer's source project can build.
