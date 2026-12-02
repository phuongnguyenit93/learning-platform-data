# Synthesis Exercise: Planning a Release and Verifying a Library via Maven Central

In this hands-on exercise, you take on the role of release engineer for a JVM library development team. The team needs to release a small library to Maven Central, provide metadata and provenance evidence, and then prove that independent users can download and use the artifact with both Maven and Gradle.

You will go through the full lifecycle of a release: lock in the GAV and namespace, prepare source/POM, generate sources and Javadoc JARs, sign with GPG, build the bundle, check validation on Central Portal, publish under control, and then test from a consumer project with a clean cache. At the end of the lesson, you design a CI/CD release gate and hand over the release dossier.

This lesson belongs to the **Hands-on Practice** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module. The module teaches the workflow of using and publishing JVM libraries to Maven Central: identifying GAVs, verifying namespaces, preparing POMs, signing artifacts, and verifying releases. Learners practice integrating Maven, Gradle, and CI/CD to distribute libraries with clear provenance.

## 1. Objectives and Deliverables

After completion, you will be able to:

- Plan a release with a GAV belonging to a verified namespace.
- Prepare a Maven library with appropriate POM and dependency metadata.
- Create the main JAR, sources JAR, and Javadoc JAR.
- Sign artifacts with GPG and verify signatures from a public key.
- Build a Central bundle, inspect inventory, and check validation.
- Publish a release following a process with a review step.
- Create independent consumer projects to verify with Maven and Gradle.
- Design CI/CD release gates, managing tokens and signing keys through a secret store.
- Preserve evidence so others can audit and reproduce the release.

### Final Deliverables

| Deliverable | Required Contents |
|---|---|
Release plan | GAV, namespace, version, owner, timing, dependencies, and stop conditions |
Producer project | Source code, tests, POM, Maven Wrapper or pinned toolchain |
Release bundle | JAR, POM, sources, Javadoc, signatures, and checksums |
Validation record | Deployment ID, Portal state, validation results, and publish decision |
Consumer verification | Build/run results from independent Maven and Gradle projects |
CI/CD plan | Triggers, protected environment, secret handling, approvals, and post-checks |
Release evidence | Commit/tag, file inventory, SHA-256, key fingerprint, and verification logs |

## 2. Practice Scenario

You are tasked with releasing the **Date Utils Core** library for JVM applications. The library provides a date-range calculation API, not an executable application. The team chooses release version 1.0.0.

Example coordinate:

```text
groupId:    com.acme.training
artifactId: date-utils-core
version:    1.0.0
GAV:        com.acme.training:date-utils-core:1.0.0
```

The coordinates above are only illustrative in this lesson. When publishing for real, replace groupId with a namespace your organization has verified and your account is authorized for. Do not upload the com.acme.training example if you do not own that namespace.

Release 1.0.0 must be a version never previously published. Maven Central does not allow overwriting public components; if fixes are needed after publishing, you must release a new version.

### Two Ways to Complete

1. **Safe simulation:** build, sign, create the bundle using skipUpload mode, inspect all files locally, and then use a consumer project with an existing public artifact to practice the resolution step. This approach requires no real token or namespace.
2. **Real release:** use a verified namespace, Portal user token, signing key, and unused version; upload to Central Portal, check validation, and click Publish only after team review.

Central Portal does not provide a separate sandbox publishing environment for all publishers. Do not use example namespaces or dummy versions to test production publishing. The simulation path still fulfills most technical requirements without creating a public component.

## 3. Environment Setup

### Tools

- JDK 17 or higher; use the exact JDK version supported by the project.
- Apache Maven 3.x or the project's Maven Wrapper.
- GnuPG 2.x and a securely managed signing key.
- Git to lock commit/tag.
- Browser to use Central Portal if performing a real publish.
- Gradle Wrapper to run consumer tests with Gradle.
- curl and a SHA-256 checksum tool.

At the time of writing (30-11-2026), the Maven example uses Central Publishing Maven Plugin 0.12.0. Check release notes before upgrading the plugin or changing Maven major versions; current plugin documentation notes compatibility limitations with Maven 4.x.

