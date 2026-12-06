# Publishing Sources, Javadoc, and Essential Metadata

## 1. Objectives and Context

When a Java library is distributed through **Sonatype Nexus Repository**, the bytecode JAR is only one part of what consumers need. Developers want to browse source code while debugging, read Javadoc in their IDE, inspect versions and dependencies, and know who maintains the library. In **Gradle** projects, these capabilities are primarily implemented through the <code>maven-publish</code> plugin, the <code>java</code>/<code>java-library</code> component, and metadata declarations in <code>build.gradle.kts</code> or <code>build.gradle</code>.

This lesson in the **Gradle** chapter walks through publishing a complete Maven publication to Nexus, including:

- **Binary JAR:** primary artifact containing compiled bytecode and resources.
- **Sources JAR:** source code matching the binary so IDEs support navigation and debugging.
- **Javadoc JAR:** API documentation generated from the project's Javadoc comments.
- **Maven POM:** artifact coordinates, dependencies, and descriptive fields, licenses, developers, and SCM.
- **Gradle Module Metadata:** additional metadata describing variants and dependencies under Gradle's model when enabled.

Examples throughout use an internal library <code>com.example:catalog-client:1.3.0-SNAPSHOT</code>, built with Gradle and published to a Nexus **Maven 2 hosted repository**. Addresses, coordinates, and team names are examples only; replace them with real data and credentials.

After this lesson, you will be able to write the publishing configuration, run the tasks, verify classifiers/metadata in Nexus, troubleshoot common errors, and integrate the workflow into CI/CD without putting passwords in Git.

## 2. Distinguishing the Components of a Maven Publication

Maven coordinates are typically written as <code>groupId:artifactId:version</code>. For our example:

~~~text
groupId:    com.example
artifactId: catalog-client
version:    1.3.0-SNAPSHOT
~~~

A single publication can deliver multiple assets belonging to one logical version:

| Asset | Role | Example Filename for Release <code>1.3.0</code> |
|---|---|---|
| Binary JAR | Contains classes/resources for applications | <code>catalog-client-1.3.0.jar</code> |
| Sources JAR | Contains source code matching the binary | <code>catalog-client-1.3.0-sources.jar</code> |
| Javadoc JAR | Contains HTML API documentation | <code>catalog-client-1.3.0-javadoc.jar</code> |
| POM | Describes GAV, packaging, dependencies, and project info | <code>catalog-client-1.3.0.pom</code> |
| Gradle Module Metadata | Expresses variants/dependencies for supporting Gradle consumers | <code>catalog-client-1.3.0.module</code> |

**Classifiers** distinguish artifacts sharing the same primary coordinates, such as <code>sources</code> and <code>javadoc</code>; they are not sub-version names. For <code>1.3.0-SNAPSHOT</code>, files stored in Nexus may use timestamped snapshot names instead of literal <code>-SNAPSHOT</code>; always read server metadata rather than guessing filenames.

Each component serves a different consumer group:

1. **Application runtimes** normally need only the binary JAR and runtime dependencies.
2. **Developer IDEs** automatically download sources and Javadoc to open definitions, view API docs, and step into library code while debugging.
3. **Maven consumers** rely on the POM for dependency resolution and basic metadata; Maven does not read <code>.module</code> files for variant selection.
4. **Gradle consumers** can use Gradle Module Metadata when published and accepted by the client, preserving variant, dependency constraint, and capability details that Maven POMs cannot fully express.

Publishing complete assets makes a library much easier to consume, yet **does not automatically mean source code, licenses, or dependencies are cleared for disclosure**. Before pushing sources or Javadoc to Nexus, classify internal vs. public content per organizational policy.

## 3. How a Maven Publication Flows Through Nexus

~~~mermaid
flowchart LR
    S["Source code + Gradle build script"] --> G["Gradle java-library, maven-publish"]
    G --> B["jar / sourcesJar / javadocJar"]
    G --> M["POM / Gradle Module Metadata"]
    B --> P["Gradle publication mavenJava"]
    M --> P
    P --> H["Nexus maven2 hosted"]
    H --> C["Maven / Gradle consumer"]
    H --> DB[("Metadata database")]
    H --> BS[("Blob store payload")]
~~~

