# Using maven-publish to Create a MavenPublication

## 1. Context and Objectives

Nexus Repository stores and distributes artifacts across build and release workflows. A team using Gradle may successfully compile a JAR yet still lack a **Maven publication** that other applications can consume by `groupId:artifactId:version` (GAV) coordinates. Gradle's `maven-publish` plugin describes the artifacts and metadata to publish into a Nexus **Maven hosted repository**, serving both CI/CD pipelines and Maven/Gradle consumers.

This lesson in the **Gradle** chapter of the Nexus Repository management module equips you to:

- Enable the `maven-publish` plugin and define a valid `MavenPublication`.
- Explain the roles of `publishing.publications`, `publishing.repositories`, and `from(components["java"])`.
- Set accurate GAV coordinates and attach POMs, sources, Javadoc, or extra artifacts when required.
- Configure URLs and credentials to publish releases and SNAPSHOTs to a Nexus hosted repository.
- Inspect POM and Gradle Module Metadata before publishing, and verify artifacts after upload.
- Troubleshoot common errors involving components, versions, repositories, permissions, and CI/CD.

> **Rule of thumb:** `MavenPublication` answers **what to publish**. `publishing.repositories` answers **where to publish**. `repositories` or `dependencyResolutionManagement.repositories` is mainly for **downloading dependencies during builds**.

## 2. From Source Code to a Maven Component in Nexus

~~~mermaid
flowchart LR
  A["Java source + Gradle build"] --> B["Java software component"]
  B --> C["MavenPublication: GAV + artifacts + POM"]
  C --> D["Gradle publish task"]
  D --> E["Nexus Maven hosted"]
  E --> F["Nexus Maven group (read)"]
  G["Nexus proxy to Maven Central"] --> F
  F --> H["Gradle/Maven consumer"]
~~~

An example Java library publication has coordinates:

~~~text
groupId:    com.acme.billing
artifactId: billing-sdk
version:    1.2.0

GAV: com.acme.billing:billing-sdk:1.2.0
~~~

Nexus hosted serves assets under the Maven 2 layout path:

~~~text
/repository/maven-releases/com/acme/billing/billing-sdk/1.2.0/
  billing-sdk-1.2.0.pom
  billing-sdk-1.2.0.jar
  billing-sdk-1.2.0-sources.jar   # if sources enabled
  billing-sdk-1.2.0-javadoc.jar   # if Javadoc enabled
  billing-sdk-1.2.0.module        # if Gradle Module Metadata is emitted
  ...                            # checksums/signatures/metadata depending on config
~~~

Files belonging to a single GAV are not necessarily separate components: Nexus typically displays **one Maven component with multiple assets**. Each asset retains its own name/path, checksum, and size. A Nexus **group** provides an aggregated download URL; it is not a pipeline write target.

### 2.1. Three Frequently Confused Configuration Layers

| Layer | Gradle DSL | Meaning |
|---|---|---|
| Where libraries are downloaded | `repositories { maven { ... } }` | Gradle resolves dependencies/plugins required to build |
| What is published | `publishing.publications` | Selects component, GAV, artifacts, and POM |
| Where it is published | `publishing.repositories` | Maven repository receiving uploads; in Nexus, typically hosted |

Simply declaring the `maven-public` URL in `repositories { }` enables Gradle to download libraries, but **does not configure publishing**. You must declare a separate publication and publishing repository.

## 3. Prerequisites Before Configuration

Assume the organization already has:

| Nexus Name | Type | Purpose |
|---|---|---|
| `maven-releases` | hosted | Receives stable releases; typically forbids redeploy |
| `maven-snapshots` | hosted | Receives `-SNAPSHOT` builds with appropriate retention |
| `maven-central-proxy` | proxy | Caches dependencies from Maven Central |
| `maven-public` | group | Provides unified download URL across hosted and proxy repos |

Prerequisites to verify include: project-managed Gradle Wrapper version, appropriate Java plugins, a username/token scoped with write access solely to the target hosted repository, valid HTTPS/TLS, and a version compatible with Nexus policy. Never use a Nexus admin account to publish when a least-privilege service account suffices.

Example project layout:

~~~text
billing-sdk/
  settings.gradle.kts
  build.gradle.kts
  gradlew
  gradlew.bat
  gradle/wrapper/...
  src/main/java/com/acme/billing/BillingClient.java
  src/test/java/com/acme/billing/BillingClientTest.java
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "billing-sdk"
~~~

