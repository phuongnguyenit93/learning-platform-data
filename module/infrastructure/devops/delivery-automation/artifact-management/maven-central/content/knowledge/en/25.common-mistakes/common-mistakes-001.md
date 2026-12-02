# Treating mvn install or publishToMavenLocal as Publishing to Maven Central

A build command that finishes with `BUILD SUCCESS` only proves that the steps actually executed by that command succeeded. It does not by itself prove that the artifact has been uploaded to Maven Central, validated by the Central Publisher Portal, and published to all consumers.

Two commands that commonly cause confusion are:

- `mvn install` installs the artifact into the Maven local repository on the machine running the build.
- `./gradlew publishToMavenLocal` copies the publication into the Maven local repository.

Both are useful when developing and testing libraries across projects on the same machine. They do not send artifacts to a public repository. For an actual release, you need a publication workflow with a remote destination, appropriate credentials, a compliant bundle, validation, and a Published state on the Central Publisher Portal.

This lesson belongs to the **Common Mistakes** chapter in the Maven Central artifact management module. The module guides you through consuming and publishing JVM libraries with GAV, verifying namespaces, preparing POMs, signing artifacts, and verifying releases. This lesson helps distinguish local installation operations, publishing to an arbitrary Maven repository, and publishing publicly via the Central Publisher Portal.

After this lesson, you will be able to:

- Explain precisely what `mvn install`, `mvn deploy`, `publishToMavenLocal`, and `publish` do.
- Determine whether an artifact is written to a local repository or sent to a remote repository.
- Understand why a consumer on the same machine can resolve an artifact that has never been released.
- Distinguish upload, validation, and publish in the Central Publisher Portal.
- Choose the current release workflow for Maven and Gradle.
- Verify a version from an independent consumer environment after release.

## 1. Distinguishing build, package, install, and publish

These operations often appear sequentially in a release workflow, but they serve different purposes:

| Operation | Purpose | Artifact destination |
| --- | --- | --- |
| Build/test | Compile and test the source | Workspace and build directory |
| Package | Create JAR, POM, or distribution output | `target/` or `build/` |
| Install local | Make the artifact usable by other projects on the same machine | Maven local repository |
| Publish remote | Send the artifact to a Maven-compatible repository | Configured remote repository |
| Publish to Central | Submit deployment through Portal validation and publish on Maven Central | Central Publisher Portal and Central Repository |

Overview flow:

~~~mermaid
flowchart TD
    A["Source code"] --> B["Build and test"]
    B --> C["Package JAR/POM"]
    C --> D{"Choose destination"}
    D -->|"Install local"| E["~/.m2/repository"]
    D -->|"Publish remote"| F["Configured Maven repository"]
    D -->|"Central Portal"| G["Upload deployment bundle"]
    G --> H["Validation"]
    H --> I{"Validation passed?"}
    I -->|"No"| J["Fix errors and create new deployment"]
    I -->|"Yes"| K["Manual publish or autoPublish"]
    K --> L["Maven Central"]
~~~

A local repository is a directory on the machine. A remote repository is a service or repository accessed over the network. Maven Central is a public repository, and Central's current publishing workflow uses the Central Publisher Portal to receive deployments, validate them, and publish them.

Do not infer the destination solely from a command name containing `install` or `publish`. Inspect the plugin configuration, repository URL, and actual task logs.

## 2. Maven: `mvn install` only installs to the local repository

The Maven default lifecycle has key phases in order:

~~~text
validate
  -> compile
  -> test
  -> package
  -> verify
  -> install
  -> deploy
~~~

`mvn install` runs the lifecycle up to the `install` phase. Maven creates the artifact and installs the artifact along with its POM and related metadata into the local repository so other projects on the same machine can declare a dependency on it.

With the default configuration, the local repository is usually located at:

~~~text
~/.m2/repository/
~~~

On Windows, the path typically corresponds to:

~~~text
C:/Users/<user>/.m2/repository
~~~

For example, a project with the coordinates:

~~~text
com.acme.codec:codec-core:1.4.0
~~~

Maven typically places the local files at:

~~~text
~/.m2/repository/com/acme/codec/codec-core/1.4.0/
├── codec-core-1.4.0.jar
├── codec-core-1.4.0.pom
└── ...
~~~

