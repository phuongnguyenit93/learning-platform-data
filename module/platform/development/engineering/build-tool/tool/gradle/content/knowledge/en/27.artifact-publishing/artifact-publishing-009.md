# Versioning, Changelogs, Tags, and Traceable Artifact Releases in Gradle

## 1. Goal: tracing from a JAR back to the exact source commit

A released Java library is more than a `library-1.0.0.jar` file. When a user reports a bug in version `1.0.0`, the team must determine **precisely** which commit produced the artifact, the matching version/changelog, which Gradle/JDK and dependency versions were used, which test results passed, who approved it, and the SHA-256 of the final file.

A complete workflow has an evidence chain:

```text
PR + review
    |
    v
Source commit + CHANGELOG.md + version decision
    |
    v
Annotated/signed Git tag v1.0.0
    |
    v
CI checkout exact tag/commit
    |
    v
Gradle Wrapper + Java 17 toolchain + locked inputs
    |
    v
Compile + tests + metadata validation
    |
    v
Build JAR / sources / Javadoc / POM / .module
    |
    v
Stage + hashes/signatures/SBOM/consumer check
    |
    v
Approval -> promote exact verified bytes
    |
    v
Immutable Maven GAV + release notes + audit evidence
```

This lesson focuses on **artifact publishing with Gradle**. Git and CI provide traceability, the Maven repository distributes the artifact, and Gradle handles building/publishing. No single component replaces all the others.

## 2. Identifiers that must be distinguished

| Item | Example | Meaning |
| --- | --- | --- |
| **Project version** | `1.0.0` | Version used in Gradle/POM. |
| **Maven GAV** | `com.example.training:traceable-greeting:1.0.0` | Group, artifact, version for consumers to resolve. |
| **Git tag** | `v1.0.0` | Release milestone name attached to a Git object/commit. |
| **Full commit SHA** | Output of `git rev-parse HEAD` | Exact identity of the source commit. |
| **Artifact SHA-256** | Hash of the published JAR | Byte identity of the file. |
| **Signature** | OpenPGP `.asc` | Signature proof under an appropriate public key/trust model. |
| **CI run ID** | ID issued by pipeline | Look up logs, checks, approvals, and build environment. |

**A Git tag is not an artifact SHA-256.** A tag points to a commit; JARs built from that commit can differ if build inputs/toolchains are not pinned. A filename `1.0.0.jar` can also be renamed arbitrarily. Therefore you must cross-verify Git SHA, GAV, hashes, signatures, and the evidence record.

## 3. Version policy: SemVer, snapshot, prerelease

With **Semantic Versioning** `MAJOR.MINOR.PATCH`:

- **MAJOR** when changes break the public API contract.
- **MINOR** when adding features/APIs backward-compatible with the prior contract.
- **PATCH** for backward-compatible bug fixes.
- **Prerelease** takes forms like `2.0.0-rc.1`, `2.0.0-beta.2`.
- `0.y.z` typically denotes the phase before the API is fully stabilized.

Examples:

| Change | Version |
| --- | --- |
| Bug fix without changing public API | `1.0.0 -> 1.0.1` |
| Compatible API addition | `1.0.1 -> 1.1.0` |
| Removing a public method | `1.x -> 2.0.0` |
| Testing an upcoming major release | `2.0.0-rc.1` |
| Development under Maven convention | `2.0.0-SNAPSHOT` |

The team must define what constitutes the **public API**. For a Java library, this includes class/method signatures, behavior, minimum Java runtime, and possibly serialization formats. For a Gradle plugin, plugin IDs, task names, DSL extensions, and minimum Gradle version may also be part of the contract.

**Maven `-SNAPSHOT` is not a stable release**, and should not be equated completely with a SemVer prerelease. Snapshots are usually governed by distinct repository/retention policies; a `-rc.1` carries a concrete version identity. Never reuse a stable version that has already been published.

### 3.1. A single source of truth

You can choose one of these approaches:

1. Commit the version in `gradle.properties` and verify the Git tag matches it.
2. Derive the version from a protected release tag and pass it to Gradle via `-PreleaseVersion=...`.
3. For a monorepo with multiple publications, maintain a release manifest listing each module/version/tag/commit.

In this lab, CI can pass `-PreleaseVersion=1.0.0`. When omitted, Gradle uses `0.1.0-SNAPSHOT` for local development. Choose a fixed policy and **do not duplicate hardcoded versions** across multiple scripts without consistency checks.

## 4. Release lifecycle and quality gates

