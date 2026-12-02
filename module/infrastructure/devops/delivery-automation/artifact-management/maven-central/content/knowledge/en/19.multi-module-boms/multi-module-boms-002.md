# Keeping Coordinates and Dependency Relationships Correct Across Modules

A multi-module JVM library typically publishes multiple related artifacts: API, core, adapter, integration, and a BOM grouping compatible versions. If each module declares groupId, artifactId, version, and dependencies in its own way, users may download the wrong version, miss required modules, or encounter errors when Maven resolves the parent POM. A good multi-module structure must keep coordinates consistent, accurately express dependency relationships, and publish all POMs that consumers need.

In the **Multi-module and BOMs** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson explains how to organize a Maven reactor, distinguish between aggregator, parent POM, and BOM, manage versions across artifacts, publish them as a consistent set, and verify from an independent consumer project.

## 1. Model of a multi-module library

Suppose Acme develops the Retry Client library suite consisting of:

- **retry-api**: public interfaces and data types.
- **retry-core**: core implementation, depends on retry-api.
- **retry-http**: HTTP integration, depends on retry-core.
- **retry-bom**: BOM managing compatible versions of the artifacts.
- **acme-parent**: parent POM sharing build configuration and versions across modules.

A release coordinate set might be:

| Role | groupId | artifactId | version | packaging |
| --- | --- | --- | --- | --- |
| Parent POM | com.acme.platform | acme-parent | 1.6.0 | pom |
| API | com.acme.platform | retry-api | 1.6.0 | jar |
| Core | com.acme.platform | retry-core | 1.6.0 | jar |
| HTTP adapter | com.acme.platform | retry-http | 1.6.0 | jar |
| BOM | com.acme.platform | retry-bom | 1.6.0 | pom |

Relationship diagram:

~~~mermaid
flowchart TD
    P[acme-parent:1.6.0] --> A[retry-api:1.6.0]
    P --> C[retry-core:1.6.0]
    P --> H[retry-http:1.6.0]
    P --> B[retry-bom:1.6.0]
    C --> A
    H --> C
    H --> A
    B -. manages version .-> A
    B -. manages version .-> C
    B -. manages version .-> H
    U[Consumer application] --> B
    U --> H
~~~

The parent POM provides configuration and inherited values. The BOM provides dependency versions for consumers. The JAR modules contain executable code and actual dependencies. These three roles can be placed in the same Git repository, but they should not be treated as the same concept.

## 2. Distinguish aggregation, inheritance, and dependency

Maven supports multiple relationships between projects. It is necessary to understand each relationship accurately so as not to confuse build order with inheritance or runtime dependencies.

| Relationship | How declared | Effect | Automatically adds dependencies to consumer? |
| --- | --- | --- | --- |
| **Aggregation** | modules element in an aggregator POM | Groups multiple projects into one Maven reactor to build in a single Maven invocation. | No. |
| **Inheritance** | parent element in a child POM | Inherits properties, dependencyManagement, pluginManagement, and inherited POM configuration. | Does not automatically add all sibling modules. |
| **Project dependency** | dependencies element | Creates a dependency relationship between artifacts and participates in the dependency graph. | Yes, according to scope and transitive dependency rules. |
| **Dependency management** | dependencyManagement element | Manages version/scope/exclusions for a dependency when declared elsewhere. | No. |
| **BOM import** | Dependency with type pom and scope import in dependencyManagement | Imports dependency management entries from another BOM. | Does not automatically add the artifacts listed in the BOM. |

A POM can be both an aggregator and a parent. However, the two roles are independent:

- An aggregator lists modules by relative path in the modules section.
- A parent is referenced by child modules via parent coordinates.
- A POM used solely to aggregate the reactor does not necessarily have to be published to Maven Central.
- If a public child POM references a parent POM, external consumers must be able to resolve that parent from a repository or another valid parent source.