You can run:

~~~bash
mvn clean install
~~~

After the command succeeds, another project on the same machine can resolve `com.acme.codec:codec-core:1.4.0` from the local repository without downloading that version from Central.

This does not create a deployment on the Central Publisher Portal. There is no bundle upload, Central validation, or Published state simply because the `install` phase completed.

The Apache Maven Install Plugin describes the `install:install` goal as installing the main artifact and attached artifacts into the local repository. See [Maven Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html).

## 3. Maven: `mvn deploy` means deploying to a configured repository

In the Maven lifecycle, the `deploy` phase comes after `install`. Under the traditional Maven mechanism, the Maven Deploy Plugin sends the artifact to a remote repository configured in the POM or via parameters/plugin configuration.

Example of configuring a remote repository:

~~~xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.net/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.net/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

Corresponding credentials are usually placed in `settings.xml` with a server ID matching `company-releases` or `company-snapshots`.

When invoking:

~~~bash
mvn clean deploy
~~~

Maven may deploy to Nexus, Artifactory, or another remote Maven repository. That still does not mean the artifact is on Maven Central. The destination depends on the actual build configuration.

### Important note about Central after June 30, 2025

Maven Central discontinued support for the legacy deployment protocol used by the Maven Deploy Plugin starting **June 30, 2025**. Therefore, do not use an old OSSRH/legacy configuration and assume `mvn deploy` will send artifacts to Central by default.

The current Maven workflow uses `central-publishing-maven-plugin` to create a deployment bundle and upload it to the Central Publisher Portal. The plugin is configured as a Maven build extension; in that workflow, the `mvn deploy` command triggers the Portal publishing functionality integrated by the plugin.

Here is the important distinction:

| Invocation | Actual destination |
| --- | --- |
| `mvn install` | Local Maven repository |
| `mvn deploy` with standard remote repository configuration | Declared remote repository |
| `mvn deploy` with Central Publishing Maven Plugin configured | Creates a bundle and sends it to Central Publisher Portal |
| `mvn deploy` with old legacy OSSRH configuration | No longer a directly supported deployment flow for Central |

Sources: [Apache Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle) and [Gradle documentation — Publishing to Maven Central](https://docs.gradle.org/current/userguide/publishing_maven.html#publishing_to_maven_central).

## 4. Maven Central: upload, validation, and publish are different states

When using the Central Publisher Portal, sending a bundle to the Portal does not mean the component has been published to consumers.

Typical flow:

1. Build JAR, POM, sources/Javadoc, and signatures as required.
2. The plugin packages the files into a deployment bundle.
3. The bundle is uploaded to the Central Publisher Portal.
4. The Portal runs validation and returns the result.
5. A valid deployment is published manually or automatically according to configuration.
6. The artifact is synced and made available on Maven Central.

A log might show:

~~~text
Uploaded bundle successfully
Deployment will require manual publishing
Deployment has been validated
To finish publishing visit Central Publisher Portal
BUILD SUCCESS
~~~

This is a successful build and the deployment has been validated, but if manual publishing mode is in use, the Publish action in the Portal is still required. `BUILD SUCCESS` does not replace the Published state.

### Configuring the Maven Central Publishing Plugin

Example plugin section in `pom.xml` per current Sonatype documentation:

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
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Generate a user token in the Central Publisher Portal and place the credentials in user `settings.xml`:

~~~xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
~~~

Keep the token in user settings or a CI secret manager. Do not commit the token to the source repository.

With the minimal configuration, `autoPublish` defaults to `false`. Portal validation completes, but the publisher needs to go to the Portal to publish. If the CI pipeline already has appropriate release gates and approvals, you can configure `<autoPublish>true</autoPublish>`; if you want the plugin to wait until publishing completes, also configure `<waitUntil>published</waitUntil>`.

Do not enable autoPublish just to make the pipeline "green" faster. Make the decision based on your organization's release approval policy and credential controls.

The plugin generates checksums for files in the bundle, but does not automatically create every prerequisite. Sources/Javadoc JARs, GPG/PGP signatures, and required POM metadata still need to be prepared properly. See [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 5. Gradle: `publishToMavenLocal` only writes to the Maven local repository

With the Gradle Maven Publish Plugin, the task:

~~~bash
./gradlew publishToMavenLocal
~~~

copies the declared publications into the Maven local repository, usually `~/.m2/repository`. The task can generate the POM, JAR, and metadata and place them at the path corresponding to the GAV.

Example publication configuration:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.codec"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "codec-core"
        }
    }
}
~~~

