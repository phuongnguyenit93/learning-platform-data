# Publishing a BOM to Coordinate Versions Across a Group of Libraries

When an organization releases multiple related JVM libraries, consumers often have to pick a version for each library themselves. If modules are developed and tested together yet consumers mix incompatible versions, errors can appear at runtime or during compilation. A **Bill of Materials (BOM)** solves this problem by publishing a recommended list of versions for the entire artifact group.

A Maven BOM is an artifact with `packaging=pom`. Its main content resides in `dependencyManagement`: the BOM manages versions and certain dependency attributes so consumers can declare libraries without repeating versions. A BOM contains no bytecode and does not automatically add libraries to the classpath. Consumers must declare actual dependencies and import the BOM to receive the managed versions.

This lesson belongs to the **Multi-module and BOMs** chapter in the Maven Central artifact management module. The module helps learners master the workflow for consuming and publishing JVM libraries: defining GAV, verifying namespaces, preparing POMs, signing artifacts, validating releases, and integrating Maven, Gradle, and CI/CD.

After this lesson, you can:

- Explain how a BOM manages versions for a group of libraries.
- Design a POM-only BOM for a multi-module project.
- Distinguish a BOM, parent POM, and aggregator POM.
- Import a BOM with Maven and consume a platform with Gradle.
- Publish a BOM to Maven Central alongside library modules.
- Inspect the POM, dependency management, signatures, and compatibility of a release.

## 1. The problem a BOM solves

Suppose a team publishes three libraries:

| Artifact | Purpose | Tested compatible version |
|---|---|---|
`acme-core` | Core APIs and data types | `2.4.0` |
`acme-json` | JSON serialization, depends on core | `2.4.0` |
`acme-http` | HTTP client integrating with core and JSON | `2.4.0` |

If consumers pick versions themselves, the configuration might become:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-core</artifactId>
        <version>2.4.0</version>
    </dependency>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-json</artifactId>
        <version>2.3.1</version>
    </dependency>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-http</artifactId>
        <version>2.2.0</version>
    </dependency>
</dependencies>
```

This combination may never have been tested by the library team. Consumers must know which versions are compatible and update them manually in multiple places.

A BOM consolidates version information into a single artifact:

```text
com.acme.platform:acme-platform-bom:2.4.0
  ├── acme-core:2.4.0
  ├── acme-json:2.4.0
  └── acme-http:2.4.0
```

Consumers only pick the BOM version once. When the team releases a new BOM, consumers can upgrade the BOM version to receive the set of versions coordinated and tested by the project.

## 2. A BOM manages dependencies, it does not add them automatically

Maven has two configuration sections that are frequently confused:

| Section | Meaning |
|---|---|
`<dependencies>` | Declares dependencies required by the project itself; dependencies may propagate to consumers depending on scope |
`<dependencyManagement>` | Manages versions and dependency attributes when those dependencies are declared in the current project or a consumer |

A BOM places dependencies in `dependencyManagement`. For example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-core</artifactId>
            <version>2.4.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-json</artifactId>
            <version>2.4.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

The snippet above only defines how versions are managed. It does not place `acme-core` or `acme-json` on the classpath. Consumers must still declare:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-core</artifactId>
    </dependency>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-json</artifactId>
    </dependency>
</dependencies>
```

Because versions are already managed by the BOM, consumers do not need to repeat `<version>`. If a consumer does not declare a particular dependency, the BOM does not automatically add that dependency to the project.

## 3. Designing coordinates and multi-module structure

A BOM is an independent artifact with its own GAV. For example:

```text
groupId:    com.acme.platform
artifactId: acme-platform-bom
version:    2.4.0
packaging:  pom
```

A multi-module project can be organized as follows:

```text
acme-platform/
├── pom.xml                 # Parent/aggregator for internal build
├── acme-platform-bom/
│   └── pom.xml             # Published BOM
├── acme-core/
│   └── pom.xml             # JAR library
├── acme-json/
│   └── pom.xml             # JAR library
└── acme-http/
    └── pom.xml             # JAR library
```

