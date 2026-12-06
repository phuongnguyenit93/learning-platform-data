# Declaring Coordinates, Java Component, and POM Metadata

> **Chapter:** Gradle. **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — operating Sonatype Nexus Repository to manage and distribute artifacts across build and release pipelines. This lesson focuses on how Gradle creates a Maven publication for a Java library, records POM metadata, and publishes to the appropriate Nexus hosted repository.

## 1. Problem Statement: From Gradle Source Code to a Reusable Library

A team develops the `pricing-core` library with Gradle. The `order-service` (built with Maven) and `checkout-service` (built with Gradle) both need version `1.4.2` of this library. If someone merely uploads the JAR file to a shared folder, other teams lack exact **artifact coordinates**, which transitive packages the library depends on, which version passed testing, or which commit produced that JAR.

Using the **`maven-publish` plugin** and a **Java software component**, Gradle packages the JAR, generates a POM containing identity/metadata and dependencies, and publishes a Maven module into a **Nexus Maven hosted** repository. Consumers using Maven or Gradle declare those coordinates to fetch the library through a **Nexus Maven group**.

Learning outcomes:

1. Define proper **groupId:artifactId:version** (GAV) coordinates without naming collisions across modules.
2. Understand the roles of `java-library`, `components["java"]`, and `MavenPublication`.
3. Write a `build.gradle.kts` declaring POM metadata: name, description, URL, license, developers, and SCM.
4. Inspect the generated POM and verify how `api`, `implementation`, and `runtimeOnly` are represented.
5. Distinguish **dependency read** repositories from **publish** repositories, handle releases/snapshots, CI/CD authentication, and artifact protection.

The examples below use placeholder domain `nexus.example.internal`, namespace `com.acme`, and sample Git paths. Replace them with your real data and check the features/versions of Gradle and Sonatype Nexus Repository in operation.

## 2. Three Layers to Declare: Coordinates, Component, and POM

A Java library publication has three distinct yet connected parts:

| Layer | Meaning | Example |
| --- | --- | --- |
| **Maven coordinates (GAV)** | Unique identity used by consumers to declare dependencies | `com.acme:pricing-core:1.4.2` |
| **Java component** | Set of artifacts/variants and dependencies selected by Gradle for publishing | `from(components["java"])` |
| **POM metadata** | XML describing the project, dependencies, and governance info for consumers/tools | `pricing-core-1.4.2.pom` |

```mermaid
flowchart LR
    SRC["Source + build.gradle.kts"] --> JAVA["java-library: Java component"]
    JAVA --> PUB["maven-publish: MavenPublication"]
    GAV["groupId / artifactId / version"] --> PUB
    POM["pom { metadata }"] --> PUB
    PUB --> N["Nexus Maven hosted"]
    N --> GR["Nexus Maven group"]
    GR --> C["Maven / Gradle consumer"]
```

Key takeaway: **coordinates name the module**, **the component defines what gets published**, and **the POM tells clients what this module is and what dependencies it needs**. Having the right coordinates without a component can publish no JAR; having a JAR with wrong POM dependencies will cause consumer compile or runtime errors.

## 3. Maven Coordinates: groupId, artifactId, and version

### 3.1. Where Does Gradle Get Default Values?

Gradle `maven-publish` maps these properties:

| POM Field | Default from Gradle | Overridable via |
| --- | --- | --- |
| `groupId` | Project `group` property | `MavenPublication.groupId` |
| `artifactId` | Project name `project.name` | `MavenPublication.artifactId` |
| `version` | Project `version` property | `MavenPublication.version` |

Example in `build.gradle.kts`:

```kotlin
group = "com.acme"
version = "1.4.2"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            groupId = project.group.toString()
            artifactId = "pricing-core"
            version = project.version.toString()
            from(components["java"])
        }
    }
}
```

This is an **excerpt** to place in a project that has already applied `java-library` and `maven-publish`. Even if the Gradle project name is `pricing`, the published artifact will use `pricing-core` because `artifactId` was overridden.

Maven stores the module under a path matching its coordinates:

```text
com.acme:pricing-core:1.4.2
          |
          v
<repository-root>/com/acme/pricing-core/1.4.2/
    pricing-core-1.4.2.jar
    pricing-core-1.4.2.pom
    pricing-core-1.4.2.module       # when Gradle Module Metadata is published
    pricing-core-1.4.2-sources.jar  # if withSourcesJar() is enabled
    pricing-core-1.4.2-javadoc.jar  # if withJavadocJar() is enabled
```

