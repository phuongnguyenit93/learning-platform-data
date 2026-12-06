# Publishing a Library with Gradle Including POM, Sources, and Javadoc

In this hands-on lab, you will package a Java library using Gradle and publish it to a Maven hosted repository in Sonatype Nexus Repository. A single publish operation will upload the main JAR, the POM describing the library's coordinates and metadata, a sources JAR, and a Javadoc JAR. You will then verify the uploaded files in Nexus and use another Gradle project to download the library.

This exercise simulates a step in the artifact build and release pipeline: the development team creates a reusable library version, while Nexus manages storage and distribution of that version to downstream applications.

## Expected Outcomes

After completing this lab, you will be able to:

- Create a Maven hosted repository suitable for release versions.
- Configure Gradle `maven-publish` to create a Maven publication from a Java component.
- Include the POM, main JAR, sources JAR, and Javadoc JAR in the same publication.
- Supply credentials to Gradle via environment variables or a secret store.
- Publish to the right Nexus endpoint, inspect Maven coordinates, and verify artifact consumption.
- Recognize common errors involving URLs, permissions, release/snapshot policies, and publication contents.

## Prerequisites

You need:

- A development machine with JDK 17 and the Gradle Wrapper used by the project. You may use a Gradle version approved by your project team and compatible with the JDK.
- A Nexus Repository 3 instance accessible over HTTPS.
- Nexus administrative privileges to create repositories, or have an administrator prepare the repository beforehand.
- A publishing account granted permissions on the target Maven hosted repository.
- An account or read permissions to inspect artifacts after publishing.

In the examples, replace `nexus.example.com` with your actual Nexus hostname. Never put real passwords in build files, committed `gradle.properties`, command-line arguments containing secrets, or CI logs.

## Part 1. Prepare a Maven Hosted Repository in Nexus

Sign in to the Nexus admin UI, open **Administration → Repository → Repositories**, and create a new repository with the following properties:

| Property | Lab value |
|---|---|
| Recipe/Format | Maven2 |
| Type | Hosted |
| Name | `maven-releases` |
| Version policy | Release |
| Layout policy | Strict |
| Deployment policy | Disable redeploy |
| Blob store | Blob store designated by the administrator, e.g. `default` |

Save the repository. The publish endpoint will look like:

```text
https://nexus.example.com/repository/maven-releases/
```

A hosted repository is the destination for artifacts published by your team. A Maven group repository is typically configured for clients downloading dependencies; a proxy repository caches artifacts from remote repositories. In this lab, Gradle publishes directly to the hosted repository.

### Check publish permissions

The lab account needs appropriate permissions on the `maven-releases` repository. In Nexus Repository 3, permissions are typically configured using repository view privileges scoped by format and repository name. For deploy operations, administrators typically review `add` and `edit` permissions on the specific repository; read or browse permissions may be needed for verification. Specific privilege names follow the pattern `nx-repository-view-maven2-maven-releases-...`.

Grant permissions only on the required repository in accordance with your organization's authorization policy. Do not use an admin account to run pipelines. If you do not have permission to create repositories or roles, ask an administrator to prepare the repository and publishing account before proceeding.

## Part 2. Create the Java Library Project

Create a project directory named `sample-library`. Inside it, create the following structure:

```text
sample-library/
  settings.gradle
  build.gradle
  src/
    main/
      java/
        com/
          example/
            Greeter.java
```

In `settings.gradle`, set the project name:

```groovy
rootProject.name = 'sample-library'
```

Create `src/main/java/com/example/Greeter.java`:

```java
package com.example;

/**
 * A small greeting library used by the publishing lab.
 */
public final class Greeter {

    /**
     * Builds a greeting for the supplied name.
     *
     * @param name recipient name
     * @return greeting message
     */
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

Javadoc on the class and method gives the Javadoc JAR meaningful content. In real projects, document public APIs, parameters, return values, and exceptions according to your team's conventions.

## Part 3. Configure the Gradle Publication

Create `build.gradle` with the following contents:

```groovy
import org.gradle.api.credentials.PasswordCredentials

plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'sample-library'

            pom {
                name = 'Sample Library'
                description = 'A small Java library for the Nexus publishing lab.'
                url = 'https://example.com/sample-library'

                licenses {
                    license {
                        name = 'Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0.txt'
                        distribution = 'repo'
                    }
                }

                developers {
                    developer {
                        id = 'example-team'
                        name = 'Example Team'
                    }
                }

                scm {
                    connection = 'scm:git:https://example.com/team/sample-library.git'
                    developerConnection = 'scm:git:ssh://example.com/team/sample-library.git'
                    url = 'https://example.com/team/sample-library'
                }
            }
        }
    }

    repositories {
        maven {
            name = 'nexus'
            url = uri(providers.gradleProperty('nexusUrl').getOrElse(
                'https://nexus.example.com/repository/maven-releases/'
            ))
            credentials(PasswordCredentials)
        }
    }
}
```

Key parts of the configuration:

- `java-library` creates a publishable Java component.
- `maven-publish` provides publications and tasks to publish to a Maven repository.
- `group`, `artifactId`, and `version` define the library's Maven coordinates.
- `from components.java` includes the Java component in the publication.
- `withSourcesJar()` and `withJavadocJar()` produce source and documentation artifacts and attach them to the Java component so the publication publishes them alongside the main JAR.
- `pom { ... }` declares additional metadata for the POM. Replace the URL, license, developer, and SCM fields with real library details before any official release.
- The `nexus` repository uses `PasswordCredentials`. Gradle can read `nexusUsername` and `nexusPassword` from project properties; this lab passes them via `ORG_GRADLE_PROJECT_...` environment variables.

The publication's Maven coordinates are:

| Element | Value |
|---|---|
| Group | `com.example` |
| Artifact | `sample-library` |
| Version | `1.0.0` |
| Coordinates | `com.example:sample-library:1.0.0` |

When publishing to Maven, the storage path is derived from groupId, artifactId, and version. Thus, this artifact will reside under `com/example/sample-library/1.0.0/` in the Maven repository.

## Part 4. Build and Inspect Artifacts Locally

Run the Gradle Wrapper from the `sample-library` directory.

On Linux or macOS:

```bash
./gradlew clean build generatePomFileForMavenJavaPublication
```

On Windows PowerShell:

```powershell
.\gradlew.bat clean build generatePomFileForMavenJavaPublication
```

The build must complete successfully. Check the generated files in `build/libs/`:

```text
sample-library-1.0.0.jar
sample-library-1.0.0-sources.jar
sample-library-1.0.0-javadoc.jar
```

Inspect the JAR contents using the JDK `jar` tool:

```bash
jar tf build/libs/sample-library-1.0.0.jar
jar tf build/libs/sample-library-1.0.0-sources.jar
jar tf build/libs/sample-library-1.0.0-javadoc.jar
```

Expected observations:

- The main JAR contains `com/example/Greeter.class`.
- The sources JAR contains `com/example/Greeter.java`.
- The Javadoc JAR contains documentation generated from Javadoc, typically including `index.html` and API pages.

Gradle also generates the POM at:

```text
build/publications/mavenJava/pom-default.xml
```

Open this file and verify `groupId`, `artifactId`, `version`, `packaging`, and the declared metadata fields. The POM is the publication descriptor used by Maven and Gradle clients when resolving dependencies.

If the sources or Javadoc JAR is missing, check the `withSourcesJar()` and `withJavadocJar()` calls inside the `java` block, and confirm the publication is built from `components.java`.

## Part 5. Supply Credentials Securely and Publish

Gradle retrieves credentials matching the repository name `nexus`. Set the following environment variables in your terminal session or configure them from your CI secret store:

| Environment variable | Value |
|---|---|
| `ORG_GRADLE_PROJECT_nexusUrl` | `https://nexus.example.com/repository/maven-releases/` |
| `ORG_GRADLE_PROJECT_nexusUsername` | Publishing account username |
| `ORG_GRADLE_PROJECT_nexusPassword` | Password or token accepted by Nexus |

On Bash (Linux/macOS if using Bash), you can enter credentials interactively to avoid recording passwords directly in commands:

```bash
export ORG_GRADLE_PROJECT_nexusUrl='https://nexus.example.com/repository/maven-releases/'
read -r -p 'Nexus username: ' ORG_GRADLE_PROJECT_nexusUsername
read -r -s -p 'Nexus password/token: ' ORG_GRADLE_PROJECT_nexusPassword
printf '\n'
export ORG_GRADLE_PROJECT_nexusUsername ORG_GRADLE_PROJECT_nexusPassword

./gradlew --no-daemon publishMavenJavaPublicationToNexusRepository

unset ORG_GRADLE_PROJECT_nexusUsername ORG_GRADLE_PROJECT_nexusPassword ORG_GRADLE_PROJECT_nexusUrl
```

