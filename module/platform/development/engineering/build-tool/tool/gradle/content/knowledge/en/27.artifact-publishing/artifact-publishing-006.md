# Separating Snapshot, Release Repositories, and Credentials When Publishing Artifacts with Gradle

## 1. Problem: the same library must not be published indiscriminately to the same repository

During Java development, a team can produce multiple builds of a library. For example:

- `com.example.training:greeting-api:1.4.0-SNAPSHOT`: an in-development build that may still be republished.
- `com.example.training:greeting-api:1.4.0`: an official release, which should be immutable, tagged/approved, and consumed stably.
- `com.example.training:greeting-api:1.4.0-rc1`: a release candidate; whether it counts as a snapshot or release under the organization's policy is a decision that must be defined explicitly.

If the same Maven repository, the same credentials, and the same `publish` command are used without policy, it is easy for the following to happen:

1. An experimental commit writes `-SNAPSHOT` into the release repository.
2. An official release is republished/overwritten because an account has excessive permissions.
3. CI for a feature branch has write access to the production release repository.
4. Usernames/tokens live in `build.gradle.kts` or are printed in logs.
5. Gradle's `publish` task writes to **all declared repositories**, not just the one the developer thought was appropriate.
6. Consumers read a snapshot as a release and hit byte discrepancies because snapshots change.
7. Teams confuse `repositories { }` for **downloading dependencies** with `publishing.repositories { }` for **pushing artifacts**.
8. Missing or wrong credentials are "fixed" by disabling HTTPS/authentication, weakening supply-chain security.

Good design **separates three decisions**:

- **Artifact identity:** what are `groupId:artifactId:version` and which metadata are published?
- **Publish destination:** for the current version, which single snapshot/release endpoint is allowed to receive the artifact?
- **Authentication/authorization:** which account/token is used, does it have the right scope, expiration, and secret protection?

This lesson uses Gradle **`maven-publish`** for Java 17. You will get a demo that **actually publishes to two directory-based Maven repositories on disk** without needing any account; then the same logic transfers to remote Nexus/Artifactory/GitHub Packages or compatible repositories using **Gradle properties/CI secrets**.

After this lesson, you will be able to:

- Understand the semantics of `-SNAPSHOT` and Maven releases.
- Create a `MavenPublication` from `components["java"]` and select the repository by version.
- Use **one dynamically routed Maven repository definition** so `publish` never accidentally pushes to both repositories.
- Separate credentials by **repository name**, using `PasswordCredentials` with automatic property lookup.
- Map CI secrets into `ORG_GRADLE_PROJECT_*` instead of committing passwords.
- Verify artifacts, POM, Gradle Module Metadata, metadata checksums, and GAV coordinates.
- Distinguish publish permissions, resolve permissions, credential types, HTTPS, and release authorization.
- Handle 401/403/404 errors, invalid versions, snapshot policies, checksum mismatches, duplicate releases, and incomplete metadata.
- Set up pipelines with gates for snapshots and releases plus rollback/safety mechanisms.

**Most important rule:** picking the right URL **is not enough**. The repository manager must enforce snapshot/release policies and separate write permissions; CI must verify branches/tags, artifacts, tests, and approvals before publishing.

## 2. Concepts before writing Gradle scripts

### 2.1. What do snapshot and release mean?

In the Maven ecosystem, version `1.4.0-SNAPSHOT` expresses a **changing build**. Many repository managers store each snapshot deployment with a timestamp/build number in metadata, though **physical file naming depends on the server**. Developers typically request the logical version `1.4.0-SNAPSHOT`, and Maven metadata locates the current contents.

Version `1.4.0` is normally a release: once published, its bytes/POM/signature **should not change**. That is an immutability policy; **Gradle alone does not guarantee the server forbids overwrites**.

| Property | Snapshot | Release |
| --- | --- | --- |
| Example | `1.4.0-SNAPSHOT` | `1.4.0` |
| Purpose | Dev, integration, testing | Stable publication |
| Can bytes change over time? | Usually yes under snapshot policy | Should be forbidden |
| Where stored? | Maven snapshots repository | Maven releases repository |
| Consumer cache | Must consider changing metadata/cache policy | Can be treated as immutable |
| Publish permissions | Scoped CI/dev account | Release-only service account/approval |
| Version source | Controlled branch/build metadata | Official tag/version |
| Pre-publish gate | Tests + snapshot validation | Tests + tag + signing + approval + release checks |

**Do not generalize from every pre-release suffix**: `1.4.0-rc1` or `1.4.0-beta2` **is not automatically treated as a Maven SNAPSHOT**. In this lesson, the rule is **the exact suffix `-SNAPSHOT`**; all other versions take the release branch. Organizations with a dedicated staging/RC channel must add that classification rule rather than checking `endsWith("SNAPSHOT")` and hoping every pre-release lands in the right repo.

### 2.2. Three types of repositories in Gradle

| Block / command | Function | Notes |
| --- | --- | --- |
| `pluginManagement.repositories` in settings | **Download Gradle plugins** | Not a repository receiving Maven publications |
| `repositories` or `dependencyResolutionManagement.repositories` | **Download project dependencies** | E.g., `mavenCentral()`, private Maven proxy |
| `publishing.repositories` | **Push publications** | Where `publish` sends JAR/POM/metadata |
| `publishToMavenLocal` | Publish to Maven local cache | Does not prove remote authentication/upload |
| `publish` | Aggregate publish tasks | Runs tasks for **every publication x configured repository** |
| `publish...To...Repository` | Publish one publication to one repository | Name depends on publication/repository names |

Consumption configuration example:

```kotlin
repositories {
    mavenCentral()
}
```

Publication configuration example:

```kotlin
publishing {
    repositories {
        maven {
            name = "releases"
            url = uri("https://repo.example.invalid/repository/maven-releases/")
        }
    }
}
```

The `example.invalid` URL is **a documentation address, not a real server**. This example distinguishes blocks, **lacks credentials and a publication**, and cannot perform a real upload.

**Do not "fix" a 401 publish error by adding `mavenCentral()` to `repositories`**: repository resolution and publishing are two independent directions. They may use the same organizational server yet have different configurations and permissions.

### 2.3. A publication is not just a single JAR file

A `MavenPublication` from a Java component can publish:

- Binary JAR.
- Sources JAR/Javadoc JAR if enabled in `java { }`.
- Maven POM, stating GAV and dependency metadata.
- Gradle Module Metadata `.module`, describing relevant variants/attributes.
- Checksum sidecars if supported by the repository/plugin, and signatures if `signing` is configured.

Therefore, manually copying a `build/libs/*.jar` to a repository can leave consumers **missing metadata or transitive dependencies**. `maven-publish` understands publications/artifacts/metadata and generates the associated tasks.

## 3. Choosing a repository separation strategy

There are two common approaches.

### 3.1. One repository in `publishing`, URL switched by version

```kotlin
publishing {
    repositories {
        maven {
            name = "deployment"
            val selectedUrl = if (
                project.version.toString().endsWith("-SNAPSHOT")
            ) {
                "https://repo.example.invalid/repository/snapshots/"
            } else {
                "https://repo.example.invalid/repository/releases/"
            }
            url = uri(selectedUrl)
        }
    }
}
```

This is a **URL routing pattern** per Gradle documentation, not yet including credentials or production release policy. Advantages:

- Only **one** repository is configured for the current build.
- `publish` cannot accidentally hit both remote repositories.
- The task name stays stable if the repository name is fixed.
- Logic is easy to test since selection is driven by `project.version`.

Disadvantage: with a single repository name `deployment` and a single set of credentials, one account might be granted overly broad permissions. We will improve this by **having the selected repository name also vary by version kind**, so Gradle loads separate snapshot/release credentials.

### 3.2. Two repositories declared simultaneously