This layout is the **logical Maven repository structure**, not the physical layout inside the Nexus blob store. Nexus manages raw byte storage internally. Checksums and auxiliary metadata files may also appear depending on the publisher and repository.

### 3.2. Coordinate Naming Rules

- `groupId` represents the team or product namespace, typically reverse-DNS such as `com.acme.platform`, standardized by owner.
- `artifactId` identifies a single library/module and should be concise and stable, such as `pricing-core`.
- `version` must reflect lifecycle. `1.4.2` is a stable release; `1.5.0-SNAPSHOT` is a mutable development build following the snapshot workflow.
- Two different projects **must never accidentally share the same GAV** to publish different contents. If published content changes, increment the version.
- In a multi-module project, each published module must have a unique `artifactId`; sharing `groupId` and `version` can make sense, provided GAV collisions are avoided.

For Maven releases in Nexus, set **Deployment Policy = Disable redeploy** to prevent overwriting an existing GAV. For snapshots, configure a policy compatible with Maven timestamped snapshots and retention rules. Never treat Docker tags, npm versions, or Maven snapshots as having the same immutability guarantees as a protected Maven release.

## 4. Java Software Component: Why Use from(components["java"])?

Gradle's **`java-library`** creates the Java component comprising primary outputs and variants for client resolution. With **`maven-publish`**, `from(components["java"])` instructs the publication to export **the JAR and dependency metadata** of that Java component.

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

With this setup, the publication typically includes:

1. **Main JAR** containing compiled classes and resources of the Java library.
2. **Sources JAR** if `withSourcesJar()` is enabled.
3. **Javadoc JAR** if `withJavadocJar()` is enabled.
4. **POM** generated by Gradle with matching coordinates and dependencies.
5. **Gradle Module Metadata** (`.module`) containing richer variant details when published by default.

**Do not add `artifact(tasks.jar)` just to include the JAR** when `from(components["java"])` is already used. Publishing a raw JAR manually without the component can strip transitive dependencies or required variant metadata from the POM. For Kotlin/JVM, Android, or Java Platform/BOM projects, components and plugins differ; do not apply `components["java"]` blindly to every project type.

## 5. Complete Kotlin DSL Configuration for Publishing a Java Library

The `build.gradle.kts` below includes reading dependencies through a **Maven group**, defining the Java component, POM metadata, and **publishing to a Maven hosted** repository. Nexus Maven 2 hosted repositories serve artifacts generated by Gradle.

```kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme"
version = "1.4.2"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withSourcesJar()
    withJavadocJar()
}

// Use a Maven group to resolve this library's own dependencies.
repositories {
    maven {
        name = "nexusPublic"
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_TOKEN").orNull
        }
    }
}

dependencies {
    // Public API of the library exposes SLF4J.
    api("org.slf4j:slf4j-api:2.0.16")

    // Library uses Jackson internally in its implementation.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")

    // Test dependencies should not appear in the production POM.
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}

tasks.test {
    useJUnitPlatform()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            groupId = project.group.toString()
            artifactId = "pricing-core"
            version = project.version.toString()

            // Publish the JAR and dependency metadata from the Java component.
            from(components["java"])

            pom {
                name.set("Pricing Core")
                description.set("Shared pricing rules library")
                url.set("https://git.example.internal/platform/pricing-core")
                licenses {
                    license {
                        name.set("Proprietary")
                        url.set("https://git.example.internal/policies/software-license")
                        distribution.set("repo")
                    }
                }
                developers {
                    developer {
                        id.set("platform-team")
                        name.set("Platform Team")
                    }
                }
                scm {
                    url.set("https://git.example.internal/platform/pricing-core")
                    connection.set(
                        "scm:git:https://git.example.internal/platform/pricing-core.git"
                    )
                }
            }
        }
    }

    // Publish target is hosted; never publish to a read group.
    repositories {
        maven {
            name = "nexus"
            url = uri(
                if (project.version.toString().endsWith("-SNAPSHOT")) {
                    "https://nexus.example.internal/repository/maven-snapshots/"
                } else {
                    "https://nexus.example.internal/repository/maven-releases/"
                }
            )
            credentials {
                username = providers.environmentVariable("NEXUS_PUBLISH_USER").orNull
                password = providers.environmentVariable("NEXUS_PUBLISH_TOKEN").orNull
            }
        }
    }
}
```

