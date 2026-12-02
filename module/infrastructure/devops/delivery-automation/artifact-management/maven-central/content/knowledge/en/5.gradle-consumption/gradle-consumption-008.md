# Distinguishing mavenLocal from Maven Central when verifying releases

A JVM library may be downloaded and used successfully by Gradle on a developer's machine, yet when a teammate or CI declares the exact same `groupId:artifactId:version`, it fails with `Could not find ...`. A common cause is that the developer's machine is reading the library from **Maven Local**, while the corresponding release **is not yet on Maven Central**. When verifying a library before and after release, these two sources must be clearly distinguished.

In the workflow of consuming and publishing JVM libraries to Maven Central, the goal is not merely producing a JAR. You must verify exact GAV coordinates, a verified namespace, POM metadata, signatures, and accompanying artifacts, then prove that **an independent application can download the public release from Central and use it**. This lesson focuses on the most easily confused point in verification: Gradle's `mavenLocal()` versus `mavenCentral()`.

After this lesson, you will be able to:

- Explain which kinds of repositories `mavenLocal()` and `mavenCentral()` point to, and how they relate to the Gradle cache and repository order.
- Distinguish `publishToMavenLocal`, publishing to a remote repository, and a release actually being available on Maven Central.
- Set up an independent consuming Gradle project using only Maven Central to verify a library version.
- Read dependency resolution output, inspect POM/JAR files, and recognize cases where local artifacts shadow remote ones.
- Design post-release checks in CI/CD to catch issues before announcing to users.

## 1. How do Maven Local and Maven Central differ?

| Criterion | `mavenLocal()` | `mavenCentral()` |
| --- | --- | --- |
| Repository type | **Local** Maven repository on the machine executing the build | **Remote, public** Maven repository |
| Common location | `~/.m2/repository`; configurable via Maven/system settings | `https://repo.maven.apache.org/maven2/` |
| When do artifacts appear? | After installing/publishing artifacts to Maven Local (e.g., `mvn install` or Gradle `publishToMavenLocal`) | After the release has been published and made available on Maven Central |
| Access scope | Specific to machine, OS user, and local repository path | Accessible over the network for public artifacts |
| Artifact identification | By GAV and Maven repository layout | Also by GAV and Maven repository layout |
| Strength | Quick local testing of in-development builds, pre-release integration checks | Proves external users can fetch the public release |
| Verification risk | Picking up a stale JAR, unpublished build, or local build sharing the same GAV as the official release | Depends on network connectivity and repository config; can be shadowed by cache/mirrors if the test is not isolated |
| Suitable to confirm “available on Central”? | **No** | **Yes**, if the project actually resolves from Central and verifies the exact version |

Both are declared inside Gradle's `repositories` block:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
```

This configuration means Gradle is allowed to search for libraries from **two sources**. It does not mean Gradle compares the two copies against each other, nor does it guarantee an artifact came from Maven Central. When verifying a public release, this configuration can produce misleading results.

### Maven Local is not the same as the Gradle cache

Two concepts must be kept separate:

- **Maven Local:** a Maven repository on disk, defaulting to `~/.m2/repository`, holding POMs/JARs installed or published by Maven or Gradle according to GAV. Its actual path can be customized in Maven configuration.
- **Gradle dependency cache:** a cache managed by Gradle inside Gradle User Home, typically defaulting to `~/.gradle/caches`, holding metadata and artifacts Gradle has resolved from repositories. The cache tracks data against its source repository.

Declaring `mavenCentral()` **does not automatically add `mavenLocal()`**. Conversely, even if a project only declares `mavenCentral()`, Gradle can still reuse valid cache entries from previous resolutions. Thus, “the command ran without network downloads” is not enough to conclude it used Maven Local.

## 2. Two workflows: testing local builds and publishing public releases

Suppose a team develops a Java library with hypothetical GAV:

```text
groupId    = com.acme.libs
artifactId = text-codec
version    = 1.4.0

