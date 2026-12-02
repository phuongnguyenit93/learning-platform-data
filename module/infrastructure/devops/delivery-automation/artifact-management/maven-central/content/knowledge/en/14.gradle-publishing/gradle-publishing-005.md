# Choosing a Tool Supporting the Central Portal and Checking Maintainers

Gradle has the `maven-publish` plugin to create Maven publications, POMs, and push artifacts to repositories compatible with the Maven protocol. However, **`maven-publish` does not natively integrate the Central Publisher Portal API**. Since June 30, 2025, Maven Central has retired the legacy OSSRH deploy protocol; Gradle projects need to use a tool supporting the Central Portal or the current API to submit publications to the Portal.

A key distinction to make immediately when selecting a tool: according to Sonatype documentation verified on **November 30, 2026**, Sonatype does not provide an official Gradle plugin for the Central Publishing Portal. The listed Gradle plugins are community contributions; Sonatype does not provide technical support for these plugins and instructs users to contact the plugin authors when encountering issues. Therefore, the selection must consider functionality, Gradle compatibility, release quality, and **the entity/maintainer group actually behind the source code**.

This lesson belongs to the **Publishing with Gradle** section in the workflow of distributing JVM libraries to Maven Central. After this lesson, you will be able to:

- Distinguish the role of `maven-publish` from tools that submit publications via the Central Publisher Portal.
- Choose among the Vanniktech Maven Publish Plugin, JReleaser, and GradleUp/nmcp based on project needs.
- Inspect the organization/account owning the repository, maintainers, release history, issues, and compatibility matrix.
- Configure POM metadata, sources/Javadoc JARs, OpenPGP signatures, and credentials for the Central Portal.
- Execute publications in two controlled stages: upload, validation, and publish.

## 1. Understanding the required tool layers

A Gradle release workflow typically consists of three layers:

| Layer | Responsibility | Example |
|---|---|---|
Creating the publication | Selecting components, artifacts, GAV coordinates, and POM metadata | Gradle `maven-publish` |
Meeting release requirements | Generating sources/Javadoc JARs, OpenPGP signing, preparing checksums, and checking metadata | `java-library`, `signing`, or supporting plugins |
Submitting to Central Portal | Calling the Central Publisher API, uploading bundles, monitoring validation, and publishing | Vanniktech, JReleaser, nmcp, or other community tools |

Standard Gradle plugins can handle the first two layers and publish to a regular Maven repository. However, with Maven Central today, **you cannot simply configure a legacy OSSRH URL in `publishing.repositories` and expect the Central Portal to receive the publication**. Gradle docs clearly state that Maven Central's legacy deploy protocol has been retired since June 30, 2025.

Before choosing a plugin, determine whether the project needs:

- Only publishing a standard Java/Kotlin library.
- Automatic generation of POM, sources/Javadoc JARs, and signing of publications.
- Reusing existing `MavenPublication` configurations.
- Managing GitHub releases, checksums, signatures, announcements, and multiple distribution channels within the same release workflow.

The broader the scope, the more steps the tool must control. Do not introduce an overarching release system if the project only needs to upload a simple Maven library.

## 2. Community options supporting the Central Portal

Sonatype's Central Portal documentation lists JReleaser and several community options, including Vanniktech and GradleUp/nmcp. These projects are **not official plugins released or supported by Sonatype**. Version details below were checked as of November 30, 2026; re-check the release page and compatibility matrix before pinning a version in a project.

| Tool | Observed maintainer entity/account | Key capabilities | When to consider |
|---|---|---|---|
Vanniktech Maven Publish Plugin — `com.vanniktech.maven.publish` | Repository `vanniktech/gradle-maven-publish-plugin`; Plugin Portal lists owner Niklas Baudy; release 0.37.0 published by the project on June 21, 2026 | Auto-configures publications for Java/Kotlin/Android, POM, sources/Javadoc JARs, signing, and publishing via Central Portal | Suitable first candidate to evaluate for standard JVM libraries |
JReleaser — `org.jreleaser` | Repository `jreleaser/jreleaser`; Plugin Portal lists owner Andres Almiray; release 1.26.0 on August 31, 2026 with multiple contributors | Holistic release automation, POM validation, signing, checksums, deploying via Central Publisher API and other release channels | Suitable when the project wants a broader release workflow beyond Maven publication |
GradleUp/nmcp — New Maven Central Publishing | GitHub organization `GradleUp`, repository `gradleup/nmcp`; source code, docs, changelog, tests, and workflows are public | Uses the Central Portal Publisher API to publish existing Gradle publications; supports multi-project and modern Gradle features | Suitable when wanting to keep existing publication configurations and add the Portal upload layer |