```kotlin
publishing {
    repositories {
        maven {
            name = "snapshots"
            url = uri("https://repo.example.invalid/repository/snapshots/")
        }
        maven {
            name = "releases"
            url = uri("https://repo.example.invalid/repository/releases/")
        }
    }
}
```

**WARNING:** if you run `./gradlew publish` with both repositories declared, Gradle generates tasks for **both** and aggregate `publish` may run them. It **does not automatically exclude the release task just because the version has `-SNAPSHOT`**. The server may reject one target, but letting tasks send data to the wrong endpoint is poor design.

If you must declare both, use the **specific task** (e.g., `publishMavenJavaPublicationToSnapshotsRepository`) or `PublishToMavenRepository.onlyIf(...)` with a clear policy, while also enforcing server-side restrictions. However, for most libraries targeting one destination per version, **declaring a single selected repository** is simpler and safer.

## 4. Demo design: one library, two local Maven repositories, no passwords

The demo uses **Gradle Kotlin DSL + Java 17**, naming the project `publishing-lab`. The public artifact ID intentionally differs from the project name to emphasize that **Maven coordinates do not have to match the local JAR name**.

```text
publishing-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── .gitignore
├── src/main/java/demo/publish/Greeting.java
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── .demo-repo/                  (created by Gradle when publishing)
│   ├── snapshots/
│   └── releases/
└── consumer/                    (an independent Gradle build to test consumption)
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/demo/consumer/Client.java
```

**Do not** commit `.demo-repo/` to Git. This is a filesystem Maven repository for experimentation; it has no server-side access control or immutability and does not simulate Nexus/Artifactory security. We place it outside `build/` so running `clean` does not erase the snapshot published in an earlier step.

Requirements: a JDK 17-compatible Gradle Wrapper, JDK 17 recognized by Gradle, a writable environment, and no external library downloads required. `java-library` and `maven-publish` are **Gradle core plugins**, so the demo can operate offline once the Wrapper/Gradle distribution is ready.

### 4.1. File `settings.gradle.kts`

```kotlin
rootProject.name = "publishing-lab"
```

`rootProject.name` sets the project name and default local JAR filename, while `MavenPublication.artifactId` can be set differently. This is an isolated build, **excluding `consumer`** because we want to test a consumer just like a real external user.

### 4.2. File `.gitignore`

```gitignore
.gradle/
build/
.demo-repo/
consumer/.gradle/
consumer/build/
```

Do not copy the entire local repository, `.gradle` caches, or secrets into Git. Gradle Wrapper files **should be committed** per policy, not ignored by `.gitignore`.

### 4.3. File `src/main/java/demo/publish/Greeting.java`

```java
package demo.publish;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello from published library";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

`main` is merely a self-check entry point in the lesson; consumers call `Greeting.message()` as a library API. The code has no dependencies outside the JDK, making Maven publishing/resolution metadata easy to observe.

Compile/run directly with Java 17 when needed:

```bash
javac --release 17 -d build/manual-classes src/main/java/demo/publish/Greeting.java
java -cp build/manual-classes demo.publish.Greeting
```

**Exact stdout of the program**:

```text
Hello from published library
```

These commands can be run independently to verify Java code; they **do not create a publication**, POM, or Maven repository. On Windows PowerShell, paths can also use `\`, such as `build\manual-classes`.

## 5. Complete `build.gradle.kts`: auto-selecting snapshot/release and local/remote

This is the central configuration of the lesson, **runnable immediately in default local mode**. When ready to publish remotely, simply supply real Gradle properties/CI secrets **without changing the snapshot/release logic**.

```kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.training"

// Version can be provided by CI via -PartifactVersion=...
val artifactVersion = providers.gradleProperty("artifactVersion")
    .orElse("1.0.0-SNAPSHOT")
    .get()
require(artifactVersion.isNotBlank() && artifactVersion != "unspecified") {
    "A meaningful artifactVersion is required"
}
version = artifactVersion

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
    withSourcesJar()
}

// The -SNAPSHOT suffix is the demo's classification rule.
val isSnapshot = artifactVersion.endsWith("-SNAPSHOT")

// local: file:// repositories inside the .demo-repo folder
// remote: HTTPS repository from Gradle properties
val publishTarget = providers.gradleProperty("publishTarget")
    .orElse("local")
    .get()
require(publishTarget == "local" || publishTarget == "remote") {
    "publishTarget must be local or remote"
}

// Repository name is also the prefix for Gradle credentials.
val destinationName = if (isSnapshot) "snapshots" else "releases"

// On each invocation only ONE destination URI is configured.
val destinationUrl = if (publishTarget == "remote") {
    val urlProperty = if (isSnapshot) {
        "snapshotRepoUrl"
    } else {
        "releaseRepoUrl"
    }
    uri(providers.gradleProperty(urlProperty).get())
} else {
    val directory = if (isSnapshot) {
        ".demo-repo/snapshots"
    } else {
        ".demo-repo/releases"
    }
    layout.projectDirectory.dir(directory).asFile.toURI()
}

// Disallow sending credentials over plain-text HTTP.
require(publishTarget != "remote" || destinationUrl.scheme == "https") {
    "Remote publication requires an HTTPS URL"
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            groupId = project.group.toString()
            artifactId = "greeting-api"
            version = artifactVersion

            // Includes binary JAR + Java variants metadata.
            from(components["java"])

            pom {
                name.set("Greeting API")
                description.set("Library for snapshot/release publishing lab")
            }
        }
    }

    repositories {
        maven {
            name = destinationName
            url = destinationUrl

            // No credentials required when publishing to file://.
            if (publishTarget == "remote") {
                credentials(PasswordCredentials::class)
            }
        }
    }
}