The Maven reactor collects projects, sorts the build order, and builds in dependency order. The reactor recognizes dependency relationships between modules, parent modules, and certain plugin/build extension relationships; merely declaring a dependency in dependencyManagement does not automatically create a build order relationship. Therefore, if module B truly needs module A to compile, declare the actual dependency between B and A.

## 3. Parent POM: where configuration and versions are shared

A parent POM typically has pom packaging. It helps multiple modules share:

- groupId and version.
- properties such as Java release, encoding, and plugin versions.
- dependencyManagement for internal and third-party dependencies.
- pluginManagement and shared plugin configuration.
- license, SCM, and developer information where appropriate.

Example parent POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>acme-parent</artifactId>
    <version>1.6.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>retry-api</module>
        <module>retry-core</module>
        <module>retry-http</module>
        <module>retry-bom</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-api</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-core</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-http</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

The example uses version 1.6.0 to align modules within the same release. When a child module inherits from the parent, it can use the inherited groupId/version and only needs to declare artifactId along with its actual dependencies.

Child POM retry-core:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-parent</artifactId>
        <version>1.6.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>retry-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-api</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

The retry-api dependency does not need to declare a version because the parent manages the version in dependencyManagement. It must still be in dependencies to create the actual compile/runtime relationship. If it is only in dependencyManagement without dependencies, retry-core will not automatically depend on retry-api.

### When must a Parent POM be published?

If the published POM of retry-core contains a parent section referencing acme-parent:1.6.0, an external Maven consumer must be able to download that parent POM. Placing the parent in the same Git repository or using relativePath only helps builds in a workspace with the matching directory layout; it does not provide the parent POM to users who downloaded the dependency from Maven Central.

Therefore, when a child POM inherits from a public parent, the parent POM must be published with the exact coordinates and version that the child references. If you do not want consumers to depend on an internal build parent, you can configure the publishing process to generate an appropriate standalone/flattened POM, but you must inspect the final distributed POM and preserve the required dependency metadata.

## 4. BOM: managing dependency versions for consumers

A BOM (Bill of Materials) is a POM with pom packaging, usually focused on dependencyManagement. It provides a recommended set of versions for artifacts belonging to the same platform or library.

Example BOM for Acme:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>retry-bom</artifactId>
    <version>1.6.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-api</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-core</artifactId>
                <version>1.6.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>retry-http</artifactId>
                <version>1.6.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

The BOM contains no JAR and does not automatically pull retry-api, retry-core, or retry-http onto the classpath. It only tells Maven which version to use when consumers declare those dependencies.

Consumer importing the BOM in dependencyManagement:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-bom</artifactId>
            <version>1.6.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>retry-http</artifactId>
    </dependency>
</dependencies>
~~~

The consumer only declares the BOM version once. Dependencies listed in the BOM can omit the version unless overridden by other dependencyManagement or declared with an explicit version.

### BOM import is not parent inheritance

When importing a BOM:

- Maven imports the dependencyManagement entries published by the BOM.
- Maven does not inherit properties, build plugins, pluginManagement, profiles, or repositories from the BOM as it does when using a parent.
- The BOM does not automatically add listed artifacts to dependencies.
- Consumers must still declare the dependencies their application actually uses.

A project can both use a parent POM to inherit build configuration and import one or more BOMs to manage dependency versions. These are two complementary mechanisms.

## 5. Relationship between module dependencies and BOM entries

Three layers of information must remain synchronized:

1. **Build graph:** which module needs which module to compile/test/package.
2. **Published POM:** which dependencies consumers must resolve when using the artifact.
3. **BOM:** which versions are recommended when consumers select modules from the library suite.

Example:

| Artifact | Build dependency | Dependency recorded in POM | BOM manages |
| --- | --- | --- | --- |
| retry-api | Does not depend on other Acme modules | May have no internal dependencies | Version 1.6.0 |
| retry-core | retry-api | retry-api:1.6.0 | Version 1.6.0 |
| retry-http | retry-core and retry-api | retry-core:1.6.0; other runtime dependencies | Version 1.6.0 |
| retry-bom | Does not need JAR modules to build the BOM | dependencyManagement entries | Manages retry-api/core/http |