### Vanniktech Maven Publish Plugin

This option offers a relatively concise configuration for Java, Kotlin, and Android libraries. Current documentation describes how to publish directly to the Central Portal, sign all publications, and automatically configure sources/Javadoc JARs according to the plugins applied by the project.

Release `0.37.0` published on June 21, 2026 lists minimum versions: JDK 17, Gradle 9.0.0, Android Gradle Plugin 8.13.0, and Kotlin Gradle Plugin 2.2.0. If the project is using an older Gradle/JDK, do not copy the latest configuration without checking version compatibility.

### JReleaser

JReleaser is a multi-target release automation tool with a Gradle plugin and Central Publisher API support. Besides Maven Central deployment, the tool can check POM rules, verify sources/Javadoc JARs, generate checksums, and sign staged artifacts. If the project also distributes binaries, GitHub releases, or packages for other ecosystems, JReleaser can consolidate those steps into a single workflow.

In return, the configuration scope is broader and the team must understand JReleaser's staging/deploy workflow. Do not treat it merely as a drop-in replacement for a single `publish` line.

### GradleUp/nmcp

Nmcp (New Maven Central Publishing) uses the Central Portal Publisher API to submit publications already created in Gradle. The public repository describes support for configuration cache, isolated projects, multi-project builds, and classloader isolation; the README also mentions several projects using it such as Apollo Kotlin, Koin, Kotest, and Minestom.

When choosing nmcp, check the latest plugin version, plugin ID, Gradle requirements, and specific configuration in the project's documentation. Do not take configuration examples from another Central plugin and apply them to nmcp because the DSL, tasks, and credential declarations are not necessarily the same.

## 3. Checking maintainers before adding a plugin

A publishing plugin has access to Portal credentials and signing keys. Therefore, evaluate the plugin's provenance just like a dependency with sensitive privileges, rather than choosing solely by download count or star count.

### Verifying maintainer identity

1. Open the plugin page on the Gradle Plugin Portal and note the **plugin ID**, displayed owner, and source repository link.
2. Open the source repository; verify that the organization/account managing the repository corresponds to the author or group publishing the plugin.
3. Inspect `README`, `CONTRIBUTING`, `CODEOWNERS`, release notes, and support contact information.
4. Check who has release permissions, who reviews pull requests, and whether multiple maintainers can step in if the primary maintainer is unavailable.
5. Cross-check the plugin marker/artifact resolved by Gradle against the declared source repository; avoid plugins with similar names but different coordinates or owners.

### Evaluating activity and maintainability

| Signal | Questions to ask |
|---|---|
Release cadence | When was the latest stable release? Is there a history of updates when Gradle or the Central Portal changes? |
Release notes | Do they document breaking changes, migration guides, and tested Gradle/JDK versions? |
Issues and pull requests | How are bugs related to uploading, signing, and credentials responded to and closed? |
CI and tests | Does the repository have a build/test pipeline, compatibility tests, and a release creation process? |
Security | Is there a security policy, vulnerability reporting channel, and process for handling vulnerable dependencies? |
License | Is the license compatible with the organization's dependency usage policy? |
Bus factor | Does a single maintainer hold all release permissions, or is there a team capable of taking over? |
Documentation | Do the guides clearly explain Central Portal, snapshot/release, signing, and secret storage? |

A repository with many commits or many stars is not necessarily well maintained. Read release contents, issue status, compatibility matrices, and evidence of reviews/releases.

### Checking support status

Sonatype explicitly states that community Gradle plugins on its list are not supported by Sonatype. When errors occur:

- Central Portal API/validation errors: check Portal documentation and contact Sonatype through support channels.
- Plugin task, DSL, Gradle compatibility, or credential-handling errors: check the issue tracker and contact the plugin maintainers.
- Non-compliant POM, signature, or artifact errors: inspect the build configuration and Central publishing requirements.

Do not open tickets with Sonatype asking them to fix a community-maintained plugin; identify the responsible party accurately.

## 4. Sample configuration with the Vanniktech Maven Publish Plugin

The example below is for a Java library using Kotlin DSL. Version `0.37.0` is selected based on the release available at the time of writing; re-confirm compatibility with the project's Gradle Wrapper and JDK.

In `build.gradle.kts`:

```kotlin
plugins {
    id("java-library")
    id("com.vanniktech.maven.publish") version "0.37.0"
}

group = "com.acme.platform"
version = "1.2.0"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

mavenPublishing {
    coordinates(
        groupId = "com.acme.platform",
        artifactId = "date-utils",
        version = "1.2.0"
    )

    pom {
        name.set("Acme Date Utilities")
        description.set("Date and time utilities for JVM applications.")
        url.set("https://example.org/projects/date-utils")

        licenses {
            license {
                name.set("Apache-2.0")
                url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                distribution.set("repo")
            }
        }

        developers {
            developer {
                id.set("acme-maintainers")
                name.set("Acme Platform Maintainers")
                url.set("https://example.org")
            }
        }

        scm {
            url.set("https://github.com/acme/date-utils")
            connection.set("scm:git:https://github.com/acme/date-utils.git")
            developerConnection.set("scm:git:ssh://git@github.com/acme/date-utils.git")
        }
    }

    publishToMavenCentral()
    signAllPublications()
}
```

The `com.acme.platform` values and URLs in the example are illustrative data; replace them with a verified namespace and real project information. The plugin auto-configures publications based on the project type and can generate sources/Javadoc JARs according to the active Java/Kotlin/Android plugins. Inspect the output configuration rather than assuming every project type produces the same artifact set.

### Storing credentials outside source code

The plugin uses a username/password from a **Central Portal user token**, not the Portal account login password. On a development machine, they can be placed in `gradleUserHome/gradle.properties`:

```properties
mavenCentralUsername=PORTAL_TOKEN_USERNAME
mavenCentralPassword=PORTAL_TOKEN_PASSWORD

signingInMemoryKey=ARMORED_PRIVATE_KEY
signingInMemoryKeyPassword=SIGNING_KEY_PASSPHRASE
```

These values are placeholders. This file belongs in Gradle user home, never committed to Git. For CI, pass them via the secret store as Gradle project properties:

```sh
ORG_GRADLE_PROJECT_mavenCentralUsername
ORG_GRADLE_PROJECT_mavenCentralPassword
ORG_GRADLE_PROJECT_signingInMemoryKey
ORG_GRADLE_PROJECT_signingInMemoryKeyPassword
```

The variables above are **secret/environment variable names**, not assignment commands. Configure the values directly in the CI secret manager. Never print private keys, passphrases, or Portal tokens to logs; grant them only to protected release jobs. If using a key file instead of an in-memory key, store the key file in secret storage and restrict read permissions.

## 5. Upload, validation, and publish workflow

With the manual publishing configuration in the example:

```sh
./gradlew publishToMavenCentral
```

Typical flow:

1. The plugin builds the publication and uploads artifacts to a new deployment on the Central Portal.
2. The Central Portal validates the bundle and metadata.
3. The publisher inspects the deployment, then selects **Publish** on the Portal.
4. The Portal synchronizes artifacts to Maven Central; only after synchronization completes can consumers download them from the public repository.

The plugin documentation notes that the final synchronization step can take roughly 10–30 minutes. Therefore, a successful upload task does not mean the artifact is immediately visible on every Central endpoint.

### Manual release and automatic release

With manual release, the team has an opportunity to inspect the deployment, read validation results, and proactively click Publish after verification. This is an appropriate starting approach or for projects requiring approval before public release.

The plugin also supports automatic release, for example:

```sh
./gradlew publishAndReleaseToMavenCentral
```

Or enabling `automaticRelease = true` in the `publishToMavenCentral` DSL. Only enable this once the team has tested the pipeline, protected tag creation and release approval permissions, and understands that the task can publish immediately once validation succeeds. Do not put automatic publishing on every pull request or unprotected build.

### Snapshot

A snapshot is a version ending in `-SNAPSHOT` and is published to the Central Portal snapshot repository if the namespace has this feature enabled. Snapshots serve integration testing and do not replace fixed releases. Separate snapshot rules from release rules and do not use snapshots as stable dependency coordinates in user documentation.

## 6. When to choose JReleaser or nmcp?

### Use JReleaser when releases have multiple outputs

JReleaser has the `org.jreleaser` Gradle plugin and a Maven Central deployer using the Central Publisher API. A minimal Gradle configuration might include:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    id("org.jreleaser") version "1.26.0"
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("maven") {
            from(components["java"])
        }
    }
}