## 4. Kotlin DSL: Creating MavenPublication in build.gradle.kts

Below is a complete example for a Java library, using publication name `mavenJava` and Gradle repository name `nexus`. URLs and credentials are illustrative.

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.billing"
version = providers.gradleProperty("publishVersion")
    .orElse("1.2.0-SNAPSHOT")
    .get()

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api("org.slf4j:slf4j-api:2.0.13")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "billing-sdk"

            pom {
                name.set("Billing SDK")
                description.set("SDK integrating with the Billing system")
                url.set("https://example.org/billing-sdk")
            }
        }
    }

    repositories {
        maven {
            name = "nexus"
            val releasesUrl =
                uri("https://nexus.example.org/repository/maven-releases/")
            val snapshotsUrl =
                uri("https://nexus.example.org/repository/maven-snapshots/")

            url = if (project.version.toString().endsWith("-SNAPSHOT")) {
                snapshotsUrl
            } else {
                releasesUrl
            }

            credentials {
                username = providers.environmentVariable("NEXUS_USER").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
    }
}
~~~

### 4.1. Line-by-Line Explanation

1. **`java-library`** creates `components["java"]` and configurations for API/implementation dependencies. The `maven-publish` plugin adds `publishing` and Maven publication tasks.
2. **`group` / `version`** on the project become the default groupId/version of the publication. The `publishVersion` property can be passed by CI via `-PpublishVersion=...`.
3. **`create<MavenPublication>("mavenJava")`** sets the logical publication name; this is not a repository name in Nexus.
4. **`from(components["java"])`** selects the Java component, bringing the primary artifact and dependency metadata into the publication. Sources and Javadoc are attached by the `java { ... }` block.
5. **`artifactId = "billing-sdk"`** can be omitted if `project.name` already matches the desired package name.
6. **`pom { ... }`** enriches POM metadata for consumers; never place credentials inside the POM.
7. **`repositories.maven.name = "nexus"`** names the repository within Gradle and is used to generate publish task names.
8. **`url`** selects the hosted repository by version: `-SNAPSHOT` goes to snapshots, all other versions go to releases.
9. **`credentials`** reads secrets from the environment; real tokens must be supplied by the CI secret manager before invoking Gradle.

This URL selection logic is **illustrative**. Nexus still enforces version policies, deployment policies, permissions, and release immutability. CI should validate version formats, privileges, and policies rather than relying solely on string suffixes.

### 4.2. Three Names That Must Be Distinguished

~~~text
Gradle publication name:       "mavenJava"
Publishing repository name:    "nexus"
Artifact ID (GAV):             "billing-sdk"
Actual Nexus repository:       "maven-releases" or "maven-snapshots"
~~~

Corresponding publish task:

~~~text
publishMavenJavaPublicationToNexusRepository
~~~

Gradle constructs the task name from the **publication name** and the **publishing repository name**, not from the GAV or the Nexus hosted repository name.

## 5. Groovy DSL: build.gradle

If the project uses `build.gradle` instead of `build.gradle.kts`, the equivalent syntax is:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.billing'
version = providers.gradleProperty('publishVersion')
        .orElse('1.2.0-SNAPSHOT')
        .get()

java {
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    api 'org.slf4j:slf4j-api:2.0.13'
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'billing-sdk'

            pom {
                name = 'Billing SDK'
                description = 'SDK integrating with the Billing system'
                url = 'https://example.org/billing-sdk'
            }
        }
    }

    repositories {
        maven {
            name = 'nexus'
            def releasesUrl =
                uri('https://nexus.example.org/repository/maven-releases/')
            def snapshotsUrl =
                uri('https://nexus.example.org/repository/maven-snapshots/')

            url = project.version.toString().endsWith('-SNAPSHOT') ?
                    snapshotsUrl : releasesUrl

            credentials {
                username = providers.environmentVariable('NEXUS_USER').orNull
                password = providers.environmentVariable('NEXUS_PASSWORD').orNull
            }
        }
    }
}
~~~

Comparison:

| Kotlin DSL | Groovy DSL |
|---|---|
| `create<MavenPublication>("mavenJava")` | `mavenJava(MavenPublication)` |
| `from(components["java"])` | `from components.java` |
| `name.set("...")` in POM | `name = '...'` |
| `plugins { `java-library` }` | `plugins { id 'java-library' }` |

Never mix both DSLs in a single file. For Kotlin Multiplatform, Android, or custom plugin projects, verify which software component the plugin actually creates; `components["java"]` is standard for Java/Java Library projects and does not exist in every Gradle project type.

## 6. Default GAV and Overrides

By default, Gradle maps:

| Maven Publication Field | Default Source |
|---|---|
| `groupId` | `project.group` |
| `artifactId` | `project.name` |
| `version` | `project.version` |

Example:

~~~kotlin
// settings.gradle.kts
rootProject.name = "billing-core"

// build.gradle.kts
group = "com.acme.billing"
version = "1.2.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "billing-sdk"
        }
    }
}
~~~

The published GAV is `com.acme.billing:billing-sdk:1.2.0`, even though the project name is `billing-core`. You can also override `groupId` and `version` on the publication, but keep a single reliable version source so build outputs, Git tags, releases, and Nexus artifacts stay aligned.

**Warning:** changing `artifactId` does not update consumer modules that already depend on the old coordinates. Before renaming, coordinate with consumers and verify no GAV conflicts exist in Nexus.

## 7. Why Use from(components["java"])?

`components["java"]` is the `SoftwareComponent` provided by the Java plugin. Using `from(...)`:

- Includes the component's main JAR in the publication.
- Includes secondary artifacts attached to the component (such as sources/Javadoc).
- Translates library dependency metadata into the POM and Gradle Module Metadata as supported.
- Wires artifact-producing tasks into the publishing lifecycle automatically.

Conversely, using:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            artifact(tasks.named("jar"))
        }
    }
}
~~~

attaches only a raw JAR file manually **without carrying the Java component's full dependency metadata**. When publishing a Java library for other applications to consume, prefer `from(components["java"])`.

### 7.1. How api and implementation Affect the POM

With `java-library`:

~~~kotlin
dependencies {
    api("com.google.guava:guava:33.2.1-jre")
    implementation("org.slf4j:slf4j-api:2.0.13")
}
~~~

Gradle maps `api` dependencies to compile API scope and `implementation` dependencies typically to Maven `runtime` scope when generating the POM. This determines which dependencies consumers see on their compile vs. runtime classpaths. Inspect the generated POM directly rather than guessing from `build.gradle.kts`, especially when plugins modify variants or dependency constraints.

### 7.2. One Software Component per Publication

Per Gradle's API, a single `MavenPublication` accepts **one** `from(...)` component. You can add individual artifacts with `artifact(...)`, but you cannot combine multiple software components into one publication by calling `from` repeatedly. For multiple distinct binaries or variants, consider dedicated plugins or multiple publications by design.

## 8. Adding Sources, Javadoc, and Custom Artifacts

Concise setup for a Java library:

~~~kotlin
java {
    withSourcesJar()
    withJavadocJar()
}
~~~

Combined with `from(components["java"])`, Gradle can publish:

~~~text
billing-sdk-1.2.0.jar
billing-sdk-1.2.0-sources.jar
billing-sdk-1.2.0-javadoc.jar
billing-sdk-1.2.0.pom
billing-sdk-1.2.0.module
~~~

Do not manually re-attach sources or Javadoc when the component already includes them: identical classifier + extension combinations trigger duplicate artifact errors.

To attach extra documentation files, create a Zip task:

~~~kotlin
val docsZip by tasks.registering(Zip::class) {
    archiveClassifier.set("docs")
    from(layout.projectDirectory.dir("docs"))
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifact(docsZip)
        }
    }
}
~~~

This snippet is a **standalone attachment pattern**; when adding it to a project that already defines `mavenJava`, **merge it into the existing publication block** rather than declaring a second publication with the same name. The ZIP file receives classifier `docs` and extension `zip` from the task.

## 9. Another Case: Publishing a BOM from java-platform

A BOM does not necessarily produce a main JAR. With the `java-platform` plugin, use the `javaPlatform` component:

~~~kotlin
plugins {
    `java-platform`
    `maven-publish`
}

group = "com.acme.platform"
version = "2.0.0"

dependencies {
    constraints {
        api("com.acme.billing:billing-sdk:1.2.0")
    }
}