The root POM can serve both as a parent so modules inherit build configuration and as an aggregator so the Maven Reactor coordinates the modules:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.platform</groupId>
    <artifactId>acme-platform-parent</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>acme-platform-bom</module>
        <module>acme-core</module>
        <module>acme-json</module>
        <module>acme-http</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
</project>
```

Child modules can inherit from the root parent. The BOM remains a separate POM with its own public GAV. You should not equate the root parent/aggregator with the BOM: the parent serves inheritance and builds; the aggregator serves reactor coordination; the BOM serves consumers for dependency version management.

### Note on importing a BOM within the same reactor

Do not let a module in a reactor import a BOM defined in another submodule of that same reactor as if the BOM were already published. Maven needs to resolve the imported POM when constructing the effective model, before submodule artifacts can be installed; this can create a circular dependency or cause the build to fail to resolve the BOM.

Internally in a multi-module build, versions can be managed via the parent POM or constraints declared directly in build logic. A BOM is the dependency management interface published for external consumers. When you need to test the BOM, build/install the BOM separately first or use a consumer test workflow after the artifacts are in an appropriate repository.

### The BOM's Parent POM must be resolvable externally

If the BOM file inherits from the root parent via a `<parent>` element, the POM that consumers download from Maven Central still retains the reference to that parent. Consumers must be able to download the parent at the declared GAV. Therefore, publish the parent POM to a repository accessible to consumers, or produce a standalone/flattened published POM according to your project's build process. A parent existing only in a workspace or internal repository will prevent external consumers from constructing the BOM's effective model.

## 4. Creating a BOM POM for publication

A BOM needs `packaging=pom` and must declare the coordinates/versions it manages. For example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.platform</groupId>
    <artifactId>acme-platform-bom</artifactId>
    <version>2.4.0</version>
    <packaging>pom</packaging>

    <name>Acme Platform BOM</name>
    <description>Coordinated dependency versions for Acme Platform libraries.</description>
    <url>https://example.org/acme-platform</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>acme-maintainers</id>
            <name>Acme Platform Maintainers</name>
            <url>https://example.org/engineering</url>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://github.com/acme/acme-platform.git</connection>
        <developerConnection>scm:git:ssh://git@github.com/acme/acme-platform.git</developerConnection>
        <url>https://github.com/acme/acme-platform</url>
        <tag>v2.4.0</tag>
    </scm>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>acme-core</artifactId>
                <version>2.4.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>acme-json</artifactId>
                <version>2.4.0</version>
            </dependency>
            <dependency>
                <groupId>com.acme.platform</groupId>
                <artifactId>acme-http</artifactId>
                <version>2.4.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

The domains, repositories, organization, and coordinates in the example are illustrative data. When publishing for real, replace them with a verified namespace and project information controlled by your organization.

### A BOM can manage multiple types of dependency attributes

In addition to version, dependency entries in `dependencyManagement` can manage scope, type, classifier, exclusions, and other appropriate dependency attributes. However, a BOM is primarily used to coordinate versions; do not include overly opinionated configuration that makes it hard for consumers to understand or override.

Do not put `pluginManagement` into a BOM expecting Maven consumers to receive plugin configuration. Dependency management does not manage Maven plugin dependencies. If you need to share plugin versions, compiler settings, or build lifecycles, use a parent POM or a separate build management mechanism.

## 5. Importing a BOM differs from inheriting a parent POM

Maven allows a project to inherit directly from only one parent POM, whereas it can import multiple BOMs in `dependencyManagement`. The two mechanisms serve different purposes:

| Characteristic | Parent POM | BOM |
|---|---|---|
How referenced | `<parent>` element at project level | Dependency with `type=pom` and `scope=import` inside `dependencyManagement` |
Quantity | One direct parent | Multiple BOMs can be imported |
Shared items | Properties, build/plugin configuration, dependency management, and inherited metadata | Dependency management |
Primary purpose | Standardize project/build configuration | Coordinate library versions |
Consumer | Inherits the project model | Imports managed versions without inheriting the build |

Consumer importing a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-platform-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Then declare the libraries:

```xml
<dependencies>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-core</artifactId>
    </dependency>
    <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>acme-json</artifactId>
    </dependency>
