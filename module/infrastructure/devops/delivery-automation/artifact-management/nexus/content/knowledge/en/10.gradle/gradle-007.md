# Selecting a Release or Snapshot Repository by Artifact Version in Gradle

## 1. Why Must Gradle Pick the Right Publishing Repository?

In a setup using **Sonatype Nexus Repository** for artifact management, teams typically maintain two Maven hosted repositories: **`maven-releases`** for official releases and **`maven-snapshots`** for versions under active development. A Java/Kotlin library published by Gradle must go to the right repository based on the **artifact version**.

For example:

- `com.acme.platform:payment-sdk:1.4.0-SNAPSHOT` is a snapshot build and must be published to `maven-snapshots`.
- `com.acme.platform:payment-sdk:1.4.0` is a release build and must be published to `maven-releases`.
- `1.4.0-rc.1` does **not** end with `-SNAPSHOT`, so under this lesson's rule it routes to the release repository; an "RC" label does not automatically make it a snapshot.

Gradle does not automatically infer your organization's two Nexus URLs. We configure the **`maven-publish`** plugin, declare a Maven publication, and select **one publishing endpoint** based on the version. This lets CI/CD run the same `publish` task for both snapshots and releases while Nexus policies govern each artifact type independently.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **dependency download repositories** from **artifact publishing repositories** in Gradle.
2. Configure `maven-publish` in **Kotlin DSL** (`build.gradle.kts`) and **Groovy DSL** (`build.gradle`), routing the Nexus URL based on the `-SNAPSHOT` suffix.
3. Supply Gradle properties/CI secrets for authentication without storing passwords in source code.
4. Verify GAV coordinates, JAR/POM files, snapshot metadata, and artifact re-download results.
5. Troubleshoot wrong repository selection, 401/403/404 errors, release redeploys, and unintended pipeline publications.

> **Context:** Examples target Nexus Repository **3**, using placeholder hostname `https://nexus.example.com`, modern Gradle with the `maven-publish` plugin, and a Java library project. Check your actual Gradle version, project type, permissions, and live URLs before running in your environment.

## 2. Diagram: Reading Dependencies via Group, Publishing to Hosted

```mermaid
flowchart LR
    C["Gradle on dev machine / CI"] -->|"Resolve dependencies"| G["maven-public<br/>Maven group"]
    G --> HR["maven-releases<br/>hosted"]
    G --> HS["maven-snapshots<br/>hosted"]
    G --> PX["maven-central<br/>proxy"]
    PX --> UP["Maven Central"]
    C -->|"Publish version 1.4.0"| HR
    C -->|"Publish version 1.4.0-SNAPSHOT"| HS
```

Different repository blocks in Gradle serve different purposes:

| Gradle Block | Role | Typical Nexus URL |
|---|---|---|
| `repositories { ... }` in project or dependency resolution management | **Downloads** libraries and metadata during build/test | `/repository/maven-public/` |
| `publishing { repositories { ... } }` | **Uploads** publications produced by the project to Nexus | `/repository/maven-releases/` or `/repository/maven-snapshots/` |
| `publishing { publications { ... } }` | Declares artifacts and metadata **to publish** | Does not directly choose server URL |
| `pluginManagement { repositories { ... } }` in settings | Downloads Gradle plugins | Separately configured repository or plugin portal |

**Never use `maven-public` as a publishing URL** just because it works for dependency resolution. A Maven group serves reads aggregated across member repositories. Always target release/snapshot hosted repositories for writes; having read access to a group does not grant publish rights to hosted repos.

## 3. Preparing Nexus Repository

In the Nexus administration UI, open **Repositories** and confirm the following two repositories exist and are Online:

| Configuration Field | Release Hosted | Snapshot Hosted |
|---|---|---|
| Format | `maven2` | `maven2` |
| Type | `hosted` | `hosted` |
| Example Name | `maven-releases` | `maven-snapshots` |
| Maven Version Policy | **Release** | **Snapshot** |
| Deployment Policy | Should forbid redeploy for immutable releases | Per organizational snapshot policy |
| Publish URL | `https://nexus.example.com/repository/maven-releases/` | `https://nexus.example.com/repository/maven-snapshots/` |
| Storage | Healthy blob store with sufficient capacity | Healthy blob store with sufficient capacity |

If Nexus runs behind a reverse proxy or uses a custom context path, URLs may differ from these examples. **Always copy the active URL from your instance**—never reuse Nexus Repository 2 paths like `/nexus/content/repositories/...` on a default Nexus 3 deployment.

### Version Policy vs. Deployment Policy

**Version Policy** controls whether a repository accepts **release**, **snapshot**, or **Mixed** artifacts. For snapshot repositories, Maven versions normally end with `-SNAPSHOT`; Nexus and clients collaborate via metadata to map the logical version to concrete timestamp/build-number files.