publishing {
    publications {
        create<MavenPublication>("platformBom") {
            from(components["javaPlatform"])
            artifactId = "acme-bom"
        }
    }
}
~~~

A BOM publication emits POM metadata translating dependency constraints into `dependencyManagement`. Choose the component matching the **project type**: Java libraries use `java`, Java platforms use `javaPlatform`. Never create a dummy empty JAR just to publish a BOM.

## 10. Customizing POM Metadata

POM fields help consumers and operators identify the package, licensing, and source repository:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Billing SDK")
                description.set("Billing integration library")
                url.set("https://example.org/billing-sdk")

                licenses {
                    license {
                        name.set("Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }

                developers {
                    developer {
                        id.set("platform-team")
                        name.set("Platform Team")
                    }
                }

                scm {
                    connection.set("scm:git:https://example.org/billing-sdk.git")
                    url.set("https://example.org/billing-sdk")
                }
            }
        }
    }
}
~~~

License, SCM, and URL values in examples are **illustrative only**; use accurate values for your project. Never embed personal emails, tokens, private endpoints, or credentials in a POM.

### 10.1. How POM Differs from Gradle Module Metadata

| File | Typical Consumer | Characteristics |
|---|---|---|
| `.pom` | Maven and Gradle | GAV, packaging, scopes, and standard Maven metadata |
| `.module` | Gradle | Expresses richer variants, attributes, and dependency constraints than a POM |
| `.jar` | JVM | Bytecode and resources |
| `-sources.jar` | IDE/source tools | Accompanying source code |
| `-javadoc.jar` | IDE/API docs | API documentation |

Gradle inserts a marker into the POM so Gradle consumers detect the `.module` file, while Maven consumers continue reading the POM. Some Gradle variant details cannot be represented completely in a Maven POM; pay attention to metadata warnings when publishing multi-variant libraries.

### 10.2. Published Dependency Versions

By default, Gradle publishes the **declared dependency versions** from build configuration. If a project uses dynamic versions, resolution rules, or dependency locking, the versions resolved during tests may differ from those written into the POM. Gradle supports `versionMapping` to publish resolved versions intentionally.

Illustrative example:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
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
~~~

Only adopt version mapping after verifying the resulting POM, dependency graph, and reproducibility. For most internal libraries, explicit pinned versions alongside lockfiles and clear release workflows are simpler and more reliable.

## 11. Selecting the Right Nexus Hosted Repo and Version Policy

Nexus hosted repositories enforce **version policy** (release/snapshot/mixed) and **deployment policy** (notably forbidding release redeploy). Gradle logic only picks the target URL; Nexus decides whether to accept the upload.

| Version | Example Target | Meaning |
|---|---|---|
| `1.2.0-SNAPSHOT` | `maven-snapshots` | Development build; can be published repeatedly per policy |
| `1.2.0` | `maven-releases` | Stable GAV release, typically immutable |
| `1.2.1` | `maven-releases` | New version instead of overwriting `1.2.0` |

Never send publications to `maven-public` (group) or `maven-central-proxy` (proxy). Groups serve Maven/Gradle downloads; uploads must target a specific hosted repo with proper permissions.

If you declare **two remote repositories simultaneously** in `publishing.repositories`, running `publish` pushes publications to every configured remote. To send a version to only one destination, select a single URL conditionally as shown in Section 4, or invoke targeted tasks under clear CI orchestration.

## 12. Protecting Credentials

Supply `NEXUS_USER` and `NEXUS_PASSWORD` from a secret manager when CI runs. Never commit secrets into `build.gradle`, repository `gradle.properties`, or logs. Environment variables can still be exposed via debug output or privileged processes, so restrict runner scope and never print values.

Example release check—**strictly for learners to run in a lab with appropriate permissions**:

~~~bash
./gradlew -PpublishVersion=1.2.0 clean check \
  publishMavenJavaPublicationToNexusRepository
~~~

The account reading `maven-public` should be separate from the account publishing to hosted repos. For critical releases, CI should grant publisher secrets only to approved branches/tags after quality and security gates pass.

### 12.1. Using Gradle Named Credentials

Besides `providers.environmentVariable`, Gradle supports credentials keyed by repository name:

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials

publishing {
    repositories {
        maven {
            name = "nexus"
            url = uri("https://nexus.example.org/repository/maven-releases/")
            credentials(PasswordCredentials::class)
        }
    }
}
~~~

With Gradle repository name `nexus`, Gradle looks for properties:

~~~text
nexusUsername
nexusPassword
~~~

One way to supply them via CI environment variables:

~~~text
ORG_GRADLE_PROJECT_nexusUsername = publish account
ORG_GRADLE_PROJECT_nexusPassword = secret/token
~~~

Never put real values in shared files. Note that `nexusUsername` is a **Gradle property derived from the repo name**, distinct from `<server><id>` in Maven `settings.xml`; the two tools do not share a credential lookup scheme.

## 13. Plugin Tasks and Pre-Publish Verification

Tasks related to publication `mavenJava` and repository `nexus`:

| Task | Purpose |
|---|---|
| `generatePomFileForMavenJavaPublication` | Generates POM locally without uploading |
| `generateMetadataFileForMavenJavaPublication` | Generates Gradle Module Metadata when applicable |
| `publishMavenJavaPublicationToMavenLocal` | Copies one publication to the local Maven repository |
| `publishToMavenLocal` | Copies all publications to the local Maven repository |
| `publishMavenJavaPublicationToNexusRepository` | Pushes the specific publication to Gradle repo `nexus` |
| `publish` | Pushes all publications to all declared publishing repositories |

Inspection commands:

~~~bash
./gradlew tasks --all
./gradlew generatePomFileForMavenJavaPublication

# Inspect the generated POM:
# build/publications/mavenJava/pom-default.xml
~~~

If the POM lacks dependencies or has incorrect GAV coordinates, fix it before uploading. `publishToMavenLocal` can test consumers locally:

~~~bash
./gradlew clean check publishToMavenLocal
~~~

This task **does not upload to Nexus**. Moreover, `publishToMavenLocal` typically does not generate the same checksum files as remote publishing; do not assume local test output mirrors every asset/checksum in hosted.

**Crucial for CI:** `publish` builds the artifacts it publishes, but does not automatically run unit tests, SCA, or quality gates. Run `check` and required validation stages before publishing.

## 14. CI/CD: From Verification to Release

A Gradle/Nexus pipeline can follow:

~~~mermaid
flowchart TD
  A["Checkout + Gradle Wrapper"] --> B["Build, unit test, check"]
  B --> C["Generate/verify POM and metadata"]
  C --> D{"Security / policy gate passed?"}
  D -->|No| X["Stop, fix dependency / policy"]
  D -->|Yes| E["Inject publish credentials"]
  E --> F["publishMavenJavaPublicationToNexusRepository"]
  F --> G["Verify hosted assets and GAV"]
  G --> H["Consumer downloads via Nexus group"]
~~~

Pseudo-CI (logical flow, not directly runnable YAML for GitLab/GitHub/Jenkins):

~~~yaml
jobs:
  verify:
    commands:
      - "./gradlew clean check"
      - "./gradlew generatePomFileForMavenJavaPublication"
      - "review POM and dependency metadata"
  publish:
    requires: ["verify", "policy_gate"]
    secrets: ["NEXUS_USER", "NEXUS_PASSWORD"]
    commands:
      - "./gradlew -PpublishVersion=1.2.0 publishMavenJavaPublicationToNexusRepository"
  smoke_test:
    requires: ["publish"]
    commands:
      - "resolve com.acme.billing:billing-sdk:1.2.0 in clean consumer"
~~~

When integrating Sonatype Lifecycle or Repository Firewall, policy evaluations serve a different function than Nexus hosted/proxy/group hosting. A successful upload alone does not prove dependencies are vulnerability-free.

### 14.1. Post-Publish Verification

Use Nexus UI `Browse/Search` or the REST `Components/Assets` API to find:

~~~text
Nexus hosted: maven-releases
Component:    com.acme.billing:billing-sdk:1.2.0
Expected:
  billing-sdk-1.2.0.pom
  billing-sdk-1.2.0.jar
  billing-sdk-1.2.0-sources.jar   # if sources enabled
  billing-sdk-1.2.0-javadoc.jar   # if Javadoc enabled
  billing-sdk-1.2.0.module        # if Gradle metadata emitted
~~~

