# Excluding the Influence of mavenLocal and Stale Caches During Testing

A release may already be published to Maven Central yet consumer tests still pass because the developer's machine previously installed the same GAV into the Maven local repository. In another scenario, the consumer uses an old JAR in the Gradle dependency cache, so the result does not reflect the newly released artifact.

For example, a team publishes `com.example:order-client:2.1.0` after previously running `mvn install` for the same coordinates on the machine. When testing the consumer, Maven finds the file in `~/.m2/repository` and the build succeeds even if Central does not yet have the artifact or the POM on Central is wrong. With Gradle, declaring `mavenLocal()` can cause the build to pull files from the local Maven repository.

To confirm a release genuinely works for consumers, create an independent test: **a consumer project outside the publisher reactor, declaring only the intended repository, using a fresh local repository/cache, and downloading the GAV from the public source**. This lesson explains how to isolate Maven local, the Gradle dependency cache, and build caches so verification results are meaningful.

## 1. Why can testing on a developer machine yield false results?

When building a library, developers often install artifacts locally to test other projects:

- Maven uses `mvn install` to write the JAR, POM, and attached artifacts into the local Maven repository.
- Gradle uses `publishToMavenLocal` to write the publication into the local Maven repository.
- Gradle stores resolved dependency metadata and artifacts in Gradle User Home.
- CI may restore caches from a previous run.
- Build tools may use mirrors or internal repositories instead of Maven Central.

These mechanisms speed up builds and support multi-module development, but they can mask release errors if used to verify a public release.

### 1.1. Four data sources to distinguish

| Source | Default location / example | Contents |
|---|---|---|
| Maven local repository | `~/.m2/repository` | Maven artifacts downloaded or installed via `install`/`publishToMavenLocal` |
| Gradle dependency cache | `~/.gradle/caches/modules-2` | Artifacts, POM/Ivy metadata, and dependency resolution results |
| Gradle build cache | `~/.gradle/caches/build-cache-1` or remote cache | Cached task outputs to avoid re-running |
| Project build output | `target/` or `build/` | Output of the build in the current workspace |

These are separate storage areas. Deleting `target/` or running `mvn clean` does not clear the Maven local repository. Running `gradlew clean` does not clear the Gradle dependency cache. Disabling the build cache also does not clear downloaded dependencies.

### 1.2. Two questions that must be answered during release verification

1. **Where were artifacts fetched from?** Local Maven, Gradle cache, corporate mirror, or Maven Central?
2. **Did the build actually need to re-download data?** Or did the build merely reuse existing artifacts and metadata?

Without answering these two questions, a `BUILD SUCCESS` result is insufficient to prove the public release works.

## 2. Maven local repository holds both cache and manually installed artifacts

The default Maven local repository is:

~~~text
~/.m2/repository
~~~

On Windows, the default location is usually:

~~~text
C:\Users\<user>\.m2\repository
~~~

The path can be changed in `settings.xml` via the `localRepository` element. The local repository holds both dependencies downloaded from remotes and artifacts installed via `mvn install` or `mvn install:install-file`.

For example, after running in the publisher project:

~~~bash
mvn clean install
~~~

Maven writes the project's artifacts into the local repository. A consumer running on the same machine can resolve that GAV without the artifact existing on Central.

### 2.1. `mvn clean` does not clean the Maven local repository

`mvn clean` invokes the Clean Plugin to delete the project's build outputs, typically `target/`. It does not delete artifacts inside `~/.m2/repository`.

Similarly, the command:

~~~bash
mvn -U clean verify
~~~

tells Maven to check for updated releases/snapshots on remote repositories per Maven policy, but it is not a command to clear the local repository and does not guarantee bypassing a locally installed release.

If verifying a release from Central, use a fresh local repository and do not run `mvn install` on the publisher prior to the consumer test.

### 2.2. Inspecting the actual local repository

You can view the effective Maven configuration:

~~~bash
mvn help:effective-settings
~~~

Find the `localRepository` element to know the local repo location and inspect active mirrors/profiles. Do not share full output publicly if settings contain sensitive details.

Maven can pull configuration from user settings and global settings. A mirror with `mirrorOf=*` can route Maven Central requests through an internal repository manager. That suits enterprise builds, but if the goal is proving the artifact is reachable from public Central, inspect the final endpoint the consumer actually uses.