// Plan inspection task: DO NOT print URL or credentials.
tasks.register("showPublishPlan") {
    group = "publishing"
    description = "Prints selected publication mode and repository name"
    doLast {
        println("ARTIFACT_VERSION=" + artifactVersion)
        println("VERSION_KIND=" + if (isSnapshot) "SNAPSHOT" else "RELEASE")
        println("PUBLISH_TARGET=" + publishTarget)
        println("REPOSITORY_NAME=" + destinationName)
        println("MAVEN_GAV=com.example.training:greeting-api:" + artifactVersion)
    }
}
```

### 5.1. Why does this configuration prevent mis-publishing?

- `artifactVersion` is read once and assigned to both `project.version` and `MavenPublication.version`.
- `endsWith("-SNAPSHOT")` is **one single rule** governing both the URL and credential prefix.
- `publishTarget` accepts only `local` or `remote`. Any invalid input stops the build instead of guessing.
- With `local`, Gradle picks either `.demo-repo/snapshots` or `.demo-repo/releases` and **configures no authentication**.
- With `remote`, Gradle requires exactly one URL property: `snapshotRepoUrl` or `releaseRepoUrl`.
- With `remote`, only URLs with scheme `https` are accepted, preventing accidental plaintext password transmission over HTTP.
- The repository `name` is `snapshots` or `releases`, so Gradle looks up **distinct** credentials automatically.
- **Only one `maven { ... }` entry is created** on the current invocation. Therefore `publish` has no second repository task that it would have to skip.
- `showPublishPlan` never reveals usernames/passwords or full URLs (URLs sometimes carry query tokens).
- The primary product is published from `components["java"]`, giving the POM/Gradle Module Metadata proper Java component semantics.
- `withSourcesJar()` adds the sources artifact; there is no need to manually zip `src/main/java` and upload it.

### 5.2. Why is the local file repo outside `build/`?

If the local demo used `layout.buildDirectory.dir("repos/snapshots")`, running `clean` would delete every artifact published in that directory. With `.demo-repo/`, you can publish a snapshot, run `clean`, publish a release, and compare the two repositories without losing the previous one.

**This is strictly a lab choice.** In production, a Maven repository manager handles storage, retention, access control, HTTPS, immutable releases, and audit logs. Do not turn `.demo-repo/` into an organization-wide shared repository by committing it to Git or mounting it on an unprotected shared file server.

### 5.3. ArtifactId differs from project name

The project name is `publishing-lab`, yet the Maven publication sets `artifactId="greeting-api"`. Consequently:

- The pre-publish JAR is typically at `build/libs/publishing-lab-1.0.0-SNAPSHOT.jar`.
- The Maven coordinates are `com.example.training:greeting-api:1.0.0-SNAPSHOT`.
- The Maven repository folder path uses the group path `com/example/training/greeting-api/...`.
- The published binary file is renamed to match the Maven artifact ID, such as `greeting-api-1.0.0.jar` for a release.

**Do not infer GAV solely from filenames in `build/libs/`.** Inspect `MavenPublication`, the POM, and the repository tree itself.

## 6. Running the snapshot demo: development build goes into the snapshots repo

Linux/macOS:

```bash
./gradlew --version
./gradlew showPublishPlan
./gradlew clean publish
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat showPublishPlan
.\gradlew.bat clean publish
```

Because `artifactVersion` is not passed, the configuration defaults to `1.0.0-SNAPSHOT` and `publishTarget=local`.

Intended stdout **solely from the `showPublishPlan` task**:

```text
ARTIFACT_VERSION=1.0.0-SNAPSHOT
VERSION_KIND=SNAPSHOT
PUBLISH_TARGET=local
REPOSITORY_NAME=snapshots
MAVEN_GAV=com.example.training:greeting-api:1.0.0-SNAPSHOT
```

This is **not the entire Gradle console output**: Gradle also prints task headings, build result, and warnings/caching messages.

After `publish`, inspect:

```text
.demo-repo/snapshots/com/example/training/greeting-api/1.0.0-SNAPSHOT/
```

This directory should contain the snapshot publication's artifacts/metadata in Maven format. Actual filenames may use logical `-SNAPSHOT` or timestamped snapshot naming depending on metadata/publishing implementation; **do not hardcode a fake timestamped filename**. Use `find`/`Get-ChildItem` to inspect actual entries.

View main paths:

```bash
find .demo-repo/snapshots -type f
```

PowerShell:

```powershell
Get-ChildItem .demo-repo\snapshots -Recurse -File |
    Select-Object FullName
```

The `publish` command builds the Maven artifact/POM/metadata, and **does not automatically run unit tests as a mandatory gate**. For real applications, CI should run `check` first before allowing `publish`.

### 6.1. Tasks generated by `maven-publish`

With publication name `mavenJava` and selected repository name `snapshots`, Gradle generates tasks such as:

```text
generatePomFileForMavenJavaPublication
generateMetadataFileForMavenJavaPublication
publishMavenJavaPublicationToSnapshotsRepository
publish
publishToMavenLocal
```

Some dependent tasks and artifact-specific names may vary by plugin/Gradle version. Use:

```bash
./gradlew tasks --all
./gradlew publish --dry-run
```

to verify in the current build.

**`--dry-run` only displays the task graph**; it does not upload artifacts or verify remote usernames/passwords. To confirm the publication task targets the right URL, inspect `showPublishPlan` and approved configuration/properties; never log secrets or tokenized URLs.

## 7. Running the release demo: same publication, different destination

Using the same build, do not edit any file to change the URL. Simply pass a release version:

```bash
./gradlew showPublishPlan -PartifactVersion=1.0.0
./gradlew clean publish -PartifactVersion=1.0.0
```

PowerShell:

```powershell
.\gradlew.bat showPublishPlan -PartifactVersion=1.0.0
.\gradlew.bat clean publish -PartifactVersion=1.0.0
```

Intended stdout of `showPublishPlan`:

```text
ARTIFACT_VERSION=1.0.0
VERSION_KIND=RELEASE
PUBLISH_TARGET=local
REPOSITORY_NAME=releases
MAVEN_GAV=com.example.training:greeting-api:1.0.0
```

The release artifact is written to:

```text
.demo-repo/releases/com/example/training/greeting-api/1.0.0/
```

The snapshot in `.demo-repo/snapshots` **still exists** even though `clean` ran, because both test repositories sit outside `build/`.

**This is a routing switch, not "release promotion".** The release was rebuilt under version `1.0.0`; bytecode/artifact bytes may differ from the snapshot if manifest/version metadata or build inputs changed. For pipelines requiring promotion of the *exact same bytes*, use a repository manager's promote/stage/release capability or a verified artifact storage workflow; do not assume rebuilding from the same commit always produces identical bytes without verifying reproducibility.

### 7.1. Inspect published files, not just task status

On Unix:

```bash
find .demo-repo -type f
jar tf build/libs/publishing-lab-1.0.0.jar
```

On PowerShell:

```powershell
Get-ChildItem .demo-repo -Recurse -File |
    Select-Object FullName
jar tf build\libs\publishing-lab-1.0.0.jar
```

Expected:

- `.jar` contains `demo/publish/Greeting.class`.
- `-sources.jar` contains `demo/publish/Greeting.java`.
- Maven POM states `groupId=com.example.training`, `artifactId=greeting-api`, `version=1.0.0`.
- Gradle Module Metadata describes Java variants if published under the current configuration.
- Checksum files if supported by the publisher/repository or generated by Gradle Maven publishing.

**Do not assert that every repository uses identical sidecar filenames.** Repository managers may generate their own metadata, rewrite snapshot filenames, or apply specific signing/staging configurations.

## 8. Independent consumer: proving snapshot/release resolve from the right repository

A publisher succeeding at `publish` does not prove an external consumer can resolve the module with the right GAV. We create **a separate Gradle build** under `consumer/`, without adding it to the root publisher's `include(...)`.

### 8.1. `consumer/settings.gradle.kts`

```kotlin
rootProject.name = "publish-consumer"
```

### 8.2. `consumer/build.gradle.kts`

```kotlin
plugins {
    application
}

repositories {
    maven {
        url = uri("../.demo-repo/releases")
        mavenContent {
            releasesOnly()
        }
    }
    maven {
        url = uri("../.demo-repo/snapshots")
        mavenContent {
            snapshotsOnly()
        }
    }
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation("com.example.training:greeting-api:1.0.0-SNAPSHOT")
}

application {
    mainClass.set("demo.consumer.Client")
}
```

**Important:** `mavenContent { releasesOnly()/snapshotsOnly() }` is a filter **on consumer repository resolution**, not a rule blocking the publisher from uploading to the wrong place. The filter tells Gradle which target holds which kind of version; it **does not grant permissions**, **does not enforce server release immutability**, and does not make `publishing.repositories` choose a target.

The relative paths in the file above are relative to the **`consumer/` project directory**. They access the two file repositories created earlier by the lab publisher. For enterprise repositories, replace them with organization-approved HTTPS URLs and configure separate read credentials (typically with fewer privileges than publish credentials).

### 8.3. `consumer/src/main/java/demo/consumer/Client.java`

```java
package demo.consumer;

import demo.publish.Greeting;