Then test from another Gradle consumer:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.org/repository/maven-public/")
    }
}
dependencies {
    implementation("com.acme.billing:billing-sdk:1.2.0")
}
~~~

This consumer snippet assumes anonymous read access on the group. If the Nexus group requires authentication, configure a **read-only** account on the consumer. Use an isolated project/cache to prove remote resolution; a pass from a warm local cache does not prove the hosted/group path works.

## 15. Troubleshooting MavenPublication

| Symptom | Common Cause | Priority Check |
|---|---|---|
| `SoftwareComponent with name 'java' not found` | Missing Java/Java Library plugin or non-standard project component | `plugins` and project type |
| `create<MavenPublication>` fails in `build.gradle` | Kotlin syntax used in Groovy DSL | Use `mavenJava(MavenPublication)` |
| `mavenJava(MavenPublication)` fails in Kotlin DSL | Groovy syntax used in Kotlin DSL | Use `create<MavenPublication>("mavenJava")` |
| Task `publish...ToNexusRepository` not found | Mismatched publication or repository name | `./gradlew tasks --all` |
| Nexus HTTP `401` | Missing/invalid credentials, expired token, proxy auth | Check whether secrets were injected into runner |
| Nexus HTTP `403` | Account lacks publish privilege | Inspect Nexus RBAC on target hosted repo |
| Nexus HTTP `400` | Version violates policy or malformed request | `-SNAPSHOT` suffix and target URL |
| Re-deploying release with duplicate GAV | Hosted forbids redeploy | Increment version; inspect existing artifact state |
| HTTP `405` or blocked method | Pointed at group/proxy or misconfigured reverse proxy | Confirm target hosted URL |
| Gradle `PKIX` / TLS error | JVM does not trust CA/certificate | Configure truststore/TLS properly |
| Only POM/JAR, no sources | Sources not enabled or not attached | `withSourcesJar()`, Gradle tasks |
| POM lacks dependencies | Manual JAR attachment without Java component metadata | `from(components["java"])`, `api`/`implementation` |
| Duplicate artifact classifier | Sources/Javadoc attached twice | Remove redundant `artifact(...)` declarations |
| Upload succeeds yet consumer fails | Group membership, permissions, cache, POM, wrong GAV | Test hosted directly, then group |
| Upload timeout / 5xx | Nexus unready, storage, proxy, network | Nexus logs, HTTP status, blob store, CI timeout |

### 15.1. Ordered Investigation Steps

1. **Verify Gradle Wrapper:** run `./gradlew --version` to confirm the expected toolchain.
2. **Verify plugins and publication:** `java-library` or equivalent created the component; POM generates cleanly.
3. **Verify GAV and metadata:** inspect `build/publications/mavenJava/pom-default.xml` and resolved versions.
4. **Verify upload target:** URL points to Maven hosted, matching release/SNAPSHOT version policy.
5. **Verify identity:** CI has publisher credentials, upload rights on that specific repository, and valid TLS certificates.
6. **Inspect status and logs:** distinguish 401/403 auth issues from 400 redeploy/version errors or 5xx infrastructure failures.
7. **Verify artifacts and consumer:** Nexus holds all expected assets and the consumer uses the right group, credentials, and version.
8. **Retry safely:** never overwrite an existing release or delete assets without knowing upload state and having a recovery plan.

## 16. Verifiable Lab Exercise

**Scenario:** create library `com.acme.training:gradle-publish-demo:0.1.0-SNAPSHOT` on a lab Nexus with hosted snapshots/releases and appropriately scoped accounts. Commands below are **actions for learners to run in a lab**, not steps executed while authoring this guide.

### Task A — Create Publication and Test Locally

1. Apply `java-library` and `maven-publish`.
2. Set group, artifactId, version, and `from(components["java"])`.
3. Enable `withSourcesJar()`; optionally add Javadoc.
4. Run:

~~~bash
./gradlew clean check
./gradlew generatePomFileForMavenJavaPublication
./gradlew publishToMavenLocal
~~~

5. Inspect the POM and assets in the local Maven repository; explain why `publishToMavenLocal` has not sent anything to Nexus.

### Task B — Publish SNAPSHOT to Hosted

1. Pass `-PpublishVersion=0.1.0-SNAPSHOT`.
2. Confirm the Gradle target URL is `maven-snapshots`.
3. Supply CI/lab secrets and invoke the specific publication task:

~~~bash
./gradlew -PpublishVersion=0.1.0-SNAPSHOT \
  publishMavenJavaPublicationToNexusRepository
~~~

4. Inspect the component and assets via Nexus UI/API. For timestamped SNAPSHOTs, check server metadata and actual paths rather than guessing filenames.
5. Resolve the exact GAV from a separate Maven/Gradle consumer through the `maven-public` group.

### Task C — Release and Immutability

1. Pick an unused lab version such as `0.1.0`.
2. Ensure the target is `maven-releases`, run `check`, and publish.
3. Verify POM/JAR/sources in Nexus; confirm a read-only user can download them.
4. Explain why re-deploying the same version can be rejected by Nexus. Never test disabling immutability on production repositories.

### Task D — Intentional Fault Diagnosis

| Hypothetical Change | What to Diagnose |
|---|---|
| Remove `java-library` while keeping `components["java"]` | Missing software component |
| Rename publishing repo from `nexus` to `internalRepo` | Publish task name changes |
| Version is `-SNAPSHOT` but target URL is releases | Version policy may reject it |
| Omit `NEXUS_PASSWORD` | Credential error or 401 |
| Add sources JAR manually alongside `withSourcesJar()` | Duplicate classifier/extension |
| Run `publish` with both snapshots and releases URLs declared | Risk of pushing publication to both |

### PASS Criteria

The lab **PASSES** when the learner can explain the structure of `MavenPublication`; generate POM and JAR with accurate GAV; protect credentials; publish to the right hosted repository; prove a consumer resolves the artifact; and distinguish Gradle DSL, Nexus policy, credential, and metadata errors.

## 17. Self-Check Questions

1. **What does `MavenPublication` define?** The publication model including GAV coordinates, artifacts, POM/metadata, and publication rules.
2. **Why is `from(components["java"])` needed?** It brings the Java component's artifacts and dependency metadata into the publication.
3. **Is `mavenJava` a Nexus repository name?** No, it is the publication name inside Gradle.
4. **What is `nexus` in `publishing.repositories` used for?** It names the publishing repository in Gradle and forms part of the publish task name.
5. **Which URL should be used to publish releases?** Maven hosted releases—not a Maven group or proxy.
6. **How do you include sources without writing a custom task?** Use `java { withSourcesJar() }`.
7. **Where do default GAV values come from?** `project.group`, `project.name`, and `project.version`.
8. **Does `publishToMavenLocal` upload files to Nexus?** No, it writes to the local Maven repository.
9. **For a BOM project, which component is used?** `javaPlatform` from the `java-platform` plugin.
10. **Does running `publish` alone guarantee tests passed?** Not by default; you must orchestrate `check` and quality/security gates separately.
11. **What should you do if publishing the same release GAV a second time is rejected?** Check deployment policy, inspect existing artifact state, and release a new version per process.
12. **Why does a POM differ from `.module`?** Gradle Module Metadata can represent richer variant information than a Maven POM.

## Official References

- [Gradle – The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publications, POM, dependencies, and publishing repositories.
- [Gradle – Maven Publish Plugin Tasks](https://docs.gradle.org/current/userguide/maven_plugin.html): task naming conventions and `publishToMavenLocal`.
- [Gradle – MavenPublication API](https://docs.gradle.org/current/javadoc/org/gradle/api/publish/maven/MavenPublication.html): `from(...)`, `artifact(...)`, `pom`.
- [Gradle – Publishing Overview](https://docs.gradle.org/current/userguide/publishing_overview.html): components, publications, and repositories.
- [Gradle – Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): HTTP(S) and authentication.
- [Gradle – Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): secure credentials and Gradle properties.
- [Gradle – Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` and components.
- [Gradle – Java Platform Plugin](https://docs.gradle.org/current/userguide/java_platform_plugin.html): publishing BOMs via `javaPlatform`.
- [Gradle – Publishing Customization](https://docs.gradle.org/current/userguide/publishing_customization.html): variants, sources, and Javadoc.
- [Sonatype Nexus Repository – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Nexus Maven hosted, proxy, group repos, and Maven clients.

*Paths, hostnames, GAVs, versions, and secrets in this guide are examples. When applying to real environments, check your Gradle Wrapper version, Nexus edition, publish/retention policies, and organizational RBAC.*