com.acme.libs:text-codec:1.4.0
```

The coordinates `com.acme.libs:text-codec:1.4.0` in this example are **illustrative** and do not assert that this artifact exists on Maven Central.

If the library project uses Gradle `maven-publish`:

```kotlin
// build.gradle.kts of the LIBRARY project
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.libs"
version = "1.4.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "text-codec"
        }
    }
}
```

Running:

```bash
./gradlew publishToMavenLocal
```

Gradle executes the corresponding publication to **install artifacts into Maven Local**. Under the default path, you will see files similar to:

```text
~/.m2/repository/
└── com/
    └── acme/
        └── libs/
            └── text-codec/
                └── 1.4.0/
                    ├── text-codec-1.4.0.pom
                    ├── text-codec-1.4.0.jar
                    └── ...
```

Auxiliary artifacts and metadata may vary depending on publication configuration. **Success of `publishToMavenLocal` only proves the build was installed into the local repository**; it does not prove the publisher's namespace is verified or that Central has received that build.

With Maven, `mvn install` similarly places artifacts into Maven Local. Both are useful for testing a library under development.

To publish to Maven Central, a separate workflow must handle account and namespace details, required POM metadata, source/Javadoc artifacts, signatures, transferring/uploading the release, and acceptance/release status in Sonatype's system. Some projects use a Gradle plugin for the Central Portal, while others use a different packaging and upload workflow; **do not assume a generic Gradle task like `publishToMavenLocal` performs those steps automatically**.

### Same coordinates, two independent storage locations

```mermaid
flowchart LR
    B["Library Gradle build<br/>com.acme.libs:text-codec:1.4.0"] --> L["publishToMavenLocal"]
    B --> P["Publish workflow to Central"]
    L --> LM["Maven Local<br/>~/.m2/repository"]
    P --> V["Sonatype: validate, verify, and publish"]
    V --> C["Maven Central<br/>repo.maven.apache.org"]
    LM --> T["Test app with mavenLocal()"]
    C --> U["Consuming app with mavenCentral()"]
```

When testing a public release, evidence must come from the **Maven Central → independent consuming application** branch.

## 3. Why can configuring both repositories mislead?

Consider this Kotlin DSL configuration:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}

dependencies {
    implementation("com.acme.libs:text-codec:1.4.0")
}
```

If Maven Local already has version `1.4.0`, Gradle can resolve it from the local source before needing to read the copy on Central. Even if Central does not yet have this artifact, tests on the developer's machine can still pass.

Repository order and metadata matter greatly. Gradle typically searches in the **declared repository order**; once it identifies a module in one repository, Gradle pins artifacts and metadata to that source rather than automatically merging contents from every repository. Caching behavior and repository stickiness also affect results. Therefore, merely reversing repository order is not strong proof that the release on Central is valid and complete.

### Three concrete scenarios

| Scenario | Developer machine with `mavenLocal()` | App using Central only | Conclusion |
| --- | --- | --- | --- |
| Ran `publishToMavenLocal`, not yet published to Central | Can resolve successfully | Reports GAV not found | The local build is **not yet** a public release |
| Central has `1.4.0`, local also has `1.4.0` but with different JAR contents | May download local copy | Downloads public copy (unless shadowed by another mirror/cache) | Local testing did not verify public bytecode |
| Local has `1.5.0-SNAPSHOT`, Central only has `1.4.0` | Can test the new build locally | Cannot download `1.5.0-SNAPSHOT` from Central if Central lacks those coordinates | Do not turn “local build succeeded” into “release is available” |

For Maven Central, a release under a given GAV must be treated as immutable. Avoid reusing the same version to publish different contents. If a fix is needed after publishing, pick a **new version**, then verify again.

## 4. Configuring Gradle to fetch dependencies only from Maven Central

A reliable way to verify a release is to use a **fresh consuming project independent of the library's repository**. In that test, allow only Maven Central as the application's repository.

### Approach 1: Simple configuration in build.gradle.kts

```kotlin
// build.gradle.kts of the CONSUMING project
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.acme.libs:text-codec:1.4.0")
}
```