Check tools:

```sh
java -version
mvn -version
gpg --version
git --version
```

Record the JDK, Maven, GPG, and operating system in the release plan. Do not change the toolchain between the build that creates the bundle and bundle verification.

### Preparing Central Portal Permissions

If publishing for real, confirm beforehand:

1. Central Portal account can sign in.
2. Namespace belongs to the right organization and is in verified status.
3. User has permission to publish to that namespace.
4. Central Portal user token has been generated and stored in a secret manager.
5. Signing public key has been distributed via keyservers/channels consumers can look up.
6. Intended version does not yet exist on Maven Central.

A Portal user token consists of a token username and token password. The Maven plugin reads these two values from Maven settings.xml; do not use the Portal login password and do not commit tokens to the repository.

## 4. Creating a Release Plan Before Building

Fill the following information into the release record:

| Field | Value to Confirm |
|---|---|
Project | Date Utils Core |
GroupId | Verified namespace |
ArtifactId | date-utils-core |
Version | 1.0.0 or a version never previously published |
Packaging | jar |
Java baseline | 17 |
Release owner | Person responsible for the release |
Signing key | Fingerprint of the public key used for signing |
Central organization | Organization owning the namespace |
Consumer matrix | Maven + Gradle, supported JDKs |
Approval | Bundle reviewer and publish approver |

Answer the questions:

- Does the namespace truly belong to the development team?
- Is the GAV stable and clear to consumers?
- Is this a fixed release or a development build? Central releases must not end in -SNAPSHOT.
- Is the public API compatible with prior versions?
- Which dependencies need to be exported via the POM?
- Who is responsible for holding the private signing key and Portal token?
- If validation fails, who fixes the build and who confirms the new bundle?

Do not start uploading when the GAV, namespace permissions, or responsible owner are unclear.

## 5. Creating the Producer Project

Create a Maven project with the structure:

```text
date-utils-core/
├── pom.xml
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/acme/date/
│   │           └── DateRange.java
│   └── test/
│       └── java/
│           └── com/acme/date/
│               └── DateRangeTest.java
└── .mvn/
```

The package in source code can be independent of groupId, though a consistent naming convention makes it easier for consumers and maintainers to understand.

Example API:

```java
package com.acme.date;

import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.Objects;

public final class DateRange {
    private final LocalDate start;
    private final LocalDate end;

    public DateRange(LocalDate start, LocalDate end) {
        this.start = Objects.requireNonNull(start, "start");
        this.end = Objects.requireNonNull(end, "end");
        if (end.isBefore(start)) {
            throw new IllegalArgumentException("end must not be before start");
        }
    }

    public LocalDate start() {
        return start;
    }

    public LocalDate end() {
        return end;
    }

    public long lengthInDays() {
        return ChronoUnit.DAYS.between(start, end);
    }
}
```

Example unit test with JUnit 5:

```java
package com.acme.date;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class DateRangeTest {
    @Test
    void computesLengthInDays() {
        DateRange range = new DateRange(
            LocalDate.of(2026, 1, 1),
            LocalDate.of(2026, 1, 8)
        );
        assertEquals(7, range.lengthInDays());
    }

    @Test
    void rejectsEndBeforeStart() {
        assertThrows(IllegalArgumentException.class, () ->
            new DateRange(
                LocalDate.of(2026, 1, 8),
                LocalDate.of(2026, 1, 1)
            )
        );
    }
}
```

Write unit tests for at least three cases:

- Valid date range.
- Identical start and end dates.
- End date earlier than start date.

Do not use current time or default timezone in tests unless necessary. Tests must deterministically produce the same results on developer machines and CI.

## 6. Completing the POM and Metadata

Maven Central requires the POM to have GAV and project metadata. The POM is also where dependencies are described so consumers resolve transitive dependencies.