Not every module has to depend directly on every other module. For example, retry-http might declare only retry-core; if retry-core publishes a compile dependency on retry-api, Maven can resolve retry-api transitively. However, the BOM can still list retry-api so any consumer needing to use the API directly also gets an aligned version.

### Dependency management does not replace a real dependency

Common incorrect example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-api</artifactId>
            <version>1.6.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The snippet above only manages the version. It does not make the current module depend on retry-api. If source code imports classes from retry-api, the module needs to declare the dependency in dependencies.

Similarly, a BOM only manages versions. Consumers must declare actual dependencies in dependencies or the corresponding Gradle configuration.

## 6. Keep GAV consistent across modules

GAV consists of groupId, artifactId, and version. In a multi-module library suite, clear rules should be established:

- **groupId:** use the same verified namespace for artifacts belonging to the same product, unless there is a clear organizational reason to split groups.
- **artifactId:** unique, describes the module's role, and stays stable across releases.
- **version:** follows the compatibility policy; modules designed to release together typically use the same version.
- **packaging:** JAR for modules containing code; POM for parent/BOM.
- **classifier:** used only for supplementary variants such as sources, javadoc, or specialized artifacts; do not use classifiers as a substitute for standalone modules.

Example coordinates:

~~~text
com.acme.platform:retry-api:1.6.0
com.acme.platform:retry-core:1.6.0
com.acme.platform:retry-http:1.6.0
com.acme.platform:retry-bom:1.6.0
~~~

Cases to avoid:

- A module using a different groupId due to an accidental declaration or missing parent.
- The retry-http POM referencing retry-core:1.5.0 while the release being published is 1.6.0.
- The BOM managing retry-core:1.6.0 while transitive dependencies or metadata pull an incompatible version.
- The parent POM being at version 1.6.0 while a child references 1.5.0.
- A module having its artifactId renamed while the BOM or consumer documentation still uses the old coordinates.
- A release POM still containing a SNAPSHOT dependency.

### Choosing a versioning strategy

**A single shared version for the entire suite** is suitable when modules share the same release cadence and need tight coordination. Updating one module may lead to re-releasing the BOM and related modules as a release train.

**Independent versions for each module** are suitable when modules have independent lifecycles. However, the BOM must specify the tested version combination, and release notes must clearly state which module versions are compatible with one another.

It is not mandatory for every artifact in an ecosystem to have the same version. What matters is that dependency relationships and the BOM accurately reflect the tested version set. If modules have separate versions, do not use a single version property for all internal dependencies; manage each version explicitly with properties or a BOM.

## 7. Organize the Maven reactor and build in the right order

A multi-module repository may have the structure:

~~~text
retry-client/
├── pom.xml
├── retry-api/
│   └── pom.xml
├── retry-core/
│   └── pom.xml
├── retry-http/
│   └── pom.xml
└── retry-bom/
    └── pom.xml
~~~

Root POM lists modules:

~~~xml
<modules>
    <module>retry-api</module>
    <module>retry-core</module>
    <module>retry-http</module>
    <module>retry-bom</module>
</modules>
~~~

When running from root:

~~~bash
mvn clean verify
~~~

The Maven reactor collects the modules and sorts them according to actual relationships. If retry-core depends on retry-api, the reactor builds retry-api before retry-core even if the order listed in modules differs.

Useful commands:

| Command | Effect |
| --- | --- |
| mvn -pl retry-core -am verify | Builds retry-core along with the modules it needs in the reactor. |
| mvn -pl retry-http -am verify | Builds retry-http and its related dependency modules. |
| mvn -pl retry-core -amd verify | Builds retry-core along with the modules that depend on it. |
| mvn -pl retry-api,retry-core -am verify | Selects multiple modules and builds the required dependencies. |
| mvn --resume-from retry-core verify | Resumes the reactor from the specified module after fixing an error. |

Do not rely on dependencyManagement to make the reactor deduce module order. Reactor sorting is based on actual project relationships, not mere version management entries.

