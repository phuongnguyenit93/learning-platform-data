# Combining Signing with Publications to Be Released

## 1. Why must signatures be attached to the right publication?

A JVM project can produce multiple outputs from the same build: primary JAR, sources JAR, Javadoc JAR, BOM, plugin marker, or artifacts with classifiers. When releasing to Maven Central, every deployed artifact and POM must have a corresponding OpenPGP signature. If only the primary JAR is signed while skipping the POM or sources JAR, the publication set has incomplete signatures; if a separate runtime configuration is signed and you forget to attach the signatures to the publication, consumers may not receive the accompanying `.asc` files.

In the **Publishing with Gradle** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson focuses on how to combine the Gradle Signing Plugin with the publications to be released. We will distinguish signer configuration from the target being signed, select the right publications, supply keys securely to the build, and verify signatures before uploading.

After this lesson, you will be able to:

- Explain the roles of `maven-publish` and `signing` in a release workflow.
- Sign a `MavenPublication` so that signatures are attached to the right publication.
- Select one, multiple, or all publications to be released.
- Understand per-publication signing tasks, such as `signMavenJavaPublication`, and their dependency relationship with publish tasks.
- Configure in-memory OpenPGP keys or use a GnuPG agent.
- Require signing only in release builds while still failing if a release lacks key credentials.
- Inspect the POM, JAR, sources, Javadoc, and `.asc` signatures in a staging repository.
- Distinguish signing a publication from the upload mechanism to the Central Publisher Portal.

## 2. Publication, artifact, and signatory

Before configuring, distinguish the components:

| Concept | Meaning in Gradle |
| --- | --- |
| **Artifact** | A distributed file, such as a JAR, sources JAR, Javadoc JAR, or attached file with a classifier |
| **Publication** | Describes a release unit: Maven coordinates, artifacts, POM, and related metadata |
| **Repository** | Destination receiving the publication, such as an internal Maven repository or staging directory |
| **Signatory** | Identity/key used to generate digital signatures |
| **Signature artifact** | OpenPGP signature file, typically with the `.asc` suffix, generated for an artifact or metadata |

`maven-publish` creates publications and publishing tasks. `signing` provides the OpenPGP mechanism and needs to know two things: **which key to use for signing** and **which publications need to be signed**. These two configurations are independent. Having a valid key without calling `sign(...)` will not automatically sign publications; selecting a publication to sign without supplying a key prevents the signing task from generating signatures when required.

The Gradle Signing Plugin currently supports OpenPGP signatures, which is the signature format required by Maven Central. The plugin can sign a publication's artifacts and metadata, including the Maven POM and Gradle Module Metadata when they belong to the publication.

## 3. Declaring the publication before signing

For a standard Java library, create a publication using `maven-publish`. Kotlin DSL example in `build.gradle.kts`:

```kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

group = "com.example.platform"
version = "1.4.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "report-core"

            pom {
                name = "Report Core"
                description = "Core APIs for generating and validating reports on the JVM."
                url = "https://example.com/platform/report-core"
            }
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository"))
        }
    }
}
```

This is a local directory-based Maven repository for inspecting outputs. The coordinates and URLs are examples only. `withSourcesJar()` and `withJavadocJar()` add sources/Javadoc to the Java component; `from(components["java"])` brings the component and its artifacts into the `mavenJava` publication.

The Maven Publish Plugin generates the POM from publication information, including GAV, dependencies, and configured metadata. The publication is named `mavenJava`, so Gradle creates the POM generation task `generatePomFileForMavenJavaPublication` and publish tasks named after the publication and repository.

**Complete the publication configuration before calling `sign(...)`.** If the project attaches additional classifiers or custom artifacts, add them to the publication before configuring signing so signatures cover the exact set of released files.

## 4. Signing a specific publication

After creating the publication, add:

```kotlin
signing {
    sign(publishing.publications["mavenJava"])
}
```

This instructs the Signing Plugin to sign the publishable artifacts and metadata in `mavenJava`. Gradle creates the task:

```bash
./gradlew signMavenJavaPublication
```