| Stage | Work | Evidence |
| --- | --- | --- |
| Prepare | Review PR, API, changelog, and version. | PR/approval links. |
| Freeze | Select a source commit and an unused tag. | Full SHA and tag. |
| Build | Check out tag, build with pinned Wrapper and JDK. | CI run, toolchain info. |
| Verify | Unit/integration tests, scans, metadata QA. | Test reports/quality status. |
| Stage | Upload release candidate to staging. | Artifact listing/GAV/checksums. |
| Consume | Clean consumer resolves and runs staged artifact. | Consumer smoke results. |
| Approve | Reviewer/approval per policy. | Approval record. |
| Promote | Upload/promote **the exact verified bytes**. | Published repository audit. |
| Announce | Release notes linking tag/GAV/digest. | Changelog/release page. |
| Observe | Monitor defects and release hotfixes if needed. | Incident/release history. |

Gradle's `publish` task **does not automatically imply tests passed**. In the lab we add `publish.dependsOn(check)` as a policy. Real CI also needs security gates, approvals, and staging verification.

## 5. Maven publication identity in Gradle

`maven-publish` provides `MavenPublication`. Under standard Java component configuration:

```text
groupId    <- project.group
artifactId <- project.name, unless overridden by publication
version    <- project.version
```

Example:

```kotlin
group = "com.example.training"
version = "1.0.0"
```

and `settings.gradle.kts`:

```kotlin
rootProject.name = "traceable-greeting"
```

yields GAV:

```text
com.example.training:traceable-greeting:1.0.0
```

Maven layout:

```text
com/example/training/traceable-greeting/1.0.0/
  traceable-greeting-1.0.0.jar
  traceable-greeting-1.0.0.pom
  traceable-greeting-1.0.0-sources.jar
  traceable-greeting-1.0.0-javadoc.jar
  ...
```

Besides these files, Gradle may publish Gradle Module Metadata `.module` and checksum files depending on configuration/repository. Each artifact has its own hash; the POM/GAV identifies the module, not the JAR's checksum.

## 6. Complete Java 17 example: building and publishing to a local Maven repository

The exercise uses core plugins `java-library` and `maven-publish`, a Java 17 toolchain, JUnit Jupiter, sources/Javadoc JARs, and a file-based Maven repository under `build/`. It **does not upload publicly** and requires no Maven server or credentials.

### 6.1. Directory tree

```text
traceable-greeting/
├── settings.gradle.kts
├── build.gradle.kts
├── CHANGELOG.md
├── LICENSE
├── README.md
└── src/
    ├── main/java/demo/release/Greeting.java
    └── test/java/demo/release/GreetingTest.java
```

When publishing for real, `README.md` and `LICENSE` must contain meaningful content matching actual usage rights. Do not treat an empty license file as fulfilling legal obligations.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "traceable-greeting"
```

### 6.2. Complete `build.gradle.kts`

```kotlin
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-library`
    `maven-publish`
}

group = "com.example.training"
version = providers.gradleProperty("releaseVersion")
    .orElse("0.1.0-SNAPSHOT")
    .get()

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])

            pom {
                name.set("Traceable Greeting")
                description.set("Java library demonstrating traceable releases")
                url.set("https://example.org/traceable-greeting")

                licenses {
                    license {
                        name.set("The Apache License, Version 2.0")
                        url.set("https://www.apache.org/licenses/LICENSE-2.0.txt")
                    }
                }
                developers {
                    developer {
                        id.set("example-maintainer")
                        name.set("Example Maintainer")
                    }
                }
                scm {
                    connection.set(
                        "scm:git:https://example.org/traceable-greeting.git"
                    )
                    developerConnection.set(
                        "scm:git:ssh://git@example.org/traceable-greeting.git"
                    )
                    url.set("https://example.org/traceable-greeting")
                }
            }
        }
    }

    repositories {
        maven {
            name = "LocalStaging"
            val lane = if (project.version.toString().endsWith("-SNAPSHOT")) {
                "snapshots"
            } else {
                "releases"
            }
            url = uri(layout.buildDirectory.dir("publication-repo/$lane"))
        }
    }
}

// Lab-specific quality gate: publish must pass check.
tasks.named("publish") {
    dependsOn(tasks.named("check"))
}
```

**Explanation:**

1. `java-library` creates `components["java"]` so `MavenPublication` publishes a Java library.
2. `version` reads `-PreleaseVersion` when present; if missing, it defaults to a snapshot version, avoiding accidentally publishing a stable release locally.
3. `withSourcesJar()` and `withJavadocJar()` create `sources`/`javadoc` classifiers.
4. `testImplementation`/`testRuntimeOnly` provide JUnit solely for tests; the production library has no JUnit dependency.
5. `pom` includes standard repository metadata; `example.org` and the maintainer name are **illustrative details** and must be replaced for real releases.
6. `publishing.repositories` is the **upload destination**, not where Java `implementation(...)` downloads dependencies.
7. `publish` writes to a directory under `build/`; `clean` can erase it. It is **not equivalent to a public release**.
8. `publish.dependsOn(check)` is configured **intentionally**. The `publishToMavenLocal` task does not inherit this relationship automatically; CI must guard every upload path.

