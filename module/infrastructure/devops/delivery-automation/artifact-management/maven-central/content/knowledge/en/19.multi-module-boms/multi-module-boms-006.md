# Choosing Shared or Independent Versioning and Documenting the Consequences

A multi-module JVM library needs a clear versioning rule. For example, the **com.acme.libs** ecosystem consists of **acme-core**, **acme-client**, **acme-adapter**, and a BOM managing those modules. The team can release all modules at the same version **4.2.0**, or release each module on its own cadence such as **acme-core:2.4.1**, **acme-client:1.8.0**, **acme-adapter:3.1.2**. Both approaches are valid, yet their impacts on dependencies, compatibility testing, releasing, support, and how users upgrade are very different.

In the **Multi-module and BOMs** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson helps choose between shared versioning and independent versioning while explaining the consequences of that choice. The content covers Maven multi-module, parent POM, BOM, Maven reactor, Gradle multi-project, **java-platform**, version catalog, and the publishing workflow to Maven Central. The focus is distinguishing **a module's version** from **the version of the managed dependency suite**, because a BOM can have its own version and manage multiple modules bearing different versions.

## 1. First, distinguish three types of versions

In a multi-module system, the word "version" can refer to three things:

| Version type | Example | Meaning |
| --- | --- | --- |
| Module/artifact version | **com.acme.libs:acme-core:2.4.1** | Version of the binary and API published by that module |
| BOM/platform version | **com.acme.libs:acme-bom:2026.11.0** | Version of the rule set selecting compatible modules/dependencies |
| Third-party dependency version | **org.slf4j:slf4j-api:2.0.16** | Version of the external library used by the modules |

These three may match, but there is no requirement that they match. For example, a BOM version **2026.11.0** can manage **acme-core:2.4.1**, **acme-client:1.8.0**, **acme-adapter:3.1.2**, and **slf4j-api:2.0.16**.

A BOM does not change the version of modules when imported. It supplies version rules for dependencies that consumers declare. Similarly, a parent POM has its own version for the parent artifact; a module inheriting configuration from a parent does not force the module to publish at the same version if the child declares its own version.

## 2. Three common strategies

### 2.1. Using a single shared version for the entire release train

Example:

~~~text
com.acme.libs:acme-parent:4.2.0
com.acme.libs:acme-core:4.2.0
com.acme.libs:acme-client:4.2.0
com.acme.libs:acme-adapter:4.2.0
com.acme.libs:acme-bom:4.2.0
~~~

Every module is tested and released as a suite. When one module has changes to release, the team creates a new release train and bumps the versions of the modules according to agreed rules.

This approach fits when:

- Modules depend tightly on one another and are usually upgraded together.
- APIs between modules change in sync.
- The team wants a single tag, a single consolidated release note, and a single release window.
- Users mainly consume the whole library suite or use a BOM to pick a compatible set.
- The cost of releasing all modules together is lower than the cost of managing multiple version branches.

Consequence: a small change in one module may cause the remaining modules to receive a new version even if their binaries did not change functionally. In return, users easily recognize a set of modules tested together by the team. The team must also ensure every required artifact in the release train is built, signed, published, and verified.

### 2.2. Using independent versions for each module

Example:

~~~text
com.acme.libs:acme-core:2.4.1
com.acme.libs:acme-client:1.8.0
com.acme.libs:acme-adapter:3.1.2
com.acme.libs:acme-bom:2026.11.0
~~~

Each module increments its version when that module itself has changes to release. One module can have a faster release cadence than another.

This approach fits when:

- Modules have relatively independent APIs and lifecycles.
- Some modules change frequently while others remain stable long term.
- Users only need a few modules and do not need to upgrade the entire library suite.
- Modules have different maintainers, compatibility levels, or release cadences.
- The team has the capability to manage the dependency graph, compatibility matrix, and per-module release automation.

Consequence: reduces the number of re-releases for unchanged modules, yet increases the number of versions to track. When **acme-core** changes its API, the team must determine which versions of **acme-client** and **acme-adapter** are compatible with the new core. The BOM must be updated to describe a tested version set. A release of **acme-core** does not automatically give **acme-client** a new version.