**Nexus hosted** receives artifacts published by the organization; **proxy** fetches and caches libraries from Maven Central or upstream sources; **group** exposes a unified read endpoint. Publications must be pushed to **hosted**, while consumers read from hosted or an appropriate group. Never point Gradle publishing to a group repository meant only for dependency resolution.

Nexus stores metadata and binaries in its database and blob store, while Gradle is responsible for building the POM, sources/Javadoc archives, and extra metadata. Nexus does not generate Javadoc or infer licenses automatically for a library.

## 4. Preparing the Project and Nexus

Before configuring Gradle, confirm:

1. **The project is a Java library** following Gradle source layout (e.g., <code>src/main/java</code>) with a reliable Gradle Wrapper.
2. **Gradle and JDK compatibility** with Java toolchains, plugins, and the CI environment. Use the project's Wrapper instead of relying on arbitrary Gradle installs on runners.
3. **Nexus has Maven 2 hosted repositories**, such as <code>maven-snapshots</code> (Snapshot version policy) and <code>maven-releases</code> (Release version policy).
4. **The CI account** holds upload rights on the exact target repository, including add/edit rights when updating snapshot metadata; consumer accounts need only read access.
5. **HTTPS/TLS and durable storage** are configured; database, blob store, and backups operate per operational policy.
6. **Licenses, SCM, and maintainer info** have been reviewed; never paste an open-source license just to satisfy validation.

In practice, Nexus stores multiple packages sharing the Maven format. Publishing Javadoc and sources is not always technically mandatory for every Nexus hosted repo, though organizational release policies or external targets like Maven Central may require specific metadata or signing. This lesson focuses on **Nexus hosted**, while pointing out metadata needed if distributing externally later.

## 5. Complete Kotlin DSL Configuration with maven-publish

Assuming the project uses <code>build.gradle.kts</code>, the snippet below provides a reference configuration for modern Gradle supporting the Java plugin, <code>maven-publish</code>, and <code>withSourcesJar</code>/<code>withJavadocJar</code>.

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.example"
version = "1.3.0-SNAPSHOT"

base {
    archivesName.set("catalog-client")
}

java {
    // Register sourcesJar task and attach the sources JAR to the Java component.
    withSourcesJar()

    // Register javadocJar task and attach the Javadoc JAR to the Java component.
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            // Pull binary, sources, Javadoc, and dependency metadata
            // from the Java component; avoid manually re-attaching secondary artifacts.
            from(components["java"])

            artifactId = "catalog-client"

            pom {
                name.set("Catalog Client")
                description.set("Client library for communicating with the catalog service.")
                url.set("https://git.example.internal/platform/catalog-client")

                licenses {
                    license {
                        // Example: use only if this is genuinely the project's license.
                        name.set("The Apache License, Version 2.0")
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
                    url.set("https://git.example.internal/platform/catalog-client")
                    connection.set(
                        "scm:git:https://git.example.internal/platform/catalog-client.git"
                    )
                }
            }
        }
    }

    repositories {
        maven {
            name = "nexus"

            // Select the hosted repo matching the version type using a real HTTPS endpoint.
            url = uri(
                if (project.version.toString().endsWith("-SNAPSHOT"))
                    "https://nexus.example.internal/repository/maven-snapshots/"
                else
                    "https://nexus.example.internal/repository/maven-releases/"
            )

            credentials {
                // CI supplies values from its secret store.
                username = providers.environmentVariable("NEXUS_USERNAME").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
    }
}
~~~

**Key points:**

- The <code>java-library</code> plugin provides the Java component (typically <code>components["java"]</code>) so Gradle publishes API/runtime dependencies under the component model.
- <code>maven-publish</code> provides <code>publishing.publications</code>, <code>MavenPublication</code>, and publish tasks.
- <code>withSourcesJar()</code> creates/attaches the <code>sources</code> classifier artifact; <code>withJavadocJar()</code> creates/attaches the <code>javadoc</code> classifier artifact.
- <code>from(components["java"])</code> binds the **Java software component** to the publication, publishing the binary, registered secondary artifacts, and dependency metadata together.
- <code>pom { ... }</code> adds descriptive metadata. Replace example licenses and SCM fields with real approved values.
- The target URL is chosen by version: snapshots go to hosted snapshots, releases to hosted releases.
- Credentials come from CI environment variables. Never store passwords in committed Gradle scripts.

**Do not call both <code>withSourcesJar()</code> and <code>artifact(tasks.sourcesJar)</code> on the same publication** when the Java component already exposes the sources variant; doing so causes duplicate classifier errors or publication failures. If a project does not use a standard Java component, attachment differs depending on the plugin in use.

### Why Not Just Publish a Single JAR Manually?

Writing <code>artifact(tasks.jar)</code> without <code>from(components["java"])</code> may upload the binary to Nexus, but omits the Java component's full dependency and variant metadata. Consumers will not know which dependencies the library requires, or metadata will drift from the build. Always use the component model when packaging via the Java/Java Library plugin.

## 6. Equivalent Groovy DSL Version

If the project uses <code>build.gradle</code>, the corresponding syntax is:

~~~groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.3.0-SNAPSHOT'

base {
    archivesName = 'catalog-client'
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'catalog-client'

            pom {
                name = 'Catalog Client'
                description = 'Client library for communicating with the catalog service.'
                url = 'https://git.example.internal/platform/catalog-client'
                licenses {
                    license {
                        name = 'The Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0.txt'
                    }
                }
                developers {
                    developer {
                        id = 'platform-team'
                        name = 'Platform Team'
                    }
                }
                scm {
                    url = 'https://git.example.internal/platform/catalog-client'
                    connection = 'scm:git:https://git.example.internal/platform/catalog-client.git'
                }
            }
        }
    }
    repositories {
        maven {
            name = 'nexus'
            url = uri(project.version.toString().endsWith('-SNAPSHOT')
                ? 'https://nexus.example.internal/repository/maven-snapshots/'
                : 'https://nexus.example.internal/repository/maven-releases/')

            credentials {
                username = System.getenv('NEXUS_USERNAME')
                password = System.getenv('NEXUS_PASSWORD')
            }
        }
    }
}
~~~