### 6.3. `Greeting.java` compiled and run with JDK 17

**`src/main/java/demo/release/Greeting.java`:**

```java
package demo.release;

import java.util.Objects;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Hello, " + Objects.requireNonNull(name).strip() + "!";
    }

    public static void main(String[] args) {
        System.out.println(message(" Release "));
    }
}
```

This is Java 17-compatible code with no external dependencies. Manual compile/run:

```bash
mkdir -p manual-out
javac --release 17 -d manual-out src/main/java/demo/release/Greeting.java
java -cp manual-out demo.release.Greeting
```

**Exact stdout:**

```text
Hello, Release!
```

`String.strip()` was added in Java 11. Use JDK 17+ for `javac --release 17`; the Java runtime must support Java 17 bytecode. If the shell picks a different Java version, check `java -version`.

### 6.4. `GreetingTest.java` with JUnit Jupiter

**`src/test/java/demo/release/GreetingTest.java`:**

```java
package demo.release;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

public class GreetingTest {
    @Test
    void normalizesName() {
        assertEquals("Hello, Release!", Greeting.message(" Release "));
    }

    @Test
    void handlesBlankName() {
        assertEquals("Hello, !", Greeting.message(" "));
    }
}
```

`useJUnitPlatform()` and JUnit Jupiter dependencies are configured. To run:

```bash
./gradlew test
./gradlew check
```

Requires a Java 17-compatible Gradle Wrapper and Maven Central connectivity/cache to fetch JUnit. Passing tests verify behavior on source/classes, **not that a remote artifact uploaded exact bytes**. Therefore staging/consumer/hash checks are still needed.

### 6.5. Building test release `1.0.0`

```bash
./gradlew --version
./gradlew -PreleaseVersion=1.0.0 clean check publish
```

Outputs under lab configuration:

```text
build/libs/
  traceable-greeting-1.0.0.jar
  traceable-greeting-1.0.0-sources.jar
  traceable-greeting-1.0.0-javadoc.jar

build/publication-repo/releases/com/example/training/
  traceable-greeting/1.0.0/
    traceable-greeting-1.0.0.jar
    traceable-greeting-1.0.0.pom
    traceable-greeting-1.0.0-sources.jar
    traceable-greeting-1.0.0-javadoc.jar
    traceable-greeting-1.0.0.module
    ...
```

Presence of `.module` and checksums depends on the Gradle version's publication/repository behavior. Do not assume `publishToMavenLocal` generates checksums the way remote/file-backed repos do.

Inspect:

```bash
jar tf build/libs/traceable-greeting-1.0.0.jar
java -cp build/libs/traceable-greeting-1.0.0.jar demo.release.Greeting
```

Stdout:

```text
Hello, Release!
```

**Do not use `java -jar` with this JAR**: the Java Library plugin does not generate `Main-Class`, even though the source has `main`. `java -cp <jar> demo.release.Greeting` is the right command.

## 7. Equivalent Groovy DSL for the lab

Keep the Java source and tests unchanged. Use `settings.gradle`:

```groovy
rootProject.name = 'traceable-greeting'
```

Use `build.gradle` instead of the Kotlin script:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example.training'
version = providers.gradleProperty('releaseVersion')
    .orElse('0.1.0-SNAPSHOT')
    .get()

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withSourcesJar()
    withJavadocJar()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java

            pom {
                name = 'Traceable Greeting'
                description = 'Java library demonstrating traceable releases'
                url = 'https://example.org/traceable-greeting'
                licenses {
                    license {
                        name = 'The Apache License, Version 2.0'
                        url = 'https://www.apache.org/licenses/LICENSE-2.0.txt'
                    }
                }
                developers {
                    developer {
                        id = 'example-maintainer'
                        name = 'Example Maintainer'
                    }
                }
                scm {
                    connection = 'scm:git:https://example.org/traceable-greeting.git'
                    developerConnection =
                        'scm:git:ssh://git@example.org/traceable-greeting.git'
                    url = 'https://example.org/traceable-greeting'
                }
            }
        }
    }
    repositories {
        maven {
            name = 'LocalStaging'
            def lane = project.version.toString().endsWith('-SNAPSHOT')
                ? 'snapshots'
                : 'releases'
            url = layout.buildDirectory.dir("publication-repo/${lane}")
        }
    }
}

tasks.named('publish') {
    dependsOn tasks.named('check')
}
```

Groovy `"publication-repo/${lane}"` interpolates the variable as a GString. Pick **one** DSL per build—never mix both DSLs in a single script. JAR/POM outputs and Java stdout match the Kotlin version.

## 8. Changelog: clarifying changes between versions

`CHANGELOG.md` is not a verbatim dump of `git log`. It selects changes meaningful to consumers, documents migration/compatibility, and summarizes releases.

Example `CHANGELOG.md` following Keep a Changelog:

```markdown
# Changelog