public final class Client {
    private Client() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
```

### 8.4. Running the consumer on the snapshot

From root `publishing-lab/`, after publishing the snapshot:

```bash
./gradlew -p consumer clean run
```

PowerShell:

```powershell
.\gradlew.bat -p consumer clean run
```

Stdout of `Client.main`:

```text
Hello from published library
```

If you only ran the release version without publishing the snapshot first, the consumer will fail on `1.0.0-SNAPSHOT` — which is expected because the dependency does not yet exist in the snapshots repository.

### 8.5. Switching to the release

In **`consumer/build.gradle.kts`**, replace the dependency line with:

```kotlin
implementation("com.example.training:greeting-api:1.0.0")
```

Then:

```bash
./gradlew -p consumer clean run
```

The consumer will find `1.0.0` in the releases repo and is expected to print the same stdout if the source API has not changed. Identical stdout does **not** mean the two publications have identical bytes; verify using the POM, selected dependency report, and SHA-256.

Inspect the graph:

```bash
./gradlew -p consumer dependencies --configuration runtimeClasspath
./gradlew -p consumer dependencyInsight --dependency greeting-api \
    --configuration runtimeClasspath
```

PowerShell can write the last command on **one line**; Bash's `\` line continuation does not work identically in PowerShell.

## 9. Moving from local file repositories to remote HTTP(S)

The publisher code in section 5 **already supports** `-PpublishTarget=remote`. When remote is selected, the URL is read from one of two Gradle properties:

| Version type | Required URL property | Repository name | Credentials looked up by Gradle |
| --- | --- | --- | --- |
| `-SNAPSHOT` | `snapshotRepoUrl` | `snapshots` | `snapshotsUsername` / `snapshotsPassword` |
| Without `-SNAPSHOT` | `releaseRepoUrl` | `releases` | `releasesUsername` / `releasesPassword` |

**Do not use the same credentials for both repositories.** Each destination should have a separate service account/token with least privilege, and release uploads in particular must be more strictly restricted than snapshots.

A **URL-only** example using a non-existent documentation domain:

```properties
snapshotRepoUrl=https://repo.example.invalid/repository/maven-snapshots/
releaseRepoUrl=https://repo.example.invalid/repository/maven-releases/
```

You can put **those two non-secret URLs** in the project's `gradle.properties` if allowed by your organization, after replacing them with real URLs. Never put usernames/passwords in a committed file. The `example.invalid` domain is a placeholder for documentation and **has no live server**.

### 9.1. Remote publish commands only when real endpoints and credentials exist

Snapshot:

```bash
./gradlew showPublishPlan -PpublishTarget=remote \
    -PartifactVersion=1.4.0-SNAPSHOT

./gradlew check publish -PpublishTarget=remote \
    -PartifactVersion=1.4.0-SNAPSHOT
```

Release:

```bash
./gradlew showPublishPlan -PpublishTarget=remote \
    -PartifactVersion=1.4.0

./gradlew check publish -PpublishTarget=remote \
    -PartifactVersion=1.4.0
```

**These commands are production patterns only after permissions and environment setup are complete.** With `example.invalid`, they cannot upload successfully. `check publish` runs both lifecycle tasks **in the same invocation**, yet task ordering in the graph should not be treated as a strict release gate merely from command-line argument order. Pipelines should separate **a passing test job/stage first, followed by a publish stage**, or define verified explicit task dependencies/gates.

When using PowerShell, run each Gradle command on a single line without Bash `\`; placing Gradle flags after the tasks is also valid.

### 9.2. What happens if the URL is missing?

Because the script uses:

```kotlin
providers.gradleProperty(urlProperty).get()
```

when `publishTarget=remote` is set without `snapshotRepoUrl` or `releaseRepoUrl`, the build **fails early during configuration**. This is an intentional **fail-closed** mechanism; never fall back to a guessed remote URL or default to a public repository.

In `local` mode, the script does not need either URL, requires no username/password, and still publishes in the sandbox. For real releases, you can also add policy checks on allowed hostnames/paths in addition to enforcing the `https` scheme, preventing redirection to servers outside the organization.

## 10. Credentials: where to obtain them without writing them into source

In the build script:

```kotlin
maven {
    name = "snapshots"
    credentials(PasswordCredentials::class)
}
```

When the repository name is `snapshots`, Gradle automatically looks up the **Gradle properties**:

- `snapshotsUsername`
- `snapshotsPassword`

When the repository name is `releases`:

- `releasesUsername`
- `releasesPassword`

This relies on Gradle's `credentials(PasswordCredentials::class)` mechanism and automatic property lookup. **Names must match exact case**; `snapshotUsername` (missing `s`) is not the same as `snapshotsUsername`. In the demo, credentials are configured only when `publishTarget == "remote"`.

### 10.1. Common Gradle property sources

Gradle can read project properties from:

- User-home `~/.gradle/gradle.properties` (**never** commit to the project).
- Project `gradle.properties` (place only non-secret values, unless a private/ignored repo has special policies).
- CLI `-Pkey=value` (not recommended for secrets as it can leak in process lists, shell history, and CI logs).
- Environment variables prefixed with `ORG_GRADLE_PROJECT_`.
- Platform/CI-configured Gradle property mechanisms depending on version/platform.

Example corresponding environment variable names:

```text
ORG_GRADLE_PROJECT_snapshotsUsername
ORG_GRADLE_PROJECT_snapshotsPassword
ORG_GRADLE_PROJECT_releasesUsername
ORG_GRADLE_PROJECT_releasesPassword
```

These are **variable names**, not secret values. Organizations should use a secret manager/CI secrets to inject values into the environment only when **the appropriate publish job** runs.

### 10.2. Shell pattern with secrets already provided in CI

Bash example in a job where a secret manager **already** provides `CI_SNAPSHOT_USER` and `CI_SNAPSHOT_TOKEN`:

```bash
export ORG_GRADLE_PROJECT_snapshotsUsername="$CI_SNAPSHOT_USER"
export ORG_GRADLE_PROJECT_snapshotsPassword="$CI_SNAPSHOT_TOKEN"

./gradlew publish -PpublishTarget=remote \
  -PartifactVersion=1.4.0-SNAPSHOT
```

Do not hardcode token values in the script, do not enable `set -x` over sections handling secrets, and do not `echo` env variables. The release job should use **two distinct secret variables** mapped to `ORG_GRADLE_PROJECT_releasesUsername` and `ORG_GRADLE_PROJECT_releasesPassword`, never reusing snapshot credentials.

**Do not assume every server uses a real human username/password.** Many Nexus/Artifactory deployments support scoped tokens; you can use a robot username + token as the password. GitHub Packages has its own token/permissions model. Use only the scheme required by the server.

### 10.3. Why not use `System.getenv("PASSWORD")!!` directly?

Anti-pattern sample:

```kotlin
credentials {
    username = "developer"
    password = "literal-secret-in-git"
}
```

This is a **deliberate bad pattern for recognition**, containing no real secret. It exposes secrets, is non-reusable in CI, and is hard to rotate.

Also avoid forcing:

```kotlin
val token = System.getenv("REPO_PASSWORD")!!
```

at the top level for **every invocation**: even `help`, `tasks`, or `test` would fail if a developer lacks the token. Use `PasswordCredentials::class` so Gradle only requires credentials when a task actually uses the repository needing authentication; this mechanism is documented in the Gradle manual.

**Caveat:** if the script still calls `providers.gradleProperty("releaseRepoUrl").get()` at configuration time, it can require the URL even when not publishing. That is a separate endpoint configuration concern, not the lazy credential lookup mechanism.

### 10.4. HTTP Basic vs. HTTP header token

`PasswordCredentials` suits many Maven repository servers, while some hosts require a header token or another scheme. Gradle offers:

- `PasswordCredentials`: user/password.
- `HttpHeaderCredentials`: header name/value, such as a bearer token depending on the server.
- `AwsCredentials`: access/secret/session tokens for S3-compatible repository paths per API.

**Mechanism example** for header auth—**do not paste alongside `PasswordCredentials` in the demo publisher**:

```kotlin
import org.gradle.api.credentials.HttpHeaderCredentials
import org.gradle.authentication.http.HttpHeaderAuthentication

publishing {
    repositories {
        maven {
            name = "privateHeaderRepo"
            url = uri("https://repo.example.invalid/repository/maven-private/")
            credentials(HttpHeaderCredentials::class)
            authentication {
                create<HttpHeaderAuthentication>("header")
            }
        }
    }
}
```

With `privateHeaderRepo`, Gradle looks up `privateHeaderRepoAuthHeaderName` and `privateHeaderRepoAuthHeaderValue`. Header name/value must follow the host's documentation; **do not assume every server accepts `Authorization: Bearer ...` or the same header name**. This is an **alternative pattern** requiring a real publication and URL, not a complete runnable build.

### 10.5. HTTPS is foundational, yet not sufficient

HTTPS protects transport when certificate validation is correct; it does not prove the published artifact itself is safe. Beyond HTTPS, you need:

- Repository host allowlist and valid TLS certificate chain.
- Service accounts/tokens with narrow scopes and short lifetimes where possible.
- Separate read vs. deploy rights; snapshot accounts must not deploy releases.
- Secret masking/log retention in CI, never writing tokens into artifact metadata.
- Revocation/rotation and audit logs.
- Branch/tag protection and publish approvals.
- Checksums/signatures/provenance for release artifacts.

Never use `allowInsecureProtocol=true` to bypass HTTPS or certificate errors. If an internal CA is untrusted, configure a valid trust store/certificate chain according to policy.

## 11. Separating snapshot and release permissions in CI

### 11.1. Snapshot pipeline

A snapshot pipeline may run on authorized development branches:

```text
Feature/main commit
       |
 Checkout + Gradle Wrapper verification
       |
 Build/test/quality checks
       |
 Security/dependency checks per policy
       |
 Compute allowed -SNAPSHOT version
       |
 Select snapshot URL and snapshot service account
       |
 publish (only 1 selected repository)
       |
 Verify artifact/POM/metadata + save build trace
```

Do not grant release credentials to feature branch jobs, as credential theft can occur via malicious scripts, plugins, or dependencies during a build.

### 11.2. Release pipeline

Releases should be a separate job/stage:

```text
Protected tag v1.4.0 + approval
       |
 Checkout exact commit/tag, clean workspace
       |
 Verify Wrapper/JDK/dependencies
       |
 Full tests, quality, security/license checks
       |
 Verify version does not contain -SNAPSHOT
       |
 Select releases endpoint + release-only credentials
       |
 Sign artifacts and emit provenance per policy
       |
 publish / stage / promote per repository manager
       |
 Verify published GAV, POM, checksum, signature
       |
 Record release audit trail
```

**Nothing in `maven-publish` automatically validates that a Git tag is legitimate.** That is the responsibility of CI and release policy.

### 11.3. An illustrative CI skeleton

```yaml
# Snapshot stage: runs only on permitted branches.
steps:
  - name: Verify and test
    run: ./gradlew clean check