Example POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.acme.training</groupId>
    <artifactId>date-utils-core</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Date Utils Core</name>
    <description>Reusable date range utilities for JVM applications.</description>
    <url>https://example.org/date-utils-core</url>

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
            <name>Acme Maintainers</name>
            <organization>Acme</organization>
            <organizationUrl>https://example.org</organizationUrl>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.org/scm/date-utils-core.git</connection>
        <developerConnection>scm:git:ssh://git@example.org/date-utils-core.git</developerConnection>
        <url>https://example.org/scm/date-utils-core</url>
        <tag>v1.0.0</tag>
    </scm>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Replace groupId, project URL, license, developers, and SCM with real data. Do not keep dummy metadata in a production release. If the project has runtime/compile dependencies, declare them in the POM; do not require consumers to manually add dependencies that the library needs.

### Self-Checking the POM

```sh
mvn --batch-mode help:effective-pom
mvn --batch-mode validate
```

Verify:

- GroupId falls under the verified namespace.
- ArtifactId and version match the release plan.
- Name, description, and URL are meaningful.
- License matches source/binary distribution rights.
- Developers and SCM reflect the team owning the project.
- Dependencies and scopes match public API/runtime needs.

## 7. Generating the Sources JAR and Javadoc JAR

Projects with packaging other than pom must provide sources and Javadoc JARs matching the main artifact. The POM in the previous section already has a build/plugins section for compiler and Surefire. Insert the two plugins below into that same plugins list, without creating a second build section:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>attach-sources</id>
            <goals>
                <goal>jar-no-fork</goal>
            </goals>
        </execution>
    </executions>
</plugin>
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.11.2</version>
    <executions>
        <execution>
            <id>attach-javadocs</id>
            <goals>
                <goal>jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Run:

```sh
mvn --batch-mode clean verify
```

Check in the target directory:

```text
date-utils-core-1.0.0.jar
date-utils-core-1.0.0-sources.jar
date-utils-core-1.0.0-javadoc.jar
```

Open each archive and confirm it has content. The Sources JAR must contain source matching the bytecode; the Javadoc JAR must contain API documentation. Do not use empty archives merely to pass validation when the project can generate real documentation.

## 8. Generating and Verifying the GPG Signing Key

Maven Central requires every published file to have a corresponding GPG/PGP signature. The public key must be discoverable by consumers, and the fingerprint must be published through a trusted channel.

### Checking the Signing Key

```sh
gpg --list-secret-keys --keyid-format LONG
gpg --fingerprint
```

Record the full fingerprint of the signing key. Compare the fingerprint against the release plan and distributed public key. Do not rely solely on a short key ID.

If you need to generate a new key, perform it on a protected signing machine per organizational policy. Store the private key/passphrase in a secret manager, hardware token, or controlled signer. Distribute the public key per Sonatype's current GPG guidance; never upload the private key.

### Configuring the Maven GPG Plugin

Add the artifact signing plugin to the same build/plugins list in the POM:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.8</version>
    <executions>
        <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals>
                <goal>sign</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

The plugin is bound to the verify phase, after the main JAR, sources, and Javadoc have been created. Configure GPG agent, pinentry, and passphrase according to the signing machine environment; do not put passphrases into the POM or Git.

Run the build and check signature files:

```sh
mvn --batch-mode clean verify
```

The bundle needs .asc signatures for the POM, main JAR, sources JAR, and Javadoc JAR. If an artifact with an additional classifier is published, that file must also be signed.

### Verifying Signatures

```sh
gpg --verify target/date-utils-core-1.0.0.jar.asc target/date-utils-core-1.0.0.jar
gpg --verify target/date-utils-core-1.0.0.pom.asc target/date-utils-core-1.0.0.pom
```

Repeat for the sources and Javadoc JARs. Results must indicate valid signatures and a key fingerprint matching the release plan. A valid signature with the wrong fingerprint is still a release failure.

## 9. Configuring the Central Publishing Maven Plugin

Central Publishing Maven Plugin creates the bundle following Maven Repository Layout, uploads it to Central Portal, and waits for validation. At the time of writing, the example uses version 0.12.0.