Notable changes are documented for each release.

## [Unreleased]

### Added
- Added tests for names containing Unicode characters.

## [1.0.0] - 2026-11-09

### Added
- Greeting.message(String) API supporting Java 17.
- Maven publication with binary, sources, Javadoc, and POM.
- Tested with JUnit Jupiter.

[Unreleased]: https://example.org/traceable-greeting/compare/v1.0.0...HEAD
[1.0.0]: https://example.org/traceable-greeting/releases/tag/v1.0.0
```

This is a **hypothetical release sample**, not a claim that a repo at `example.org` has a real release. In practice, use real dates, issue/PR links, and the actual source repository.

### 8.1. Useful changelog categories

- **Added**: new features, APIs, configurations.
- **Changed**: altered behavior or contracts.
- **Deprecated**: APIs slated for removal, with alternatives.
- **Removed**: removed APIs and migration guide.
- **Fixed**: bug fixes, regression tests.
- **Security**: security patches per disclosure policy.
- **Compatibility**: minimum Java, Gradle plugin compatibility, serialization/runtime requirements.

Empty headings are not needed in every release. However, for incompatible public API changes, clearly document breaking changes, version-bump rationale, and migration paths.

### 8.2. Finalize the changelog before the Git tag

1. Significant PRs update `Unreleased` or change fragments.
2. Reviewers decide the MAJOR/MINOR/PATCH version.
3. Release preparation moves merged entries under `[1.0.0]` and adds migration notes.
4. Commit changelog/version updates after review.
5. Create the tag on **the commit containing the finalized changelog**.
6. After artifacts publish successfully, publish release notes pointing to the exact tag/GAV.

Never tag commit A, edit the changelog in commit B, and let the release artifact build from A while release notes claim contents from B. Some teams use Conventional Commits to suggest release notes automatically; that is an assistive tool, **not a substitute for reviewing semantic compatibility**.

## 9. Git tags: annotated, signed, commit SHA

Git tags and Maven versions are two identities linked by policy:

```text
Git tag:        v1.0.0
Gradle version: 1.0.0
Maven GAV:      com.example.training:traceable-greeting:1.0.0
Changelog:      [1.0.0]
```

### 9.1. Lightweight vs. annotated tags

```bash
git tag v1.0.0
```

is a lightweight tag. An annotated tag is better suited for releases because it stores tagger, message, and timestamp:

```bash
git tag -a v1.0.0 -m "Release 1.0.0"
```

A signed tag when a signing key/backend is configured:

```bash
git tag -s v1.0.0 -m "Release 1.0.0"
git tag -v v1.0.0
```

Pick **one** tag creation method per policy. `git tag -v` verifies a cryptographic signature only when the tag is signed and trust setup is configured; an unsigned annotated tag has no signature to verify.

### 9.2. Checks before and after creating a tag

```bash
git status --short
git fetch --tags origin
git switch main
git pull --ff-only
git log -1 --format="%H %cI %s"
git diff --exit-code
git diff --cached --exit-code
```

After release approval, an authorized maintainer runs:

```bash
git tag -a v1.0.0 -m "Release 1.0.0"
git show v1.0.0 --no-patch
git rev-parse v1.0.0^{commit}
git push origin v1.0.0
```

These Git commands are **operational examples**, not commands against a real repository. Enforce branch/tag protection and avoid releasing from an uncommitted working tree. **Never force-move a published tag** to swap code under the same release name.

### 9.3. CI deriving the version from the tag

Illustrative POSIX shell:

```bash
TAG=$(git describe --tags --exact-match)
VERSION=${TAG#v}

echo "tag=${TAG}"
echo "version=${VERSION}"
git rev-parse HEAD

./gradlew -PreleaseVersion="${VERSION}" clean check
```

In production CI, validate tags against a strict SemVer/repo-policy parser or regex and verify the exact full source SHA checked out. Do not accept arbitrary strings starting with `v` and blindly strip the first character to publish a stable release. Shallow Git clones may omit tag metadata; configure fetching of full refs/tags properly.

### 9.4. A signed tag still does not sign the JAR

A signed Git tag proves a Git tag object was signed. It **does not verify** the artifact's SHA-256 or who ran CI. Publication signing and release provenance must be verified separately. If a tag points to commit X yet a publisher uploads a JAR built from commit Y, a signed tag cannot catch that mismatch by itself.

## 10. Invariant: blocking version drift before publishing

A release must be consistent across:

```text
Git tag:         v1.0.0
Git SHA:         commit pointed to by tag
Gradle version:  1.0.0
POM version:     1.0.0
GAV:             com.example.training:traceable-greeting:1.0.0
Artifact path:   .../traceable-greeting/1.0.0/...
Changelog:       [1.0.0]
Release notes:   1.0.0
```

If the tag is `v1.0.0` yet the POM says `0.1.0-SNAPSHOT`, the pipeline **must fail**. If a multi-project build uses independent module versions, a release manifest should list each module/tag/GAV explicitly. Do not assume every subproject inherits the root version unless configured.

## 11. `publishToMavenLocal`, private Maven, and Maven Central differ

| Command/system | Actual destination |
| --- | --- |
| `publishToMavenLocal` | Local Maven cache, usually `~/.m2/repository`. |
| `publish` in the lab | File-based Maven repo under `build/publication-repo`. |
| `publish` with private repository | Nexus/Artifactory or Maven-compatible endpoint with valid credentials. |
| Maven Central Portal | Public publishing flow with validation/signatures/namespace per Sonatype. |

**Current Maven Central is not equivalent to legacy OSSRH upload.** Gradle docs note a protocol change effective **June 30, 2025**; new projects should use a Central Publisher Portal-compatible plugin/flow rather than copying old OSSRH endpoints. When releasing publicly, consult current Sonatype docs.

### 11.1. What does POM metadata mean?

Maven Central has specific POM requirements: `name`, `description`, `url`, `license`, `developers`, `scm`, namespace, and signatures. The lab uses `example.org` strictly for illustration—never publish publicly with placeholder values. `from(components["java"])` generates POM/module metadata for the Java component; inspect declared/resolved dependencies and scopes when the project has external dependencies.

`versionMapping` in Maven Publish lets you select resolved versions in metadata per strategy; if using dynamic dependency versions, lock/verify and inspect the resolved graph before release. Do not assume a version catalog locks all selected dependency versions by itself.

## 12. Separating snapshot, prerelease, and stable repositories

`0.1.0-SNAPSHOT` can be published under snapshot policy (cleanable/overwritable). `1.0.0-rc.1` is a prerelease with a concrete version identity. `1.0.0` is stable: **must never be redeployed/overwritten**.

In the lab, `version.endsWith("-SNAPSHOT")` routes snapshots into the `snapshots` directory and everything else into `releases`. **This is not a complete SemVer classifier**: `1.0.0-rc.1` also enters the `releases` lane unless extra rules are added. Real pipelines need explicit prerelease policies if managing three separate lanes.

Repository managers should block overwriting stable artifacts, retain audit logs, separate release credentials from snapshot permissions, and enforce retention. Once a stable version has been downloaded by consumers, altering bytes under the same GAV destroys traceability and causes cache inconsistency.

## 13. Signing the publication with the Gradle Signing Plugin

Gradle provides the `signing` plugin to create **OpenPGP signatures** for a publication. Example add-on in a build that already applies `maven-publish` and defines `mavenJava`:

**Kotlin:**

```kotlin
plugins {
    `signing`
}

signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull
    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

**Groovy:**

```groovy
plugins {
    id 'signing'
}

signing {
    def signingKey = providers.gradleProperty('signingKey').orNull
    def signingPassword = providers.gradleProperty('signingPassword').orNull
    useInMemoryPgpKeys(signingKey, signingPassword)
    sign publishing.publications.mavenJava
}
```

This is an **extension snippet, not standalone**: it needs real signing keys and a publication. CI can supply secret variables `ORG_GRADLE_PROJECT_signingKey` and `ORG_GRADLE_PROJECT_signingPassword` without committing private keys/passwords. If policy requires signed artifacts yet keys are absent, the release gate must fail rather than silently publishing unsigned.

**OpenPGP `.asc` differs from a signed Git tag.** JAR/POM signatures verify who signed specific bytes, while test/CI/provenance evidence must still be recorded; a signed artifact does not automatically prove regression tests passed.

## 14. SHA-256 and release evidence

A release evidence record should capture:

- Source repository URL, tag, and **full Git commit SHA**.
- CI provider/run ID, builder identity, workflow revision.
- Gradle Wrapper version, JDK/toolchain vendor/version, OS/container digest.
- Dependency lock/verification records and SBOM if available.
- Test report IDs, security checks, approvals.
- Maven GAV, artifact file list, SHA-256 of each file, signatures.
- Repository publish URL, release timestamp, and changelog link.

An illustrative JSON **structure to populate with real data**:

```json
{
  "release": {
    "group": "com.example.training",
    "artifact": "traceable-greeting",
    "version": "1.0.0",
    "tag": "v1.0.0"
  },
  "source": {
    "commitShaSource": "git rev-parse HEAD"
  },
  "build": {
    "runIdSource": "CI_RUN_ID"
  },
  "artifact": {
    "file": "traceable-greeting-1.0.0.jar",
    "sha256Source": "hash of published bytes"
  }
}
```

The `...Source` fields in the template only describe **where to obtain the data**, not real evidence. Production CI must record actual commit SHAs, CI run IDs, and artifact hashes, storing the record where retention and write permissions are controlled.

### 14.1. Checking SHA-256 with built-in tools

Linux:

```bash
sha256sum build/libs/traceable-greeting-1.0.0.jar
```

macOS:

```bash
shasum -a 256 build/libs/traceable-greeting-1.0.0.jar
```

PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 build/libs/traceable-greeting-1.0.0.jar
```

Never fabricate a fixed hash for a JAR. To compare a published artifact with the built/tested binary, compute hashes of both actual files and compare.

### 14.2. Standalone Java 17 program comparing two artifacts

Create `ReleaseHashCheck.java` at the root:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;

public final class ReleaseHashCheck {
    private ReleaseHashCheck() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException("Provide two file paths");
        }

        byte[] first = Files.readAllBytes(Path.of(args[0]));
        byte[] second = Files.readAllBytes(Path.of(args[1]));

        byte[] a = MessageDigest.getInstance("SHA-256").digest(first);
        byte[] b = MessageDigest.getInstance("SHA-256").digest(second);

        System.out.println("identical=" + Arrays.equals(a, b));
    }
}
```

Compile/run with JDK 17:

```bash
mkdir -p hash-out
javac --release 17 -d hash-out ReleaseHashCheck.java
java -cp hash-out ReleaseHashCheck \
  build/libs/traceable-greeting-1.0.0.jar \
  build/publication-repo/releases/com/example/training/traceable-greeting/1.0.0/traceable-greeting-1.0.0.jar
```

If the staged artifact matches the Java component's binary JAR:

```text
identical=true
```

If they differ, the program prints `identical=false`; **halt promotion to investigate**. For large JARs, `Files.readAllBytes` consumes significant RAM—real systems should stream-hash. Hash equality checks do not replace public key verification.

## 15. Consumer smoke test: resolving published GAV instead of using source directly

A build can publish the wrong POM/GAV even while project tests pass. Therefore create **a standalone Gradle build** declaring only the lab's Maven staging repository:

```text
traceable-greeting/
└── consumer-check/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    └── src/main/java/demo/consumer/Main.java
```

**`consumer-check/settings.gradle.kts`:**

```kotlin
rootProject.name = "consumer-check"
```

**`consumer-check/build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

repositories {
    maven {
        url = uri("../build/publication-repo/releases")
    }
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.consumer.Main")
}

dependencies {
    implementation("com.example.training:traceable-greeting:1.0.0")
}
```

**`consumer-check/src/main/java/demo/consumer/Main.java`:**

```java
package demo.consumer;

import demo.release.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message(" Consumer "));
    }
}
```

After the publisher has run `publish` for version `1.0.0`:

```bash
./gradlew -p consumer-check -q run
```

Stdout:

```text
Hello, Consumer!
```

This consumer must have its own `settings.gradle.kts` and must not add `mavenLocal()` ahead of the staging repository, as a stale Maven Local artifact can yield a false green test. It genuinely imports the published GAV rather than using `project(":...")` within the same source tree.

**Groovy consumer:**

```groovy
// consumer-check/settings.gradle
rootProject.name = 'consumer-check'
```

```groovy
// consumer-check/build.gradle
plugins {
    id 'application'
}
repositories {
    maven {
        url = uri('../build/publication-repo/releases')
    }
}
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
application {
    mainClass = 'demo.consumer.Main'
}
dependencies {
    implementation 'com.example.training:traceable-greeting:1.0.0'
}
```

Keep `Main.java` unchanged. Beyond stdout, verify the resolved artifact digest matches the release manifest.

## 16. CI releasing from a tag: workflow example

A provider-agnostic CI flow:

```text
Protected tag v1.0.0
   -> checkout exact commit/tag
   -> validate version/changelog/GAV uniqueness
   -> Gradle Wrapper/JDK/dependencies pinned
   -> clean check
   -> generate publication artifacts
   -> stage
   -> checksum/sign/SBOM/consumer smoke
   -> approval
   -> publish/promote exact verified bytes
   -> verify remote GAV/hash + announce release notes
```

Shell example running from a tag checkout:

```bash
set -eu

TAG=$(git describe --tags --exact-match)
VERSION=${TAG#v}

echo "release tag=${TAG}"
echo "artifact version=${VERSION}"
git rev-parse HEAD
git diff --exit-code

./gradlew --version
./gradlew -PreleaseVersion="${VERSION}" clean check publish
```

This is an **illustrative script**, not complete production CI. You must validate the full SemVer/tag pattern, reject snapshots when expecting stable, verify release commit, approvals, repository target, signing credentials, and published SHA. `publish` in the lab only uploads to `build/publication-repo`.

### 16.1. Protecting secrets

PRs/forks can run arbitrary build logic, so never grant stable publishing secrets to unreviewed jobs. Restrict publish tokens to protected tags/branches, approvals, and least-privilege repository scopes. Never echo tokens or write secrets into `CHANGELOG.md`, POM, provenance JSON, or stdout.

### 16.2. Build once, promote the exact bytes

If CI tests JAR A and then rebuilds JAR B to upload, they may differ due to dynamic dependencies, JDK, timestamps, or generated tasks. Stage and verify the exact output you intend to promote; pass artifacts between jobs via checksummed storage rather than rebuilding from a branch that might change.

## 17. Reproducibility does not happen automatically from a Git tag

The same source commit does not guarantee identical output bytes if any of these vary:

- Dynamic dependencies/ranges or changing repository metadata.
- Different Gradle Wrapper/plugin/JDK versions.
- Archive file ordering, timestamps, or generated build info.
- Environment variables, OS/paths/timezone.
- Code generation/annotation processing inputs outside Git.
- Build caches or overwritten artifacts.

Gradle's `Jar` task supports:

**Kotlin:**

```kotlin
tasks.withType<Jar>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
```

**Groovy:**

```groovy
tasks.withType(Jar).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

These flags improve archive reproducibility, yet **do not prove every build is byte-identical**. For trustworthy releases, pin the Gradle Wrapper, Java Toolchain, dependencies, and plugins; use dependency locking/verification where appropriate; emit an SBOM; and empirically verify hashes.

`Version catalog` manages requested versions without guaranteeing the final resolved graph. `Dependency locking` preserves resolved versions; `dependency verification` checks artifact integrity; `SBOM` lists components; `provenance` links source/builder/output. Each serves a distinct purpose.

## 18. Handling errors after tagging or after publishing

| When | Right policy |
| --- | --- |
| Tests fail before tag | Fix, make a new commit, and re-test. |
| Tag pushed, network upload fails, source/artifact unchanged | May retry from the same tag/commit if policy/repo permits. |
| Tag pushed yet code needs a fix | Create a new version/tag; never force-move a public tag. |
| Staging metadata wrong before promotion | Abort/fix staging per policy and re-verify artifacts. |
| Stable `1.0.0` is public yet has a bug | Release hotfix `1.0.1` with a new changelog/tag. |
| Same GAV yet artifacts have different SHAs | Halt release and investigate; never overwrite. |
| Signing verification fails | Halt promotion; verify keys/bytes and trust chain. |
| Consumer fails to import GAV | Check POM/`.module`/URL/permissions/cache/dependency graph. |

**Never force-push a release tag already referenced by users**, and never swap a JAR under a stable GAV. When a fix requires changing code, a new version preserves historical truth and lets consumers roll back or upgrade safely.

## 19. Common Gradle publishing errors table

| Symptom | Cause | Fix |
| --- | --- | --- |
| Tag `v1.0.0` yet POM `0.1.0-SNAPSHOT` | Property not passed or version overridden wrongly. | Check Gradle `project.version`, tag, and generated POM. |
| `publish` passes yet absent on Maven Central | Uploaded only to file/private repository. | Check `publishing.repositories` and Central Portal flow. |
| Exists in Maven Local yet CI cannot download | `publishToMavenLocal` writes only to dev cache. | Upload to proper staging/remote repo; test clean consumer. |
| Sources JAR or Javadoc JAR missing | `withSourcesJar`/`withJavadocJar` not called. | Configure Java publication and verify files. |
| POM lacks developer/license/SCM | Insufficient metadata. | Supply real metadata; validate per repository requirements. |
| Build green yet tests didn't run | `publish` not wired to quality gates. | CI check/approval and `publish.dependsOn(check)` if suitable. |
| Central rejects upload | Legacy protocol, missing signature/namespace/metadata. | Use Central Portal flow per current docs. |
| Git tag not found in CI | Shallow checkout or tags omitted. | Fetch exact release refs and commits. |
| Release notes differ from source | Changelog edited after tag without a post-release note. | Finalize changes inside the tagged commit. |
| Same-GAV JAR has different checksum | Repo allowed overwrite, rebuild drift, stale cache. | Block redeploys and verify provenance/hashes. |
| Consumer test passes on dev yet fails in CI | Consumer read `mavenLocal()` or local cache. | Use staging repo exclusively; compare digests. |
| `java -jar` fails: no main manifest attribute | Library JAR lacks `Main-Class`. | Run with `java -cp <jar> demo.release.Greeting`. |
| Signed Git tag verifies yet JAR signature fails | Git tag signing differs from publication signing. | Verify Maven signatures and public key separately. |
| Artifact bytes differ across two runners | Unpinned compiler/plugins/inputs/timestamps. | Pin toolchain, locking, archive reproducibility, hashes. |
| Stable GAV already exists on retry | Repository enforces immutability policy. | Inspect published release or create a new version. |

### 19.1. Gradle tasks for investigation

```bash
./gradlew --version
./gradlew tasks --all
./gradlew -PreleaseVersion=1.0.0 test
./gradlew -PreleaseVersion=1.0.0 check
./gradlew -PreleaseVersion=1.0.0 generatePomFileForMavenJavaPublication
./gradlew -PreleaseVersion=1.0.0 generateMetadataFileForMavenJavaPublication
./gradlew -PreleaseVersion=1.0.0 publish
./gradlew -PreleaseVersion=1.0.0 publishToMavenLocal
```

The name `generatePomFileForMavenJavaPublication` comes from the publication name `mavenJava`. With another publication name, Gradle generates the corresponding task name.

### 19.2. Git commands for investigation

```bash
git tag --list "v*"
git show v1.0.0 --no-patch
git rev-parse v1.0.0^{commit}
git log -1 --format="%H %cI %s" v1.0.0
git status --short
```

`git tag -v v1.0.0` verifies a cryptographic signature only if the tag was actually signed and trust setup is configured.

## 20. Release checklist

### Before tagging

- [ ] Version bump aligns with public API contract; stable GAV does not yet exist.
- [ ] Changelog and migration/compatibility notes reviewed.
- [ ] Code merged, working tree clean, commit SHA recorded.
- [ ] Gradle Wrapper/JDK/plugin/dependency versions pinned.
- [ ] Test/quality/security gates pass per policy.
- [ ] Publish credentials restricted to approved release jobs.

### During build/staging

- [ ] Git tag, Gradle version, GAV/POM, and changelog match.
- [ ] CI checks out the exact tagged source commit.
- [ ] `MavenPublication` publishes binary, sources, Javadoc, and metadata.
- [ ] SHA-256 computed from the exact artifact to be uploaded.
- [ ] Signing/SBOM/provenance generated and verified if required by policy.
- [ ] Independent consumer resolves GAV from the staging repository.
- [ ] CI run ID, source SHA, test reports, and approvals archived.

### After publishing

- [ ] Stable repository keeps GAV immutable without redeploys.
- [ ] Consumer re-downloads artifact and verifies SHA-256 and signature.
- [ ] Release notes link exact tag, changelog, Maven GAV, and commit.
- [ ] Evidence record has managed retention and write permissions.
- [ ] Rollback/upgrade guide exists; hotfixes release a new version.

## 21. Quick reference table

| Goal | Tool/configuration |
| --- | --- |
| Pass version from CI into Gradle | `-PreleaseVersion=1.0.0`, `providers.gradleProperty("releaseVersion")`. |
| Maven GAV | `group:artifact:version`. |
| Publish Java library | `java-library`, `maven-publish`, `MavenPublication.from(components["java"])`. |
| Add sources/Javadoc | `withSourcesJar()` and `withJavadocJar()`. |
| Create release tag | `git tag -a v1.0.0 -m "Release 1.0.0"`. |
| Sign Git tag | `git tag -s v1.0.0 ...` per policy. |
| Sign publication | Gradle `signing`/OpenPGP and CI secrets. |
| Record changes | `CHANGELOG.md` with `Unreleased`/release headings. |
| Test Maven publication safely | File-based Maven repository under `build/`. |
| Publish to local Maven cache | `publishToMavenLocal` — not a public release. |
| Quality gate before upload | `check` in CI or `publish.dependsOn(check)`. |
| Audit JAR bytes | SHA-256 and comparing staged/published copies. |
| Trace GAV back to source | Tag, full commit SHA, CI run, artifact hashes in evidence. |
| Test real consumer | Standalone build resolving exact GAV from staging repo. |
| Public Maven Central | Central Publisher Portal-compatible flow, metadata/signature requirements. |
| Buggy release after going public | New hotfix version, never overwrite old artifact. |

**Conclusion:** A traceable release workflow must connect **version policy, changelog, Git tag, source commit, Maven GAV, Gradle publication, quality gates, artifact SHA-256/signature, CI evidence, and repository immutability**. Any missing link weakens reproducibility and defect investigation. Build from approved source, test and stage the exact artifacts to be promoted, and publish an immutable stable version; all post-release fixes go through a new version and tag.

### References

- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publications, POM, repositories, snapshots, Maven Local.
- [Gradle — Publishing Overview](https://docs.gradle.org/current/userguide/publishing_overview.html): publication model.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): OpenPGP signing, publications, in-memory keys.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): Java component.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): pinning resolved versions.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying dependency artifacts.
- [Git — git-tag](https://git-scm.com/docs/git-tag): annotated/signed tags.
- [Semantic Versioning](https://semver.org/): SemVer 2.0.0.
- [Keep a Changelog](https://keepachangelog.com/en/1.1.0/): changelog format.
- [Sonatype Central Portal](https://central.sonatype.org/): current publishing flow.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, signing, license, SCM.