  - name: Publish snapshot
    env:
      ORG_GRADLE_PROJECT_snapshotsUsername: ${{ secrets.SNAPSHOT_PUBLISH_USER }}
      ORG_GRADLE_PROJECT_snapshotsPassword: ${{ secrets.SNAPSHOT_PUBLISH_TOKEN }}
    run: |
      ./gradlew publish -PpublishTarget=remote \
        -PartifactVersion=1.4.0-SNAPSHOT
```

**This snippet uses GitHub Actions secrets syntax and is not a complete workflow**: it needs triggers, permissions, branch restrictions, checkout, JDK setup, Wrapper integrity, caches, approved URLs, and organizational secret definitions. Do not copy it verbatim into CI and assume releases are protected.

A release stage looks similar but uses `releasesUsername`/`releasesPassword` and a stable version from a protected tag. Only the release job should have access to those two release secrets. Using a snapshot account to deploy releases violates the principle of least privilege.

### 11.4. Why should releases be a separate job rather than just changing the version?

Even though the script routes via `-SNAPSHOT`, release policy differs from snapshots in many steps:

- Release artifacts must be immutable and require appropriate signing/checksums and retention.
- Built from an exact protected tag; never accept arbitrary versions from untrusted pull requests.
- Requires POM license/SCM/developer metadata if demanded by the repository.
- Has different deploy/stage/release permissions from snapshots.
- May require verifying the artifacts are the exact tested bytes.
- Needs rollback or deprecation procedures instead of silently overwriting a published version.

**Repository separation is a technical control, not a substitute for release governance.**

## 12. Specific publish tasks and the aggregate `publish` trap

### 12.1. Task names from publication and repository names

In the demo:

- Publication name: `mavenJava`.
- Snapshot repository name: `snapshots`.
- Release repository name: `releases`.

For a snapshot, Gradle creates:

```text
publishMavenJavaPublicationToSnapshotsRepository
```

For a release:

```text
publishMavenJavaPublicationToReleasesRepository
```

In each build invocation, only one of the two is created because `destinationName` depends on the version. Run `./gradlew tasks --all` to confirm accurately. `./gradlew publish` runs whichever publication-to-repository tasks exist in that invocation.

### 12.2. If a build must declare both repositories simultaneously

Gradle supports `PublishToMavenRepository.onlyIf(...)`. **Predicate illustration only**:

```kotlin
import org.gradle.api.publish.maven.tasks.PublishToMavenRepository

tasks.withType<PublishToMavenRepository>().configureEach {
    onlyIf("snapshot to snapshots, release to releases") {
        val snapshot = project.version.toString().endsWith("-SNAPSHOT")
        (repository.name == "snapshots" && snapshot) ||
        (repository.name == "releases" && !snapshot)
    }
}
```

**This does not replace configuring the two repository URLs**, nor does it guarantee credentials will be demanded only for the unskipped repository task across all Gradle/plugin versions. If you run aggregate `publish` and both repos configure credentials, Gradle may evaluate credential requirements from the task graph before execution. Thus **one selected repo per invocation** is simpler when the goal is avoiding wrong destinations and needing only one credential set.

Even with `onlyIf`, the repository manager must still reject snapshots in the releases repository and reject releases in the snapshots repository. Do not treat a client-side task predicate as a security boundary.

### 12.3. `publishToMavenLocal` is not a deployment step

`./gradlew publishToMavenLocal` publishes to the local Maven repository, usually `~/.m2/repository`. It:

- Does not use `publishing.repositories` remote targets for upload.
- Does not require remote deployment credentials.
- Does not test network, TLS, HTTP authentication, or write permissions.
- Does not replace the snapshot/release pipeline.
- Can overwrite local modules and cause discrepancies when consumers prioritize `mavenLocal()`.

In the demo, **use the selected file-based repository via `publish`** to verify snapshot/release routing, rather than running `publishToMavenLocal` and assuming remote repository selection was tested.

## 13. Consumer repository filters and the supply chain

Another system downloading your dependency needs **consumption configuration**:

```kotlin
repositories {
    maven {
        url = uri("https://repo.example.invalid/repository/releases/")
        mavenContent {
            releasesOnly()
        }
    }

    maven {
        url = uri("https://repo.example.invalid/repository/snapshots/")
        mavenContent {
            snapshotsOnly()
        }
    }
}
```

This is a **consumer-side model** using non-existent example URLs. Functionality:

- When needing a release, Gradle prefers repositories allowed to contain releases.
- When needing a snapshot, Gradle checks repositories declaring `snapshotsOnly()`.
- Reduces querying the wrong repository, increases clarity, and can reduce dependency-name leakage.
- Does not define publish credentials.
- Does not prevent a repository manager from holding the wrong version type if server policy is misconfigured.

For internal private groups, consider `content { includeGroup("com.example.training") }` or `exclusiveContent` to prevent dependency confusion/repository shadowing. `exclusiveContent` has whole-repository-handler semantics and limitations in `pluginManagement`; apply it only after understanding transitive dependencies and organizational Gradle settings.

**Watch repository ordering:** Gradle can select a module from the first repository with matching metadata; do not let Maven Central or `mavenLocal` shadow a private group accidentally. Use content filters and govern namespaces by policy.

### 13.1. Why might a snapshot consumer not see new bytes immediately?

A logical snapshot version changes over time; Gradle caches **changing modules**/metadata. The same `1.4.0-SNAPSHOT` can be republished while a consumer still uses cached resolution for a policy-defined interval. That does not mean the publisher pushed to the wrong URL.

When investigating:

```bash
./gradlew dependencyInsight --dependency greeting-api \
  --configuration runtimeClasspath
./gradlew --refresh-dependencies run
```

`--refresh-dependencies` asks Gradle to re-check resolution metadata/artifacts per policy; it **does not** prove the source artifact is safe and does not force re-downloading every file when checksums/caches show no change. For release reproducibility, avoid depending on mutable snapshots in production.

## 14. Publishing metadata, checksums, and signatures

### 14.1. POM and Gradle Module Metadata

With `MavenPublication.from(components["java"])`:

- The POM carries GAV, dependencies per Java variant mapping, and project details.
- Gradle Module Metadata can record variants/attributes and API/runtime distinctions.
- Additional sources/Javadoc artifacts must be enabled in the Java plugin.
- Publication version must align with project/Git tag/repository policy.

Testing from an **external consumer** matters because a project dependency `project(":module")` can resolve within the same build even when the publication lacks metadata or artifacts. The consumer demo in section 8 specifically tests the Maven file repository layout.

Gradle generates tasks such as `generatePomFileForMavenJavaPublication` and `generateMetadataFileForMavenJavaPublication`. You can inspect files under `build/publications/mavenJava/` after those tasks run. Never hand-edit the generated POM inside `build/` expecting the next publish to use it.

### 14.2. Checksums and dependency verification

Maven publish can create checksums such as SHA-256/SHA-512; remote repositories can also verify/write sidecars. Yet a checksum issued by the same untrusted source does not establish publisher identity.

On the consumer side, Gradle **Dependency Verification** uses `gradle/verification-metadata.xml` and reviewed checksums/PGP fingerprints to control accepted bytes. This differs from publish URL routing and from **dependency locking** (pinning selected versions). When releases need strong provenance, add signing/attestation per security policy.

### 14.3. Signing releases

Gradle provides the core `signing` plugin; for example, a publishing build can sign `publishing.publications["mavenJava"]` with a private key supplied from a secret manager. **Never commit PGP private keys or passphrases**, and never copy personal keys into CI logs.

A release policy may define:

- Snapshot: signing optional or mandatory per organization.
- Release: signing mandatory, public key fingerprint published/verified.
- Both snapshot/release use HTTPS and controlled credentials.
- Artifact repository enforces immutable release policy and checksum validation.
- CI records source commit, build provenance, and JDK/Wrapper/plugin versions.

Maven Central has its own release/deployment workflow, and per current Gradle documentation does not use the legacy Maven Deploy Plugin/old OSSRH endpoint. **Do not assume simply adding `maven-publish` with a Maven Central URL can publish directly to modern Maven Central.** The demo targets generic Maven-compatible repositories like Nexus/Artifactory and does not replace a dedicated portal workflow.

## 15. Common errors and how to distinguish them

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Snapshot appears in releases repo | Wrong version routing or both repositories declared and aggregate `publish` ran | Check `-SNAPSHOT`, URLs, task graph; configure one selected repo + server policy |
| Release appears in snapshots repo | Default `artifactVersion=...-SNAPSHOT` used when intending a release | Pass stable version from protected tag, check `showPublishPlan` |
| `1.4.0-rc1` goes to releases | Rule checks only `-SNAPSHOT` | Build separate staging/RC policy if needed; not a Gradle bug |
| `401 Unauthorized` | Missing/wrong username/token or auth scheme | Check repo name -> property names, token validity, server challenge |
| `403 Forbidden` | Account authenticated but lacks deploy/overwrite permission | Check role/scope, release immutability, project policy |
| `404 Not Found` on upload | Wrong URL, non-existent repo path, reverse proxy, or server masks permissions | Verify endpoint with admin; do not disable TLS |
| `Could not get property snapshotRepoUrl` | Remote snapshot URL not supplied | Supply properly named Gradle property with HTTPS URL |
| Gradle reports missing `snapshotsUsername` | Typo `snapshotUsername` or secret not injected | Use `ORG_GRADLE_PROJECT_snapshotsUsername`/`snapshotsPassword` |
| Username/password present yet request fails | Server requires bearer/header auth or token lacks scope | Read host docs, use `HttpHeaderCredentials` when appropriate |
| `publish` runs two remote tasks | Both `maven { }` configured at once | Use one selected repo or explicit task/predicate |
| `publishToMavenLocal` passes yet remote fails | Local publishing does not test HTTPS/auth | Run proper remote task with credentials and approved URL |
| `generatePomFile...` passes yet upload fails | POM generation and remote network/deploy are separate stages | Check repo permissions, network, URL, server logs |
| `Publication ... not found` | `MavenPublication` not created or `mavenJava` misspelled | Inspect `publishing.publications`, `tasks --all` |
| `Cannot publish multiple publications with same coordinates` | Duplicate GAV across publications or modules | Assign unique `group`/`artifactId`/`version` per policy |
| Artifact uploaded yet POM wrong | Not published from Java component or wrong POM customization | Use `from(components["java"])` and consumer test |
| Library resolves internally yet external consumer fails | Project dependency masked missing publication metadata | Publish to sandbox Maven file repo and resolve from standalone build |
| New snapshot unseen by consumer | Changing module cache or stale snapshot metadata | Check server metadata, `--refresh-dependencies` per policy |
| Existing release GAV rejected | Server immutable release policy working properly | Create a new version, do not overwrite old release |
| Source JAR missing from repo | Forgot `withSourcesJar()` or publication config lacks variant | Enable Java sources JAR, inspect metadata/artifact tree |
| `java.lang.UnsupportedClassVersionError` in consumer | Compiler target newer than consumer runtime | Use proper Java toolchain/`--release`, test minimum runtime |
| `Unsupported protocol HTTP` / TLS error | Insecure URL or certificate trust failure | Fix HTTPS/trust chain, do not enable insecure fallback |
| Build fails immediately on `help` in remote mode | URL property `.get()` evaluated at configuration time missing | Supply URL first or use local mode for project inspection; credentials remain task-scoped |
| CI logs leak token | Debug logging, `-Psecret=...`, shell tracing, or printing URL query token | Rotate token, turn off tracing, mask/review logs |
| CI fails yet laptop passes | Different Wrapper/JDK/secrets/repo endpoint/certificates | Pin environment, use protected CI secret injection |
| `.demo-repo` deleted after `clean` | File repository placed under `build/` or custom cleanup | Keep lab repo outside `build/` and in `.gitignore` |
| Maven Central upload fails | Not using current supported Portal workflow/plugin | Use flow supported by current Maven Central/Gradle docs |
| Client `repositories { mavenContent ... }` doesn't block publisher | `MavenContent` is a resolution filter | Use publish routing and server-side staging/release policies |

### 15.1. 401 and 403 are not the same error

**401** usually signals missing/invalid authentication; **403** usually signals insufficient permissions for the operation. However, repository managers/proxies may return different codes or intentionally mask resources. Do not guess the cause from HTTP status alone: check URI, method, user scope, repository type (hosted/proxy/group), server logs, and token policy.

### 15.2. Do not fix errors by broadening release account permissions

If a snapshot publish fails against the releases repository, that may be a **symptom of wrong routing**; granting extra permissions to "fix" it degrades security. Check `showPublishPlan`, `project.version`, `publishing.repositories`, generated task names, CI secrets, and server policy first.

## 16. Systematic troubleshooting procedure

**Step 1 — confirm version and repository selection without printing secrets:**

```bash
./gradlew showPublishPlan -PartifactVersion=1.4.0-SNAPSHOT
./gradlew showPublishPlan -PartifactVersion=1.4.0
```

Check `VERSION_KIND` and `REPOSITORY_NAME`.

**Step 2 — confirm the task graph:**

```bash
./gradlew tasks --all
./gradlew publish --dry-run
```

In the demo with one selected repository, there should be only one publish-to-repository target per publication in an invocation.

**Step 3 — inspect Java artifact, POM, and metadata:**

```bash
./gradlew clean jar generatePomFileForMavenJavaPublication
jar tf build/libs/publishing-lab-1.0.0-SNAPSHOT.jar
```

The `jar tf` command here **assumes the default snapshot version**. If `-PartifactVersion=1.0.0` was passed, the filename differs. Read `build/publications/mavenJava/pom-default.xml` once the task succeeds.

**Step 4 — publish to the file-based repository first:**

```bash
./gradlew publish -PpublishTarget=local \
  -PartifactVersion=1.0.0-SNAPSHOT
```

Inspect the snapshots directory and actual POM. If local publishing fails, fix the build/publication before blaming HTTP authentication.

**Step 5 — verify the real remote endpoint and permissions:**

- Confirm the real URL is HTTPS and the repository type is **hosted** (accepting deployments), not proxy-only.
- Confirm snapshot/release URL matches the version suffix.
- Verify exact credential property names and secret injection.
- Identify which token has deployment permission and which group/path/version scope it covers.
- Never print tokens, full URLs, or query parameters; use repository manager logs or redacted stack traces.

**Step 6 — verify server-side policy:** immutable releases, snapshot retention, authentication, allowed groups, deploy paths, audit events, no release overwrites. A server blocking an accidental upload should be viewed as a helpful guardrail.

**Step 7 — test an external consumer:** resolve the GAV from the real repository (with read-only creds), inspect the dependency graph and metadata, and run a smoke test on the target JDK rather than only checking that `publish` exited with code 0.

**Step 8 — record evidence:** commit SHA, tag, Gradle Wrapper, toolchain, GAV, repository name, artifact SHA-256, results/checksums, and CI job ID — **never secrets**.

## 17. Multi-project, convention plugins, and centralized policy

In a monorepo:

```text
root/
├── settings.gradle.kts
├── gradle/libs.versions.toml
├── api/build.gradle.kts
├── client/build.gradle.kts
└── build-logic/
    └── ...
```

Some modules should publish, others should not:

- `:api` and `:client` are public/internal Java libraries needing Maven publications.
- `:integration-tests` is a test-only module and should not have a publication.
- `:docs` or `:tools` might build ZIPs rather than Maven components.
- The root aggregator does not necessarily have a Java component to publish.

**Do not apply `maven-publish`/credentials across `subprojects { ... }` giving every module a production upload path.** Create a convention plugin like `company.publish-java-library` and apply it only to modules meant to be published. It can:

1. Apply Java library/Maven publish plugins.
2. Enforce clear `groupId`/`artifactId` conventions.
3. Supply POM metadata (license, SCM, developers) as required.
4. Choose snapshot/release destination from version + policy.
5. Produce sources/Javadoc artifacts in the right scope.
6. Wire signing/release verification tasks when needed.
7. Enforce HTTPS, an endpoint allowlist, and disallow publishing `unspecified` versions.
8. Avoid reading secrets in the root build when publish tasks are not invoked.

Each module must have **unique Maven coordinates**. When two modules share the same version and `artifactId`, they can overwrite each other or be rejected by the repository manager; that is not a Gradle bug you can "fix" by increasing retry counts.

### 17.1. Version catalogs do not protect release endpoints

`libs.versions.toml` pins dependency/plugin versions, but **does not choose publication destinations or supply credentials**. `settings.pluginManagement.repositories` is where build plugins are downloaded, whereas Maven publish destinations remain in `publishing.repositories`. Keep these two separate so secrets are never accidentally sent to plugin repository resolution.

### 17.2. Distinguishing module deployment from Gradle plugin deployment

If publishing a Gradle plugin to the **Gradle Plugin Portal**, `com.gradle.plugin-publish` has different policies and credentials from a generic Maven repository. This lesson teaches **Maven-compatible module publication**; do not copy Nexus snapshot routing directly to Plugin Portal. When publishing a plugin to an internal Maven repository via marker/implementation artifacts, ensure all publications and plugin metadata satisfy `java-gradle-plugin`/Gradle docs.

## 18. Protecting the publishing pipeline: from demo to production

### 18.1. Releases must be immutable

A release version `1.4.0` should be published **once**. If a bug is discovered after release, create `1.4.1` or deprecate/revoke via formal process. Never overwrite `1.4.0` because:

- Consumer caches may retain the old bytes.
- Dependency verification pinning checksums will detect the alteration.
- Software bills of materials/attestations and signatures lose meaning if bytes change.
- Downstream builds using the same version produce different results.
- The audit trail can no longer reliably tie the artifact to a source commit.

**Server-side immutability** matters more than client-side `onlyIf`, because leaked credentials or another HTTP client could still send requests.

### 18.2. Snapshots also need accountability

Mutable snapshots do not mean unlimited or unaccountable:

- CI logs the commit/branch/build ID that produced the artifact.
- Only authorized jobs publish; never use the release deploy account.
- Clear retention and cleanup policies exist.
- Versions/tags clearly identify branches when multiple branches run in parallel.
- Snapshot consumers apply suitable caching policies; avoid pinning mutable snapshots in production.
- Internal dependencies are not accidentally shadowed by external repositories.

When dev builds truly need immutability, consider **unique pre-release versions per commit/build number** instead of repeatedly overwriting `-SNAPSHOT`. When using a version pattern other than `-SNAPSHOT`, update routing policy first; do not assume Gradle knows it is a snapshot.

### 18.3. Secret hygiene

- **Never commit** tokens/passwords/private signing keys to Git.
- **Never** pass secrets inline via `-P...=secret` where CI/shell history can record them.
- **Never** enable `set -x`/verbose HTTP logging in jobs holding secrets.
- Apply masking and retention policies to logs.
- Separate read tokens from publish tokens, and snapshot publish tokens from release publish tokens.
- Keep tokens short-lived and minimally scoped; maintain a rotation/revocation playbook.
- Audit all build plugins/scripts because they run inside the Gradle build process and can read the environment.
- Use HTTPS + validated TLS/CA; never disable certificate verification.
- Signing secrets are injected only in release jobs, never attached to pull requests from forks.
- Ensure protected branches/tags and CI workflows cannot be modified by untrusted contributors to leak secrets.

### 18.4. Build reproducibility

Pin the Gradle Wrapper, Java toolchains, and dependency versions, and verify checksums/PGP when appropriate. Release builds should be reproducible, or at minimum carry sufficient provenance for investigation. The same tag does not guarantee identical bytes if generated files or tool versions change. Best practice is saving checksums before/after upload and verifying the artifact fetched back from the repository.

## 19. Common decision scenarios

| Scenario | Choice |
| --- | --- |
| Developer wants to test Maven publishing without an account | Demo file repositories `.demo-repo/snapshots`/`releases` |
| CI `main` branch wants to publish unreleased builds | `x.y.z-SNAPSHOT` to snapshots repo, snapshot-only account |
| Approved protected tag `v1.4.0` | `1.4.0` to releases repo, release-only account, signing/checks |
| `1.4.0-rc1` must not enter releases | Add staging/RC channel or update routing policy; do not rely solely on `-SNAPSHOT` |
| Multiple repos configured and `publish` called | Caution: aggregate sends to all repos; switch to one selected repo or gate tasks |
| Server uses username + token | `PasswordCredentials`, token as password per server docs |
| Server uses HTTP header bearer token | `HttpHeaderCredentials` with property prefix/`HttpHeaderAuthentication` |
| Secret missing in CI | Fail early during publish, never fall back to anonymous/insecure |
| Release GAV rejected by server as existing | Preserve immutability; create a new version or perform audited release recovery |
| Consumer needs both snapshots and releases | `mavenContent { snapshotsOnly() / releasesOnly() }` in **consumer repositories** |
| User wants to publish to Maven local | `publishToMavenLocal`, not remote deploy |
| Internal repo is a read-only proxy/cache | Do not publish to a proxy/group URL that rejects deploys; use a hosted deployment endpoint |
| Tests pass yet Maven consumer reports missing dependency | Inspect published POM/`.module` and external consumer build, not just the JAR |

## 20. Self-check questions

1. **Which repository does `1.4.0-SNAPSHOT` typically go to?** The Maven snapshots repository, per routing policy.
2. **Which repository does `1.4.0` typically go to?** The releases repository, where artifacts should be immutable.
3. **Is `1.4.0-rc1` automatically a SNAPSHOT?** No. Only the `-SNAPSHOT` suffix matches the demo rule; a separate staging lane is needed if desired.
4. **Does `repositories { mavenCentral() }` determine where `publish` uploads?** No; `publish` uses `publishing.repositories`.
5. **If two repos are declared in `publishing.repositories`, does running `publish` pick just one automatically?** No. The aggregate creates tasks for both.
6. **If the repository name is `snapshots`, which credentials does Gradle look up?** `snapshotsUsername` and `snapshotsPassword`.
7. **Does `snapshotUsername` automatically substitute for `snapshotsUsername`?** No, names and case must match.
8. **Why use `ORG_GRADLE_PROJECT_*` in CI?** To pass Gradle properties from the environment/secret manager without committing values.
9. **What is the risk of one token having both snapshot and release permissions?** A compromised snapshot job can deploy a release; least privilege is violated.
10. **Does `publishToMavenLocal` test remote username/password?** No.
11. **Does `mavenContent { snapshotsOnly() }` in a consumer block uploading a release?** No, it filters dependency resolution.
12. **If a local build passes yet remote reports 403, fix by adding Maven Central?** No. Check server permissions/roles/hosted endpoint.
13. **Why is a built JAR not enough for Maven consumers to resolve properly?** Publication metadata—POM/Gradle Module Metadata, dependencies, and GAV—is required.
14. **Does `version="1.4.0"` guarantee the release was built from a protected Git tag?** No; CI/release policy must enforce tag/source checks.
15. **If a new snapshot was published yet the consumer still gets the old build, what might be happening?** The consumer's changing-module cache or metadata TTL.
16. **Should you run `--refresh-dependencies` to fix a checksum mismatch and accept the new artifact?** No. Verify the source and bytes.
17. **How do you prevent `clean` from deleting the local test repository?** Place the demo repository outside `build/` or avoid cleaning that folder.
18. **If the releases repository already has `1.4.0` and rejects overwrites, is that a bug or protection?** Usually an intended guardrail to preserve immutability.
19. **Why is HTTPS insufficient to prove an artifact came from the right publisher?** TLS only protects transport/endpoint; provenance, checksums/signatures, and code review are also needed.
20. **Why test with an external consumer?** It catches publications missing metadata/GAV/dependencies even when the producer build and project dependencies look fine.

## 21. Pre-enablement checklist for real publishing

- [ ] Maven coordinates `groupId:artifactId:version` are verified, and version is not `unspecified`.
- [ ] Snapshot classification via `-SNAPSHOT` or another policy is clearly defined.
- [ ] Only one selected repository per version per publish invocation, or a verified two-repo gate is in place.
- [ ] Snapshot and release have proper hosted endpoints with **HTTPS** URLs and allowlists.
- [ ] Snapshot and release accounts/tokens are separated with least-privilege permissions.
- [ ] Credentials come from CI secrets/Gradle user properties, never committed to source.
- [ ] Repository name and property prefixes match exactly; `ORG_GRADLE_PROJECT_*` is understood.
- [ ] Tokens, basic auth headers, or URLs containing secrets are never printed to logs.
- [ ] Releases run only from protected tags/branches with approvals and passing tests.
- [ ] Snapshots lack permission to overwrite releases; server rejects mismatched version types.
- [ ] Release immutability is enforced at the repository manager, not only in the Gradle script.
- [ ] Publication uses `from(components["java"])` and appropriate sources/Javadoc artifacts when needed.
- [ ] POM/Gradle Module Metadata/dependencies are verified by an external consumer.
- [ ] `publishToMavenLocal` is not mistaken for a production deployment.
- [ ] Consumer repositories apply Maven snapshot/release filters per policy.
- [ ] Build Wrapper/JDK/dependencies and generated outputs have provenance/checksums.
- [ ] Release signing/attestation is enabled if required by the repository/organization.
- [ ] Audit logs, release ID, Git commit, artifact checksums, and rollback/revocation procedures exist.
- [ ] CI jobs do not receive secrets when running untrusted PR/fork code.
- [ ] Procedures exist for 401/403 errors, repository permissions, metadata resolution, and key rotation.

## 22. Key takeaways

- **Snapshots** use versions ending in `-SNAPSHOT`, are normally stored in a snapshots repo, and have mutable semantics.
- **Releases** are stable versions and should be published once to a releases repo with server-side immutability.
- **`publishing.repositories` selects the upload target**, distinct from `repositories` (downloading libraries) and `pluginManagement.repositories` (downloading build plugins).
- **`publish` aggregates all configured repository tasks.** To target only one destination, configure **one repository selected by version**.
- **Repository name serves as credential identity** when using `credentials(PasswordCredentials::class)`: `snapshotsUsername/Password` and `releasesUsername/Password` can be injected separately.
- **`ORG_GRADLE_PROJECT_*` passes Gradle properties from the CI environment**, never as an excuse to print secrets to console.
- **`mavenContent { snapshotsOnly()/releasesOnly() }` only filters consumer resolution**, not publishing.
- **`MavenPublication.from(components["java"])` publishes the Java artifact with POM/variants**, unlike merely copying a JAR to a folder.
- **`publishToMavenLocal` does not verify remote auth or permissions**; it is strictly the local Maven repository.
- **CI and the repository server provide the final safeguards**: protected tags, tests, HTTPS, least privilege, release immutability, checksums, and audit trails.

## Official documentation

- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, `publishing.repositories`, snapshot/release URL routing, generated tasks, and `publishToMavenLocal`.
- [Gradle — Publishing Setup](https://docs.gradle.org/current/userguide/publishing_setup.html): publications, metadata, repositories, task mapping, and checksums.
- [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): `PasswordCredentials`, automatic Gradle property lookup by repository name, conditional credentials, HTTP/header authentication.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): secrets, authentication, TLS, and repository security.
- [Gradle — Customizing Publishing](https://docs.gradle.org/current/userguide/publishing_customization.html): `PublishToMavenRepository.onlyIf` for conditional publishing.
- [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html): `mavenContent { snapshotsOnly() / releasesOnly() }` in consumer repositories.
- [Gradle — Declaring Dependency Versions](https://docs.gradle.org/current/userguide/dependency_versions.html): `-SNAPSHOT` as a changing module and caching implications.
- [Gradle — Maven Publication DSL](https://docs.gradle.org/current/dsl/org.gradle.api.publish.maven.MavenPublication.html): `groupId`/`artifactId`/`version` and publication APIs.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): consumer-side checksum and signature checks.
- [Gradle — Publishing to Maven Central](https://docs.gradle.org/current/userguide/publishing_maven.html#publishing_maven:publishing_maven_central): current Maven Central publishing limitations/flow, avoiding confusion between legacy OSSRH and generic Maven deployment.