Run:

~~~bash
./gradlew publishToMavenLocal
~~~

Afterward, the publication may appear at:

~~~text
~/.m2/repository/com/acme/codec/codec-core/1.4.0/
~~~

This task helps another Maven project on the developer's machine test the newly built library version. It does not call the Central Publisher Portal and does not make the artifact public.

The Gradle documentation clearly specifies that `publishToMavenLocal` copies publications to the local Maven cache, while `publish` is an aggregate task that sends publications to the declared repositories. See [Gradle Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html).

## 6. Gradle: `publish` does not automatically mean publishing to Central

The Gradle Maven Publish Plugin allows declaring multiple publications and multiple repositories. Gradle creates tasks for each publication/repository pair.

Example:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }

    repositories {
        maven {
            name = "internalReleases"
            url = uri("https://repo.example.net/repository/releases/")
        }
    }
}
~~~

The corresponding task might be:

~~~bash
./gradlew publish
~~~

With the configuration above, Gradle sends the publication to the `internalReleases` repository. If the configuration points to a local directory, the artifact is written to that directory. If the configuration points to Nexus/Artifactory, the artifact is sent to the repository manager.

Therefore, read `publishing.repositories` to know the destination. Looking at the task name `publish` alone is not enough to conclude that the artifact is published on Central.

### What to know about Gradle and Central Publisher Portal

According to current Sonatype documentation at the time of writing, **the Central Publisher Portal does not yet have an official Gradle plugin released by Sonatype**. Sonatype lists several community solutions, including JReleaser's Gradle integration and other plugins. These community plugins are not directly supported by Sonatype; users need to evaluate their maintenance status, how they use the Portal API, token management, and ability to meet publication requirements.

A Gradle project wanting to publish to Central needs to choose an appropriate Portal integration flow, for example:

- Use an evaluated community plugin configured for the Central Publisher Portal.
- Use JReleaser with Gradle integration to create and submit deployments.
- Integrate directly with the Publisher API or create/upload a bundle according to Sonatype documentation.

Gradle `maven-publish` is still useful for creating the MavenPublication and metadata. However, applying `maven-publish` alone does not automatically turn `publishToMavenLocal` or `publish` into a Central Portal publication.