**Before running against a real environment:** create Maven hosted `maven-releases` (Release version policy), `maven-snapshots` (Snapshot policy), and group `maven-public` with the appropriate members/proxies. Configure TLS/CA trust, read/publish roles, and secret environment variables. If the read repository permits anonymous access, omit the read `credentials` block; if policy requires login, the read account must hold read privileges. Git and license URLs are placeholders to replace with real owned URLs; never claim `Apache-2.0` licensing for proprietary internal code.

SLF4J, Jackson, and JUnit versions in the snippet are **illustrative versions to demonstrate POM generation**, not recommendations for current production upgrades. Always verify security advisories, compatibility, and organizational dependency policies for production.

### 5.1. Read and Publish Are Separate Configurations

| Gradle Block | Data Flow | Nexus Repository | Recommended Identity |
| --- | --- | --- | --- |
| `repositories { ... }` | Reads dependencies for compile/test | `maven-public` (group) | `NEXUS_READ_USER` / read-only token |
| `publishing.repositories { ... }` | Writes artifacts during publish | `maven-releases` or `maven-snapshots` (hosted) | `NEXUS_PUBLISH_USER` / write-scoped token |
| `publishing.publications { ... }` | Defines **what** gets published | GAV + JAR/POM/metadata | Grants no permissions itself |
| `pluginManagement.repositories` in `settings.gradle.kts` | Reads external plugins from plugin sources | Matching plugin repo/proxy if used | Per organizational plugin policy |

Projects may use Gradle settings-level `dependencyResolutionManagement` to centralize read repositories instead of per-build-script `repositories`. When `RepositoriesMode.FAIL_ON_PROJECT_REPOS` is active, **remove read repositories from project build scripts** to avoid duplicate declaration errors.

## 6. What Does the Generated POM Contain?