These two samples are **mutually exclusive alternatives**; use only the one matching your project's DSL. If a project already defines a <code>publishing</code> block, merge settings into the existing publication rather than accidentally declaring two publications with identical coordinates.

## 7. How Sources JAR and Javadoc JAR Are Built

With the Java plugin, Gradle provides these tasks:

| Task | Produces | When Used |
|---|---|---|
| <code>jar</code> | Binary JAR with classes/resources | Main artifact compiled or run against by consumers |
| <code>sourcesJar</code> | JAR containing source files from the main source set | For IDEs to browse code, set breakpoints, inspect APIs |
| <code>javadoc</code> | HTML Javadoc from source code | Generates API documentation pages |
| <code>javadocJar</code> | Archive packaging output of the <code>javadoc</code> task | For IDEs or doc servers to download as a single archive |

Run locally or in CI:

~~~bash
./gradlew --no-daemon clean jar sourcesJar javadocJar
~~~

With archive name <code>catalog-client</code>, release outputs look like:

~~~text
build/libs/
  catalog-client-1.3.0.jar
  catalog-client-1.3.0-sources.jar
  catalog-client-1.3.0-javadoc.jar
~~~

For <code>1.3.0-SNAPSHOT</code>, local filenames keep the <code>-SNAPSHOT</code> suffix. When uploaded to a Maven hosted repo, snapshot metadata and unique versions may produce timestamped filenames on the server. Never guess exact server filenames from local build filenames.

### Verifying Archive Contents

Use the JDK's built-in tool:

~~~bash
jar tf build/libs/catalog-client-1.3.0-SNAPSHOT-sources.jar
jar tf build/libs/catalog-client-1.3.0-SNAPSHOT-javadoc.jar
~~~

The sources JAR should contain expected source files such as <code>com/example/catalog/Client.java</code>. The Javadoc JAR should contain HTML pages, an index file, and Javadoc assets. If an archive is empty, inspect source sets, task inputs, and Javadoc generation output.

**Javadoc does not write good documentation automatically.** It builds pages from API signatures and existing doc comments. Review public API descriptions, cross-links, character encoding, and unresolved type warnings.

### When the Javadoc Task Fails