Source: [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

## 7. Why local testing can create the illusion of having published

Suppose you have a library:

~~~text
com.acme.codec:codec-core:1.4.0
~~~

You run:

~~~bash
mvn clean install
~~~

Then, another application on the same machine declares:

~~~xml
<dependency>
    <groupId>com.acme.codec</groupId>
    <artifactId>codec-core</artifactId>
    <version>1.4.0</version>
</dependency>
~~~

The application can build successfully because Maven finds the JAR in `~/.m2/repository`. This result only confirms that the artifact can be resolved from the local repository.

There are two mechanisms that commonly hide errors:

1. **Local Maven repository:** `mvn install` or `publishToMavenLocal` placed the artifact locally.
2. **Dependency cache:** the build tool may have previously downloaded the same GAV from a repository and kept it in cache.

With Gradle, if the build declares `mavenLocal()` in dependency repositories, Gradle may fetch the local artifact instead of downloading from Central. Gradle recommends limiting the use of `mavenLocal()` in production builds because the local repository is not a stable dependency source and reduces build reproducibility.

A test run only on the machine that just published locally cannot prove that external consumers can download the artifact from Central.

## 8. Distinguishing `mavenLocal()` from `publishToMavenLocal`

These two names are easily confused because both relate to the local Maven repository, but they do two different things:

| Component | Role |
| --- | --- |
| Gradle `publishToMavenLocal` | Writes the current project's publication to the local Maven repository |
| Gradle `mavenLocal()` in `repositories {}` | Allows the build to consume dependencies from the local Maven repository |
| Maven `install` | Writes the current Maven artifact to the local Maven repository |
| Maven local repository | Local storage for artifacts; not Maven Central |

Example of Gradle consuming locally:

~~~kotlin
repositories {
    mavenLocal()
    mavenCentral()
}

dependencies {
    implementation("com.acme.codec:codec-core:1.4.0")
}
~~~

If the local repository contains the GAV above, the build can resolve it locally. Declaring `mavenLocal()` does not upload artifacts; it only adds a dependency source for the consumer.

In production builds, prefer managed and reproducible repositories. Only add `mavenLocal()` when truly needed for local integration testing, and remember to remove or control that configuration before release.

## 9. How to verify an artifact is actually on Maven Central

After the Portal reports Published, verify the artifact from a consumer's perspective.

### Step 1: confirm status on the Central Publisher Portal

Open the Deployments page of the Central Publisher Portal and inspect the corresponding deployment:

- The deployment uploaded the right bundle.
- Validation succeeded.
- The deployment has been published and is no longer waiting for manual publishing.
- The GAV and version in the deployment match the intended release.

`Validated` and `Published` are two different states. If the deployment is still waiting to be published, public consumers cannot treat it as a completed release.

### Step 2: check the Maven Central URL by GAV

With GAV:

~~~text
com.acme.codec:codec-core:1.4.0
~~~

The Maven repository path converts the groupId into a directory path:

~~~text
com/acme/codec/codec-core/1.4.0/
~~~

Check the POM and JAR at the Central endpoint:

~~~bash
curl -fI https://repo.maven.apache.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0.pom
curl -fI https://repo.maven.apache.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0.jar
~~~

`-f` makes cURL return an error code if the server returns an HTTP error; `-I` fetches headers only. You can use `curl.exe` in PowerShell.

Also check sources/Javadoc and checksums if required by the release:

~~~bash
curl -fI https://repo.maven.apache.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0-sources.jar
curl -fI https://repo.maven.apache.org/maven2/com/acme/codec/codec-core/1.4.0/codec-core-1.4.0-javadoc.jar
~~~

If publishing just finished and the URL does not respond yet, wait for synchronization to complete and retry at reasonable intervals. Do not conclude the release failed solely because the search index does not show it immediately; distinguish Portal status, file accessibility on the repository endpoint, and search/index results.

### Step 3: test with a clean consumer

Create a new test environment or container without locally installed artifacts. With Maven, you can specify a separate local repository:

~~~bash
mvn -Dmaven.repo.local=/tmp/maven-central-verification dependency:get -Dartifact=com.acme.codec:codec-core:1.4.0
~~~

On Windows PowerShell, use a new temporary directory for `maven.repo.local`. Ensure Maven settings do not redirect Central to a local mirror containing test artifacts if the goal is to verify public Central.

With Gradle, use an independent verification project declaring:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.codec:codec-core:1.4.0")
}
~~~

Do not add `mavenLocal()` in this verification test. Use a clean Gradle User Home if needed to eliminate old caches. When an independent project resolves the exact version from Central, that is stronger evidence than just building on the release machine.

## 10. Common mistakes and fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Running `mvn install` and announcing the release is published | Artifact is only in the local repository | Complete the Central Portal publishing flow |
| Running `publishToMavenLocal` and testing with another project on the same machine | Consumer may resolve locally | Verify from a clean machine/container |
| Running Gradle `publish` without checking the repository URL | Task publishes to configured repository, which may be an internal repo | Inspect `publishing.repositories` and the specific task |
| Assuming `mvn deploy` always means Central | Deploy may target Nexus/Artifactory or a legacy endpoint | Confirm plugin and Central Portal integration |
| Using legacy OSSRH configuration after June 30, 2025 | Central no longer supports the legacy deployment protocol | Migrate to Central Publisher Portal |
| Assuming uploading a bundle means publishing is complete | Deployment may only be uploaded or validated | Confirm Published status or autoPublish completion |
| Enabling `mavenLocal()` in production consumers | Local artifacts can mask missing artifacts on remote | Use managed repositories and remove local repo from release verification |
| Checking only Central Search | Search index may not update immediately after publish | Check Portal status and direct POM/JAR URLs |
| Reusing the same version to fix already public content | Components on Central are immutable | Release a new version and update consumers |
| Assuming Gradle `maven-publish` natively supports Central Portal | This plugin creates publications for Maven-compatible repositories; Portal requires separate integration | Choose the Portal API or an evaluated community Gradle solution |