## 8. Publish parent, BOM, and modules as a set

Central Publisher Portal accepts bundles following the Maven Repository Layout. A multi-module release can contain multiple components in the same bundle: parent POM, BOM POM, JARs of each module, sources/Javadoc, and the corresponding signature/checksum files.

Example file tree after staging:

~~~text
com/acme/platform/
├── acme-parent/1.6.0/
│   ├── acme-parent-1.6.0.pom
│   └── acme-parent-1.6.0.pom.asc
├── retry-api/1.6.0/
│   ├── retry-api-1.6.0.pom
│   ├── retry-api-1.6.0.pom.asc
│   ├── retry-api-1.6.0.jar
│   └── retry-api-1.6.0.jar.asc
├── retry-core/1.6.0/
│   ├── retry-core-1.6.0.pom
│   ├── retry-core-1.6.0.pom.asc
│   ├── retry-core-1.6.0.jar
│   └── retry-core-1.6.0.jar.asc
├── retry-http/1.6.0/
│   ├── retry-http-1.6.0.pom
│   ├── retry-http-1.6.0.pom.asc
│   ├── retry-http-1.6.0.jar
│   └── retry-http-1.6.0.jar.asc
└── retry-bom/1.6.0/
    ├── retry-bom-1.6.0.pom
    └── retry-bom-1.6.0.pom.asc
~~~

This is an abbreviated example; an actual bundle requires supplementary files, checksums, and metadata per current requirements. BOM and parent are POM artifacts and do not have runtime JARs.

### Configuring Central Publishing Maven Plugin

The plugin can be placed in the parent POM so modules inherit the publishing configuration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <autoPublish>false</autoPublish>
                <waitUntil>validated</waitUntil>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Maven settings contains the Portal user token under server ID central. When running from root:

~~~bash
mvn clean deploy
~~~

The plugin stages the reactor artifacts, creates the bundle, and uploads it to the Portal. The team then reviews the deployment and publishes according to policy. The plugin does not automatically generate all prerequisites: sources/Javadoc, GPG signatures, and POM metadata must still be prepared; checksums can be generated by the plugin according to configuration.

### Publishing only changed modules

If parent, retry-api, and retry-core were already published at version 1.6.0, and later only retry-http changes and releases version 1.6.1, you should not resubmit component version 1.6.0 as if it could be overwritten.

The Central Publishing Maven Plugin has an **ignorePublishedComponents** option to skip previously published components when creating a multi-module bundle. The **skipPublishing** option can exclude specific modules from the bundle. Inspect the output bundle to ensure new/changed modules are present and all required dependencies/parent/BOM already exist in the repository.

Do not use skipPublishing to omit a parent POM that a public child POM still references at a version that has never been published. If that parent version already exists on Central, it may not need to be resent; if it does not exist yet, you must publish it or adjust the child POM so it does not reference an unresolvable coordinate.

## 9. BOM versioning and release order

A BOM is an independent component with its own GAV. It must be published so consumers can import it. Having the BOM in the same repository or same reactor as the JARs does not make it appear on Maven Central automatically if the BOM module is excluded from the bundle.

A synchronized release workflow might be:

1. Finalize the versions of parent, modules, and BOM.
2. Verify that internal dependencies in POMs all point to the expected versions.
3. Generate the BOM with the tested versions.
4. Build all modules and test the dependency graph.
5. Produce POMs, JARs, sources/Javadoc, and signatures.
6. Stage the parent, BOM, and modules to be released.
7. Verify the bundle has all required coordinates and no duplicate already-published versions.
8. Upload, wait for validation, and publish.
9. Use an independent consumer to import the BOM and resolve the modules.
10. Record the release matrix and evidence.

If the BOM and JARs are submitted in the same bundle, the Portal processes the deployment as a unit. If published separately, ensure every coordinate managed by the BOM already exists or will be published before consumers use the BOM. Do not publish a BOM pointing to a module version that is not yet in the repository.

### When modules have independent versions