## 3. Gradle mavenLocal can leak results from the local machine

In Gradle, declaring:

~~~kotlin
repositories {
    mavenLocal()
    mavenCentral()
}
~~~

allows Gradle to look up dependencies in the local Maven repository. If the same GAV was installed via Maven or `publishToMavenLocal`, the consumer can resolve the local copy.

Gradle evaluates repositories as configured and tracks which repository resolved a module. Thus, repository order can affect where Gradle pulls metadata/artifacts from. Do not rely on having “declared `mavenCentral()` below” to claim the consumer downloaded from Central.

### 3.1. Why does Gradle recommend limiting mavenLocal?

The local Maven repository can be mutated directly by multiple builds and users. It may contain:

- a new JAR with an old POM or vice versa;
- artifacts missing sources/Javadoc;
- manually installed release versions;
- artifacts that were never published;
- files whose contents differ from the same GAV on remotes.

Gradle also notes that the local Maven repository does not offer the reliability and reproducibility of a managed remote repository. When sharing artifacts between projects, prefer an internal repository or composite build; use `mavenLocal()` only for limited local development workflows.

### 3.2. Gradle may reuse files in Maven local even without declaring mavenLocal

An easily overlooked detail: Gradle may reuse artifacts already downloaded by Maven into the local repository as a cache source if contents match the checksum provided by the remote repository. Therefore, removing `mavenLocal()` from `repositories` is an important step, yet the final consumer test should still use an isolated environment/cache.

Gradle determines the Maven local location in priority order consisting of the `maven.repo.local` system property, `localRepository` in Maven settings, and the default path. You can point this property to a dedicated directory during testing to avoid referencing the developer's regular local repository.

## 4. Creating a Maven consumer with a fresh local repository

Consumer verification must reside in an independent Maven project, outside the publisher library's reactor. The consumer POM declares only the GAV to test and does not declare file repositories or local paths to publisher artifacts.

Dependency example:

~~~xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>order-client</artifactId>
    <version>2.1.0</version>
</dependency>
~~~

In a simple public consumer test, Maven Central is the default repository; there is no need to declare an extra repository unless otherwise required.

### 4.1. Using a temporary local repository

On Linux/macOS:

~~~bash
mvn -Dmaven.repo.local=/tmp/m2-central-check clean verify
~~~

On Windows PowerShell:

~~~powershell
mvn "-Dmaven.repo.local=$env:TEMP\m2-central-check" clean verify
~~~

The path must be a new or empty directory. If the directory already exists from an earlier test run, use a new path or delete that exact test directory before re-running.

You can add `-U` so Maven checks remote repositories for updates:

~~~bash
mvn -U -Dmaven.repo.local=/tmp/m2-central-check clean verify
~~~

The main effect comes from the empty local repository. `-U` does not replace cache isolation and is not a way to remove artifacts already installed in an old local repo.

### 4.2. Do not use offline mode to confirm Central

`mvn -o` instructs Maven to run offline using only available local data. Offline builds can be useful when disconnected or testing cache usage, but cannot prove a GAV has been published and is downloadable from Maven Central.

Public consumer verification requires network connectivity and a clean local repository.

### 4.3. Checking Maven mirrors and profiles

If the local repo is empty yet the consumer still resolves from an unintended source, check:

- `settings.xml` in user home and Maven installation;
- `mirrors` and `mirrorOf`;
- profiles adding repositories;
- repositories declared in parent POMs or the consumer POM;
- proxies or repository managers in the CI environment.

When needing to test Central directly, use a runner/test environment that does not automatically replace Central with an internal mirror. If the organization mandates routing through a proxy, explicitly record that verification went through the mirror and verify the mirror properly synced Central contents.

## 5. Creating a Gradle consumer independent of Maven local

A public Gradle consumer should declare only Maven Central:

~~~kotlin
repositories {
    mavenCentral()
}
~~~

Do not add `mavenLocal()`, `flatDir`, `libs` folders, or local repositories containing publisher artifacts in public verification.

Dependency:

~~~kotlin
dependencies {
    implementation("com.example:order-client:2.1.0")
}
~~~

If the project uses `dependencyResolutionManagement` in `settings.gradle.kts`, check repositories there as well. An init script inside Gradle User Home can also add or alter repositories; an isolated Gradle environment helps detect such hidden configuration.