### 2.3. Using a hybrid strategy

Not every module in an ecosystem needs the same degree of coupling. A team might release **acme-core**, **acme-api**, and **acme-client** in a shared release train, while adapters for databases or cloud providers have independent versions.

Example:

| Module | Version | Policy |
| --- | --- | --- |
| **acme-core** | **4.2.0** | Same release train |
| **acme-api** | **4.2.0** | Same release train |
| **acme-client** | **4.2.0** | Same release train |
| **acme-postgres-adapter** | **2.7.1** | Released independently |
| **acme-cloud-adapter** | **1.9.3** | Released independently |
| **acme-bom** | **2026.11.0** | Records tested version set |

A hybrid strategy is useful when there is a stable core API and many optional integrations. However, you must clearly document which modules belong to which release train, which modules have separate versions, and which BOM guarantees the compatible set. Without those rules, a hybrid strategy easily turns into inconsistent versioning practices.

## 3. Comparing consequences before choosing

| Criterion | Shared version | Independent versions |
| --- | --- | --- |
| Understandability for consumers | Easy to recognize a release suite | Must look up each module's version or use a BOM |
| Release frequency | May re-release unchanged modules | Only releases modules with changes |
| Compatibility management | Simpler if modules are always tested together | Requires a compatibility matrix and combination testing |
| Inter-module dependencies | Usually use the same version | Must explicitly specify dependent module versions |
| Release notes | One summary for the release train | Separate notes, optionally plus BOM notes |
| Rollback/upgrade | Usually upgrade the whole suite | Can upgrade individual modules if compatible |
| CI/CD | Release pipeline per single version/tag | Pipeline per module or affected module set |
| BOM | Can carry the same release train version | Usually serves as a version map across modules |
| Main risk | Cascading version bumps, releasing many artifacts | Version drift, dependency mismatch, stale BOM |

Neither strategy is always better. Choose based on the level of coupling and compatibility commitment between modules. If modules are designed, tested, and supported as a unified product, shared versioning is usually easier to operate. If modules can be consumed and released independently, separate versions combined with a BOM provide more flexible upgrades.

## 4. Parent POM, aggregator POM, and BOM are not the same concept

All three POM types commonly use **packaging=pom**, yet their roles differ:

| POM type | What does it do? | How do consumers use it? |
| --- | --- | --- |
| Parent POM | Provides inherited configuration such as properties, **dependencyManagement**, **pluginManagement**, plugin config | Declared in the **parent** section |
| Aggregator POM | Declares **modules** so the Maven Reactor builds multiple projects in one run | Typically used in the root directory when building |
| BOM POM | Publishes managed versions in **dependencyManagement** | Imported into **dependencyManagement** with **type=pom**, **scope=import** |

A POM can be both a parent and an aggregator, or a parent can simultaneously provide dependency management. However, a BOM is designed for consumers to manage dependencies; it does not perform reactor builds on its own and does not provide full build configuration like a parent POM.

**Parent is an inheritance relationship; aggregator is a module-grouping relationship for building; BOM is a dependency version management contract.** Do not assume a POM performs all three just because it has **packaging=pom**.

Maven clearly distinguishes project inheritance and project aggregation in [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html). The Maven Reactor collects modules, sorts build order, and builds projects in the proper order; **dependencyManagement** and **pluginManagement** alone do not create reactor ordering relationships.

## 5. Maven: inheriting a shared version from a parent

With a shared version strategy, the parent POM can set **groupId** and **version**; child modules inherit them if not redeclared.

Example structure:

~~~text
acme-libraries/
├── pom.xml
├── acme-core/
│   └── pom.xml
├── acme-client/
│   └── pom.xml
└── acme-adapter/
    └── pom.xml
~~~

Parent/aggregator POM:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-parent</artifactId>
    <version>4.2.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>acme-core</module>
        <module>acme-client</module>
        <module>acme-adapter</module>
    </modules>
</project>
~~~

POM of **acme-core**:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-parent</artifactId>
        <version>4.2.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>acme-core</artifactId>
</project>
~~~

Because the child does not redeclare **groupId** and **version**, its effective coordinates are:

~~~text
com.acme.libs:acme-core:4.2.0
~~~

Other child modules can use the same parent and inherit version **4.2.0**. When the **acme-client** module depends on **acme-core**, the version can be written using the Maven placeholder **${project.version}** if the two modules share the same version:

~~~xml
<dependency>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-core</artifactId>
    <version>${project.version}</version>
</dependency>
~~~

This keeps the internal dependency version aligned with the current module version. Use this only when the shared version policy genuinely applies to both modules.

## 6. Maven: independent versions in the same reactor

Maven allows a child POM to declare its own version while still inheriting configuration from the parent. In that case, the parent's version and the module's version are two distinct values.

Parent/aggregator:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-build-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>acme-core</module>
        <module>acme-client</module>
    </modules>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.libs</groupId>
                <artifactId>acme-core</artifactId>
                <version>2.4.1</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

Child **acme-core**:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-build-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>acme-core</artifactId>
    <version>2.4.1</version>
</project>
~~~

Child **acme-client** can use its own version and declare the core dependency without repeating the version because the parent already manages it:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-build-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>acme-client</artifactId>
    <version>1.8.0</version>

    <dependencies>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-core</artifactId>
        </dependency>
    </dependencies>
</project>
~~~

Effective coordinates:

~~~text
com.acme.libs:acme-build-parent:1.0.0
com.acme.libs:acme-core:2.4.1
com.acme.libs:acme-client:1.8.0
~~~

Parent version **1.0.0** must still be declared in the child's parent relationship. If the parent POM is published and public child POMs continue referencing that parent, the parent must be resolvable by consumers in the repository; if the project uses the Flatten Maven Plugin to generate consumer POMs, verify whether the flattened POM still requires the parent.

With independent versions, do not mechanically use **${project.version}** for every internal dependency. If **acme-client:1.8.0** depends on **acme-core:2.4.1**, the version must reflect the tested core version. Versions can be managed via **dependencyManagement**, dedicated properties, or a BOM. When core moves to **2.5.0**, the team must evaluate whether client is compatible before updating the managed version.

## 7. Maven BOM: publishing a tested version set

A BOM is typically a POM with **packaging=pom** and a **dependencyManagement** section. A BOM does not contain the binaries of **acme-core** or **acme-client**; it only manages the versions of those artifacts.

Example BOM for an independent versioning strategy:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-bom</artifactId>
    <version>2026.11.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.libs</groupId>
                <artifactId>acme-core</artifactId>
                <version>2.4.1</version>
            </dependency>
            <dependency>
                <groupId>com.acme.libs</groupId>
                <artifactId>acme-client</artifactId>
                <version>1.8.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.libs</groupId>
                <artifactId>acme-adapter</artifactId>
                <version>3.1.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
~~~

Maven consumer importing the BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-bom</artifactId>
            <version>2026.11.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-core</artifactId>
    </dependency>
    <dependency>
        <groupId>com.acme.libs</groupId>
        <artifactId>acme-client</artifactId>
    </dependency>
</dependencies>
~~~

Consumers only need to declare dependencies; Maven gets versions from the imported BOM. However, **importing a BOM does not automatically add modules to the dependency graph**. Consumers must still declare **acme-core**, **acme-client**, or needed modules in **dependencies**. A BOM only manages versions for dependencies declared directly or pulled into the graph according to Maven rules.