A POM is standard Maven XML. Based on the configuration above, the essential sections of the generated file look **roughly** like this (Gradle may add marker metadata, element ordering, and additional tags):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>
  <name>Pricing Core</name>
  <description>Shared pricing rules library</description>
  <url>https://git.example.internal/platform/pricing-core</url>
  <licenses>
    <license>
      <name>Proprietary</name>
      <url>https://git.example.internal/policies/software-license</url>
    </license>
  </licenses>
  <developers>
    <developer><id>platform-team</id><name>Platform Team</name></developer>
  </developers>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
      <scope>compile</scope>
    </dependency>
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.17.2</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>
</project>
```

This is a **condensed XML snippet for learning how to read POMs**, not an exact file captured from executing Gradle while writing this guide. Always inspect your actual generated file during verification, as output varies with plugins, version mapping, dependency constraints, and component types.

### 6.1. Dependency Mapping to Maven Scopes

When a project uses `java-library` and publishes `components["java"]`:

| Gradle Declaration | Present in POM? | Typical Maven Scope | Meaning for Consumers |
| --- | --- | --- | --- |
| `api("...")` | Yes | `compile` | Needed to compile code calling the public API |
| `implementation("...")` | Yes | `runtime` | Internal dependency; needed at runtime, hidden from compile API |
| `runtimeOnly("...")` | Yes | `runtime` | Needed to run the application, not needed at compile time |
| `testImplementation("...")` | Not included in main Java publication POM | — | Dependencies for the library's own tests |
| `compileOnly("...")` | Usually not published as runtime dependency | — | Compile-time only; consumer is not guaranteed to receive it |
| `compileOnlyApi("...")` | Special case | Inspect emitted Gradle metadata | Consumer API needs the type without runtime dependency; verify actual `.module`/POM |

Never hand-edit XML in Nexus if a scope is wrong; fix the dependency configuration in `build.gradle.kts` and release a new version. For dependencies whose types appear in public signatures (e.g., an interface returning `org.slf4j.Logger`), use `api`; dependencies used solely inside method bodies normally belong in `implementation`.

### 6.2. Legal and Traceability Metadata

The POM should reflect truthful information:

- `name` and `description`: clear summary for consumers.
- `url`: project page or documentation, which can be an internal Git URL.
- `licenses`: the actual applicable license; never invent a license just to populate the field.
- `developers`, `organization` (if used): maintaining team.
- `scm`: source repository URL and connection; helps correlate releases with commits/tags in audit systems.

These fields **do not by themselves prove** provenance, integrity, or security status. Pipelines should also record commits, build IDs, checksums, and SBOMs/signatures if policy mandates them. POMs carry descriptive and dependency metadata; uploaded artifacts must still be protected by Nexus RBAC and repository policies.

## 7. Gradle Module Metadata and Maven Compatibility

By default, Gradle publishes **`.module` (Gradle Module Metadata)** alongside the POM when using `maven-publish`. This file captures rich version constraints, variants, capabilities, and attributes that a Maven POM cannot fully express. The POM contains a marker telling Gradle consumers that module metadata exists; Maven consumers ignore the marker and read the POM normally.

| Consumer | Metadata Typically Used | What to Test |
| --- | --- | --- |
| Maven | `.pom` and JAR/classifiers | Dependency scopes, versions, published sources/Javadoc |
| Gradle | Prefers `.module`, falls back to POM per `metadataSources` | Variants, API/runtime dependencies, resolution behavior |
| Nexus artifact management | POM, binaries, metadata, and checksums/assets | GAV identity, complete upload, download permissions |

If Gradle emits **POM metadata warnings**, some Gradle variant feature cannot be mapped cleanly to a Maven POM. Read the warnings and test Maven consumers before deciding; **never silence all warnings blindly with `suppressAllPomMetadataWarnings()`** just to get a green build. If `.module` generation must be disabled due to repository or consumer constraints, Gradle provides a way to disable the `GenerateModuleMetadata` task, though you must evaluate the impact on Gradle consumers.

## 8. Version Mapping: Publish Declared or Resolved Versions?

By default, Gradle publications use **declared versions** from `dependencies`. If a project relies on dynamic versions, version resolution rules, or dependency locking, the versions resolved during tests may differ from what gets written to the POM. When you want the POM to record resolved versions, configure `versionMapping`:

```kotlin
publishing {
    publications {
        named<MavenPublication>("mavenJava") {
            versionMapping {
                usage("java-api") {
                    fromResolutionOf("runtimeClasspath")
                }
                usage("java-runtime") {
                    fromResolutionResult()
                }
            }
        }
    }
}
```

This **augments** the existing `mavenJava` publication rather than creating a second one. Note that this may require dependency resolution and Nexus access during publishing tasks in CI, so appropriate read permissions and test setups must be present.

For reproducible releases, prefer **pinned versions**, enable dependency locking where appropriate, and record the tested dependency set. Never rely on `1.+` or `latest.release` just because Gradle can resolve them at publish time.

## 9. Groovy DSL Guide for Projects Using build.gradle

If your project uses `build.gradle` (Groovy), the concepts match Kotlin DSL:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme'
version = '1.4.2'

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            groupId = 'com.acme'
            artifactId = 'pricing-core'
            version = project.version
            from components.java

            pom {
                name = 'Pricing Core'
                description = 'Shared pricing rules library'
                url = 'https://git.example.internal/platform/pricing-core'
                licenses {
                    license {
                        name = 'Proprietary'
                        url = 'https://git.example.internal/policies/software-license'
                    }
                }
            }
        }
    }
    repositories {
        maven {
            name = 'nexus'
            url = uri(
                project.version.toString().endsWith('-SNAPSHOT')
                    ? 'https://nexus.example.internal/repository/maven-snapshots/'
                    : 'https://nexus.example.internal/repository/maven-releases/'
            )
            credentials {
                username = System.getenv('NEXUS_PUBLISH_USER')
                password = System.getenv('NEXUS_PUBLISH_TOKEN')
            }
        }
    }
}
```

This second example is for **syntax comparison**—do not apply both Kotlin and Groovy build scripts in the same project. `java-library` and `maven-publish` are built-in Gradle plugins; if a project uses a custom plugin to produce components, inspect the actual software component before publishing.

## 10. Running Tasks and Inspecting Outputs Before Pushing to Nexus

Gradle generates tasks for each `MavenPublication`. With publication `mavenJava` and publishing repository `nexus`:

| Task / Command | Effect | Notes |
| --- | --- | --- |
| `./gradlew tasks --all` | Lists POM generation and publish tasks | Use to confirm exact task names in your project |
| `./gradlew clean test` | Builds and runs tests before publishing | Include additional checks/lint/scans if configured |
| `./gradlew generatePomFileForMavenJavaPublication` | Writes `build/publications/mavenJava/pom-default.xml` | Verify GAV, scopes, license, SCM, dependencies |
| `./gradlew publishMavenJavaPublicationToMavenLocal` | Publishes sample output to `~/.m2/repository` | Does not upload to Nexus |
| `./gradlew publishMavenJavaPublicationToNexusRepository` | Publishes publication to Gradle repo `nexus` | Uses write credentials and hosted URL |
| `./gradlew publish` | Publishes all publications to all declared publishing repositories | Only use when you know every configured target |

On Windows, use `gradlew.bat`. These commands are **lab instructions for learners**, not commands automatically executed during authoring.

Example POM inspection on Linux:

```bash
./gradlew clean test generatePomFileForMavenJavaPublication

grep -E '<(groupId|artifactId|version|scope|name|description)>' \
  build/publications/mavenJava/pom-default.xml

./gradlew publishMavenJavaPublicationToMavenLocal
```

Open the **entire** generated POM (not only `grep` lines) to validate XML structure, dependency scopes, SCM, licenses, and required metadata. When testing local publish, inspect `~/.m2/repository/com/acme/pricing-core/1.4.2/`. Local publishing helps verify packaging, yet **cannot validate Nexus RBAC, TLS, or redeploy policies**; always run a real test publish to a lab hosted repo.

### 10.1. Test Publishing to Nexus

Before calling publish, CI injects `NEXUS_READ_USER`, `NEXUS_READ_TOKEN`, `NEXUS_PUBLISH_USER`, and `NEXUS_PUBLISH_TOKEN` via its secret store. Operators confirm the target hosted repo, version policy, privileges, and backups. Then:

```bash
# Run only in a lab or authorized pipeline.
./gradlew --no-daemon clean test \
  publishMavenJavaPublicationToNexusRepository
```

Expected outcome: `pricing-core:1.4.2` appears in `maven-releases` with JAR, POM, sources/javadoc JARs, and `.module` if enabled. Verify with both a **Maven consumer** and a **Gradle consumer** that the exact GAV resolves, dependencies match, and checksums agree. Attempting to re-publish the same version under `Disable redeploy` must be rejected; if code changes, increment the version for a new release.

## 11. Consumers Read from a Nexus Group, Not the Publish Hosted Repo

Another Gradle project can declare:

```kotlin
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")
        credentials {
            username = providers.environmentVariable("NEXUS_READ_USER").orNull
            password = providers.environmentVariable("NEXUS_READ_TOKEN").orNull
        }
    }
}

dependencies {
    implementation("com.acme:pricing-core:1.4.2")
}
```

A Maven consumer declares:

```xml
<dependency>
  <groupId>com.acme</groupId>
  <artifactId>pricing-core</artifactId>
  <version>1.4.2</version>
</dependency>
```

Maven consumers can configure a mirror in `settings.xml` to route to `maven-public`. **Never assume Gradle publish success is sufficient:** the POM must resolve dependencies properly for Maven consumers, and Gradle consumers must resolve variants/module metadata accurately. In multi-module builds, verify every published artifact has a unique GAV and inter-module dependencies map to the right coordinates.

## 12. Common Errors and Root-Cause Analysis

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| `SoftwareComponent with name 'java' not found` | `java`/`java-library` not applied, different component, or evaluated too early | Check plugins and components before `from(components["java"])` |
| JAR exists, yet POM has no dependencies | Raw JAR published manually without `from(components["java"])` | Use Java component; inspect generated POM |
| Unexpected GAV | `project.name` differs from `artifactId`, or `group`/`version` overridden | Check `groupId`, `artifactId`, `version` in publication and generated POM |
| Maven consumer missing library at compile time | `implementation` hid a dependency required on the public API | Consider promoting that dependency to `api` |
| Maven consumer fails at runtime | Dependency declared `compileOnly` despite runtime need, or POM lacks it | Review `runtimeOnly`/`implementation`, POM scopes, run integration tests |
| Generated POM missing SCM/license metadata | Missing `pom` block or attached to wrong publication | Inspect `build/publications/mavenJava/pom-default.xml` |
| Gradle warning about metadata not mappable to POM | Rich Gradle variants/constraints exceed Maven POM capabilities | Test Maven consumers and publication config; do not suppress warnings blindly |
| Publish returns `401` | Missing/expired token | Inspect CI environment, URL, auth scheme without leaking tokens |
| Publish returns `403` | Authenticated, lacks add/edit privilege on hosted | Inspect Nexus RBAC for the exact target repository |
| Publish returns `400` or rejects version | Release sent to snapshot repo or redeploy forbidden | Check version policy, hosted URL, and Deployment Policy |
| Consumer receives `404` | Wrong GAV, group missing hosted member, or POM/JAR unpublished | Check Nexus Browse, group members, coordinates, and logs |
| `PKIX path building failed` | JVM does not trust Nexus CA or broken TLS chain | Fix JVM truststore/certificate chain; never disable TLS checks |
| Task publishes to wrong repository | Multiple publishing repos combined with aggregate `publish` task | Call explicit publication-to-repository task; check `publishing.repositories` |
| `.module` exists yet Maven still fails | Maven reads the POM, not Gradle Module Metadata | Check Maven scopes, versions, and transitive dependencies |