### 5.1. Using a fresh Gradle User Home

On Linux/macOS:

~~~bash
GRADLE_USER_HOME=/tmp/gradle-central-check ./gradlew --no-daemon --refresh-dependencies clean check
~~~

On Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = "$env:TEMP\gradle-central-check"
.\gradlew.bat --no-daemon --refresh-dependencies clean check
~~~

A fresh Gradle User Home creates an independent dependency cache and user configuration. The Wrapper distribution may also need to be re-downloaded. If the enterprise environment requires proxies or CA certificates, configure them on the test runner without adding unintended replacement repositories.

### 5.2. Also isolating Maven local if the build still includes mavenLocal

Public tests should remove `mavenLocal()`. If needing to run a test that retains `mavenLocal` to verify local behavior, point it to a temporary Maven local directory:

~~~bash
GRADLE_USER_HOME=/tmp/gradle-central-check ./gradlew -Dmaven.repo.local=/tmp/m2-gradle-check --no-daemon --refresh-dependencies clean check
~~~

On PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = "$env:TEMP\gradle-central-check"
.\gradlew.bat "-Dmaven.repo.local=$env:TEMP\m2-gradle-check" --no-daemon --refresh-dependencies clean check
~~~

This is an extra isolation measure. If the consumer project still declares `mavenLocal()`, Gradle will search in that temporary local repository; therefore confirm it is empty and do not run `publishToMavenLocal` into it before the consumer test.

## 6. Understanding refresh and cache-clean commands accurately

Commands commonly used to “refresh” have different effects:

| Command/mechanism | Effect | Does not guarantee |
|---|---|---|
| `mvn clean` | Deletes project build outputs | Does not clear Maven local repository |
| `mvn -U` | Forces Maven to check remote updates per policy | Does not delete release artifacts installed in local repo |
| `-Dmaven.repo.local=...` | Switches Maven local repository to another path | Does not automatically bypass configured mirrors/repositories |
| `./gradlew clean` | Deletes project build outputs | Does not clear Gradle dependency cache |
| `--refresh-dependencies` | Forces Gradle to re-resolve dependency metadata/artifacts | Does not mean every file is always re-downloaded |
| `--no-build-cache` | Disables Gradle task output build cache for that run | Does not clear dependency cache |
| `--rerun-tasks` | Forces tasks to re-run instead of being up-to-date | Does not refresh dependency repositories |
| `--offline` | Uses cached dependencies only | Does not verify remote releases |

### 6.1. `--refresh-dependencies` does not mean re-downloading every JAR

When using `--refresh-dependencies`, Gradle bypasses stale resolution cache state and rechecks repositories. If remote checksums show the artifact is unchanged, Gradle may retain the already-downloaded file instead of re-downloading everything.

This is an intentional optimization. Therefore, if the goal is eliminating all influence from an old Gradle User Home, use a fresh `GRADLE_USER_HOME`. `--refresh-dependencies` is helpful as an extra layer, not a substitute for a clean cache.

### 6.2. Build cache is not the dependency cache

The Gradle build cache stores task outputs for reuse. The dependency cache stores resolved artifacts and metadata. Disabling the build cache does not refresh downloaded dependencies; clearing the dependency cache does not necessarily clear task outputs elsewhere.

When needing a trustworthy consumer test, use a dedicated workspace, a dedicated Gradle User Home, and a dedicated local Maven repository. There is no need to wipe the developer's default caches.

## 7. Checking which repository is actually used

Before running the build, inspect repository declarations from:

- `pom.xml` and parent POMs;
- Maven `settings.xml`, mirrors, and active profiles;
- `settings.gradle(.kts)` and `build.gradle(.kts)`;
- convention plugins and init scripts;
- repository manager or proxy configurations in CI.

With Gradle, the following command shows the dependency tree:

~~~bash
./gradlew dependencies
~~~

To see why a specific dependency was chosen:

~~~bash
./gradlew dependencyInsight --dependency order-client --configuration runtimeClasspath
~~~

With Maven:

~~~bash
mvn dependency:tree
~~~

These commands show the dependency graph and selected versions. They do not by themselves prove artifacts came from Central; combine them with repository configuration checks and cache isolation.

### 7.1. Checking the artifact path directly on Central