The snippet above uses hypothetical coordinates. Run it only when the library has actually been published, or replace it with the GAV of the release under verification.

If the project uses Groovy DSL (`build.gradle`), the equivalent is:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.acme.libs:text-codec:1.4.0'
}
```

Point to verify: the consuming file **does not contain `mavenLocal()`** in its effective repository list, nor does it point to an internal repository that could substitute for Central.

### Approach 2: Locking repository sources in settings.gradle.kts

For multi-module builds or CI, repositories can be controlled in settings:

```kotlin
// settings.gradle.kts of the independent consuming project
rootProject.name = "verify-public-release"

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}
```

And in `build.gradle.kts`:

```kotlin
plugins {
    java
}

dependencies {
    implementation("com.acme.libs:text-codec:1.4.0")
}
```

`RepositoriesMode.FAIL_ON_PROJECT_REPOS` makes Gradle fail if a project or plugin tries to add project-level repositories. This prevents the test from accidentally using a `repositories { mavenLocal() }` added inside a module build script. However, this setting does not replace reviewing init scripts or organization-wide Gradle policies that could alter build behavior.

Repositories used to download **Gradle plugins** (in `pluginManagement.repositories`) are a separate mechanism. In the example using the built-in `java` plugin, the test focuses on the application's JVM dependencies.

## 5. Verifying a release in two layers

Both **the repository** and **usable library behavior** must be checked.

### Layer A: Central actually holds the POM and JAR for the exact GAV

For the hypothetical GAV `com.acme.libs:text-codec:1.4.0`, the standard Maven repository paths look like:

```text
groupId:artifactId:version
com.acme.libs:text-codec:1.4.0

POM:
https://repo.maven.apache.org/maven2/com/acme/libs/text-codec/1.4.0/text-codec-1.4.0.pom

JAR:
https://repo.maven.apache.org/maven2/com/acme/libs/text-codec/1.4.0/text-codec-1.4.0.jar
```

Use `curl` to check HTTP responses from Central (replace the GAV in the URL with a real release):

```bash
curl -fIL \
  https://repo.maven.apache.org/maven2/com/acme/libs/text-codec/1.4.0/text-codec-1.4.0.pom

curl -fIL \
  https://repo.maven.apache.org/maven2/com/acme/libs/text-codec/1.4.0/text-codec-1.4.0.jar
```

The `-I` option only fetches headers; a successful HTTP status proves the URL is reachable, **not what is inside**. If you need to read the actual POM, download it with `curl -fL -o text-codec-1.4.0.pom URL` or open the URL directly in a browser.

For artifacts with `packaging=pom` such as a BOM, **do not expect a JAR**. For regular JARs, verify the corresponding POM and JAR. Depending on the release type, also check source/Javadoc JARs, signatures, and required metadata.

If Central does not yet show the new version right after publishing, check the **publishing status** in the Central Portal. Having a draft/upload batch accepted does not necessarily mean all artifacts are published to consumers yet.

### Layer B: An independent application can download and use the dependency

Once Central has published the release, from the project configured with only `mavenCentral()`, run the Gradle Wrapper:

```bash
./gradlew dependencies --configuration compileClasspath

./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency text-codec \
  --configuration runtimeClasspath

./gradlew compileJava
./gradlew test
```

On Windows PowerShell, replace `./gradlew` with `.\gradlew.bat`, running commands on a single line or using PowerShell line-continuation characters.

What to observe:

1. `dependencies` displays the exact GAV and selected version on the appropriate configurations.
2. `dependencyInsight` shows the path and reason for selecting the version, especially when transitive dependencies or constraints/BOMs are involved.
3. `compileJava` proves the application can reference the expected public classes.
4. `test` can prove basic business behavior works together with required runtime dependencies.

**A dependency report does not prove functional quality.** Conversely, passing application tests on a personal machine does not prove it downloaded the artifact from Central if repositories or caches were not isolated.

### Real download test with a fresh Gradle User Home

During an independent verification run, you can use a separate Gradle User Home to eliminate the effect of dependency caches accumulated in the development environment:

```bash
./gradlew \
  --gradle-user-home .gradle-central-verification \
  dependencies --configuration runtimeClasspath