Common causes include incompatible JDK toolchains, broken Javadoc references, missing classpath entries, or malformed HTML/syntax in comments. Do not globally ignore Javadoc errors by default, as that can ship incomplete or broken documentation archives. Inspect stderr first, re-run the <code>javadoc</code> task directly, and fix the offending code, comments, or toolchain config.

## 8. What Metadata Does the POM Contain?

Gradle generates a Maven POM during publishing. Beyond <code>groupId</code>, <code>artifactId</code>, <code>version</code>, <code>packaging</code>, and component dependencies, the POM can include:

| POM Field | Purpose | Recommended Source |
|---|---|---|
| <code>name</code> | Human-readable library name | Approved project/software name |
| <code>description</code> | Functionality and scope | Concise summary free of sensitive details |
| <code>url</code> | Project homepage or guide | Real URL accessible to intended consumers |
| <code>licenses</code> | Terms governing the release | Actual license verified by legal/governance owners |
| <code>developers</code> | Maintainers/owners | Responsible team or contact |
| <code>scm</code> | Source code location and repo info | Accurate URL/connection matching data classification |
| <code>dependencies</code> | Libraries consumers must resolve | Derived from Java component API/implementation mapping |

**Never put internal Git URLs into a public package's POM if those URLs are confidential.** Likewise, seeing Apache-2.0 in an example does not authorize tagging an internal proprietary package with that license.

### API Dependencies vs. Implementation Dependencies

The <code>java-library</code> plugin separates dependencies exposed through the public API from internal-only dependencies:

~~~kotlin
dependencies {
    api("org.example:public-api:1.2.0")
    implementation("org.example:internal-helper:3.0.0")
}
~~~

These coordinates are **placeholders** to illustrate scope mapping. With a standard Java component, Gradle maps <code>api</code> dependencies to Maven <code>compile</code> scope and <code>implementation</code> dependencies to <code>runtime</code> scope in the POM. Maven consumers resolve dependencies via those scopes, while Gradle consumers can additionally read variant details from Gradle Module Metadata.

A frequent mistake is writing a library whose public method returns a type from a dependency declared as <code>implementation</code>. Consumers resolving via the POM may lack that API type on their compile classpath. Audit your public API surface, declare exposed dependencies as <code>api</code>, and inspect the generated POM.

## 9. How Gradle Module Metadata Differs from Maven POM

Gradle Module Metadata is typically published with a <code>.module</code> extension and captures richer details than a POM about publication **variants**, attributes, dependency constraints, and capabilities. With <code>from(components["java"])</code>, modern Gradle generates this metadata and links it from the POM.

| Criterion | Maven POM | Gradle Module Metadata |
|---|---|---|
| Primary consumer | Maven and Maven-compatible tools | Gradle supporting Gradle metadata model |
| Dependencies | Coordinates, scopes, standard Maven fields | Per-variant dependencies and rich constraints |
| Sources/Javadoc classifiers | Companion assets next to POM in Maven repo | Can describe documentation variants attached to Java component |
| Format | XML (<code>.pom</code>) | JSON (<code>.module</code>) |
| Standalone replacement? | No | Do not assume all consumers understand <code>.module</code> |

To support both Maven and Gradle clients, most projects **keep both POM and Gradle Module Metadata**. If Nexus or consumers enforce policies regarding <code>.module</code> files, check asset serving and publication settings rather than disabling metadata arbitrarily upon seeing an unfamiliar file.

When dependency constraints, custom variants, or feature variants are used, a plain Maven POM cannot express everything Gradle relies on. If company policy mandates POM-only publications, test both Maven and Gradle consumers and accept the limitations of the chosen metadata format.

## 10. Inspecting Metadata Before Uploading to Nexus

Gradle creates metadata tasks for publication <code>mavenJava</code>:

~~~bash
./gradlew --no-daemon \
  generatePomFileForMavenJavaPublication \
  generateMetadataFileForMavenJavaPublication
~~~

In modern Gradle, generated files typically appear at:

~~~text
build/publications/mavenJava/
  pom-default.xml
  module.json
~~~

Output paths depend on the task and Gradle version; confirm via build logs or task descriptions if customized. Note that <code>module.json</code> is the **local** output filename of the metadata task, while the file uploaded to the Maven repository usually carries the <code>.module</code> extension.

What to check in <code>pom-default.xml</code>:

1. **Accurate GAV:** groupId, artifactId, and version match the intended artifact.
2. **Sensible dependency scopes:** no missing API dependencies and no unintended leaked dependencies.
3. **Valid metadata:** name, description, license, developers, and SCM follow policy.
4. **No secrets:** no tokens, passwords, credentialed URLs, or out-of-scope internal details.
5. **Traceable version info:** generated POM ties back to a specific commit and CI run.

In <code>module.json</code>, inspect variants, dependencies, and constraints. Successful metadata generation proves Gradle can build the files, **not that Nexus accepts them or consumers can download them**; still verify against the live endpoint.

## 11. Publish Locally First, Then Publish to Nexus

### Step 1 — Test the Publication in the Local Maven Repository

Before writing to a live Nexus repo, run:

~~~bash
./gradlew --no-daemon clean test publishToMavenLocal
~~~

The <code>publishToMavenLocal</code> task publishes to the **Maven local repository**, usually <code>~/.m2/repository</code>. This is distinct from the **Gradle dependency cache**. Local publishing lets you inspect artifacts, sources, Javadoc, POM, and metadata before requesting write credentials to Nexus.

Example output location:

~~~text
~/.m2/repository/com/example/catalog-client/1.3.0-SNAPSHOT/
  catalog-client-1.3.0-SNAPSHOT.jar
  catalog-client-1.3.0-SNAPSHOT-sources.jar
  catalog-client-1.3.0-SNAPSHOT-javadoc.jar
  catalog-client-1.3.0-SNAPSHOT.pom
  catalog-client-1.3.0-SNAPSHOT.module   (if enabled)
~~~

Do not treat local results as proof of a server publish. It is strictly a fast local packaging/metadata sanity check.

### Step 2 — Publish to Nexus Hosted

For publication <code>mavenJava</code> and Gradle repository <code>name = "nexus"</code>, the generated task is typically named:

~~~bash
# Run on a runner injected with NEXUS_USERNAME/NEXUS_PASSWORD.
./gradlew --no-daemon clean test \
  publishMavenJavaPublicationToNexusRepository
~~~

Running <code>./gradlew publish</code> publishes **all publications to all declared repositories**. In CI, invoking the **specific task** lowers the risk of pushing artifacts to unintended targets when multiple repositories exist.

<code>publish</code> and targeted publish tasks depend on tasks needed to produce attached artifacts—so sources and Javadoc JARs are built automatically when needed. However, **Gradle does not automatically force all tests to run simply because publish was invoked**. Always chain required quality tasks such as <code>test</code>, static analysis, or license checks prior to publishing.

### Step 3 — Check Logs and Verify Remote Artifacts

Inspect task output, repository URLs, and upload logs. Then open Nexus **Browse** or **Search** on the target hosted repository and find <code>com.example:catalog-client:1.3.0-SNAPSHOT</code>.

For release <code>1.3.0</code>, typical Nexus contents:

~~~text
repository: maven-releases
path: com/example/catalog-client/1.3.0/

catalog-client-1.3.0.jar
catalog-client-1.3.0-sources.jar
catalog-client-1.3.0-javadoc.jar
catalog-client-1.3.0.pom
catalog-client-1.3.0.module  (if publication emits metadata)
~~~

For snapshots, <code>maven-metadata.xml</code> and unique timestamps/build numbers may produce different filenames on disk than the logical name. Use server metadata to locate exact assets. Never declare an upload complete purely because Gradle logged <code>BUILD SUCCESSFUL</code>; verify downloadability with a read-scoped account.

## 12. Verifying JAR Contents and Metadata After Publish

Once Nexus accepts a publication, verification should confirm at least:

| Check | Expected Result |
|---|---|
| **Binary JAR** | Downloadable and byte-identical to the built artifact |
| **Sources JAR** | Has classifier <code>sources</code>, downloadable, contains expected source files |
| **Javadoc JAR** | Has classifier <code>javadoc</code>, downloadable, contains matching HTML/docs |
| **POM** | Accurate GAV, dependencies, description/license/SCM, and scopes |
| **Module metadata** | If generated, <code>.module</code> file downloads with valid variants/dependencies |
| **Permissions** | Publisher writes only to target hosted; consumers read; anonymous access aligns with policy |
| **Traceability** | Commit/CI run, version, repository, and checksum/digest recorded |