The signing task builds the required artifacts if they have not been created yet, generates signatures, and places the signature files alongside the corresponding files. Example output may include:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc
report-core-1.4.0.jar
report-core-1.4.0.jar.asc
report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

The actual list depends on the artifacts included in the publication. If the project has additional classifiers, such as `tests`, corresponding signatures also need to be generated for those artifacts.

### Why sign a publication instead of just signing the JAR?

Gradle allows signing a configuration or the output of a specific task. However, when the goal is Maven publishing, signing the publication directly has an important advantage: the signatures are added to the corresponding publication and published alongside the other artifacts.

| Call | Scope |
| --- | --- |
| `sign(publishing.publications["mavenJava"])` | Signs the artifacts and metadata belonging to that Maven publication |
| `sign(configurations.runtimeElements.get())` | Signs artifacts of the runtime configuration; signatures are placed into the `signatures` configuration |
| `sign(tasks["someArchiveTask"])` | Signs the archive produced by a specific task |

When signing a separate configuration or task, do not assume signatures are automatically attached to the Maven publication. If the release is modeled using `MavenPublication`, sign that publication directly so Gradle includes the signatures in the exact set of files to be published.

## 5. Signing multiple publications in the same project

A project may declare multiple publications, for example:

- `mavenJava`: primary JVM library.
- `pluginMaven`: plugin artifact.
- `bom`: BOM managing versions.
- `sourcesOnly`: a separate publication for a special artifact set if the project truly needs one.

If only certain publications go to a public repository, specify them explicitly:

```kotlin
signing {
    sign(
        publishing.publications["mavenJava"],
        publishing.publications["bom"]
    )
}
```

The Signing DSL supports passing multiple publications. You can pass `publishing.publications` to sign all publications:

```kotlin
signing {
    sign(publishing.publications)
}
```

Or filter by name:

```kotlin
signing {
    sign(
        publishing.publications.matching {
            it.name in setOf("mavenJava", "pluginMaven", "bom")
        }
    )
}
```

Only use sign-all when every publication in the container falls within the release scope requiring signatures. A build might create publications for testing, internal repositories, or intermediate workflows; signing all of them does not automatically make them artifacts meant for public release. Maintaining an approved list of publications gives exact control over what gets released.

## 6. How are signing tasks wired to publish tasks?

When calling `sign(publishing.publications["mavenJava"])`, Gradle creates the `signMavenJavaPublication` task. Publish tasks for that publication are wired to depend on the signing task. Therefore, when running a publish task, Gradle executes signing first and then sends the publication along with its signatures to the repository.

Example with the `staging` repository in the configuration above:

```bash
# Generate signatures for independent inspection
./gradlew signMavenJavaPublication

# Publish the signed publication to the file-based staging repository
./gradlew publishMavenJavaPublicationToStagingRepository

# Publish all publications to all declared repositories
./gradlew publish
```

Dependency diagram:

```mermaid
flowchart TD
    A["compile / jar / sourcesJar / javadocJar"] --> B["generatePomFileForMavenJavaPublication"]
    A --> C["signMavenJavaPublication"]
    B --> C
    C --> D["publishMavenJavaPublicationToStagingRepository"]
    D --> E["publish"]
```

The actual task graph may contain additional tasks for metadata generation, verification, or packaging. The key point is that the publish task of a signed publication waits for the signing task to complete. There is no need to manually add `dependsOn("signMavenJavaPublication")` to the publish task in a standard configuration; the Signing Plugin already establishes this relationship.

You can preview the task graph:

```bash
./gradlew publishMavenJavaPublicationToStagingRepository --dry-run
```

`--dry-run` only displays planned tasks without generating signatures or publishing files. To inspect actual artifacts, run the signing task or publish to a local staging repository.

## 7. Providing OpenPGP keys to Gradle

The Signing Plugin needs a secret key to sign. Gradle supports two common approaches: loading an ASCII-armored key into the build's memory or invoking GnuPG to use the system's keyring/agent.

### 7.1. In-memory ASCII-armored key

For CI, you can put the exported ASCII-armored private key and passphrase into a secret store. Kotlin DSL:

```kotlin
signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

Gradle maps environment variables prefixed with `ORG_GRADLE_PROJECT_` to project properties. For example:

```text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
```

In CI, create two secrets with the corresponding names:

- `ORG_GRADLE_PROJECT_signingKey`: contents of the ASCII-armored private key.
- `ORG_GRADLE_PROJECT_signingPassword`: passphrase of the private key.

Do not place real values in `build.gradle.kts`, a committed `gradle.properties`, or on the command line. On a personal development machine, if a `gradle.properties` file is needed, store it in Gradle User Home and restrict access permissions. In CI, only provide secrets to protected release jobs; do not expose them to pull requests or jobs running untrusted code.

The `useInMemoryPgpKeys(signingKey, signingPassword)` method uses an ASCII-armored primary key. If the organization uses a signing subkey, choose a configuration compatible with the Gradle version in use and verify the output with GnuPG before releasing. Do not assume every overload or key format has identical compatibility across all versions.

### 7.2. Using the GnuPG agent

If the key is already managed in GnuPG's keyring and the environment has `gpg-agent`, you can instruct the Signing Plugin to use the GnuPG command:

```kotlin
signing {
    useGpgCmd()
    sign(publishing.publications["mavenJava"])
}
```

GnuPG must be installed on the build machine and the `gpg` command must be in `PATH`. The agent handles unlocking and passphrase entry according to the environment configuration. You can specify the key via the `signing.gnupg.keyName` property in Gradle User Home if the keyring contains multiple keys; avoid writing passphrases in plain text in build scripts.

Choose the method based on the environment:

| Environment | Common approach | What to control |
| --- | --- | --- |
| Workstation with GnuPG | `useGpgCmd()` | Keyring, agent, access permissions, and fingerprint |
| CI with secret store | `useInMemoryPgpKeys(...)` | Secrets granted only to release jobs and never printed to logs |
| CI with dedicated signing runner | `useGpgCmd()` | GnuPG installation, agent/keyring, and runner isolation |

The Gradle Signing Plugin defaults to a Java implementation of OpenPGP. `useGpgCmd()` switches to the GnuPG signatory, allowing the use of `gpg-agent`. See [Gradle Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html).

## 8. Requiring signing only on release builds

Some projects do not need to sign internal snapshots, but every public release must be signed. Gradle allows making the signing **requirement** conditional:

```kotlin
val isReleaseVersion = !version.toString().endsWith("-SNAPSHOT")

signing {
    setRequired {
        isReleaseVersion && gradle.taskGraph.hasTask("publish")
    }
    sign(publishing.publications["mavenJava"])
}
```

In the example, the condition is evaluated once Gradle knows the task graph. When running the aggregate `publish` task for a release, Gradle requires signatory credentials; if the key or passphrase is missing, the build cannot complete the signing step.

There is a distinction to understand: if the `required` condition evaluates to false but credentials are still configured, Gradle may still sign. If you want to skip signing tasks completely on snapshot builds, you can add an `onlyIf` condition to `Sign` tasks:

```kotlin
tasks.withType<Sign>().configureEach {
    onlyIf {
        isReleaseVersion
    }
}
```

When using specific named publish tasks instead of the aggregate `publish` task, the task graph condition must be adjusted to match the exact publish tasks invoked by the pipeline. Do not make the condition so loose that a release publication runs while signing is treated as optional.

The policy should be clear: internal snapshots may skip signing per project convention; releases targeting Maven Central must fail if valid signatures cannot be produced.

## 9. Verifying signatures and publications before uploading

### 9.1. Inspecting generated files

After running:

```bash
./gradlew signMavenJavaPublication
```

Inspect the output directory or staging repository. For a Maven publication, look for the corresponding `.asc` signature for:

- The generated POM.
- The primary JAR.
- The sources JAR.
- The Javadoc JAR.
- Any classifiers or additional artifacts included in the publication.

Example:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc
report-core-1.4.0.jar
report-core-1.4.0.jar.asc
report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

Filenames depend on GAV, classifiers, and the actual publication configuration. Do not just check that an `.asc` file exists; match each signature against its exact payload.

### 9.2. Verifying signatures with GnuPG

If the corresponding public key is in the keyring, verify each pair:

```bash
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
gpg --verify report-core-1.4.0.pom.asc report-core-1.4.0.pom
gpg --verify report-core-1.4.0-sources.jar.asc report-core-1.4.0-sources.jar
gpg --verify report-core-1.4.0-javadoc.jar.asc report-core-1.4.0-javadoc.jar
```

A `Good signature` result proves the cryptographic check succeeded with the public key used. You must still compare the full key fingerprint against the fingerprint published by the publisher through a trusted channel. A valid signature does not prove the key belongs to the right organization unless the key identity has been verified.

### 9.3. Inspecting checksums and extra files

The Gradle Maven Publish Plugin generates checksums for artifacts published to a Maven repository; `publishToMavenLocal` does not create checksum sidecars in the local Maven cache. If you want to inspect the complete output, use a `file://` Maven repository like `staging` in the example rather than relying solely on `mavenLocal()`.