```

A fresh Gradle User Home typically needs to download the Gradle distribution and metadata/dependencies over the network, so the CI environment must have access to those endpoints. This isolates the Gradle cache, **not Maven Local automatically**; the prerequisite remains that the build declares only Maven Central for consumed dependencies.

Creating a fresh environment does not necessarily have to be repeated on every CI build. Once the source is verified, the Gradle cache can speed up CI; an independent smoke test can run at the release verification stage or when investigating incidents.

## 6. Why --refresh-dependencies and --offline do not replace a Central-only test

Two commonly misunderstood flags:

| Flag/mode | What does it do? | What does it NOT prove? |
| --- | --- | --- |
| `--refresh-dependencies` | Forces Gradle to re-verify resolution/metadata/artifact status per cache and repository rules; may use HTTP checks for changes | Does not force Gradle to ignore `mavenLocal()`; nor does it necessarily re-download all bytes if data has not changed |
| `--offline` | Uses only matching data already in the cache, without accessing remote repositories during that build | Does not prove a new version is currently available on Maven Central |
| Fresh Gradle User Home | Reduces influence of Gradle dependency cache from prior builds | Does not automatically disable init scripts, Maven Local, or other configured repositories |
| `mavenCentral()` as the project's only repository | Restricts target repository for application dependencies | Does not automatically check licenses, signatures, compatibility, or APIs |

If you want to know whether an artifact **really exists on Central**, combine direct URLs from `repo.maven.apache.org` with a **Central-only** consuming build in an isolated environment. There is no need to delete the entire `~/.gradle` or `~/.m2` directory on a developer machine; those actions can disrupt other projects and may not address the root cause.

An unreliable verification example:

```kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
```

```bash
./gradlew --refresh-dependencies test
```

The command can pass thanks to an artifact in Maven Local. Concluding “the release has appeared on Maven Central” from that result is **unfounded**.

## 7. POM, artifacts, and provenance: what to check after resolution?

Successful dependency resolution is only part of a trustworthy release process. Check further:

| Item | Signal to confirm | Tool/evidence |
| --- | --- | --- |
| GAV | `groupId`, `artifactId`, `version` match release notes and Gradle dependency | Central page, repository URL, `dependencies` report |
| POM | Metadata for project, license, developers, SCM, and dependencies are accurate | `.pom` file of the exact version |
| Main JAR | Contains expected classes/APIs, not mistakenly compiled from another branch | Download JAR from Central, `jar tf`, compile tests |
| Sources/Javadoc | Auxiliary artifacts are present when required by the release | Repository URL and asset listing |
| Signatures, checksums | Verification files and information match Central requirements; signing key is trusted | Verify signature with a verified public key; compare checksums from a trusted source |
| Transitive dependencies | No missing runtime dependencies or wrong version selected | `dependencies`, `dependencyInsight`, running tests |
| Reproducibility | An environment without local artifacts fetches the same version | Central-only consumer project, independent CI |

Comparing checksums against values from the same source can detect corrupted downloads, but **does not by itself prove publisher identity**. For signatures, verify both signature validity and that the signing key actually belongs to a trusted publisher. If provenance/SBOM is required, examine those artifacts separately per project policy.

A classic POM bug: the main JAR was uploaded, yet the POM declares incorrect runtime dependencies. Gradle may still resolve the JAR and compile some classes, while the application hits `NoClassDefFoundError` or `ClassNotFoundException` at runtime. Therefore, runtime or integration testing is essential for APIs with transitive dependencies.

## 8. Practice exercise: observing a local artifact shadowing Central

This exercise assumes you are authorized to work with an experimental JVM library. Do not use third-party coordinates to test publishing.

### Step 1: Create a local build of the library

In a library project configured with `maven-publish`, set an experimental version not published to Central, such as `0.1.0-localtest`:

```kotlin
group = "com.acme.training"
version = "0.1.0-localtest"
```

Ensure a `MavenPublication` is declared (like the `mavenJava` example in section 2), then run:

```bash
./gradlew publishToMavenLocal
```

The actual GAV will depend on `group`, `artifactId` in the publication, and `version`. This example only illustrates creating a local artifact for testing, not a release version to publish broadly.

### Step 2: Consumer project using both local and Central

Create another consumer project with `build.gradle.kts`:

```kotlin
plugins {
    java
}