When troubleshooting, investigate in order: **build script → generated POM/component → publish task → TLS/credentials → Nexus hosted/permissions → Nexus group → consumer**. Capture log or file evidence at each step. Never grant Nexus admin rights to CI just to work around a publish error.

## 13. Lab Exercise and Acceptance Criteria

**Lab context:** Nexus has hosted `maven-releases` (Release, `Disable redeploy`), `maven-snapshots` (Snapshot), Maven Central proxy, and `maven-public` group for consumers. A Gradle library targets Java 17 with two public dependencies for API/implementation, plus a Maven consumer project.

Steps:

1. Create `build.gradle.kts` with `java-library`, `maven-publish`, and coordinates `com.acme:pricing-core:1.4.2`.
2. Configure `from(components["java"])`, enable sources/Javadoc JARs, and add appropriate POM metadata.
3. Declare one `api` dependency and one `implementation` dependency; run Gradle to generate the POM.
4. Verify `groupId`, `artifactId`, `version`, `scope`, `name`, `licenses`, and `scm` inside the POM file.
5. Publish locally to Maven local and verify output files under the GAV directory path.
6. Inject separate CI read/publish secrets, push the publication to Nexus hosted, and verify artifact metadata.
7. Consume the library via both a Maven consumer (through the group) and a Gradle consumer; compile, run, and compare checksums.
8. Attempt to re-publish the same release version with modified content, confirm overwrite rejection, and bump to `1.4.3` for the next release.

| ID | PASS Condition | Evidence |
| --- | --- | --- |
| `GR-01` | Accurate GAV, no collision with other modules | Coordinates in build script and generated POM |
| `GR-02` | Complete Java component | JAR, sources, Javadoc, and publication from `components["java"]` |
| `GR-03` | Valid, meaningful POM metadata | Well-formed POM XML with accurate name/description/license/SCM |
| `GR-04` | Accurate dependency mapping | `api` maps to compile; `implementation` to runtime; test deps excluded |
| `GR-05` | Correct publish target and least privilege | Nexus hosted contains JAR/POM; CI logs expose no tokens |
| `GR-06` | Maven and Gradle consumers download and run | Build/test from clean machine/cache with verified checksums |
| `GR-07` | Releases cannot be silently altered | Redeploy rejected by policy |
| `GR-08` | Release record maintained | Version, commit, CI run, artifact checksum, and approver recorded |

**Self-check questions:** If `project.name` is `pricing` yet you want to publish `pricing-core`, which field must be set? Why does `artifact(tasks.jar)` not fully replace `from(components["java"])`? Why might a Maven consumer observe different scopes than a Gradle consumer? When does version mapping make the POM more accurate? Why must group read credentials and hosted publish credentials be separated?

Learners pass when **the same GAV resolves consistently from both Maven and Gradle**, the POM accurately captures the Java API and dependencies, and artifacts publish to Nexus hosted with traceability and least-privilege permissions.

## 14. Official References

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, GAV, `pom`, `versionMapping`, tasks, and publishing repositories.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`, `implementation`, `runtimeOnly`, public API, and published dependency scopes.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): `.module`, variants, POM markers, and Maven consumer compatibility.
- [Gradle — Publishing a Project as a Module](https://docs.gradle.org/current/userguide/artifact_management.html): components, repositories, and publish lifecycle.
- [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): repository credentials, authentication, and secure protocols.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Gradle usage with Nexus Maven repositories and the hosted/proxy/group model.