For example, BOM 2.0.0 manages:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-api</artifactId>
            <version>2.1.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-core</artifactId>
            <version>2.0.3</version>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-http</artifactId>
            <version>2.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The BOM has version 2.0.0, but not every module is required to share version 2.0.0. The release matrix needs to state clearly which versions were tested together. When an API module changes compatibly, the team can update the BOM without necessarily re-releasing every JAR, provided the referenced coordinates exist and are compatible.

## 10. Gradle multi-project and Java Platform BOM

In Gradle, a multi-project build is declared in settings.gradle.kts:

~~~kotlin
rootProject.name = "retry-client"

include(
    ":retry-api",
    ":retry-core",
    ":retry-http",
    ":retry-bom"
)
~~~

The root project can share group and version across subprojects:

~~~kotlin
allprojects {
    group = "com.acme.platform"
    version = "1.6.0"
}
~~~

Module retry-core declares a project dependency:

~~~kotlin
dependencies {
    api(project(":retry-api"))
}
~~~

Module retry-http can declare:

~~~kotlin
dependencies {
    implementation(project(":retry-core"))
}
~~~

The project dependency relationship both provides the classpath and helps Gradle determine which build tasks to run. The published coordinates of the projects are converted into Maven GAVs based on group, name, and version.

### Creating a BOM with the Java Platform Plugin

Gradle provides the **java-platform** plugin to create a platform containing only dependency constraints. A platform contains no source or binary JARs; it is used for version management and can be published as a Maven BOM.

Example build.gradle.kts in the retry-bom module:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.platform"
version = "1.6.0"

dependencies {
    constraints {
        api("com.acme.platform:retry-api:1.6.0")
        api("com.acme.platform:retry-core:1.6.0")
        api("com.acme.platform:retry-http:1.6.0")
        api("org.slf4j:slf4j-api:2.0.16")
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
            artifactId = "retry-bom"
        }
    }
}
~~~

The Java Platform Plugin creates dependency constraints; constraints only adjust the version if the corresponding dependency appears in the graph, without automatically adding all modules to the graph. When publishing the javaPlatform component with maven-publish, Gradle generates a BOM POM with the corresponding dependencyManagement.

Do not apply both java-platform and java/java-library in the same project. A platform project represents a set of constraints, whereas a Java/Java Library project produces a binary component.

Gradle consumer:

~~~kotlin
dependencies {
    implementation(platform("com.acme.platform:retry-bom:1.6.0"))
    implementation("com.acme.platform:retry-http")
}
~~~

You can use **enforcedPlatform** when you want to force the versions specified by the platform within an appropriate scope. However, enforced constraints can strongly affect consumer dependency resolution; use them only when compatibility policy requires it and transitive impacts are understood. Usually platform() is the softer choice.

### BOM and Gradle Version Catalog are different

A Version Catalog helps Gradle builds define aliases and versions in libs.versions.toml. It is a Gradle build configuration mechanism; it does not automatically create a public Maven BOM for other Maven projects.

A Java Platform component can be published as a BOM for both Maven and Gradle consumers to use. Gradle can also publish Gradle Module Metadata containing additional platform information. If the goal is to provide version alignment across multiple consumer projects, you need to publish a platform/BOM; do not just commit a Version Catalog to the repository.

## 11. Inspect the actual published POMs and BOM

Do not inspect only the source POMs. Inspect the POMs after Maven/Gradle generates the publication, after flattening, or after the plugin stages the bundle.

Items to verify:

| Item | Passing condition |
| --- | --- |
| Parent | Parent coordinates are correct; parent POM is published if consumers need to resolve it. |
| Module GAV | groupId, artifactId, and version match the release matrix. |
| Internal dependencies | POM references the correct module versions, with no SNAPSHOT or unintended old versions remaining. |
| Dependency management | BOM manages the correct GAV, type, and classifier as needed. |
| BOM packaging | BOM has pom packaging and dependencyManagement; do not expect the BOM to produce a JAR. |
| Actual dependencies | Module has dependencies for the libraries that source/runtime actually needs. |
| Plugin/build config | Do not expect BOM-importing consumers to receive pluginManagement or build config from a parent. |
| Namespace | All groupIds fall within verified namespaces that the account has permission for. |
| Bundle | Parent, BOM, and modules to be published are present in the bundle in the correct Maven Repository Layout. |
| Signature/checksum | Deployment files have signatures/checksums per Central requirements. |