Add the following plugin to the same build/plugins list in the POM:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <deploymentName>date-utils-core-1.0.0</deploymentName>
    </configuration>
</plugin>
```

publishingServerId must match the server ID in Maven settings.xml. autoPublish=false keeps Publish manual after validation so the release owner can review.

The plugin automatically generates checksums for files in the bundle per default configuration. The plugin does not automatically create all prerequisites: you must still create sources/Javadoc JARs, GPG signatures, and valid POM metadata.

### Configuring Maven settings.xml

In Maven user settings, add the server:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>PORTAL_TOKEN_USERNAME</username>
            <password>PORTAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

Replace placeholders with the Portal token username/password. Settings files containing credentials must be protected and never committed to the repository. In CI, generate settings from the secret store in a temporary workspace and delete them per policy after the job.

## 10. Building the Bundle in No-Upload Mode

Before submitting the bundle to the Portal, build a local bundle for review. Plugin 0.12.0 has the skipUpload option: the plugin still stages and builds the archive, then stops before uploading.

Create a separate Maven profile:

```xml
<profiles>
    <profile>
        <id>bundle-only</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.sonatype.central</groupId>
                    <artifactId>central-publishing-maven-plugin</artifactId>
                    <configuration>
                        <skipUpload>true</skipUpload>
                    </configuration>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

Run:

```sh
mvn --batch-mode -Pbundle-only clean deploy
```

The plugin builds the bundle without sending it to Central. By default, the bundle is at:

```text
target/central-publishing/central-bundle.zip
```

If the path changes due to outputDirectory/outputFilename configuration, record the actual location in the release record.

### Inspecting the Bundle

Extract the bundle to a temporary directory and check the layout:

```text
com/acme/training/date-utils-core/1.0.0/
    date-utils-core-1.0.0.jar
    date-utils-core-1.0.0.jar.asc
    date-utils-core-1.0.0.jar.md5
    date-utils-core-1.0.0.jar.sha1
    date-utils-core-1.0.0.pom
    date-utils-core-1.0.0.pom.asc
    date-utils-core-1.0.0.pom.md5
    date-utils-core-1.0.0.pom.sha1
    date-utils-core-1.0.0-sources.jar
    date-utils-core-1.0.0-sources.jar.asc
    date-utils-core-1.0.0-javadoc.jar
    date-utils-core-1.0.0-javadoc.jar.asc
```

The list above shows the main files to review; the plugin may generate additional .sha256 and .sha512 checksums. .asc signatures do not need separate checksums. Check that all files have the exact version and do not contain -SNAPSHOT.

Compute SHA-256 for the bundle and save it in the release evidence:

```sh
sha256sum target/central-publishing/central-bundle.zip
```

On Windows PowerShell:

```powershell
Get-FileHash target/central-publishing/central-bundle.zip -Algorithm SHA256
```

Review the inventory, POM, signatures, checksums, and archive size. If there are extra, missing, or wrong-GAV files, fix the build and create a new bundle. Do not manually edit the archive after signing.

## 11. Uploading and Validation on Central Portal

Perform this step only when the team has a real namespace, a valid token, and has reviewed the bundle. If following the simulation path, stop at bundle-only and move to consumer testing.

### Uploading with Maven

When omitting the bundle-only profile, the following command uploads the bundle to Central Portal:

```sh
mvn --batch-mode clean deploy
```

With autoPublish=false, the plugin uploads and waits for validation; the release still requires a manual Publish action in the Portal after validation succeeds.

Record:

- Deployment ID.
- Deployment name.
- GAV/PURL.
- Upload timestamp.
- Validation results.

### Checking Status

Sign in to Central Portal → Publishing → Deployments. Open the newly created deployment and read Validation Results.

| State | Meaning | Action |
|---|---|---|
PENDING | Deployment is waiting to be processed | Wait for Portal update |
VALIDATING | Central is checking the bundle | Monitor validation results |
VALIDATED | Bundle passed validation | Review GAV/file inventory before Publishing |
PUBLISHING | Central is distributing the release | Wait for final state |
PUBLISHED | Release is public | Begin consumer verification |
FAILED | Upload/validation/publish failed | Read errors, fix source build, and create a new deployment |