repositories {
    mavenLocal()
    mavenCentral()
}

dependencies {
    implementation("com.acme.training:training-lib:0.1.0-localtest")
}
```

Assume the publication's `artifactId` is `training-lib`. Run:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

When the local artifact is published successfully and the configuration matches the GAV, Gradle can resolve the dependency. If the actual dependency does not exist or the publication set a different `artifactId`, adjust the GAV to match.

### Step 3: Remove Maven Local and retry

Change the configuration:

```kotlin
repositories {
    mavenCentral()
}
```

Run:

```bash
./gradlew --refresh-dependencies \
  dependencies --configuration runtimeClasspath
```

To reduce cache impact, you can also run with an independent Gradle User Home:

```bash
./gradlew --gradle-user-home .gradle-central-verification \
  dependencies --configuration runtimeClasspath
```

If version `0.1.0-localtest` has never been published to Central, the Central-only check will not find the artifact. **This is the expected outcome**, exposing that the initial test only succeeded because of Maven Local.

### Step 4: Verify a real public artifact

Replace the GAV with an artifact published on Maven Central, for example:

```kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

With `mavenCentral()` as the sole consuming repository, Gradle can resolve the public artifact given normal network connectivity and build environment. Compare the difference in outcome with the `0.1.0-localtest` GAV that existed only in Maven Local.

### Step 5: Answer the questions

1. Why does the exact same `implementation(GAV)` succeed with `mavenLocal()` and fail with only `mavenCentral()`?
2. Is `--refresh-dependencies` enough to bypass a prioritized local copy?
3. If two sources share the same GAV but have different JARs, why must a Central-only check be performed separately?
4. What evidence is needed to announce that a release can be downloaded and used from Central?

## 9. Release verification workflow in CI/CD

A library delivery pipeline can be split into independent stages:

```mermaid
flowchart TD
    B["Build library and run unit tests"] --> L["Optional: publishToMavenLocal and integration tests"]
    L --> P["Create publication: POM, JAR, sources, Javadoc, signatures"]
    P --> R["Publish and confirm release status on Central"]
    R --> W["Verify public POM/JAR URLs by GAV"]
    W --> C["Fresh consumer project: mavenCentral() only"]
    C --> T["Resolve dependency, compile, and integration tests"]
    T --> D{"All checks pass?"}
    D -->|Yes| A["Announce GAV and user usage guide"]
    D -->|No| F["Investigate version, POM, dependencies, and release path"]
```

**Points to enforce in CI:**

- **Immutable GAV:** lock the release version; do not test one coordinate and announce another.
- **Separate local tests:** use `publishToMavenLocal` to catch packaging errors before publishing, while clearly labeling it as local build testing only.
- **Central confirmation step:** wait for the publish workflow to be confirmed complete; check artifacts via Central URLs for the exact GAV.
- **Independent consumer:** use the sample build from section 4 with a Central-only dependency repository, without `mavenLocal()` and without JARs declared via `files(...)`/`flatDir`.
- **Reproducible results:** record the Gradle Wrapper version, GAV, commands run, dependency tree output, compile/runtime test results, and verification timestamp.
- **Network and access:** if the runner uses a mirror repository due to network policy, explicitly note that the check verifies the mirror. Concluding directly about the public Central source requires evidence from Central or an environment able to reach Central.
- **Recovery on failure:** if the public release is unusable, avoid overwriting the same version; fix and publish a new version, and update user guidance.

A minimal example of post-release verification tasks (run in a separate **consumer project** configured with only `mavenCentral()`):