## 11. Release pipeline checklist

### Before publishing

- [ ] GAV and version are confirmed.
- [ ] Artifact is built from a reviewed source revision.
- [ ] POM contains required metadata.
- [ ] Sources/Javadoc JARs and signatures are generated as required.
- [ ] Bundle file list has been inspected.
- [ ] Credentials are retrieved from a secret manager or user settings.
- [ ] Publish destination is confirmed to be Central Publisher Portal.

### During publishing

- [ ] Maven uses Central Publishing Maven Plugin or Gradle uses an appropriate Portal integration.
- [ ] Legacy OSSRH deployment protocol is not used.
- [ ] Bundle upload succeeds.
- [ ] Validation finishes successfully.
- [ ] If manual publish, the publisher has confirmed the Publish action.
- [ ] If autoPublish, the pipeline waits until Published state when needed.

### After publishing

- [ ] Portal shows deployment as Published.
- [ ] POM and JAR are accessible from the Maven Central endpoint.
- [ ] Sources/Javadoc and required classifiers are accessible.
- [ ] Consumer test from a clean local repository/cache resolves the exact GAV.
- [ ] Release record stores deployment ID, GAV, version, commit, and verification results.

## 12. Hands-on lab: proving local install differs from Central publication

Use a test library with GAV:

~~~text
com.acme.training:demo-codec:1.0.0
~~~

Follow these steps in order:

1. Build and run `mvn clean install`.
2. Confirm files appear under `~/.m2/repository/com/acme/training/demo-codec/1.0.0/`.
3. Create another Maven consumer project on the same machine and declare dependency `com.acme.training:demo-codec:1.0.0`.
4. Confirm the consumer builds; explain why this result does not prove the artifact is on Central.
5. Attempt to access the corresponding Central URL using cURL; record the HTTP status.
6. Delete the local artifact or create a clean local repository and try resolving again.
7. If using Gradle, run `publishToMavenLocal` and observe the file location.
8. Add `mavenLocal()` to the Gradle consumer to see that the local repository can supply the dependency.
9. Inspect the `publish` task and `publishing.repositories` configuration to identify the remote destination.
10. Read the Central Portal Maven/Gradle guide and describe the upload, validation, and publish flow.
11. You do not need to publish the real test library to Central to complete this exercise.
12. Write a release checklist that includes a verification step from a clean consumer environment.

### Self-check questions

1. Where does `mvn install` write artifacts?
2. How does the Maven `install` phase differ from `deploy`?
3. What does `publishToMavenLocal` do with a MavenPublication?
4. Is `mavenLocal()` a publishing task or a consumer repository?
5. Why does Gradle's `publish` depend on `publishing.repositories`?
6. Why does `mvn deploy` not automatically prove an artifact went to Central?
7. Since what date did Central discontinue support for the legacy deployment protocol?
8. How does the Central Publisher Portal distinguish upload, validation, and Published?
9. Why does `BUILD SUCCESS` after validation not necessarily mean the release is public?
10. Which URLs/files should be checked to verify a GAV has been published?
11. Why does consumer verification require a clean local repository/cache?
12. According to current Sonatype documentation, what is the status of an official Gradle plugin for the Central Publisher Portal?

## Official References

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle): distinguishes `install` and `deploy` phases.
- [Apache Maven — Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html): installs artifacts into the local repository.
- [Apache Maven — Deploy Plugin Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html): deploys to a configured remote repository.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, user token, bundle, validation, and autoPublish.
- [Sonatype Central — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle support status and community plugins.
- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publications, `publish`, `publishToMavenLocal`, and repository destinations.
- [Gradle — Supported Repository Types](https://docs.gradle.org/current/userguide/supported_repository_types.html): local Maven repository and reasons to limit `mavenLocal()`.
- [Sonatype Central — Getting Started](https://central.sonatype.org/publish/publish-ea/publish-ea-guide/): registration, upload, validation, and publishing components.