Sonatype notes that some Gradle configurations generate additional checksums for the `.asc` files themselves. These checksums are usually unnecessary for Maven Central and can inflate the file count of a release. Inspect the file list after publishing to staging, keep the required artifacts/signatures/checksums, and review redundant sidecars against current Central requirements. See [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/).

## 10. Multi-project builds: signing in the exact publishing project

In a multi-module build, each subproject can have its own publication. The `signing` plugin is applied per project; declaring it in the root project does not automatically ensure every subproject's publications are signed.

Example:

```text
platform/
├── settings.gradle.kts
├── build.gradle.kts
├── api/
│   └── build.gradle.kts
├── core/
│   └── build.gradle.kts
└── bom/
    └── build.gradle.kts
```

If `api`, `core`, and `bom` are all released, each project needs:

1. A publication configured with accurate GAV and metadata.
2. `signing` applied to the project owning that publication.
3. Selection of the publications to be signed in that project.
4. Appropriate credentials in the release job.
5. Inspection of the combined bundle after all projects publish.

An internal convention plugin can be used to share signing logic across modules. Even then, the convention plugin must ensure publications already exist and only sign publications within the release scope. Do not simply apply the plugin at root and assume subproject publications automatically receive signing configuration.

## 11. Signing Plugin and Central Publisher Portal are two separate parts

Gradle `maven-publish` supports creating Maven publications and sending them to compatible Maven repositories. The Signing Plugin creates signatures and attaches them to publications. These two plugins do not constitute an official upload mechanism to the Central Publisher Portal.