The BOM version **2026.11.0** can be incremented when the compatible version set changes, even if some modules did not change. Once a BOM is published to Maven Central, do not overwrite contents under the same GAV; create a new BOM version. Official documentation: [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 8. BOM and a shared-version release train

If every module has the same version, the BOM can manage them using a shared version. Example:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-core</artifactId>
            <version>4.2.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-client</artifactId>
            <version>4.2.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.libs</groupId>
            <artifactId>acme-adapter</artifactId>
            <version>4.2.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The BOM can carry version **4.2.0** alongside the release train. Consumers import one BOM to obtain the version set for that release.

The benefit is simple mapping, yet the BOM still has standalone value: it officially records the artifacts tested together by the team and helps consumers avoid repeating versions. If the ecosystem has optional modules or adapters not released in every release train, the BOM can manage only those modules confirmed to be compatible.

## 9. Maven Reactor: building together does not mean versions must be shared

The Maven Reactor collects modules from the aggregator POM, sorts them by dependency relationships, and builds them in order. The reactor supports building modules with independent versions in a single run; a shared version is not a requirement for the aggregator to work.

Useful commands:

~~~bash
# Build all modules in the reactor
./mvnw -B -ntp verify

# Build client and the modules client depends on
./mvnw -B -ntp -pl :acme-client -am verify

# Build core along with modules that depend on it
./mvnw -B -ntp -pl :acme-core -am -amd verify
~~~

**-pl** selects projects; **-am** adds projects needed by the selected project; **-amd** adds projects that depend on the selected project. Reactor sorting relies on project dependency, parent, and plugin/build extension relationships per Maven rules. Merely declaring coordinates in **dependencyManagement** does not create a dependency or guarantee build order.

With independent versions, confirm that a module's dependency points to the right version of the other module in the reactor. If the dependency version does not match the current module artifact, the build may resolve an artifact from a repository instead of the module being built, resulting in testing the wrong binary.

## 10. Maven CI-friendly versions when using a shared version

Maven supports CI-friendly placeholders named **revision**, **sha1**, and **changelist** in the version field. Example parent POM:

~~~xml
<version>${revision}</version>

<properties>
    <revision>4.2.0-SNAPSHOT</revision>
</properties>
~~~

Children use the same parent version:

~~~xml
<parent>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-parent</artifactId>
    <version>${revision}</version>
</parent>
~~~

When declaring dependencies between modules sharing the same version, Maven instructs using **${project.version}**, not replacing it with **${revision}**:

~~~xml
<dependency>
    <groupId>com.acme.libs</groupId>
    <artifactId>acme-core</artifactId>
    <version>${project.version}</version>
</dependency>
~~~

With Maven 3, CI-friendly version configuration requires the Flatten Maven Plugin so installed or deployed POMs can be consumed by users. Apache documentation explicitly notes that without flattening, deployed POMs may not be consumable as intended. Maven 4 with model 4.1.0 has automatic version resolution and does not require the same Flatten usage for that case; check the Maven version and POM model in use.

Do not arbitrarily replace **revision** with custom property names in the version field. Maven CI-friendly versions only support the placeholder names specified in the documentation. Refer to [Maven — CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html).

## 11. Gradle multi-project: sharing a version across all subprojects

A Gradle multi-project build has a root project and subprojects declared in **settings.gradle.kts**. Project dependencies such as **implementation(project(":core"))** allow Gradle to build the depended-on module before the module using it.

For a shared release train, group/version can be set at the root and applied to subprojects:

~~~kotlin
// Root build.gradle.kts
group = "com.acme.libs"

val releaseVersion = providers.gradleProperty("releaseVersion")
    .orElse("4.2.0-SNAPSHOT")

subprojects {
    group = rootProject.group
    version = releaseVersion.get()
}
~~~

Specify the release value when running the build:

~~~bash
./gradlew -PreleaseVersion=4.2.0 clean build
~~~

When published, modules use the same group and version unless overridden. Practical management logic can be placed in a convention plugin to avoid repeating logic in large builds. The root project does not necessarily have to be published as an artifact; it can solely coordinate the build.

## 12. Gradle: independent versions and project dependencies

If modules have separate lifecycles, set the version on each subproject:

~~~kotlin
// Root build.gradle.kts
group = "com.acme.libs"

project(":core") {
    version = "2.4.1"
}

project(":client") {
    version = "1.8.0"
}

project(":adapter") {
    version = "3.1.2"
}
~~~

In **client/build.gradle.kts**:

~~~kotlin
dependencies {
    implementation(project(":core"))
}
~~~

Project dependencies point to projects in the same build; Gradle coordinates build order and uses the matching variant. When publishing a module, metadata will reflect the dependency coordinates/version according to the publication model. Inspect the generated POM and Gradle Module Metadata to confirm the versions consumers receive.

With independent versions, when **core** moves to **2.5.0**, the team needs to determine whether **client:1.8.0** is compatible. If dependency or API changes are needed, **client:1.8.1** or a new version can be released per the project's compatibility policy. Do not automatically increment the versions of all modules if they are not on the same release train.

## 13. Gradle Java Platform: creating a BOM from dependency constraints

Gradle has the **java-platform** plugin to create a platform containing dependency constraints. A platform contains no source code or binaries; it describes modules and versions that should be used together. This plugin must not be applied together with **java** or **java-library** in the same project, because a project is either a platform or produces binaries.

Example **platform** module:

~~~kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.libs"
version = "2026.11.0"

dependencies {
    constraints {
        api(project(":core"))
        api(project(":client"))
        api(project(":adapter"))
        api("org.slf4j:slf4j-api:2.0.16")
    }
}

publishing {
    publications {
        create<MavenPublication>("bom") {
            from(components["javaPlatform"])
            artifactId = "acme-bom"
        }
    }
}
~~~

Constraints such as **api(project(":core"))** take the coordinates/version from the referenced project and represent them in publication metadata. This is a convenient way for the BOM to keep up with independent subproject versions in the same build.

**maven-publish** together with the **javaPlatform** component generates a BOM POM with a **dependencyManagement** section. Gradle can also publish Gradle Module Metadata so Gradle consumers preserve platform information. Documentation: [Gradle — The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html).

### 13.1. Using a BOM in a Gradle consumer

~~~kotlin
dependencies {
    implementation(platform("com.acme.libs:acme-bom:2026.11.0"))

    implementation("com.acme.libs:core")
    implementation("com.acme.libs:client")
}
~~~

With a regular platform, constraints participate in version resolution and help modules coordinate. If **enforcedPlatform** is used, Gradle turns constraints into strict versions; those versions can propagate to consumers of the library. Therefore, **enforcedPlatform** is generally more suitable for applications needing to pin a dependency set, whereas public libraries should carefully weigh the impact on users' dependency graphs.

## 14. Version Catalog does not replace a BOM or platform

A Gradle version catalog in **gradle/libs.versions.toml** centralizes coordinates and versions so build scripts have type-safe accessors:

~~~toml
[versions]
junit = "5.11.0"
slf4j = "2.0.16"

[libraries]
junit-api = { module = "org.junit.jupiter:junit-jupiter-api", version.ref = "junit" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
~~~

A catalog is useful so subprojects use consistent dependency declarations. Yet a version catalog only standardizes declared versions; it does not create a platform module, does not publish a BOM, and does not force conflict resolution to pick the catalog version if the dependency graph has other platforms or constraints.

You can combine a catalog with a platform:

- The catalog helps build scripts declare dependencies uniformly.
- The platform/BOM manages version constraints in the dependency graph and shares rules with consumers.
- Dependency locking records resolution results in the build when reproducibility is needed.

Do not mistake **libs.versions.toml** for a BOM in Maven Central. A BOM is a POM artifact published with a GAV; a version catalog is a Gradle build configuration. Documentation: [Gradle — Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html).

## 15. Consequences for Maven Central publishing

Whether choosing shared or independent versions, each published module is a component with its own GAV. A BOM is also a POM component with its own GAV. A parent POM referenced by public child POMs also needs to be resolvable by consumers, unless the POM has been flattened in a way that appropriately removes the parent relationship.

With shared versioning:

1. Finalize a single release version and tag/commit for the entire release train.
2. Build/test all modules in the reactor or Gradle multi-project.
3. Generate POM, JAR, sources/Javadoc, signatures, and checksums for each module to be released.
4. Verify the parent POM and BOM have the right release version.
5. Create a deployment bundle containing the exact components.
6. Validate and publish; then test a consumer importing the BOM and resolving the modules.

With independent versioning:

1. Finalize the new version for each changed module.
2. Confirm internal dependencies point to tested versions.
3. Build changed modules together with required dependent modules.
4. Publish each new component and verify they are resolvable.
5. Update the BOM to point to the compatible version set; increment the BOM version.
6. Publish the BOM after the modules referenced by the BOM are ready.
7. Produce release notes/compatibility matrix describing the tested version set.

**Do not publish the BOM before the artifacts referenced by the BOM can be resolved by consumers.** If the BOM appears while **acme-core:2.4.1** is not yet on Central, users importing the BOM and declaring core will hit a dependency resolution failure. When releasing multiple modules in a single deployment bundle, verify all components and Portal validation according to the configured workflow.

Maven Central does not allow arbitrary overwriting of contents under the same published coordinates. A bad version must be handled under the immutable release policy; typically publish a new fix version and update the BOM, rather than replacing the contents of the old GAV.

## 16. Managing compatibility and version changes

Independent versioning is only useful when the team knows which modules are compatible with which. A simple compatibility matrix might record:

| BOM version | **acme-core** | **acme-client** | **acme-adapter** | Test result |
| --- | --- | --- | --- | --- |
| **2026.10.0** | **2.4.0** | **1.7.2** | **3.1.1** | Previous release set |
| **2026.11.0** | **2.4.1** | **1.8.0** | **3.1.2** | Integration tested |
| **2026.12.0** | **2.5.0** | **1.8.1** | **3.2.0** | Next release set |

The matrix must reflect actual test results, not merely the latest versions that happen to exist. For modules with public APIs, verify binary/API compatibility and behavior across modules. If **acme-core** changes its API and **acme-client** does not support it yet, do not put that version pair into the BOM just because both built successfully on their own.

When changing a module:

- Identify direct and transitive dependent modules.
- Check whether API/behavior is backward compatible.
- Run integration tests against the planned versions of related modules.
- Update dependency management and the BOM.
- Publish notes clearly stating minimum versions or supported version sets if applicable.
- Keep old BOMs so existing users continue resolving old version sets.

A BOM is a contract for dependency selection, not automatic proof that every module combination is compatible. Testing policies and release workflows produce that proof.

## 17. Common mistakes when managing multi-module versions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Child POM uses a non-existent parent version | Parent version was bumped while child was not updated | Align parent reference and publish parent before/with the bundle |
| Client module resolves the wrong old core | Dependency version does not match the module in the reactor or repository | Inspect effective POM, dependency tree, and reactor module GAV |
| BOM import succeeds yet dependencies are not added | BOM only manages versions, does not declare real dependencies for consumers | Declare needed modules in **dependencies** |
| BOM points to an unpublished module | Published BOM before or missing component in release | Publish/verify modules first, then release new BOM |
| Version catalog does not lock resolved version | Catalog only declares requested version | Use platform/constraints and locking as appropriate |
| **enforcedPlatform** causes conflicts for library consumers | Strict constraints propagate into consumer's graph | Consider regular **platform** or softer constraints for libraries |
| Unchanged module still gets version bumped | Shared release train applied too broadly | Consider independent versions or hybrid strategy |
| Module changed API yet BOM stayed unchanged | Compatibility mapping was missed | Update BOM version and compatibility matrix |
| Maven CI-friendly POM fails resolution after deploy | POM was not flattened per Maven 3 guide | Configure Flatten Maven Plugin or use appropriate Maven 4 model |
| **dependencyManagement** expected to create reactor order | Version management confused with real dependencies | Declare real dependencies and use **-am** when needed |

## 18. Decision and release workflow

~~~mermaid
flowchart TD
    A["List modules and dependency relationships"] --> B{"Are modules released and supported together?"}
    B -->|"Yes, tightly coupled"| C["Choose shared version / release train"]
    B -->|"No, separate lifecycles"| D["Choose independent versions"]
    B -->|"Partially"| E["Choose hybrid strategy"]
    C --> F["Finalize GAVs and version for entire suite"]
    D --> G["Finalize version for each module"]
    E --> H["Group modules by release train"]
    F --> I["Create or update BOM"]
    G --> I
    H --> I
    I --> J["Build and test compatibility matrix"]
    J --> K["Publish module artifacts"]
    K --> L["Publish verified BOM"]
    L --> M["Test consumer resolution"]
    M --> N["Record release notes and release record"]
~~~

Before finalizing the strategy, answer these questions:

1. Do users typically upgrade one module or the whole suite?
2. Do modules have tightly coupled APIs and require releasing together?
3. Is there a need to support multiple versions of a module at the same time?
4. Can the team automatically identify affected modules and test version combinations?
5. Who is responsible for updating the BOM and compatibility matrix?
6. Are there clear rules for breaking changes, deprecation, and version migration?
7. Do the parent POM and BOM have their own versions/release schedules or share the release train?

If automated compatibility testing is not yet in place and users mostly consume the entire library suite, shared versioning is usually easier to control. When modules have independent lifecycles and the team can maintain a compatibility matrix, independent versioning combined with a BOM offers more flexible upgrade options.

## 19. Practice exercise and self-check questions

**Exercise.** A library has three modules:

~~~text
com.acme.libs:acme-core
com.acme.libs:acme-client
com.acme.libs:acme-adapter
~~~

**acme-client** depends on **acme-core**; **acme-adapter** depends on **acme-core** yet is released on a separate schedule. The team wants users to be able to import a BOM to receive a tested version set.

Design two options:

1. A shared release train option with version **4.2.0** for all three modules.
2. An independent versioning option with **acme-core:2.4.1**, **acme-client:1.8.0**, **acme-adapter:3.1.2**, and BOM **2026.11.0**.

For each option:

- Determine the versions of parent POM, aggregator, and BOM.
- Write the dependency management/BOM section.
- Describe how **acme-client** references **acme-core**.
- Indicate which modules need to be built/tested when core changes.
- Determine the publish order of modules and BOM.
- Write a small compatibility matrix and release notes for the BOM.
- State pros/cons for consumers who only want to use **acme-core**.

**Question 1.** Must a Maven child POM use the same version as its parent?

**Answer:** No. A child can inherit groupId/version when not redeclared, or override its own version. The parent version remains the coordinates of the parent POM that the child references.

**Question 2.** Does an aggregator POM automatically cause children to inherit its version?

**Answer:** No. Aggregation declares modules for the Maven Reactor to build together. Inheritance requires the child to declare **parent** and allows inheriting groupId/version along with configuration from the parent.

**Question 3.** Does importing a Maven BOM automatically add all modules in the BOM to the dependency graph?

**Answer:** No. A BOM manages versions in **dependencyManagement**. Consumers must still declare the dependencies they want to use.

**Question 4.** When modules use independent versions, which versions should the BOM record?

**Answer:** Record the specific version of each module tested together. The BOM's version is its own version for that rule set and can be incremented when the compatible version set changes.

**Question 5.** Does a Gradle version catalog replace **java-platform**?

**Answer:** Not completely. A catalog standardizes coordinates/versions declared in build scripts; a platform introduces dependency constraints into the graph, influences version resolution, and can be published as a Maven BOM.

**Question 6.** Why be cautious with **enforcedPlatform** in a public library?

**Answer:** It turns constraints into strict versions and can propagate those constraints to consumers, causing conflicts with other dependency versions. For libraries, consider a regular platform or softer constraints.

**Question 7.** Can a BOM be published before the modules it references?

**Answer:** It should not be. Consumers could import the BOM yet fail to resolve the dependency versions specified by the BOM if the corresponding artifacts are not yet in the repository. Publish and verify module artifacts before publishing the BOM.

---

## Official references

- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Introduction to the POM: Inheritance and Aggregation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Introduction to the Dependency Mechanism and BOM POMs](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html)
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
- [Gradle — The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html)
- [Gradle — Platforms and BOMs](https://docs.gradle.org/current/userguide/platforms.html)
- [Gradle — Declaring Dependency Constraints](https://docs.gradle.org/current/userguide/dependency_constraints.html)
- [Gradle — Using Catalogs with Platforms](https://docs.gradle.org/current/userguide/centralizing_catalog_platform.html)

Maven and Gradle documentation may vary by version. Maven CI-friendly versions have specific notes for Maven 3 and Maven 4; Gradle platforms and version catalogs also have different semantics. Use the project's Maven/Gradle Wrapper and inspect the actual POM, Gradle Module Metadata, and dependency graph before releasing.

**Guiding principle:** Choose shared versioning when modules are a synchronized release product; choose independent versioning when modules have separate lifecycles and the team controls compatibility; use a BOM to publish a tested version set. Explicitly document relationships among modules, parent, BOM, and dependencies so consumers know exactly which component they are upgrading.