### Download Checksum Verification

Example when holding read access to a **release** and using a valid URL:

~~~bash
sha256sum build/libs/catalog-client-1.3.0.jar

curl --fail --silent --location --show-error \
  -o /tmp/catalog-client-1.3.0-from-nexus.jar \
  "https://nexus.example.internal/repository/maven-releases/com/example/catalog-client/1.3.0/catalog-client-1.3.0.jar"

sha256sum /tmp/catalog-client-1.3.0-from-nexus.jar
~~~

This <code>curl</code> example assumes a readable endpoint; for private repositories, supply authentication through an approved secure mechanism without embedding passwords directly in URLs or logs. Only compare checksums of the **same artifact type**—never compare a sources JAR checksum against a binary JAR.

To compare two files byte-for-byte directly:

~~~bash
cmp -s build/libs/catalog-client-1.3.0.jar \
  /tmp/catalog-client-1.3.0-from-nexus.jar
~~~

Exit code 0 confirms identical bytes. If they differ, check build version, pipeline run, downloaded asset, and whether an overwrite occurred on the same version. **Metadata and checksums must be captured from the exact same build**, especially for continuously updated snapshots.

### Verifying with a Maven or Gradle Consumer

A Maven consumer resolves via the POM; a Gradle consumer can leverage module metadata. Test both when a library serves diverse teams:

~~~kotlin
// Consumer settings.gradle.kts or build.gradle.kts (per project structure)
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")
    }
}

dependencies {
    implementation("com.example:catalog-client:1.3.0")
}
~~~

This snippet illustrates consumer setup and must live inside a valid project block. If the repository requires authentication, configure credentials securely. Avoid false confidence from stale local Gradle caches; test on a fresh runner/cache or clean test environment.

## 13. Additional Cases: Kotlin, Multi-Module, and Custom Artifacts

### Kotlin/JVM Projects

With the <code>org.jetbrains.kotlin.jvm</code> plugin, Java component creation and sources/Javadoc packaging depend on plugin versions. **Do not assume Javadoc is generated automatically from Kotlin sources the same way JavaDoc processes Java code.** Kotlin projects often need Dokka or an appropriate doc generator to build Javadoc-style HTML/JARs; inspect the chosen plugin and attach outputs to the right publication.

When pairing Gradle Kotlin/JVM with a Java component, confirm whether <code>sourcesJar</code> packages both Kotlin and Java sources properly. If adding a custom <code>Jar</code> task for documentation, attach only one artifact with classifier <code>javadoc</code> to the publication.

### Multi-Module Projects

A build containing <code>:catalog-api</code>, <code>:catalog-client</code>, and <code>:catalog-model</code> must decide **which modules are published libraries**. Avoid accidentally publishing a root aggregator with no meaningful artifact. Every published module must have a unique GAV and bind its own component properly.

Shared settings like <code>group</code>, <code>version</code>, licenses, and repository credentials can live in convention plugins or shared build logic. Still, inspect **each module's** generated output before pushing to hosted, as individual modules may apply different plugins or variants.

### Auxiliary Artifacts Beyond Sources and Javadoc

Organizations may attach cryptographic signatures, SBOMs, checksum attestations, or release notes per policy. These files do not appear automatically simply by applying <code>maven-publish</code>; they require dedicated generator tasks/plugins, explicit publication attachments, and clear storage/retrieval rules.

When using the Gradle Signing Plugin, verify real signing keys, secret management policies, and target repository requirements. **Checksums only prove content matches a reference hash; signatures/provenance establish origin along a trust chain.** Internal Nexus repos do not automatically require signatures on every artifact; requirements differ from public repositories.

## 14. Controlled CI/CD Integration Practices

A pipeline can execute:

~~~mermaid
flowchart TD
    A["Checkout commit / Gradle Wrapper"] --> B["Build + test + quality checks"]
    B --> C["jar, sourcesJar, javadocJar"]
    C --> D["Generate POM + module metadata"]
    D --> E["Inspect contents and policy"]
    E --> F["Publish to Nexus maven2 hosted"]
    F --> G["Re-download artifacts + verify checksums"]
    G --> H["Record release metadata / CI result"]
~~~