Do not click Publish before verifying the GAV, version, namespace, file inventory, and signature fingerprint. Once public, a release is immutable.

### Handling Validation Failures

| Error | What to Check |
|---|---|
Missing sources/Javadoc | Check attach-sources/attach-javadocs plugins and classifier filenames |
Missing signature | Check GPG plugin, verify phase, and key availability in build environment |
Invalid signature | Verify .asc matches the exact artifact and public key/fingerprint |
Missing POM metadata | Check name, description, URL, license, developers, SCM |
Namespace/groupId mismatch | Cross-check groupId against verified namespaces |
Version already exists | Choose a new version; do not edit or overwrite an old release |
Missing checksum | Check plugin checksum settings and bundle inventory |

After fixing, rebuild the bundle from the reviewed source/tag and create a new deployment. Do not edit files inside an old deployment assuming the Portal will automatically pick up the new copy.

## 12. Consumer Verification with Maven

Create a consumer project outside the producer workspace. The consumer declares only the GAV; do not use mavenLocal(), mvn install, or manually copied JAR files.

Example consumer POM:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo.consumer</groupId>
    <artifactId>date-utils-consumer-maven</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
    <dependencies>
        <dependency>
            <groupId>com.acme.training</groupId>
            <artifactId>date-utils-core</artifactId>
            <version>1.0.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Create a consumer test file to confirm the API downloaded from Central:

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.date.DateRange;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class ConsumerTest {
    @Test
    void usesDateUtilsCoreFromCentral() {
        DateRange range = new DateRange(
            LocalDate.of(2026, 1, 1),
            LocalDate.of(2026, 1, 8)
        );
        assertEquals(7, range.lengthInDays());
    }
}
```

Replace the example GAV with the real published coordinate. This test forces Maven to compile and execute code calling the downloaded artifact's API.

Create a fresh local repository:

```sh
mvn --batch-mode \
  -U \
  -Dmaven.repo.local="$PWD/.verification/m2" \
  clean verify
```

Inspect the dependency tree:

```sh
mvn --batch-mode \
  -Dmaven.repo.local="$PWD/.verification/m2" \
  dependency:tree