On Windows PowerShell, you can read the password as a SecureString and pass it into the Gradle process environment variables:

```powershell
$env:ORG_GRADLE_PROJECT_nexusUrl = 'https://nexus.example.com/repository/maven-releases/'
$env:ORG_GRADLE_PROJECT_nexusUsername = Read-Host 'Nexus username'
$securePassword = Read-Host 'Nexus password/token' -AsSecureString
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try {
    $env:ORG_GRADLE_PROJECT_nexusPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
    .\gradlew.bat --no-daemon publishMavenJavaPublicationToNexusRepository
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
    Remove-Item Env:ORG_GRADLE_PROJECT_nexusUsername -ErrorAction SilentlyContinue
    Remove-Item Env:ORG_GRADLE_PROJECT_nexusPassword -ErrorAction SilentlyContinue
    Remove-Item Env:ORG_GRADLE_PROJECT_nexusUrl -ErrorAction SilentlyContinue
}
```

In pipelines, configure these three variables using the secret/environment variable mechanism provided by your CI platform. Do not enable debug modes that could print credentials, do not store them in the repository, and do not embed tokens in URLs.

The `publishMavenJavaPublicationToNexusRepository` task is generated from the publication name `mavenJava` and repository `nexus`. If the task does not exist, check the `maven-publish` plugin, publication name, repository name, and task list via `./gradlew tasks --all` or `.\gradlew.bat tasks --all`.

When publishing succeeds, Gradle finishes the task without upload errors. This only confirms the client completed the publish request; proceed to inspect the contents in Nexus in the next section.

In addition to the POM and JARs, modern Gradle versions may publish a Gradle Module Metadata file with the `.module` extension. This is supplemental metadata Gradle uses to describe component variants; its presence does not replace the POM or the three JARs verified in this lab.

## Part 6. Verify the Publication in Nexus

Sign in to Nexus with an account that has read access, open the `maven-releases` repository, and browse along the Maven path:

```text
com/
  example/
    sample-library/
      1.0.0/
        sample-library-1.0.0.pom
        sample-library-1.0.0.jar
        sample-library-1.0.0-sources.jar
        sample-library-1.0.0-javadoc.jar
```

Inspect the component and confirm all four files are present. Open or download the POM to compare coordinates and metadata against the `pom-default.xml` verified locally. You can download each JAR and use `jar tf` to confirm its contents.

If the Search UI does not show results immediately, check the path directly in Browse or wait for the indexing task according to your Nexus configuration. Do not repeatedly publish the same release version just to make Search results appear. Release repositories usually disable redeploy to protect the immutability of published versions.

## Part 7. Verify Consumption from Another Project

Create a separate Gradle project named `sample-consumer`. Configure the repository and dependency in the consumer project's `build.gradle`:

Initialize the Gradle Wrapper for the consumer project by running `gradle wrapper` if Gradle is installed locally, or copy the wrapper files (`gradlew`, `gradlew.bat`, and `gradle/wrapper/`) from the `sample-library` project.

In `settings.gradle` for this project, set the name:

```groovy
rootProject.name = 'sample-consumer'
```

```groovy
import org.gradle.api.credentials.PasswordCredentials

plugins {
    id 'application'
}

repositories {
    maven {
        name = 'nexus'
        url = uri(providers.gradleProperty('nexusUrl').getOrElse(
            'https://nexus.example.com/repository/maven-releases/'
        ))
        credentials(PasswordCredentials)
    }
}

dependencies {
    implementation 'com.example:sample-library:1.0.0'
}

application {
    mainClass = 'com.example.app.App'
}
```

Create `src/main/java/com/example/app/App.java`:

```java
package com.example.app;

import com.example.Greeter;

public class App {
    public static void main(String[] args) {
        System.out.println(new Greeter().greet("Nexus"));
    }
}
```

Supply the `ORG_GRADLE_PROJECT_nexusUrl`, `ORG_GRADLE_PROJECT_nexusUsername`, and `ORG_GRADLE_PROJECT_nexusPassword` environment variables as in the publish step, then run:

```bash
./gradlew run
```

Or on Windows:

```powershell
.\gradlew.bat run
```

Expected output:

```text
Hello, Nexus!
```

The first run downloads the artifact from Nexus and stores it in Gradle's dependency cache. To re-verify downloading from the repository, you can use a separate Gradle user home/cache for the test run or delete only that dependency's cache in the lab environment. Never wipe a shared cache on a developer machine or production runner just to run a test.

## Part 8. Experiment with Snapshots

Release `1.0.0` was published to a repository with version policy `Release`. When developing the next version, you can use version `1.1.0-SNAPSHOT` and a separate Maven hosted repository with version policy `Snapshot`, such as `maven-snapshots`.

To test this, change:

```groovy
version = '1.1.0-SNAPSHOT'
```

and provide the snapshot repository URL:

```text
https://nexus.example.com/repository/maven-snapshots/
```

You can pass this URL via `ORG_GRADLE_PROJECT_nexusUrl` when running publish. Ensure the target repository is configured with version policy `Snapshot` and the account has deploy permissions on that repository. Do not publish snapshots to a release repository or releases to a snapshot repository. Keep release versions immutable; when you need to release changes, increment to a new version rather than enabling redeploy for published releases.

## Part 9. Lab Troubleshooting

| Symptom | What to check |
|---|---|
| HTTP 401 Unauthorized | Verify username/token, token expiration, authentication realm, and `ORG_GRADLE_PROJECT_nexusUsername`/`nexusPassword` environment variables. Check whether Gradle is receiving the project properties properly. |
| HTTP 403 Forbidden | Check roles and privileges on the exact repository, especially add/update component privileges; check whether a content selector or access policy restricts the path. |
| HTTP 404 Not Found | Check hostname, context path, and `/repository/<repository-name>/` URL; confirm the repository exists and the name in the URL matches Nexus. |
| Publish rejected due to version policy | Match the `-SNAPSHOT` suffix against the target repository's version policy. Releases and snapshots must go to their respective repositories. |
| Cannot overwrite existing artifact | Check deployment policy. For releases, increment to a new version to republish; change redeploy policy only with explicit operational approval. |
| Missing `-sources.jar` or `-javadoc.jar` | Confirm `withSourcesJar()`, `withJavadocJar()`, and `from components.java`; inspect files in `build/libs/` before publishing. |
| Javadoc task fails | Read Javadoc error messages, check JDK/toolchain and public API documentation; run `./gradlew javadoc` separately to isolate documentation generation issues. |
| Publish reports success but component not found | Verify the exact hosted repository and Maven coordinates; browse the path in Browse, check request logs, and check indexing timing. |
| HTTP 5xx or timeout | Correlate `request.log`, `nexus.log`, and reverse proxy logs; check blob store capacity, Nexus health, network connectivity, and proxy timeout limits. |

When investigating, record the timestamp, Nexus node, Gradle task, Maven coordinates, and status code. Correlate the request with `request.log` and `nexus.log` during the same time window. Do not enable debug logging or share output containing tokens, Authorization headers, or unsanitized internal data.

## Deliverables and Completion Criteria

Save the following evidence to hand over lab results:

1. Configuration of `maven-releases` in Nexus: Maven2, Hosted, Release, and appropriate deployment policy.
2. `build.gradle`, `settings.gradle`, and `Greeter.java` source code of the library project.
3. `clean build` output along with the list of three generated JARs.
4. Generated POM at `build/publications/mavenJava/pom-default.xml` with accurate coordinates and metadata.
5. Output of the successful publish task and a screenshot or path of the component in Nexus showing the POM, main JAR, sources JAR, and Javadoc JAR.
6. Execution output of the `sample-consumer` project showing `Hello, Nexus!`.

Mark complete when all of the following criteria are met:

- [ ] Publication uses the exact coordinates `com.example:sample-library:1.0.0`.
- [ ] POM contains the expected groupId, artifactId, version, and metadata.
- [ ] Main JAR, `-sources.jar`, and `-javadoc.jar` are all generated locally.
- [ ] All four publication files appear in the correct Maven hosted repository on Nexus.
- [ ] The consumer project downloads the dependency from Nexus and runs successfully.
- [ ] Credentials are absent from source code, committed build files, and handover logs.

Through this lab, you configured Gradle to package and publish a Java library complete with metadata, source code, and API documentation. This workflow enables development teams to produce consistent artifacts for Nexus to store and distribute to downstream projects in the build and release pipeline.