</dependencies>
```

Do not place a BOM import dependency inside regular `<dependencies>`. Scope `import` is only valid for POM-type dependencies inside the `dependencyManagement` section.

### Rules when multiple BOMs manage the same dependency

A consumer may import both a platform BOM and a third-party framework BOM. If two BOMs manage the same dependency coordinates, import order matters: among imported BOMs, the declaration from the BOM appearing first is selected when there is no direct management declaration in the consumer POM. Dependency management declared directly in the consumer POM can override imported versions.

Example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-platform-bom</artifactId>
            <version>2.4.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.4.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

If both BOMs manage the same library, clearly identify which one owns the version. Preferably avoid unintended overlap, document the compatibility policy, and inspect the effective POM. Do not rely on implicit ordering if the team does not test it.

## 6. Importing a third-party BOM into your own BOM

A BOM can extend the version set from another BOM. For example, the Acme platform can import the Jackson BOM and then add its own modules:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-core</artifactId>
            <version>2.4.0</version>
        </dependency>
        <dependency>
            <groupId>com.acme.platform</groupId>
            <artifactId>acme-json</artifactId>
            <version>2.4.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Consumers importing the Acme BOM will receive both the managed versions from the Jackson BOM and the versions of the Acme libraries. This gives consumers a single entry point.

Only import a third-party BOM after the team has verified compatibility and accepted its versioning policy. Track releases of the upstream BOM; when updating versions, run integration tests for the entire library suite. Do not use version ranges or dynamic versions in a published BOM because results can change without a new release.

## 7. BOM versioning and compatibility strategy

A BOM has its own version, often released in lockstep with the modules, though it is not required to match every module's version. For example:

| BOM version | acme-core | acme-json | acme-http |
|---|---|---|---|
`2.4.0` | `2.4.0` | `2.4.0` | `2.4.0` |
`2.4.1` | `2.4.1` | `2.4.1` | `2.4.1` |
`2.5.0` | `2.5.0` | `2.5.0` | `2.5.0` |

Another project may have independent versions for each module, such as BOM `2026.2` managing core `3.1.0`, JSON `2.8.4`, and HTTP `4.0.2`. In that case, document the mapping clearly in release notes.

A reference versioning policy:

- **Patch:** bug fixes or patch dependency updates without breaking the group's compatibility contract.
- **Minor:** adding managed modules or upgrading dependencies in a tested, compatible way.
- **Major:** potentially breaking changes, removing modules, or changing the baseline of the entire suite.

This is a project policy, not a mandatory Maven rule. What matters is that each BOM version points to a specific, tested, and reproducible set of versions.

Do not modify the contents of a BOM after a version has been published. Maven Central treats published releases as immutable. When managed versions need adjustment, release a new BOM version and update the release notes.

## 8. Publishing a BOM to Maven Central

A BOM is a POM-only artifact:

- The primary artifact is the `acme-platform-bom-2.4.0.pom` file.
- Do not generate a bytecode JAR for the BOM.
- Sonatype requires sources/Javadoc JARs for components with packaging other than `pom`; a BOM with `pom` packaging does not need those JARs.
- The POM must still have required metadata such as name, description, URL, license, and necessary project details.
- The POM artifact must be signed according to Maven Central signing requirements; verify the signature and checksums of the final file.

### Maven Central Publishing Plugin

For Maven builds, a BOM can be deployed via the Central Publishing Maven Plugin alongside library modules:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>PLUGIN_VERSION_APPROVED_BY_PROJECT</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`PLUGIN_VERSION_APPROVED_BY_PROJECT` is a placeholder; replace it with the plugin version pinned and tested by the project. Central Portal credentials go in Maven `settings.xml` under server ID `central`; use the Portal user token via a secret store and do not commit tokens to source.

For a BOM-only module, the GPG signing configuration must sign the published POM. If the same reactor contains JAR modules, each JAR module must still meet sources/Javadoc requirements and sign all required artifacts. The Central Publishing Plugin can aggregate multiple reactor components into one bundle; after uploading, inspect all components in the deployment and complete validation/publishing on the Portal.

Ensure every module managed by the BOM is present in the same release set or has already been published at the corresponding version before publishing the BOM. A BOM may be valid XML, yet consumers still cannot resolve libraries if the listed artifacts do not yet exist in the repository. When releasing multiple modules together, verify the deployment contains the BOM and all components managed by the BOM before publishing.

Do not confuse a successful BOM build with the BOM being public. After the Portal reports successful publication, download the POM from Central and verify GAV, dependencyManagement, signature, and checksums.

## 9. Publishing a BOM with Gradle Java Platform

Gradle has the core `java-platform` plugin to represent a set of dependency constraints. A platform contains no source or bytecode; when published with `maven-publish`, Gradle produces a Maven BOM with the corresponding `dependencyManagement`.

Do not apply `java` or `java-library` to the same project as `java-platform`. A project is either a dependency-managing platform or a binary-producing component; separate the BOM module from library modules.

### Creating a platform for internal modules

In `platform-bom/build.gradle.kts`:

```kotlin
plugins {
    id("java-platform")
    id("maven-publish")
}