**Deployment Policy** controls whether initial uploads or overwrites at the same artifact coordinates are permitted. Releases should be immutable; re-running a job to overwrite `1.4.0` should normally be rejected. Snapshots can be published repeatedly and require cleanup policies to prevent unbounded storage growth.

### CI Access Permissions

Service accounts need sufficient `add` (and related) privileges on the specific target hosted repository. Separate snapshot and release credentials when strict release governance is required. A job running `publish` with release privileges should be restricted by protected branches/tags, approvals, or release workflows.

Example NXRM3 privileges:

- `nx-repository-view-maven2-maven-snapshots-add` for the snapshot publishing account.
- `nx-repository-view-maven2-maven-releases-add` for the release publishing account.
- `read`/`browse` rights on repositories or groups if jobs re-download to verify.

Uploading metadata and deploy operations may require additional permissions depending on configuration—check logs and minimum format requirements before expanding roles. Never grant `nx-admin` just to fix a routine publish failure.

Sources: [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html), [Sonatype – Repository Management](https://help.sonatype.com/en/repository-management.html).

## 4. Version-Based Routing Rule

A simple rule aligned with Maven conventions:

```text
If project.version ends with "-SNAPSHOT"
  → publish to https://nexus.example.com/repository/maven-snapshots/
Otherwise
  → publish to https://nexus.example.com/repository/maven-releases/
```

### Prediction Table

| `project.version` | Classification Under Rule | Selected Repository |
|---|---|---|
| `0.9.0-SNAPSHOT` | Snapshot | `maven-snapshots` |
| `1.4.0-SNAPSHOT` | Snapshot | `maven-snapshots` |
| `1.4.0` | Release | `maven-releases` |
| `1.4.1-rc.1` | Does not end with `-SNAPSHOT` | `maven-releases` |
| `1.4.1-SNAPSHOT2` | Fails exact suffix check | `maven-releases` per string check, yet **should not be released** because it violates snapshot naming conventions |
| `1.4.1-snapshot` | Fails case-sensitive match | `maven-releases` per string check; standardize version casing |

**Common pitfall:** `project.version` is the actual value Gradle uses when building the publication. Git branch names like `main`, `release/*`, or `develop` do not automatically alter the version. The pipeline is responsible for setting the version prior to publishing and enforcing branch/tag checks appropriate for the release type.

```mermaid
flowchart TD
    A["./gradlew publish"] --> V["Read project.version"]
    V --> Q{"endsWith('-SNAPSHOT')?"}
    Q -->|"Yes"| S["Select maven-snapshots URL"]
    Q -->|"No"| R["Select maven-releases URL"]
    S --> P["Build JAR/POM/metadata<br/>and publish"]
    R --> P
    P --> N["Nexus checks policy + privileges"]
    N --> T["Verify GAV and re-download"]
```

Some Gradle guides check `endsWith("SNAPSHOT")`. This lesson uses **`-SNAPSHOT`** to avoid misclassifying versions ending in `SNAPSHOT` that violate standard Maven conventions.

## 5. Complete Kotlin DSL Configuration

Consider a Java library named `payment-sdk`; `settings.gradle.kts`:

```kotlin
rootProject.name = "payment-sdk"
```

Create `build.gradle.kts` with:

```kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.platform"

// Allow CI to pass -PartifactVersion=1.4.0 when publishing a release.
// Defaults to snapshot to prevent accidental release publishing.
version = providers.gradleProperty("artifactVersion")
    .orElse("1.4.0-SNAPSHOT")
    .get()

repositories {
    // Used solely to download dependencies during builds.
    mavenCentral()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "payment-sdk"
        }
    }

    repositories {
        maven {
            // A single publishing repository in Gradle:
            // URL is selected dynamically from project.version.
            name = "nexusTarget"

            val isSnapshot = project.version.toString().endsWith("-SNAPSHOT")
            url = uri(
                if (isSnapshot)
                    "https://nexus.example.com/repository/maven-snapshots/"
                else
                    "https://nexus.example.com/repository/maven-releases/"
            )

            // Gradle looks up properties:
            // nexusTargetUsername / nexusTargetPassword
            credentials(PasswordCredentials::class)
        }
    }
}
```

**Explanation:**

1. `java-library` provides the `java` component and JAR packaging for the library.
2. `maven-publish` adds Maven publication tasks.
3. `group`, `artifactId`, and `version` define GAV coordinates: `com.acme.platform:payment-sdk:1.4.0-SNAPSHOT` or `com.acme.platform:payment-sdk:1.4.0`.
4. `providers.gradleProperty("artifactVersion")` reads the version supplied by CI via `-PartifactVersion=...` or a Gradle property; defaulting to snapshot guards against accidentally publishing a release if omitted.
5. `publishing.publications.mavenJava` publishes the Java component and generates its POM; Gradle can also emit Gradle Module Metadata and extra assets as configured.
6. `publishing.repositories.maven` registers **only one** target named `nexusTarget`, selecting the URL from the current version.
7. `credentials(PasswordCredentials::class)` instructs Gradle to resolve credentials from properties matching the repository name. No secrets appear in the build script.

**Do not confuse `project.version` with a dependency's Maven group/version.** Here we are publishing **the artifact produced by this project**. When versions come from `gradle.properties`, parent/convention plugins, or CI, verify the final resolved value at configuration time.

### Guarding Against Accidental Default Versions

If your organization forbids defaulting to a snapshot version, require the property explicitly:

```kotlin
version = providers.gradleProperty("artifactVersion").get()
```

When `artifactVersion` is omitted, configuration fails fast and requires the caller to specify an explicit version. This suits centralized release pipelines, while a snapshot default is convenient during labs and local development.

## 6. Equivalent Groovy DSL Configuration

If the project uses `build.gradle`, the equivalent configuration is:

```groovy
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.acme.platform'
version = providers.gradleProperty('artifactVersion')
    .orElse('1.4.0-SNAPSHOT')
    .get()

repositories {
    mavenCentral()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifactId = 'payment-sdk'
        }
    }

    repositories {
        maven {
            name = 'nexusTarget'
            def isSnapshot = project.version.toString().endsWith('-SNAPSHOT')
            url = uri(isSnapshot
                ? 'https://nexus.example.com/repository/maven-snapshots/'
                : 'https://nexus.example.com/repository/maven-releases/')

            // Looks up Gradle properties:
            // nexusTargetUsername / nexusTargetPassword
            credentials(PasswordCredentials)
        }
    }
}
```

With Groovy DSL, set `rootProject.name = 'payment-sdk'` in `settings.gradle` to match the example JAR name. **Never keep both `build.gradle` and `build.gradle.kts` configuring the same project**; choose the syntax matching your project.

### Why Register Only One Publishing Repository?

A configuration that looks reasonable at first glance yet is **dangerous** is declaring both targets inside `publishing.repositories`:

```groovy
// Pitfall example — DO NOT use with ./gradlew publish:
publishing {
    repositories {
        maven {
            name = 'nexusReleases'
            url = uri('https://nexus.example.com/repository/maven-releases/')
        }
        maven {
            name = 'nexusSnapshots'
            url = uri('https://nexus.example.com/repository/maven-snapshots/')
        }
    }
}
```

Gradle's aggregate **`publish` task depends on publishing tasks for every publication to every registered repository**. With both declared above, `./gradlew publish` **attempts to push the same publication to both endpoints**, causing one to fail due to Nexus Version Policy. Gradle does not automatically pick release vs. snapshot between two declared repositories.

You can intentionally declare multiple repositories and invoke **named per-repository publish tasks** in multi-destination setups, provided CI orchestrates exact tasks and credentials. For a single artifact routed to release **or** snapshot by version, using **one repository with a dynamic URL** is simpler and safer.

Sources: [Gradle – Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html), [Gradle – Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html).

## 7. Supplying Credentials Securely to Gradle

### 7.1. Automatic Property Lookup from Repository `name`

With:

```kotlin
publishing {
    repositories {
        maven {
            name = "nexusTarget"
            credentials(PasswordCredentials::class)
        }
    }
}
```

Gradle looks for two **project properties**:

| Property Name | Expected Value |
|---|---|
| `nexusTargetUsername` | Username of the publish account or token user |
| `nexusTargetPassword` | Valid password/token per Nexus authentication config |

This snippet only illustrates credential naming; publishing still requires `url` as shown in Section 5. Gradle checks these properties when a task actually connects to the repository. Standard `build` or `publishToMavenLocal` tasks normally do not require Nexus credentials unless other steps access it.

**Common mistake:** renaming `name = "nexusTarget"` to `"companyNexus"` automatically changes the required properties to `companyNexusUsername` and `companyNexusPassword`.

### 7.2. Injecting via CI Environment Variables

Gradle converts environment variables prefixed with **`ORG_GRADLE_PROJECT_`** into project properties. Thus:

```text
ORG_GRADLE_PROJECT_nexusTargetUsername
    → Gradle property nexusTargetUsername

ORG_GRADLE_PROJECT_nexusTargetPassword
    → Gradle property nexusTargetPassword
```

In CI, inject both variables from a **secret manager / credential store**, never storing values in the source repository. Illustrative Bash commands on a runner already supplied with `CI_NEXUS_USER` and `CI_NEXUS_TOKEN`:

```bash
export ORG_GRADLE_PROJECT_nexusTargetUsername="$CI_NEXUS_USER"
export ORG_GRADLE_PROJECT_nexusTargetPassword="$CI_NEXUS_TOKEN"

./gradlew --no-daemon -PartifactVersion=1.4.0-SNAPSHOT clean build publish
```

This example assumes **a CI environment holding real secrets**. If source variables are empty or lack snapshot write privileges, Gradle/Nexus fails. Avoid enabling shell tracing (`set -x`), never echo sensitive variables, and never pass passwords on the CLI via `-P...Password=...` where they leak into logs or process lists.

On developer machines, credentials can live in **`~/.gradle/gradle.properties`** (inside the user's Gradle User Home with restricted filesystem permissions):

```properties
# Example property names; replace with real account/token in your personal file.
nexusTargetUsername=your-nexus-user
nexusTargetPassword=your-personal-token
```

**Never commit** a user file containing secrets into Git. Avoid putting passwords/tokens in repository `gradle.properties`, `build.gradle.kts`, or `settings.gradle.kts`. When using Gradle Configuration Cache, protect runner cache storage carefully since configuration state may be persisted in encrypted caches; use isolated/ephemeral runners and restrict cache access.

### 7.3. Using Different Accounts for Snapshots and Releases

A single publishing repository named `nexusTarget` can use **pipeline-injected credentials matching the release type**:

| Build Type | URL Selected by Version | CI Secret to Inject |
|---|---|---|
| Snapshot | `maven-snapshots` | Account/token restricted to snapshot publishing |
| Release | `maven-releases` | Account/token restricted to release publishing, exposed only to approved release jobs |

You do not need two accounts in the build script. Snapshot jobs set `ORG_GRADLE_PROJECT_nexusTargetUsername/Password` from snapshot secrets; release jobs inject release secrets. The repository block continues picking the URL from `project.version`.

The CI platform must gate access to release secrets **outside Gradle itself**. Someone able to edit a project version or run `publish` on an untrusted branch must not automatically gain release credentials.

Sources: [Gradle – Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html), [Gradle – Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html).

## 8. Hands-On Snapshot and Release Publishing

### 8.1. Preparing the Project

With the Kotlin DSL from Section 5 or Groovy DSL from Section 6:

1. Verify the Gradle Wrapper works: `./gradlew --version`.
2. Confirm `./gradlew clean build` succeeds; without Java sources, the Java plugin builds an empty JAR for practice, though real projects must inspect build outputs.
3. Verify URLs, accounts, licenses/Nexus policies, and network/TLS.
4. Confirm publication tasks were generated.
5. Pick an unpublished version when testing releases; snapshot versions must end with `-SNAPSHOT`.

List publish tasks:

```bash
./gradlew tasks --all
```

With publication `mavenJava` and repository `nexusTarget`, typical tasks are:

```text
publishMavenJavaPublicationToNexusTargetRepository
publish
publishToMavenLocal
generatePomFileForMavenJavaPublication
generateMetadataFileForMavenJavaPublication
```

Exact task names depend on declared publication and repository names. `publishToMavenLocal` writes only to the local Maven repository on the build machine; it **never sends artifacts to Nexus**, even when a remote publishing repository is configured.

### 8.2. Testing a Snapshot

Push a snapshot to Nexus:

```bash
./gradlew -PartifactVersion=1.4.0-SNAPSHOT clean build publish
```

**Expected outcomes:**

- Publication has GAV `com.acme.platform:payment-sdk:1.4.0-SNAPSHOT`.
- Selected URL is `https://nexus.example.com/repository/maven-snapshots/`.
- Gradle logs show `publishMavenJavaPublicationToNexusTargetRepository` succeeded.
- Nexus Browse displays the component and assets inside `maven-snapshots`.
- The snapshot includes POM, JAR, and Gradle/Nexus metadata; physical files may carry timestamp/build-number names per Maven snapshot layout.

Re-running the job with `1.4.0-SNAPSHOT` handles additional snapshot uploads according to hosted metadata/deployment policy and retention rules. Configure cleanup policies to prevent unbounded snapshot accumulation.

### 8.3. Testing a Release

Releases should correspond to an approved commit/tag and a version not yet present in Nexus:

```bash
./gradlew -PartifactVersion=1.4.0 clean build publish
```

**Expected outcomes:**

- Publication has GAV `com.acme.platform:payment-sdk:1.4.0`.
- Selected URL is `https://nexus.example.com/repository/maven-releases/`.
- Nexus accepts the initial deploy into the release-policy hosted repo.
- After publishing, JAR/POM can be re-downloaded from the release repo or a group containing it.

If the same version already exists and Nexus forbids redeploy, Gradle fails with a server error. **Never enable release overwrites just to make a re-run pass.** First inspect the existing version, checksum, and whether the build matches the right commit/tag; if fixes are needed, release a new version per organizational workflow.

### 8.4. Targeted Publish Task and Dry-Run

To run a specific publication:

```bash
./gradlew -PartifactVersion=1.4.0-SNAPSHOT \
  publishMavenJavaPublicationToNexusTargetRepository
```

To inspect the task execution plan without uploading artifacts:

```bash
./gradlew -PartifactVersion=1.4.0 publish --dry-run
```

```text
--dry-run only simulates Gradle task execution.
It does not verify credentials, Nexus HTTP endpoints,
publish permissions, or actual blob store health.
```

A successful `--dry-run` **is not enough** to prove a release will publish cleanly. Always test real uploads in a staging repository with matching policies, or against a dedicated allowed test GAV, and verify via actual HTTP requests.

## 9. Verifying Artifacts in Nexus and from a Client

### 9.1. Checking GAV and Maven Paths

Example GAV:

```text
groupId    = com.acme.platform
artifactId = payment-sdk
version    = 1.4.0
```

In Maven layout, the release JAR URL is typically:

```text
https://nexus.example.com/repository/maven-releases/com/acme/platform/payment-sdk/1.4.0/payment-sdk-1.4.0.jar
```

And the POM:

```text
https://nexus.example.com/repository/maven-releases/com/acme/platform/payment-sdk/1.4.0/payment-sdk-1.4.0.pom
```

In Nexus Browse, verify the right **repository**, groupId, artifactId, and version. Do not check only for the JAR: Gradle publishes a POM for Maven/Gradle dependency resolution, and may also emit Gradle Module Metadata and sources/Javadoc if configured. Snapshots include extra metadata allowing clients to resolve logical versions to concrete timestamped builds.

### 9.2. Downloading a Release and Comparing SHA-256

When the example project is named `payment-sdk`, the release build JAR is typically `build/libs/payment-sdk-1.4.0.jar`. Re-download from Nexus:

```bash
RELEASE_JAR_URL='https://nexus.example.com/repository/maven-releases/com/acme/platform/payment-sdk/1.4.0/payment-sdk-1.4.0.jar'

curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER:$NEXUS_READ_TOKEN" \
  --output /tmp/payment-sdk-1.4.0-from-nexus.jar \
  --write-out 'download_http=%{http_code}\n' \
  "$RELEASE_JAR_URL"

sha256sum \
  build/libs/payment-sdk-1.4.0.jar \
  /tmp/payment-sdk-1.4.0-from-nexus.jar
```

This snippet assumes `NEXUS_READ_USER` and `NEXUS_READ_TOKEN` are supplied safely via environment variables and the local build file remains intact. Pass verification only when HTTP returns 200 and both checksums match. Rebuilding a JAR later can change timestamps/checksums, so always compare against **the exact file that was published**, never a freshly rebuilt copy.

For snapshots, never guess timestamped filenames. Use a Maven/Gradle resolver to read `maven-metadata.xml` and resolve the right build.

### 9.3. Testing from Another Gradle Consumer

In a consuming project, declare the read source:

```kotlin
repositories {
    maven {
        name = "nexusRead"
        url = uri("https://nexus.example.com/repository/maven-public/")
        credentials(org.gradle.api.credentials.PasswordCredentials::class)
    }
}

dependencies {
    implementation("com.acme.platform:payment-sdk:1.4.0")
}
```

This is a `build.gradle.kts` fragment assuming a plugin providing `implementation` (such as `java-library`). If `maven-public` allows anonymous reads, omit `credentials(...)`; if auth is required, Gradle expects `nexusReadUsername` and `nexusReadPassword`.

Run from the **consumer's** workspace:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency payment-sdk \
  --configuration runtimeClasspath
```

To test snapshots, change the dependency version to `1.4.0-SNAPSHOT` and ensure the Nexus group includes `maven-snapshots`. Gradle treats Maven snapshots as **changing dependencies** by default, caching metadata for roughly **24 hours** before re-checking. To force a check for a newer snapshot:

```bash
./gradlew --refresh-dependencies dependencyInsight \
  --dependency payment-sdk \
  --configuration runtimeClasspath
```

```text
--refresh-dependencies asks Gradle to re-verify metadata and artifacts.
Gradle can still reuse cached artifacts if checksums and metadata are unchanged.
```

Never treat a passing resolve on a machine with a warm cache as proof that Nexus is currently reachable. For critical smoke tests, use an isolated workspace/Gradle User Home or verify HTTP requests and checksums directly.

Sources: [Gradle – Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html), [Gradle – Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html).

## 10. CI/CD Integration: Validating Version and Permissions Before Publishing

### 10.1. URL Routing Is Only the First Layer of Protection

The `endsWith("-SNAPSHOT")` rule handles technical routing, yet **does not replace release governance**. If someone passes `-PartifactVersion=1.4.0` on an unapproved branch, Gradle still selects the release URL. Pipelines must govern **Git source**, **version**, and **injected credentials** together.

| Job Type | Entry Condition | Valid Version | Secret Granted to Job | Outcome |
|---|---|---|---|---|
| Dev branch CI | Approved branch commits | Ends with `-SNAPSHOT` | Snapshot publish permission only | Continuous snapshots, no releases |
| Pull request CI | Untrusted/unreviewed source | Compile/test only | Typically **no publish secrets** | No artifacts published from untrusted code |
| Release pipeline | Approved tag/commit and passing gates | No `-SNAPSHOT` | Protected release credentials | Publishes a new release GAV |
| Staging test | Approved and isolated from production data | Per staging policy | Narrowly scoped staging credentials | Verifies URL, roles, checksums |

A shell guard in CI can validate the version before invoking Gradle. The example below uses `ARTIFACT_VERSION` and `CI_RELEASE_APPROVED` managed by the CI system, never controlled by untrusted pull requests:

```bash
# All branch/tag/approval checks must run before this step.
case "$ARTIFACT_VERSION" in
  *-SNAPSHOT)
    if [ "$CI_RELEASE_APPROVED" = "true" ]; then
      echo 'FAIL: Release job cannot publish a snapshot version'
      exit 1
    fi
    ;;
  *)
    if [ "$CI_RELEASE_APPROVED" != "true" ]; then
      echo 'FAIL: Release version requires an approved release job'
      exit 1
    fi
    ;;