```bash
./gradlew --gradle-user-home .gradle-release-smoke \
  --no-daemon \
  dependencies --configuration runtimeClasspath

./gradlew --gradle-user-home .gradle-release-smoke \
  --no-daemon \
  test
```

This is a sample set of verification commands, not a complete CI pipeline. Use the exact newly released GAV in `dependencies`, ensure the test build has appropriate tests, and ensure the build configuration genuinely consumes only from Maven Central. If the test relies on a cache or mirror, record the source and limitations of the result.

## 10. Common errors and diagnosis

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| “Works on my machine, CI reports `Could not find ...`” | Machine has artifact from `mavenLocal()`, CI does not; or version is unpublished | Check repository list, GAV, and POM/JAR files directly on Central |
| `publishToMavenLocal` succeeds but Central Search lacks the artifact | Only installed locally; Central publish workflow is incomplete | Check publishing workflow, deployment status, and namespace permissions |
| Using both `mavenLocal()` and `mavenCentral()` yet API classes differ from Central | Local JAR with same GAV has different contents | Test a Central-only consumer, compare public JAR, and release a new version if needed |
| `--offline` works but online CI misses dependency | Artifact is in local cache, remote differs, or CI has network restrictions | Test online in a fresh environment, check repository/network config |
| `--refresh-dependencies` still fetches unwanted build | Local/mirror repository remains active or Gradle selects module by different metadata/rules | Check repository sources, init scripts, dependency graph, and Central-only consumer |
| POM/JAR exist on Central but Gradle cannot find them | Wrong GAV, wrong URL, repository filter, proxy/SSL, or project config | Cross-check Central paths and `dependencyResolutionManagement`, inspect resolution logs |
| Dependency resolves but runtime throws `ClassNotFoundException` | Incomplete POM/runtime dependencies, wrong scope, or binary incompatibility | Inspect `runtimeClasspath`, POM, run integration tests |
| `mavenLocal()` is configured yet JAR is missing from `~/.m2/repository` | Maven Local path was relocated or publication has a different GAV | Check Maven local repository config, artifact name, and publication output |

An important rule: **do not delete all Maven/Gradle caches to “fix” a verification test**. Inspect the right repositories and coordinates first, using a fresh consuming project or a dedicated Gradle User Home when independent evidence is needed.

## 11. Release confirmation checklist before notifying users

| Question | Required evidence |
| --- | --- |
| Is the namespace verified and the release published? | Release status from the Central Portal or publishing workflow in use |
| Are the promised GAV and version exact? | `groupId:artifactId:version` in POM, Central, and consumer |
| Do the public POM and artifacts exist? | `repo.maven.apache.org` URLs for the right version (depending on packaging) |
| Does the consumer genuinely use only Central? | `repositories` or `dependencyResolutionManagement`, with no Maven Local in the test |
| Does the artifact resolve dependencies successfully? | `dependencies` and `dependencyInsight` reports |
| Are the API and runtime usable? | `compileJava`, `test`, integration tests on an independent consumer |
| Are provenance and release info complete? | POM, license, SCM, sources/Javadoc, signatures, and evidence matching Central requirements |
| Can CI reproduce the result? | Pipeline logs, Gradle Wrapper version, GAV, repository config, and check results |

Once the steps above are complete, you have a concrete basis to state: **“This `GAV` release can now be downloaded from Maven Central by an independent application and used via Gradle in the described verification environment.”** This is stronger evidence than the library merely building and installing successfully on the author's machine.

## Official references

- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): declaring repositories and `mavenLocal()`, `mavenCentral()`.
- [Gradle — Repository Types](https://docs.gradle.org/current/userguide/supported_repository_types.html): repository types and how Gradle resolves artifacts.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): managing repositories with `dependencyResolutionManagement`.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): Maven publications and the `publishToMavenLocal` task.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): caching, refreshing, and offline resolution.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.
- [Sonatype Central — Publishing](https://central.sonatype.org/publish/): publishing workflow and release status.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): required metadata and artifacts when publishing.
- [Sonatype Central — Search](https://central.sonatype.org/search/): verifying public artifacts by GAV.