GAV `com.example:order-client:2.1.0` has Maven layout paths:

~~~text
https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.pom
https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.jar
~~~

HTTP responses can be checked with:

~~~bash
curl -fI https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.pom
curl -fI https://repo.maven.apache.org/maven2/com/example/order-client/2.1.0/order-client-2.1.0.jar
~~~

Replace `com.example`, `artifactId`, and `version` with the real GAV. HTTP success only confirms the endpoint serves files; the consumer build must still verify the POM, transitive dependencies, and artifact usability.

## 8. Verifying downloaded artifact contents

Once the consumer downloads the release, confirm contents match the approved version.

### 8.1. Checking the POM and dependency graph

- `groupId`, `artifactId`, and `version` match the published GAV.
- Runtime/compile dependencies are right and do not point to unintended internal repositories.
- Parent POMs and BOMs resolve from public repositories.
- No remaining `SNAPSHOT`, `systemPath`, `file:` repositories, or unreplaced placeholders.
- Scopes, `optional`, and exclusions reflect the library's contract.

With Maven, inspect the resolved POM and dependency tree. With Gradle, inspect `dependencyInsight` to see selected versions and dependency paths.

### 8.2. Checking JAR, sources, and Javadoc

The consumer test should confirm:

- The primary artifact has expected classes/resources.
- The Sources JAR has sources matching the bytecode revision.
- The Javadoc JAR has useful API pages.
- Classifiers and extensions match the publication.
- No local config files, logs, or secrets are present.

When checking directly, download files from Central and run `jar tf` to list archive contents.

### 8.3. Checking checksums and signatures

If the release provides checksums, recompute checksums from downloaded files and compare against published values. If the release has detached `.asc` signatures, verify signatures using a public key whose fingerprint comes from a trusted source.

Example:

~~~bash
gpg --verify order-client-2.1.0.jar.asc order-client-2.1.0.jar
gpg --verify order-client-2.1.0.pom.asc order-client-2.1.0.pom
~~~

Do not just check that the GPG command exits with success; verify the fingerprint and key identity per organizational procedure. Checksums confirm bytes match reference values; signatures help confirm files were signed by the corresponding key.

## 9. Designing consumer verification in CI

A release pipeline should have a public release verification job separate from the build/publish job:

~~~mermaid
flowchart TD
    A["Publish job"] --> B["Central confirms PUBLISHED"]
    B --> C["Consumer verification job"]
    C --> D["Fresh workspace"]
    D --> E["Fresh Maven repo / Fresh Gradle User Home"]
    E --> F["Use Maven Central only"]
    F --> G["Resolve GAV + dependency tree"]
    G --> H["Build and test consumer"]
    H --> I["Save release verification results"]
~~~

This job does not need Central upload tokens. It only needs read access to public artifacts and connectivity to public repositories.

### 9.1. Conditions the job should enforce

- Run on a fresh runner or workspace with no local artifacts from the publisher.
- Use a dedicated local Maven repository and Gradle User Home.
- Do not restore dependency caches for the final verification step.
- Do not run `mvn install` or `publishToMavenLocal` on the publisher prior to consumer testing.
- Do not declare `mavenLocal()` or local file repositories.
- Confirm the GAV is published by the Portal and reachable via Central.
- Run `dependency:tree` or `dependencies` to verify transitive dependencies.
- Run consumer compile/test on the published Java baseline.
- Archive logs, commit/tag, GAV, checksums, and verification timestamp.

To optimize time, normal CI jobs can still cache dependencies. Only the final release confirmation job needs an independent environment to prevent caches from skewing results.

### 9.2. Do not use the publisher cache as consumer evidence

If the same job both builds the library and tests the consumer, artifacts may already exist in `target`, `build`, Maven local, or Gradle cache. Separating the consumer job and checking out an independent consumer project/revision proves the public artifact is genuinely usable.