Command-level stage illustration (Bash):

~~~bash
# Record commit hash to tie the build back to source.
git rev-parse HEAD

# Run mandatory checks before publishing.
./gradlew --no-daemon clean test jar sourcesJar javadocJar

# Inspect generated metadata for the Maven publication.
./gradlew --no-daemon \
  generatePomFileForMavenJavaPublication \
  generateMetadataFileForMavenJavaPublication

# Run in a job injected with credentials by the CI secret store.
./gradlew --no-daemon \
  publishMavenJavaPublicationToNexusRepository
~~~

In production, pipelines also run static analysis, vulnerability/license scans, or manual approvals per policy. The commands above show the publish flow—**they do not inherently enforce quality gates**.

### Why Separate Snapshots from Releases?

| Property | Snapshot | Release |
|---|---|---|
| Version | <code>1.3.0-SNAPSHOT</code> | <code>1.3.0</code> |
| Target hosted repo | <code>maven-snapshots</code> | <code>maven-releases</code> |
| Retention | Typically short-term, conditional cleanup | Protected for active deployments and rollbacks |
| Immutability | Metadata and versions can change | Should prohibit overwrites |
| Traceability | Record timestamped artifact / CI run | Record GAV with checksums and approvals |

Nexus repository policies should reflect this separation. Disable arbitrary redeploy for releases; allow valid snapshot updates and metadata refreshes paired with cleanup policies to cap disk growth. All CI publishers should use dedicated tokens with least-privilege access.

## 15. Troubleshooting Publishing Sources, Javadoc, and Metadata

| Symptom | Likely Cause | Check / Fix |
|---|---|---|
| Only binary JAR in Nexus | <code>withSourcesJar</code>/<code>withJavadocJar</code> omitted, or publication bypasses Java component | Check <code>publishing.publications</code>, task outputs, and publication artifacts |
| Sources JAR empty or missing files | Customized source sets, mixed Kotlin/Java project, wrong input dir | Inspect with <code>jar tf</code>; verify source sets and plugins |
| Javadoc JAR not generated | <code>javadoc</code> task failed, incompatible JDK, missing classpath | Run Javadoc directly, read logs, fix root cause before publish |
| POM lacks expected dependencies | Manual JAR attachment without <code>from(components["java"])</code>; wrong <code>api</code>/<code>implementation</code> | Open <code>pom-default.xml</code>, compare scopes and effective dependencies |
| POM has wrong license/SCM | Sample metadata left unedited or overridden by convention plugin | Verify owners, accurate info, and generated POM |
| Gradle consumer reports incompatible variants | Variant metadata or Gradle attributes mismatch | Check <code>module.json</code>, variants, resolution logs, and plugins |
| Publication fails with duplicate classifier | Sources/Javadoc attached twice | Remove manual attachment when Java component already includes them |
| Publish hits HTTP 401/403 | Missing credentials, missing add/edit role, or wrong endpoint | Confirm hosted URL, CI account, Nexus roles, and CI secrets |
| Publish hits HTTP 400/405/409 | Version/deployment policy, proxy/group URL used, asset already exists | Check release/snapshot version and hosted repository config |
| JAR downloads yet <code>.module</code> is missing | Metadata generation disabled or endpoint failed to serve asset | Check generate task, upload logs, and repository policies |
| Gradle or Maven consumers still get old version | Stale cache/snapshot metadata, group missing hosted member | Check group membership, snapshot update policy, and live requests |
| Component visible in UI yet archive download fails | Blob store/read permission/metadata inconsistency | Test live download, read Nexus logs, verify checksums and storage |

### Recommended Investigation Order

1. Confirm the project runs with a compatible Gradle Wrapper, Java/JDK, and plugins.
2. Verify the publication has the expected name and uses the Java component.
3. Inspect **binary, sources, Javadoc**, and POM/module metadata outputs on the build agent.
4. Confirm exact repository URL, version policy, and CI role in Nexus.
5. Correlate Gradle logs with Nexus repository logs by timestamp and HTTP status.
6. Re-download each real asset, compare checksums, then test Maven and Gradle consumers.

Never fix errors by giving CI admin rights, disabling authentication, editing files directly inside the blob store, or wiping databases. Such actions corrupt audit trails, backups, and reliable artifact rollbacks.