```

Expected results:

- Maven downloads the POM/JAR from Central or the configured consumer repository.
- GAV resolves to the exact version.
- Consumer compiles when calling the public API.
- Transitive dependencies resolve properly.
- Does not rely on artifacts installed in the maintainer's Maven local repository.

## 13. Consumer Verification with Gradle

Create an independent Gradle project, without declaring mavenLocal():

```kotlin
plugins {
    id("java")
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.training:date-utils-core:1.0.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

Create the test file at the consumer project path `src/test/java/demo/ConsumerTest.java`:

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.acme.date.DateRange;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class ConsumerTest {
    @Test
    void usesDateUtilsCoreFromCentral() {
        DateRange range = new DateRange(
            LocalDate.of(2026, 1, 1),
            LocalDate.of(2026, 1, 8)
        );
        assertEquals(7, range.lengthInDays());
    }
}
```

Replace the example GAV with the real release. The test forces Gradle to resolve dependencies, compile the API, and run tests from the configured repository.

Run with a fresh Gradle user home:

```sh
GRADLE_USER_HOME="$PWD/.verification/gradle-home" \
  ./gradlew --no-daemon \
  --refresh-dependencies \
  --no-build-cache \
  --rerun-tasks \
  clean test
```

Inspect the dependency graph:

```sh
GRADLE_USER_HOME="$PWD/.verification/gradle-home" \
  ./gradlew dependencies --configuration runtimeClasspath
```

Expected results:

- Gradle downloads the module from Maven Central.
- Compile/runtime dependency graphs are right.
- No missing dependencies caused by wrong POM/Gradle metadata.
- Build does not pull artifacts from the Maven local repository.

The Maven consumer verifies the POM; the Gradle consumer can additionally verify Gradle Module Metadata and variants. Both must run on independent projects.

## 14. Post-Publish Verification Directly from Central

After the deployment reaches PUBLISHED status, check the repository path:

```text
https://repo.maven.apache.org/maven2/com/acme/training/date-utils-core/1.0.0/
```

Convert groupId into a path by replacing dots with forward slashes. Download the files:

- POM.
- Main JAR.
- Sources JAR.
- Javadoc JAR.
- .asc signatures.
- Checksums.

Download the JAR and check SHA-256:

```sh
curl --fail --location \
  --output date-utils-core-1.0.0.jar \
  https://repo.maven.apache.org/maven2/com/acme/training/date-utils-core/1.0.0/date-utils-core-1.0.0.jar

sha256sum date-utils-core-1.0.0.jar
```

Compare the downloaded digest with the release evidence generated from the reviewed bundle. Verify the signature with a trusted public key:

```sh
gpg --verify date-utils-core-1.0.0.jar.asc date-utils-core-1.0.0.jar
```

If the Portal already reports PUBLISHED but the URL initially returns 404, confirm the groupId path/version, wait a reasonable time for propagation, and retry within limits. Do not re-upload the same GAV to handle propagation delay.

## 15. Designing CI/CD Release Gates

Organize the pipeline into stages:

```text
Protected release tag
        |
        v
Checkout exact commit + setup pinned JDK/Maven
        |
        v
Unit tests + static checks + metadata validation
        |
        v
Build sources/Javadoc + GPG signing
        |
        v
Create bundle + inspect inventory + verify signatures
        |
        v
Consumer Maven/Gradle tests (release candidate/staging)
        |
        v
Protected environment approval
        |
        v
Upload to Central Portal (autoPublish=false)
        |
        v
Validation review + manual Publish approval
        |
        v
Wait for PUBLISHED + direct Central verification
        |
        v
Archive release evidence
```

### Pipeline Checklist

1. Only protected release tags trigger the publish job.
2. Check out the exact commit/tag and record the commit SHA.
3. Use pinned JDK/Maven/plugin versions.
4. Retrieve the Central Portal token and GPG key from a secret store.
5. Do not print environment variables, Maven settings, or HTTP Authorization headers to logs.
6. Run tests, package, Javadoc, and GPG signing before uploading.
7. Build the bundle and save the file inventory/hashes.
8. Enforce environment approval before the upload step.
9. Keep autoPublish=false if the organization requires manual approval after validation.
10. Complete the pipeline only when the Portal confirms PUBLISHED and consumer tests can download the artifact.

### Pipeline Pseudocode

```yaml
release:
  trigger: protected-tag-v*
  environment: central-production
  steps:
    - checkout_exact_tag
    - setup_pinned_jdk_and_maven
    - restore_gpg_signing_key_from_secret_store
    - create_maven_settings_from_portal_token_secrets
    - run: mvn --batch-mode clean verify
    - run: mvn --batch-mode -Pbundle-only clean deploy
    - inspect_bundle_and_verify_signatures
    - require_release_approval
    - run: mvn --batch-mode clean deploy
    - wait_for_portal_validation
    - require_publish_approval
    - publish_in_central_portal
    - verify_public_repository_and_consumers
    - archive_release_evidence
```

This is pseudocode for pipeline design, not a workflow YAML that can run verbatim. Replace placeholder steps with actions/tasks for your CI platform. Never put literal tokens or private keys into workflow files.

For fully automated publishing pipelines, you can enable autoPublish=true and configure waitUntil=published. Only apply this once the organization has protected tags, environment approvals, least-privilege secrets, and a reliable bundle review process.

## 16. Failure Scenarios for Diagnostic Practice

### Scenario A: Bundle Validation Reports Missing Sources JAR

**Symptom:** the main JAR is present, but the deployment fails validation.

**Resolution:**

1. Check whether maven-source-plugin is bound to the right module.
2. Check for the sources JAR file in target.
3. Check the files inside the extracted bundle.
4. Build a new bundle and compare the inventory before re-uploading.

### Scenario B: Signature Exists but Fingerprint Is Wrong

**Symptom:** gpg --verify reports a valid signature, yet the fingerprint does not belong to the release plan.

**Resolution:**

1. Check the runner's keyring and default signing key.
2. Compare the full fingerprint against the release record.
3. Confirm the corresponding public key has been distributed.
4. Re-sign the entire bundle from the locked source/tag.
5. Do not publish a bundle with an unclear signature origin.

### Scenario C: Maven Consumer Passes but Gradle Consumer Fails

**Symptom:** Maven resolves transitive dependencies, yet Gradle fails to find a variant or dependency.

**Resolution:**

1. Inspect the POM downloaded from Central.
2. Inspect Gradle Module Metadata if the publication released a .module file.
3. Check variant attributes and dependency scopes.
4. Use a fresh Gradle user home and run --refresh-dependencies.
5. Run the consumer test outside the multi-module reactor.

### Scenario D: Portal Shows PUBLISHED Yet Consumer Receives 404

**Symptom:** deployment completed, yet the repository URL does not serve the file yet.

**Resolution:**

1. Confirm the deployment ID and PUBLISHED status.
2. Verify the groupId path, artifactId, and version.
3. Wait for propagation and retry within bounds.
4. Test from an independent runner/network.
5. If it persists, send the deployment ID and request details to Central Support.

## 17. Release Evidence and Handover Report

Store an evidence folder for each version:

```text
release-evidence/
└── 1.0.0/
    ├── release-plan.md
    ├── commit-and-toolchain.txt
    ├── bundle-inventory.txt
    ├── bundle.sha256
    ├── signing-fingerprint.txt
    ├── deployment-id.txt
    ├── portal-validation.txt
    ├── maven-consumer-result.txt
    ├── gradle-consumer-result.txt
    └── public-artifact-checksums.txt
```

Do not store Portal tokens, private keys, or passphrases in this dossier. Store only fingerprints, secret reference/identifiers if policy allows, and credential-free evidence.

### Release Report Template

```text
Project:
GAV:
Namespace:
Source commit:
Release tag:
JDK / Maven:
Central plugin version:
GPG fingerprint:
Bundle SHA-256:
Deployment ID:
Portal validation:
Portal publish state:
Maven consumer:
Gradle consumer:
Public artifact verification:
Release owner:
Approver:
Open issues:
```

## 18. Evaluation Criteria for the Hands-On Exercise

| Item | Points | Passing Condition |
|---|---:|---|
GAV and namespace | 10 | Valid namespace, version, and release plan |
POM metadata | 15 | Complete project info, license, developers, SCM, and dependencies |
Build artifacts | 10 | JAR, sources, and Javadoc created properly |
GPG signing | 15 | Valid signatures and matching fingerprint |
Bundle validation | 15 | Accurate inventory, checksums, layout, and POM |
Portal release flow | 10 | Deployment ID, validation, and publish state recorded |
Maven/Gradle consumers | 15 | Two independent consumers resolve, compile, and run |
CI/CD and evidence | 10 | Has approval gates, secret handling, and release record |
**Total** | **100** | |

### Disqualifying Conditions

- Publishing with a namespace outside authorized ownership.
- Attempting to overwrite an already existing version.
- Tokens/private keys/passphrases appearing in Git or public logs.
- Bundle missing signatures or using an unapproved fingerprint.
- Testing only with mvn install, mavenLocal(), or stale caches.
- No consumer verification from the public repository after publishing.

## 19. Completion Checklist

### Before Upload

- [ ] Namespace is verified and account has publishing rights.
- [ ] GAV/version locked and never previously published.
- [ ] POM has accurate metadata and dependencies.
- [ ] Unit tests and build pass.
- [ ] JAR, sources JAR, and Javadoc JAR are in the output.
- [ ] All files signed and signatures verified.
- [ ] Public key/fingerprint distributed and recorded.
- [ ] Bundle has checksums and inventory.
- [ ] Bundle reviewed; no extra files or wrong GAVs.

### In the Portal

- [ ] Deployment ID recorded.
- [ ] Validation Results have no remaining errors.
- [ ] Reviewer confirmed GAV, namespace, version, and fingerprint.
- [ ] Publish executed only after approval.
- [ ] Portal displays PUBLISHED status.

### After Publish

- [ ] POM/JAR/classifiers downloadable from Central.
- [ ] SHA-256 matches release evidence.
- [ ] GPG signatures valid.
- [ ] Clean Maven consumer resolves and runs.
- [ ] Clean Gradle consumer resolves and runs.
- [ ] CI job and deployment ID archived.
- [ ] Release report handed over to maintainers.

## 20. Self-Check Exercises

**Exercise 1.** Why must the namespace be verified before building a release?

**Answer:** The namespace is the publishing authorization boundary. If groupId does not sit under a verified namespace or the account lacks permission, Central rejects the upload. Early verification avoids creating a bundle with an invalid GAV.

**Exercise 2.** Does Central Publishing Maven Plugin automatically generate the sources JAR, Javadoc JAR, and GPG signatures?

**Answer:** No. The plugin generates the bundle and checksums per configuration, while the producer must still generate sources/Javadoc and sign each file. POM metadata must also be declared properly.

**Exercise 3.** Why does the hands-on exercise use skipUpload=true before a real upload?

**Answer:** This mode builds the local bundle while stopping before sending it to the Portal. The team can verify GAV, file inventory, checksums, and signatures before creating a deployment.

**Exercise 4.** Does successful Portal validation mean the artifact is already public?

**Answer:** Not yet. With autoPublish=false, a deployment in the VALIDATED state still requires an authorized person to click Publish. Afterward, wait for the PUBLISHED state.

**Exercise 5.** Can you fix a JAR of an already published version and re-upload under the same GAV?

**Answer:** No. Maven Central treats published releases as immutable. You must fix the source and release a new version.

**Exercise 6.** Why are both Maven and Gradle consumer tests needed?

**Answer:** Maven primarily resolves POMs, while Gradle can also use Gradle Module Metadata and variants. A publication might work for Maven yet have wrong metadata/variants for Gradle.

**Exercise 7.** Should release CI store tokens and private keys in release evidence for reproducibility?

**Answer:** No. Only store fingerprints, deployment IDs, digests, commit/tag, and verification results. Tokens/private keys/passphrases must stay in the secret manager.

## 21. Proposed Operational Workflow

1. **Lock GAV and permissions.** Verify namespace, organization, version, and owner.
2. **Build producer.** Run unit tests, compile, and package from a fixed commit/tag.
3. **Create metadata.** Inspect POM, dependencies, license, developers, and SCM.
4. **Create auxiliary files.** Generate sources/Javadoc and GPG signatures.
5. **Create bundle-only.** Use skipUpload to build a local bundle and review inventory.
6. **Controlled upload.** Use Portal token from secret store and keep manual publish approval.
7. **Validation.** Fix any Portal errors before Publishing.
8. **Publish.** Only authorized approvers execute the Publish action.
9. **Consumer verification.** Use a fresh Maven local repository and fresh Gradle user home.
10. **Post-check.** Download files from Central, verify SHA-256/signatures, and save evidence.
11. **Handover.** Update release record, notify maintainers, and archive the dossier.

## References

- [Sonatype — Publishing with the Central Publishing Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Maven Central Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — GPG Signing Requirements](https://central.sonatype.org/publish/requirements/gpg/)
- [Sonatype — Namespace Registration](https://central.sonatype.org/register/namespace/)
- [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Publisher API and Deployment Status](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Component Immutability](https://central.sonatype.org/publish/requirements/immutability/)
- [Apache Maven — Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/)
- [Gradle — Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html)

A complete release does not end with a successful upload. The team must prove the namespace is valid, the bundle has complete metadata/signatures/checksums, Central has published the exact version, and independent consumers can resolve, compile, and run the library with both Maven and Gradle.