jreleaser {
    signing {
        pgp {
            active = "ALWAYS"
            armored = true
        }
    }
    deploy {
        maven {
            mavenCentral {
                sonatype {
                    active = "RELEASE"
                    url = "https://central.sonatype.com/api/v1/publisher"
                    stagingRepository("build/staging-deploy")
                }
            }
        }
    }
}
```

This is a configuration skeleton illustrating Gradle integration and the Central Publisher API. Publication metadata, staging paths, credentials, and signing keys must be configured according to the documentation of the pinned JReleaser version; do not copy verbatim into a real release project without verification.

JReleaser can validate the POM, require sources/Javadoc JARs where appropriate, generate checksums, and sign staged artifacts. Consult JReleaser's documentation to configure secrets/credentials; do not place private keys or passphrases directly in committed build files.

### Use nmcp when wanting to keep existing publications

Nmcp focuses on submitting existing Gradle publications through the Central Portal Publisher API. This is useful if the project already creates `MavenPublication`, configures metadata and signing, and only needs to add the Portal upload step. Before using it, check the exact plugin ID and DSL in nmcp's documentation, then test on a sample module and verify the bundle.

Do not let two plugins manage the same upload/signing step simultaneously without clearly understanding each plugin's responsibilities. If you use Vanniktech to create publications/sign/upload while also enabling nmcp or JReleaser for the same publication, you may produce duplicate tasks, duplicate uploads, or conflicting signatures.

## 7. Reviewing maintainers and plugins before adding to a pipeline

Before pinning a plugin in a project, compile a brief profile:

| Check field | What to record |
|---|---|
Plugin ID and version | Exact coordinates in the `plugins` DSL |
Official source | Gradle Plugin Portal page and repository URL from that page |
Maintainers | Owner/organization, releasers, and reviewer group |
Latest release | Version, release date, changelog |
Compatibility | Gradle Wrapper, JDK, Kotlin/Android plugin, and configuration cache |
License | License of the plugin's source code |
Security | Security policy, vulnerability reporting, dependency updates |
Support boundary | Which errors go to maintainers, which go to Sonatype |
Handover plan | Whether there are backup maintainers, an internal fork, or an alternative option |

Re-evaluate when:

- The plugin goes a long time without a release while Gradle/Central Portal changes.
- Security issues or critical publishing bugs go unanswered.
- The repository changes owners, is archived, or loses its release pipeline.
- The plugin raises minimum Gradle/JDK beyond the project's toolchain.
- The plugin changes its API or drops Portal support.

For plugins with signing and publishing privileges, you can pin versions, enable Gradle dependency verification, inspect resolved plugin markers/artifacts, and test on staging/test namespaces before granting production secrets. If the organization requires long-term assurance, consider maintaining a fork with clear ownership and a periodic upgrade schedule.

## 8. Checking publications before uploading

Before running the publish task, confirm:

- GAV matches the verified namespace; no illustrative group ID is used.
- POM has appropriate name, description, URL, license, developers, and SCM.
- Sources/Javadoc JARs have been generated if release requirements apply.
- Primary artifact, POM, and metadata have the right version/classifier.
- OpenPGP signature uses an approved key and the public key is published.
- Portal credentials are a user token; secrets are granted only to release jobs.
- No tasks modify the POM or artifacts after signing.
- Publications are created once and not uploaded twice by two plugins.

You can inspect tasks and publications without performing a real release:

```sh
./gradlew tasks --all
./gradlew generatePomFileForMavenPublication
./gradlew publishToMavenLocal
```

The POM generation task name depends on the publication name. `publishToMavenLocal` helps test Maven/Gradle consumers with the generated publication, but does not test the Central Publisher API. Before granting production tokens, use dry-run/validation mode or a test workflow supported by the tool if available.

After uploading, inspect the deployment on the Central Portal, read validation errors, and only publish once artifacts, POM, signatures, and namespace are all valid. After the status is published and synchronized, download the artifacts from Central again to verify GAV, signatures, and checksums.

## 9. Common errors

| Symptom | Possible cause | Solution |
|---|---|---|
Gradle publish to legacy OSSRH URL rejected | Using retired deploy protocol | Switch to a tool using the Central Publisher API |
Task `publishToMavenCentral` does not exist | Plugin providing that task is not applied or wrong plugin ID used | Check `plugins` DSL and documentation for the exact version |
`401 Unauthorized` | Wrong token, expired token, or mismatched Gradle property name | Check user token and secret mapping without printing values |
`403 Forbidden` | Account lacks namespace permission or token lacks permissions | Check Central Portal account/namespace |
Validation reports missing POM metadata | Publication lacks license, SCM, developer, or mandatory fields | Fix POM metadata and regenerate the publication |
Validation reports missing signature | Signing not enabled or plugin did not sign all required artifacts | Check signing tasks and publication inventory |
Sources/Javadoc JAR missing | Corresponding task not enabled or plugin did not recognize project type | Configure sources/Javadoc and inspect staged artifacts |
Build succeeds but not visible on Central | Deployment was only uploaded/validated, not yet published or synchronized | Check Portal status and wait for synchronization to complete |
Plugin fails after upgrading Gradle | Plugin version incompatible with new Gradle/JDK | Read compatibility matrix, release notes, and test a compatible version |
Two plugins upload the same publication | Overlapping responsibilities between publisher/signing plugins | Choose a single upload path and clearly assign which plugin creates, signs, and submits artifacts |

## 10. Self-check exercises

**Exercise 1.** A project only applies `maven-publish` and configures a legacy OSSRH repository URL. Why does publishing to the Central Portal fail?

**Answer:** `maven-publish` creates Maven publications and supports repositories using the Maven protocol, but does not call the Central Publisher API. Central retired the legacy OSSRH deploy protocol on June 30, 2025; a plugin/tool supporting the Portal is required.

**Exercise 2.** Sonatype lists a Gradle plugin on its guide page. Does that mean Sonatype is responsible for supporting plugin bugs?

**Answer:** No. Sonatype's page states those options are community plugins and are not supported by Sonatype. Plugin bugs must be raised with the maintainers; Portal/API errors should be checked against Sonatype's documentation and support.

**Exercise 3.** A standard Java library wants to configure GAV, POM, sources/Javadoc JARs, and publication signing with minimal custom configuration. Which tool should be evaluated first?

**Answer:** The Vanniktech Maven Publish Plugin is an appropriate first candidate to evaluate. Check JDK/Gradle/Kotlin/Android compatibility, maintainers, and release notes before pinning a version.

**Exercise 4.** An organization already has multiple `MavenPublication` declarations and wants to keep them, adding only the step to submit to the Central Portal. Which tool should be considered?

**Answer:** GradleUp/nmcp is an option to evaluate because its goal is to use the Central Portal Publisher API to publish existing Gradle publications. Check the actual DSL, version, and signing scope.

**Exercise 5.** A team wants a release workflow that, in addition to Maven Central, creates GitHub releases, checksums, and distributes binaries across multiple channels. Which tool is worth considering?

**Answer:** JReleaser has Gradle integration and supports the Central Publisher API while managing broader release steps. Evaluate configuration complexity against the scope the team truly needs.

## 11. Process for selecting and deploying a tool

1. **Identify publication needs.** List library types, modules, artifacts, signing, and release channels.
2. **Eliminate solutions not using the Portal API.** Do not use legacy OSSRH deploy configurations or rely solely on `maven-publish`.
3. **Shortlist 2–3 suitable candidates.** Compare Vanniktech, JReleaser, and nmcp against required features.
4. **Check maintainers.** Verify plugin ID, owner, repository, release cadence, issues, CI, license, and security policy.
5. **Check compatibility.** Cross-check Gradle Wrapper, JDK, Kotlin/Android plugins, and configuration cache/isolated projects.
6. **Test on a sample module.** Generate POM, JAR, sources/Javadoc, signatures, and publications; inspect staged artifacts before uploading.
7. **Supply secrets with control.** Use a Central Portal user token and signing keys via a secret store; grant only to protected release jobs.
8. **Upload and review.** Monitor validation on the Central Portal, inspect deployment contents, and only then publish.
9. **Verify post-release.** Download artifacts from Central, verifying GAV, signatures, and checksums.
10. **Review maintainers periodically.** Monitor releases, security advisories, issues, and repository ownership changes.

## References

- [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/)
- [Vanniktech — Publishing to Maven Central](https://vanniktech.github.io/gradle-maven-publish-plugin/central/)
- [Vanniktech — GitHub releases](https://github.com/vanniktech/gradle-maven-publish-plugin/releases)
- [JReleaser — Publishing to Maven Central](https://jreleaser.org/guide/latest/examples/maven/maven-central.html)
- [JReleaser — GitHub releases](https://github.com/jreleaser/jreleaser/releases)
- [GradleUp/nmcp — Source repository](https://github.com/gradleup/nmcp)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)

Choosing a Gradle plugin for Maven Central is a decision about **both the publishing tool and who is responsible for maintaining it**. Confirm that the plugin calls the Central Publisher API properly, check maintainers and toolchain compatibility, protect credentials/signing keys, and test the entire publication before granting production publish permissions.