## 16. Practical Scenario: Shared Library Across Multiple Teams

**Context:** the Platform team provides <code>com.example:catalog-client</code> to three Java/Gradle teams. IDEs need sources for debugging; operations wants Javadoc documentation; build teams need compatible Maven dependency resolution; DevOps requires release traceability.

**Exercise:**

1. Set up a Gradle Java Library project with <code>src/main/java</code> and <code>src/test/java</code>.
2. Configure <code>java-library</code>, <code>maven-publish</code>, <code>withSourcesJar()</code>, and <code>withJavadocJar()</code>.
3. Define publication <code>mavenJava</code> from <code>components["java"]</code> with approved GAV and POM metadata.
4. Build version <code>1.3.0-SNAPSHOT</code> and inspect all three JARs using <code>jar tf</code>.
5. Generate the POM and Gradle Module Metadata; verify dependency scopes and license/SCM fields.
6. Publish to the Maven local repository and verify every expected file appears.
7. Inject Nexus credentials via CI environment variables and publish to the hosted snapshot URL.
8. Using clean-environment Maven and Gradle consumers, resolve the dependency, sources, and Javadoc (where supported by the client).
9. Verify with a read-only account: downloads succeed while publish is denied; anonymous access cannot read internal snapshots if policy forbids it.
10. Record the commit, CI run, GAV, actual filenames in Nexus, checksums, and verification results.

**Completion criteria:** Nexus holds binary + sources + Javadoc + POM (and module metadata if generated); re-downloaded bytes match the build; consumers resolve dependencies; sources/Javadoc contain real content; and permissions follow policy.

### Self-Check Questions

1. Why can uploading a binary JAR without a POM/metadata prevent consumers from resolving dependencies accurately?
2. Which classifiers do <code>withSourcesJar()</code> and <code>withJavadocJar()</code> attach?
3. Why should <code>from(components["java"])</code> be preferred over attaching a single JAR with <code>artifact(...)</code>?
4. How do a POM and Gradle Module Metadata differ and complement each other?
5. In a Gradle Java Library, how do <code>api</code> and <code>implementation</code> affect the POM?
6. Why must license and SCM fields be verified before publishing sources?
7. Why does running <code>publish</code> not replace full CI/CD quality gates?
8. What scenarios cause sources/Javadoc to exist in Maven local yet fail to download from Nexus?

## 17. Pre-Publish Checklist

- [ ] Project uses a compatible Gradle Wrapper, plugins, and JDK.
- [ ] Binary, sources, and Javadoc JARs exist and each archive's contents have been verified.
- [ ] Publication uses the Java component with no duplicate classifier attachments.
- [ ] POM has accurate GAV, dependency scopes, and name/description/license/SCM metadata.
- [ ] Gradle Module Metadata is checked when consumers rely on variants/constraints.
- [ ] <code>publishToMavenLocal</code> tested and assets inspected.
- [ ] Target Nexus repo is Maven 2 hosted with matching version/deployment policies.
- [ ] CI credentials come from secret store, least-privilege, over valid HTTPS.
- [ ] Published successfully and re-downloaded binary, sources, Javadoc, POM, and module metadata.
- [ ] Checksums match the exact build; commit, CI run, and artifact coordinates recorded.
- [ ] Snapshots have suitable retention; releases are protected against unauthorized overwrites.
- [ ] Tested with Maven or Gradle consumers in an environment free of stale caches.

A complete publication ensures Nexus stores not just a raw JAR file, but **source code, API documentation, and essential metadata** for downstream consumption. Combining clean Gradle configuration, hosted repositories, artifact checks, and least-privilege CI/CD credentials enables consistent distribution and full traceability back to source.

## 18. Official Documentation References

1. [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, POM generation, and publish tasks.
2. [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): Java component, api/implementation dependencies.
3. [Gradle — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, JAR, Javadoc, and Java tasks.
4. [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): variants and enhancements over Maven POMs.
5. [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): signing publications when policy requires.
6. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): managing Maven hosted/proxy/group repositories and related policies.

When deploying to real projects, cross-check your running Gradle version, plugin versions, Java/Kotlin toolchains, and Nexus version/edition. Examples illustrate principles and do not replace version-specific documentation or organizational release policies.