According to current Sonatype documentation, **there is no official Gradle plugin released by Sonatype to publish directly to the Central Publisher Portal**. Sonatype lists JReleaser and several community plugins as options; community integrations are not officially supported by Sonatype. See [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

Therefore, the workflow is typically divided into:

1. Gradle creates publications and metadata.
2. The Gradle Signing Plugin signs the artifacts/POMs to be released.
3. The build verifies signatures, checksums, POMs, and file lists.
4. A Central Portal-compatible upload tool, such as JReleaser or a community plugin chosen by the organization, submits the bundle/deployment to the Portal.
5. The pipeline reads the validation result and confirms publication.

Do not configure legacy OSSRH endpoints as if they were the current Central Portal. Sonatype has migrated the release flow to the Central Publisher Portal; if migrating from OSSRH, use a compatible mechanism documented by Sonatype or a tool that supports the Portal.

## 12. Common errors and troubleshooting

| Symptom | Possible cause | Solution |
| --- | --- | --- |
| Task `signMavenJavaPublication` does not exist | Signing Plugin not applied or publication does not exist | Check `plugins { signing }`, `maven-publish`, and the publication name |
| Signing task runs but POM has no signature | Signed a task/configuration by mistake instead of the publication | Call `sign(publishing.publications["mavenJava"])` |
| Primary JAR has `.asc` but sources/Javadoc do not | Sources/Javadoc added afterward or do not belong to the signed publication | Add artifacts to the publication before calling `sign(...)`, then rerun the signing task |
| DSL mismatch | Using Groovy syntax in Kotlin DSL or vice versa | Use syntax matching `build.gradle` or `build.gradle.kts` |
| Signatory not found or missing credentials | CI did not receive secrets or property names are wrong | Check `ORG_GRADLE_PROJECT_signingKey`/`signingPassword`, do not print secrets to logs |
| Bad passphrase or GPG agent fails to unlock | Passphrase, agent, or keyring is not ready | Check GnuPG, agent, key name, and runner permissions |
| Good signature but publisher is unverified | Fingerprint not checked against a trusted source | Verify the full fingerprint through an independent channel |
| Publish task does not wait for signing task | Publication not passed to the Signing DSL | Sign the publication directly and inspect the task graph |
| Snapshot build fails due to missing key | Signing is required for all versions | Configure a clear release/snapshot policy |
| Release publish does not fail when key is missing | `required` condition does not recognize the right publish task | Adjust the predicate to match the actual task graph and test the release job |
| Many unnecessary `.asc.sha256` files | Plugin generates checksums for signatures | Check checksum configuration and current Central requirements |
| Portal upload fails even though Gradle publish task succeeds | Gradle task only publishes to the declared Maven repository, not meaning the Portal received a deployment | Use an appropriate uploader/Portal integration, read validation results, and confirm deployment status |

## 13. Self-check exercises

1. Why is `sign(publishing.publications["mavenJava"])` more appropriate than `sign(configurations.runtimeElements.get())` for Maven publishing?
2. A project has two publications `mavenJava` and `bom`, but only `mavenJava` is publicly released. What signing configuration would you write?
3. After calling `sign(publishing.publications["mavenJava"])`, does `publishMavenJavaPublicationToStagingRepository` need an explicit `dependsOn("signMavenJavaPublication")`? Explain.
4. CI has an ASCII-armored private key and passphrase. What names should the two Gradle Project Property environment variables use?
5. Why should `signingPassword` not be committed in the project's `gradle.properties`?
6. A release JAR has a valid `.asc` signature, but the POM has no `.asc`. Does the bundle fully meet signature requirements yet?
7. Sonatype states there is no official Gradle plugin for the Central Portal. Is the Gradle Signing Plugin still useful?
8. Why is `publishToMavenLocal` insufficient to inspect checksum sidecars generated by the Maven Publish Plugin?

**Answer hints:** (1) Signing a publication attaches signatures to the published artifacts and metadata; signing a configuration only signs that configuration's outputs. (2) Sign only the `mavenJava` publication, or filter by exact name; do not sign the BOM if the BOM is outside the release scope of that scenario. (3) No, the Signing Plugin automatically wires publish tasks to depend on the signing task when signing a publication. (4) `ORG_GRADLE_PROJECT_signingKey` and `ORG_GRADLE_PROJECT_signingPassword`. (5) Because the passphrase could be committed and exposed to anyone with read access to the repository; use a secret store or Gradle User Home. (6) Not yet; every deployed payload, including the POM, requires a corresponding signature. (7) Yes; the Signing Plugin creates OpenPGP signatures for publications, while the Portal upload mechanism is a separate part. (8) Gradle does not generate checksum sidecars in the local Maven cache; use a file-based Maven repository to inspect checksum outputs.

## 14. Official references

- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): signatory configuration, in-memory keys, GnuPG agent, signing publications, signing tasks, and conditional signing.
- [Gradle — Signing artifacts](https://docs.gradle.org/current/userguide/publishing_signing.html): combining signing with Maven/Ivy publications and task outputs.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): creating Maven publications, POM configuration, repositories, sources/Javadoc, and a complete sign + publish example.
- [Sonatype Central — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): Central Portal Gradle support status and community options.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): inspecting generated files, checksums of signatures, and redundant artifacts.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, sources/Javadoc, checksum, and signature requirements when releasing.

When combining signing with Gradle publications, select the right publications first, supply signing keys securely, and let publish tasks run after signing tasks. Then verify each `.asc` file against its corresponding payload, verify fingerprints, and review checksums and metadata. Finally, use a Central Portal upload mechanism aligned with current Gradle support status to complete the release.