group = "com.acme.platform"
version = "2.4.0"

dependencies {
    constraints {
        api(project(":acme-core"))
        api(project(":acme-json"))
        api(project(":acme-http"))
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])

            pom {
                name.set("Acme Platform BOM")
                description.set("Coordinated dependency versions for Acme Platform libraries.")
                url.set("https://example.org/acme-platform")
            }
        }
    }
}
```

Project notation in constraints is translated into group:name:version coordinates in published metadata. Modules must have consistent group/version or be configured properly in each project.

### Importing a third-party BOM in a Gradle platform

If the platform needs to inherit constraints from another BOM, enable `allowDependencies()` and add the platform dependency:

```kotlin
javaPlatform {
    allowDependencies()
}

dependencies {
    api(platform("com.fasterxml.jackson:jackson-bom:2.18.2"))

    constraints {
        api("com.acme.platform:acme-core:2.4.0")
        api("com.acme.platform:acme-json:2.4.0")
    }
}
```

By default, Java Platform encourages using constraints instead of dependencies. A constraint takes effect only if the dependency is added to the dependency graph; it does not add the module to the graph itself. Only enable `allowDependencies()` when you actually need to import another platform/BOM or add dependencies to the platform.

### Publishing a platform as a Maven BOM

The publication uses the `javaPlatform` component:

```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenBom") {
            from(components["javaPlatform"])
        }
    }
}
```

To publish to Maven Central, integrate this publication with a project-selected Gradle-compatible Central Portal tool. Generic `maven-publish` generates a Maven publication and can publish to compatible Maven repositories; it does not replace the Central Publisher API for immutable releases on its own. After building the bundle, verify the generated POM has complete `dependencyManagement`, metadata, and version before uploading.

## 10. Consuming a BOM with Gradle

A Gradle consumer declares a platform dependency:

```kotlin
dependencies {
    implementation(platform("com.acme.platform:acme-platform-bom:2.4.0"))

    implementation("com.acme.platform:acme-core")
    implementation("com.acme.platform:acme-json")
}
```

`platform(...)` imports the constraints and lets Gradle coordinate versions according to standard resolution rules. If you want to force every consumer to use the exact versions in the platform, Gradle has `enforcedPlatform(...)`, though this mechanism is stronger and can impose versions on transitive dependencies; use it only when platform policy explicitly requires it.

Gradle platforms and Maven BOMs have similar semantics but are not completely identical. Gradle Module Metadata can represent richer constraints, variants, and configurations than a POM. If publishing both `.module` and POM, inspect both formats and test both Maven and Gradle consumers.

## 11. Verifying a BOM before release

### Inspecting the effective POM with Maven

With a test consumer that imports the BOM:

```sh
mvn help:effective-pom
mvn dependency:tree -Dverbose
```

Check:

- The BOM is imported with the right GAV and version.
- Managed dependencies have the expected versions.
- Dependencies declared without versions still resolve.
- Dependencies outside the BOM are not managed unexpectedly.
- Conflicts among imported BOMs are handled intentionally.

### Inspecting a Gradle platform

In a Gradle build:

```sh
./gradlew :platform-bom:generatePomFileForMavenBomPublication
./gradlew :platform-bom:publishToMavenLocal
./gradlew dependencyInsight --dependency acme-core --configuration runtimeClasspath
```

Task names depend on the publication name and project path. Open the generated POM to inspect `dependencyManagement`; then use a test consumer to confirm Gradle picks the expected version.

### Inspecting the release bundle

For a BOM on Maven Central, the minimum inventory should include:

```text
acme-platform-bom-2.4.0.pom
acme-platform-bom-2.4.0.pom.asc
```

Checksums can be generated by a plugin or repository according to the workflow. A BOM with `pom` packaging does not need a JAR, sources JAR, or Javadoc JAR. If the bundle also includes library JARs, those modules still need the artifacts and accompanying files required by Central.

After uploading, verify validation, publish, and re-download the POM from Central. Verify the signature with the verified public key and compare checksums with the staging files. Test a clean consumer using only Maven Central, without relying on `mavenLocal()` or internal repositories.

## 12. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
BOM imported yet no libraries appear on classpath | Confused dependencyManagement with dependencies | Consumers must declare actual dependencies |
Consumer cannot resolve BOM | BOM unpublished, wrong GAV, or BOM's parent is unreachable | Check URL, GAV, and referenced parent POM |
BOM POM asked for sources/Javadoc JARs | Applied JAR checklist to a POM-only artifact | Confirm packaging is `pom`; POM-only does not need sources/Javadoc JARs |
Consumer version is not as expected | Multiple BOMs manage the same dependency or consumer specifies its own version | Inspect import order and effective POM |
BOM manages Maven plugin version but has no effect | Confused dependencyManagement with pluginManagement | Manage plugins via parent POM/pluginManagement or build logic |
Maven reactor cannot find BOM submodule | Imported BOM within the same reactor before the POM is installed | Use parent dependencyManagement internally or build/install the BOM separately first |
Gradle platform contains no modules | Only declared constraints, thinking constraints add dependencies automatically | Consumers still declare dependencies; constraints only manage versions |
Gradle does not generate Maven BOM | Did not publish the `javaPlatform` component | Use `maven-publish` and `from(components["javaPlatform"])` |
Gradle reports dependencies are not allowed in platform | Imported another BOM without enabling allowDependencies | Enable `javaPlatform { allowDependencies() }` if genuinely needed |
Release BOM references SNAPSHOT | Version in dependencyManagement has not been finalized | Replace with an existing release version and test before publishing |
BOM is already public but needs a version fix | Attempting to overwrite an immutable release | Publish a new BOM version and update release notes |

## 13. BOM release checklist

### Design and content

- [ ] BOM has its own GAV, verified namespace, and `packaging=pom`.
- [ ] List of managed modules and versions is complete.
- [ ] No SNAPSHOT or dynamic versions are used in the release BOM.
- [ ] Dependencies are not placed in `<dependencies>` if the sole purpose is version management.
- [ ] Conflict rules when importing multiple BOMs are defined.
- [ ] Referenced parent POM can be resolved from a repository accessible to consumers.
- [ ] POM metadata has appropriate name, description, URL, license, SCM, and project information.

### Build and testing

- [ ] Root aggregator/parent and BOM have clear roles.
- [ ] Do not import a BOM submodule in a way that creates a resolution cycle in the same reactor.
- [ ] Effective POM displays the right managed versions.
- [ ] Test Maven consumer resolves dependencies without declaring versions.
- [ ] Test Gradle consumer uses the platform and selects the right versions.
- [ ] Version combinations in the BOM have passed integration tests.

### Publishing and post-verification

- [ ] BOM POM is signed and checksummed per publishing requirements.
- [ ] No dummy JAR/sources/Javadoc are generated for a POM-only artifact.
- [ ] Central Portal validation passes and the deployment is published.
- [ ] POM downloaded from Central has the right GAV and dependencyManagement.
- [ ] Signature and checksums of the downloaded POM are valid.
- [ ] Release notes document coordinated modules/versions and compatibility changes.

## 14. Self-check exercises

**Exercise 1.** A consumer imports the BOM but does not declare `acme-core` in `dependencies`. Does the BOM automatically put `acme-core` on the classpath?

**Answer:** No. A BOM only manages dependency metadata/versions. Consumers must declare the dependencies they use.

**Exercise 2.** Why does a BOM with `packaging=pom` not need a sources JAR and Javadoc JAR on Maven Central?

**Answer:** A BOM is a POM-only artifact containing no bytecode or Java APIs. The sources/Javadoc requirement applies to components with packaging other than `pom`. The POM must still have metadata and a signature per publishing requirements.

**Exercise 3.** A consumer imports the Acme BOM and then imports a framework BOM. Both manage the same dependency. What needs to be checked?

**Answer:** Check the import order and direct dependencyManagement declarations in the consumer. The BOM imported earlier takes precedence if there is no direct override; verify using the effective POM.

**Exercise 4.** A Gradle project wants to publish a Maven BOM. Which plugin creates the platform component and which component must the publication be created from?

**Answer:** Use the `java-platform` plugin, apply `maven-publish`, and create a MavenPublication from `components["javaPlatform"]`. Gradle generates a POM with dependencyManagement from the constraints.

**Exercise 5.** Can BOM `2.4.0` on Maven Central be updated to change `acme-json` from `2.4.0` to `2.4.1`?

**Answer:** No. Published releases are immutable. You must release a new BOM version, such as `2.4.1`, and document the module version mapping.

## 15. Recommended operational workflow

1. **Identify the library suite.** Choose the modules belonging to the same platform and the version combination to coordinate.
2. **Finalize the BOM GAV.** Create a dedicated artifact with `pom` packaging and a verified namespace.
3. **Declare dependencyManagement.** List each module's version, import third-party BOMs if needed, and resolve overlaps explicitly.
4. **Separate build roles.** Use the parent POM for inherited configuration, the aggregator for the reactor, and the BOM for consumers.
5. **Test consumers.** Verify Maven effective POM and Gradle platform resolution.
6. **Prepare publication.** Check metadata, POM signature, and checksums; ensure JAR modules have corresponding sources/Javadoc.
7. **Publish bundle.** Upload the BOM together with the release modules via the Central Publishing Portal.
8. **Review and release.** Read validation results, confirm the deployment, and publish per release policy.
9. **Post-verify.** Download the POM from Central, verify signatures, and test a consumer from the public repository.
10. **Maintain BOM versions.** Release a new version when mappings change; never modify the contents of a published version.

## References

- [Apache Maven — Introduction to the Dependency Mechanism and BOM POMs](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Gradle — The Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Sonatype — Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Publishing with the Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Apache Maven — Guide to Uploading Artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload.html)

A BOM is the public dependency management contract of a library suite. Manage explicit versions in the POM, test module combinations with a real consumer, publish the signed POM alongside corresponding artifacts, and release a new BOM version whenever mappings change.