esac

# CI has already injected the right ORG_GRADLE_PROJECT_nexusTargetUsername/Password.
./gradlew --no-daemon -PartifactVersion="$ARTIFACT_VERSION" clean build publish
```

This guard is illustrative, not a complete authorization system. Protected branches/tags, release approvals, and access to release secrets must be enforced by the **CI platform**. If a job can self-set `CI_RELEASE_APPROVED=true` and fetch release credentials unchecked, a shell guard cannot stop unauthorized releases.

### 10.2. Never Release by Manually Editing URLs

A common anti-pattern:

```kotlin
// NOT recommended:
val releaseUrl = "https://nexus.example.com/repository/maven-releases/"
// Developers manually swap the URL between releaseUrl and snapshotUrl before CI runs.
```

Manual URL switching risks publishing a snapshot version into the release repo and makes it hard for reviewers to tell what a job actually targeted. Version-based routing paired with separated CI credentials keeps publishing explicit and reproducible.

### 10.3. Multi-Module Projects

Given layout:

```text
payments-platform/
├── settings.gradle.kts
├── build.gradle.kts
├── payment-sdk/
│   └── build.gradle.kts
└── payment-api/
    └── build.gradle.kts
```

To publish only `payment-sdk`, invoke its module task explicitly:

```bash
./gradlew :payment-sdk:publish -PartifactVersion=1.4.0-SNAPSHOT
```

Each published module needs `maven-publish`, an appropriate publication, `group`, `version`, and publishing repository. Convention plugins can share configuration; verify versions **per subproject**, since setting a property on the root project does not automatically propagate to every module's publication.

Across modules, not every artifact shares the same lifecycle. `payment-sdk` might publish Maven snapshots while `payment-api` is a Docker-deployed service needing no Maven publication. Do not enable Maven publishing on every module merely for symmetry if unused.

### 10.4. Release and Retention Policies

Once publishing is operational:

- Releases: favor **immutable versions**, tie to tags, source commits, dependency locking, and artifact signing where mandated by policy.
- Snapshots: set **cleanup policies** compatible with keeping recent debug builds; monitor timestamped snapshots and Gradle cache behavior.
- Repositories: monitor blob store usage, capacity, 4xx/5xx rates, and backups/restores per your Nexus runbook.
- Credentials: audit token scopes and lifetimes periodically; never reuse admin accounts for publish jobs.
- Access: maintain the `maven-public` read group with proper release/snapshot/proxy members; verify both Maven and Gradle clients if both are used.

## 11. Common Mistakes When Selecting the Target Repository

| Symptom | Possible Cause | Investigation & Fix |
|---|---|---|
| Gradle reports missing `nexusTargetUsername` or `nexusTargetPassword` | Credential property matching `name` not supplied | Check repository name and runner `ORG_GRADLE_PROJECT_...` variables |
| HTTP `401 Unauthorized` on publish | Invalid token/user, credentials omitted, or auth realm mismatch | Inspect CI secrets, account, URL, and auth logs without printing tokens |
| HTTP `403 Forbidden` | Authenticated, lacks required `add/edit` privileges | Check RBAC roles/privileges on target Maven hosted repo |
| HTTP `404 Not Found` | Wrong Nexus base URL, context path, or hosted repository name | Use the instance's actual URL and check reverse proxy rules |
| HTTP `405 Method Not Allowed` | Target does not accept writes—pointed at group/proxy or blocked by gateway | Switch to Maven hosted and inspect reverse proxy/gateway |
| HTTP `400` / version policy error | `-SNAPSHOT` sent to release repo, or release sent to snapshot repo | Check actual `project.version` and selected Gradle URL |
| HTTP `400/409` re-publishing release | Deployment Policy forbids redeploy of existing GAV | Compare existing artifact and bump version if changes are needed |
| `PKIX path building failed` / TLS error | Java does not trust Nexus certificate | Update CA/truststore and TLS config; never disable SSL verification |
| `Could not find method publishing()` | `maven-publish` plugin not applied to that project | Verify `plugins` block and subproject scope |
| `publish` pushes to two repositories | Two publishing Maven repositories declared simultaneously | Use one dynamic URL or invoke a targeted publish task |
| Artifact lands in release despite "snapshot" job name | `artifactVersion` does not end with exact `-SNAPSHOT` | Inspect final configured version and `-P` overrides |
| `publishToMavenLocal` passes yet Nexus lacks artifact | Task publishes locally only | Run `publish` or the remote repository publish task |
| `publish` passes yet consumer cannot resolve | Read group missing hosted member, missing perms, wrong coordinates, or cache | Check GAV, group membership, Gradle repo config, and POM |
| New snapshot not visible to consumers | Gradle changing-module cache, Nexus metadata cache, or wrong target repo | Try `--refresh-dependencies`, check metadata and URL |
| JAR exists yet POM or sources differ from expectations | Raw JAR publication, wrong component/metadata, missing `sourcesJar` | Inspect `publications` and files in `build/publications/...` |

### Ordered Diagnostic Procedure

1. **Check version:** log or inspect `project.version`, checking for exact `-SNAPSHOT` suffix.
2. **Check publication:** plugins, component, GAV, executed Gradle task, and publishing repository name.
3. **Check endpoint:** selected hosted URL, connectivity/TLS, and context path.
4. **Check credentials:** Gradle property names, CI account/roles, and secret type injected for the job.
5. **Check server policy:** Nexus Version Policy and Deployment Policy.
6. **Verify evidence:** Gradle task output, Nexus Browse, POM/JAR/metadata, checksums, and consumer resolution.

When CI failures occur, capture timestamps, GAV, job ID, repository name, HTTP code, and relevant stack traces. **Never share logs containing tokens, passwords, or Authorization headers.** Do not enable redeploy or loosen repository permissions broadly before identifying the root cause.

## 12. Practical Scenarios

### Scenario A — Release Branch Still Publishes a Snapshot

**Situation:** pipeline runs on tag `v2.0.0`, yet `artifactVersion` remains `2.0.0-SNAPSHOT`.

**Outcome:** using Section 5's rule, Gradle picks `maven-snapshots`. The Git tag name does not override the version check.

**Fix:** release pipelines must enforce `artifactVersion=2.0.0`, protect release credentials, and verify the GAV does not yet exist before calling `publish`. Never edit URLs manually.

### Scenario B — Snapshot Publishes Fine, Release Returns 403

**Situation:** development jobs publish `2.1.0-SNAPSHOT`, while testing `2.1.0` returns HTTP 403.

**Reasonable conclusion:** the URL switched accurately by version; Nexus rejected it because the current job's credentials hold snapshot-only rights. This is **security policy working as designed**.

**Fix:** inject release credentials solely in approved release jobs. Do not grant release write privileges to snapshot runners.

### Scenario C — Declaring Two Publishing Repositories and Running `publish`

**Situation:** the build script declares both `nexusReleases` and `nexusSnapshots` under `publishing.repositories`, assuming Gradle will pick one by version.

**Outcome:** `publish` attempts to upload to both. Version Policy fails the job after one repository accepts the upload.

**Fix:** declare **one** Maven publishing repository with a URL dynamically chosen from `project.version`, or invoke explicit per-repository tasks if multiple destinations are genuinely required.

### Scenario D — New Snapshot Not Seen in Downstream Testing

**Situation:** a Gradle consumer keeps pulling an older `2.2.0-SNAPSHOT` even after publish succeeded.

**Analysis:** verify the snapshot exists in the right Nexus hosted repo, check group membership, Maven metadata, and Gradle consumer caching. Gradle caches changing dependencies for 24 hours by default.

**Fix:** run `--refresh-dependencies` on the consumer in testing; reduce cache TTL globally only with good justification, as shorter TTLs increase network requests and build latency.

## 13. Pre-Release Checklist

### Configuration

- [ ] `maven-publish` applied to the exact modules meant to be published.
- [ ] `group`, `artifactId`, and `version` match the intended GAV.
- [ ] The `endsWith("-SNAPSHOT")` rule is standardized and validated prior to publishing.
- [ ] Only one publishing repository `nexusTarget` is declared if using the aggregate `publish` task.
- [ ] Snapshot URL targets `maven-snapshots` hosted; release URL targets `maven-releases` hosted.
- [ ] Nexus Version Policy and Deployment Policy match the incoming version type.
- [ ] Dependency read repositories are configured separately via `repositories` or settings and never confused with publish targets.

### Credentials and CI

- [ ] `nexusTargetUsername` / `nexusTargetPassword` come from environment secrets.
- [ ] Release secrets exist only in protected workflows/tags/branches.
- [ ] CI validates that the version matches the job type and that the release source was approved.
- [ ] No tokens/passwords exist in build scripts, source files, or logs.
- [ ] Runners have the proper Java/Gradle Wrapper and connect to Nexus over HTTPS with a trusted CA.

### Verification

- [ ] `./gradlew clean build publish` finishes and targets the expected Nexus URL.
- [ ] JAR and POM appear in the expected hosted repository with the right version.
- [ ] For releases, re-downloaded artifacts match the published file's checksum.
- [ ] For snapshots, metadata is valid and consumers resolve the updated snapshot.
- [ ] Downstream Maven/Gradle systems download via the appropriate read group.
- [ ] Retention policies and blob store monitoring match publishing frequency.

## 14. Self-Check Questions

**Q1.** Under the `endsWith("-SNAPSHOT")` rule, where is version `3.0.0-rc.2` sent?

*Answer:* To `maven-releases` under this rule, since it does not end with `-SNAPSHOT`. Organizations can add separate governance rules for pre-releases.

**Q2.** `./gradlew publishToMavenLocal` reports `BUILD SUCCESSFUL`, yet Nexus shows no artifact. Is this a contradiction?

*Answer:* No. That task publishes solely to the local Maven repository, not Nexus.

**Q3.** A build declares two repositories under `publishing.repositories`—one release and one snapshot. Does `./gradlew publish` automatically select just the right one?

*Answer:* No. The aggregate `publish` task tries to push publications to every declared publishing repository.

**Q4.** `nexusTargetUsername` is provided while `nexusTargetPassword` is missing. Can Gradle pass `build` yet fail on `publish`?

*Answer:* Yes. Repository credentials are normally checked when a task connects to that repository; publishing requires both username and password.

**Q5.** The Git tag is `v4.0.0`, while Gradle `project.version` is `4.0.0-SNAPSHOT`. Which repository will Gradle pick?

*Answer:* The snapshot repository. The pipeline must pass a release version and validate release sources before publishing.

**Q6.** Why isn't seeing a JAR in Nexus enough to conclude consumers can use it?

*Answer:* Maven and Gradle also require valid POM or module metadata, dependency graphs, and appropriate URLs/permissions; snapshots additionally rely on metadata and cache rules.

### Key Takeaways

1. Gradle `maven-publish` lets you select **release or snapshot Maven hosted URLs by project version**.
2. Versions ending in **`-SNAPSHOT`** are snapshots; others route as releases under the illustrative rule.
3. **One publishing repository with a dynamic URL** prevents `publish` from attempting uploads to both hosted repos.
4. **The publishing repository name determines credential property names**; secrets should come from CI.
5. **Reading dependencies** via a group and **publishing artifacts** to hosted are independent configurations.
6. Verify **GAV, JAR/POM, checksums/metadata, consumer resolution**, and CI permissions before general release.

### Official References

1. [Gradle – The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — publications, the `publish` task, and release/snapshot URLs.
2. [Gradle – Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html) — repository-scoped credentials.
3. [Gradle – Supported Protocols and Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html) — repository authentication.
4. [Gradle – Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) — `-P` and `ORG_GRADLE_PROJECT_`.
5. [Gradle – Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — snapshot/changing dependencies and `--refresh-dependencies`.
6. [Gradle – Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html) — where dependency download repositories are declared.
7. [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven hosted, snapshot, and release Version Policies.
8. [Sonatype – Repository Management](https://help.sonatype.com/en/repository-management.html) — hosted/proxy/group repository setup.