Useful commands:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn -pl retry-http -am dependency:tree
mvn -pl retry-http -am verify
~~~

For the BOM, inspect the generated POM file inside the publication/bundle. Do not rely solely on the parent's effective POM; the published BOM is a separate artifact with its own coordinates and dependencyManagement contents.

## 12. Verify with an independent consumer

A multi-module suite may build successfully in the reactor because modules see each other in the workspace. That does not prove the published POMs are sufficient for external consumers to resolve.

Create a consumer project outside the library repository and import the BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>retry-bom</artifactId>
            <version>1.6.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>retry-http</artifactId>
    </dependency>
</dependencies>
~~~

Run with a dedicated local Maven repository:

~~~bash
mvn -B -ntp \
  -Dmaven.repo.local=.m2-acme-consumer \
  dependency:tree

mvn -B -ntp \
  -Dmaven.repo.local=.m2-acme-consumer \
  clean verify
~~~

The independent consumer must be able to download:

- BOM POM.
- Parent POM if the module POM inherits from that parent.
- JAR and POM of the declared module.
- Transitive dependencies and runtime dependencies.

If you want to verify a Gradle consumer, declare the platform:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation(platform("com.acme.platform:retry-bom:1.6.0"))
    implementation("com.acme.platform:retry-http")
}
~~~

Then inspect the dependency graph:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew clean test
~~~

If the consumer only runs when using the publisher's local Maven repository, the parent/BOM POM or module dependencies may not have been published properly. A clean consumer is an essential test to catch internal references or missing artifacts.

## 13. Common mistakes when publishing multi-module projects and BOMs

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Child POM cannot resolve parent | Parent POM is unpublished or version in parent reference is wrong. | Publish the right parent GAV or intentionally produce a standalone published POM. |
| BOM import succeeds but dependencies do not appear | BOM only manages versions, does not add artifacts to dependencies. | Consumer declares actual dependencies in dependencies. |
| Dependency is missing version despite importing BOM | GAV/type/classifier does not match the entry in dependencyManagement or BOM version is wrong. | Inspect the BOM POM and dependency identity. |
| Maven reactor builds in wrong order | Actual module dependency was not declared; only dependencyManagement exists. | Declare dependencies between the required modules. |
| A module pulls an old internal version | Module POM or BOM references a different version than the release matrix. | Inspect actual POMs, dependency tree, and BOM. |
| Central validation reports component already exists | Bundle resubmitted an already-published immutable version. | Use ignorePublishedComponents/skipPublishing intentionally and inspect the bundle. |
| BOM is missing on Central | BOM module was skipped or not staged. | Check reactor/module selection and bundle ZIP. |
| Maven consumer works but Gradle gets wrong version | Platform constraints/Gradle metadata or enforcedPlatform is misunderstood. | Inspect BOM POM, Gradle Module Metadata, and dependency insight. |
| Version Catalog works internally but Maven consumers have no BOM | Version Catalog is not a published BOM artifact. | Create and publish a Maven BOM or Gradle Java Platform. |
| Parent POM is omitted from bundle | Parent was already published earlier or accidentally skipped. | Confirm the parent GAV can be downloaded from a public repository. |
| Release POM contains SNAPSHOT | Module/BOM dependency has not been switched to a release version. | Check dependencyManagement and dependency tree before release. |
| BOM points to a non-existent module | BOM was published before the module or version is wrong. | Publish modules before/in the same bundle and consumer-test after release. |

## 14. Practice exercise: releasing the Acme 1.6.0 library suite

The Acme team has the modules:

~~~text
retry-api
retry-core
retry-http
retry-bom
~~~