## 10. Diagnosing when local tests pass yet public consumers fail

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Developer builds cleanly, clean runner reports artifact not found | Artifact exists only in `mavenLocal` or is not `PUBLISHED` yet | Check Portal and Central URL by GAV |
| Maven consumer resolves old version | Local repository holds artifact with same coordinates | Use a fresh `maven.repo.local` |
| Gradle resolves wrong local JAR | `mavenLocal()` or local repository exists in build | Remove local repository and isolate Maven local |
| Gradle still uses stale data | Old Gradle User Home/cache was restored | Use a fresh `GRADLE_USER_HOME` and inspect CI cache |
| `--refresh-dependencies` still does not re-download JAR | Remote checksum shows file unchanged; Gradle reuses content | Use a fresh cache when an independent test is needed |
| Maven does not access Central directly | Mirror or profile in settings | Inspect effective settings and repository endpoints |
| JAR downloads yet transitive dependencies fail | POM missing dependencies or depends on private repo | Inspect public POM and dependency tree |
| Sources/Javadoc fail to download | Classifiers not published or publication lacks attachments | Check classifier files on Central |
| Signature fails verification | Downloaded file differs from signed file or wrong fingerprint | Re-download signature/artifact and verify trusted key |
| Consumer test passes offline | Cache already held enough dependencies from before | Run online with fresh local repo/cache |

Do not conclude Central is broken from a single failed resolution. First check GAV, Portal status, repository URLs, network/proxy, caches, and the POM. Post-publish propagation errors differ from bundles lacking artifacts.

## 11. Mistakes to avoid

- Running `mvn clean` and concluding the Maven local repository is clean.
- Using `mvn -U` as if it deletes installed artifacts.
- Keeping `mavenLocal()` in public consumer tests.
- Running `publishToMavenLocal` right before checking the same GAV from Central.
- Using only `--refresh-dependencies` while still restoring an old Gradle User Home.
- Thinking `--no-build-cache` clears the dependency cache.
- Running `--offline` to prove a public release.
- Sharing the same cache between the publisher build and consumer verification.
- Failing to check mirrors or init scripts adding repositories.
- Checking only HTTP 200 without running a consumer build.
- Wiping the developer's entire default cache instead of using a dedicated test directory.

## 12. Practical exercise

A team just released `com.example:order-client:2.1.0`. On a developer's machine, both Maven and Gradle consumers build cleanly. On a fresh runner, Maven reports artifact not found; Gradle also resolves an old JAR.

The current environment has these traits:

- The developer ran `mvn install` for `order-client:2.1.0`.
- The Gradle consumer declares `mavenLocal()` before `mavenCentral()`.
- CI restores `GRADLE_USER_HOME` from the previous build's cache.
- Consumer tests run `mvn clean verify` and `./gradlew clean check`.
- The Portal received the bundle, but the team has not confirmed `PUBLISHED` status yet.

Determine:

1. Why do results on the developer machine not prove Central has the release?
2. How must the Maven command be changed to use an empty local repository?
3. How must the Gradle repository declaration be fixed?
4. Why does `clean` not eliminate both cache sources?
5. Does `--refresh-dependencies` always re-download every artifact?
6. How should the consumer verification job be separated and configured?
7. What must be verified after Central reports `PUBLISHED`?

**Hints:** Wait for `PUBLISHED` confirmation; create an independent consumer project; use `-Dmaven.repo.local` pointing to a fresh directory; declare only `mavenCentral()`; run Gradle with a fresh `GRADLE_USER_HOME` and do not restore old caches; verify GAV/POM/dependencies/signatures/checksums; run online consumer build on the Java baseline.

A release is only verified when an independent consumer can resolve and use the exact GAV from the public repository. **The local Maven repository, Gradle dependency cache, and build cache serve different purposes; isolate each storage area appropriately, remove `mavenLocal()` from public consumers, and confirm `PUBLISHED` status before concluding a release is ready.**

## Official references

- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) — dependency cache, `--refresh-dependencies`, offline mode, and artifact reuse.
- [Gradle — Supported Repository Types: Local Maven Repository](https://docs.gradle.org/current/userguide/supported_repository_types.html) — behavior and limits of `mavenLocal()`.
- [Gradle — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html) — Gradle User Home and caches.
- [Gradle API — RepositoryHandler.mavenLocal](https://docs.gradle.org/current/javadoc/org/gradle/api/artifacts/dsl/RepositoryHandler.html) — resolution order for locating Maven local.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — `localRepository`, mirrors, profiles, and settings.
- [Apache Maven — Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html) — configuring local repositories and settings.
- [Apache Maven Install Plugin](https://maven.apache.org/components/plugins/maven-install-plugin/) — how `install` writes artifacts into the local repository.