The modules use groupId com.acme.platform. retry-core depends on retry-api; retry-http depends on retry-core. The BOM needs to manage versions for all three modules. Parent POM acme-parent:1.6.0 provides compiler config and dependencyManagement for tests.

During the release, the team encountered these issues:

- The retry-core POM references parent acme-parent:1.6.0, but the parent is not yet on Maven Central.
- retry-bom declared retry-api/core/http in dependencyManagement.
- Consumers import the BOM but forget to declare retry-http in dependencies.
- CI used -pl retry-http without -am, so the local build lacked dependent modules.
- The release bundle contained retry-api:1.6.0 which was previously published, and the Portal reported that the component already exists.

**Questions:**

1. Why does the parent POM need to be published?
2. Why does importing the BOM not automatically add retry-http to the classpath?
3. Which command builds retry-http together with its dependent modules in the reactor?
4. What should be done with the already-published retry-api?
5. What needs to be verified in a consumer project after release?

**Solution guide:**

1. The retry-core POM references the parent by coordinates. Consumers outside the workspace must be able to download the parent POM from a repository; relativePath does not supply the parent to external users.
2. dependencyManagement only manages versions/scopes/exclusions. Consumers must declare retry-http in dependencies.
3. Use mvn -pl retry-http -am verify to build the selected module and the reactor modules it needs.
4. Do not overwrite retry-api:1.6.0. If the component already exists and its contents are correct, exclude it from the new bundle using an appropriate mechanism such as ignorePublishedComponents; verify that retry-core/retry-http/BOM still reference the correct existing coordinates.
5. Import retry-bom:1.6.0, declare retry-http without a version, use a clean local repository, verify that parent/BOM/JARs/transitive dependencies download, and run compile/runtime tests.

## 15. Multi-module/BOM acceptance checklist

| Item | Passing condition |
| --- | --- |
| Module graph | Project dependency relationships are declared properly; reactor builds in the right order. |
| Aggregator | The modules list matches the projects being built/released. |
| Parent | Parent GAV and version are right; parent POM is resolvable if child POMs reference it. |
| BOM | Pom packaging, complete dependencyManagement, and BOM coordinates are clearly defined. |
| GAV | GroupId is within namespace; artifactId is stable; version follows the release matrix. |
| Module dependencies | POM declares real dependencies, not only dependencyManagement. |
| BOM entries | Each entry points to a module/version that already exists or is published in the same deployment. |
| Release bundle | Contains parent/BOM/modules to be released; does not resubmit already-existing immutable components. |
| Metadata and signatures | POM, Sources/Javadoc, signatures, and checksums meet Central requirements. |
| Maven consumer | Imports BOM, resolves parent, modules, and dependency tree in a clean repository. |
| Gradle consumer | Imports platform, resolves runtimeClasspath, and runs tests. |
| Release record | Saves each module's GAV, BOM version, deployment ID, checksums, and consumer test results. |

A multi-module suite is properly released when each coordinate has a clear role, the parent POM is resolvable, actual dependencies are declared in modules, and the BOM accurately manages versions of the artifacts consumers choose to use. The Maven reactor helps build according to internal relationships; the Central Publisher Portal distributes each component by GAV; an independent consumer confirms those relationships still work after leaving the publisher's workspace.

## Official documentation

- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — aggregator, reactor, build order, and module selection commands.
- [Apache Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — dependencyManagement, transitive dependencies, and BOM imports.
- [Apache Maven – POM Reference](https://maven.apache.org/pom.html) — parent, packaging, modules, and dependency management.
- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — multi-module publishing, ignorePublishedComponents, skipPublishing, and Portal bundles.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — GAV, POM metadata, signatures, and checksums required for Central.
- [Gradle – The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html) — creating and publishing Maven BOMs with dependency constraints.
- [Gradle – Platforms](https://docs.gradle.org/current/userguide/platforms.html) — creating, consuming platforms, and managing dependency versions.
- [Gradle – Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — MavenPublication, POM, and publishing artifacts.
