# Designing Separate CI Environments for Verification Builds and Releases in Gradle

## 1. Why Separate Two Environments?

In Gradle, `build.gradle.kts`, `settings.gradle.kts`, `buildSrc`, included builds, Gradle plugins, and tests can all **execute code**. If a workflow for an untrusted pull request has access to release credentials, a contributor can modify build logic to read or exfiltrate secrets **during the configuration phase**, even before the `test` task runs.

Therefore, secure CI/CD design requires two boundaries:

**Verification environment (verify / CI):** runs the source code under test, compilation, static checks, unit/integration tests, and creates candidate artifacts; minimal read-only token, no publish secrets, and no release write permissions.

**Release environment (release / promotion):** unlocked only after passing gates, approved commits/tags, and protection rules; grants exact publish permissions to the final job/step. In stronger security models, the publisher **treats the verified artifact strictly as data** and never runs Gradle build scripts alongside credentials.

~~~text
Pull request / fork PR
       |
       v
VERIFICATION JOB (untrusted context)
- checkout PR source
- no production credentials
- read-only repository token
- isolated ephemeral runner
- Gradle Wrapper validation
- compile + tests + artifact candidate
- upload reports and data only
       |
       +--> Pull request: STOP, no release
       |
Trusted tag vX.Y.Z (protected source)
       |
       v
VERIFICATION JOB (trusted tag context)
- checkout exact tagged commit
- same tests and gates
- build ZIP once
- SHA-256 + commit/version manifest
- upload artifact to this workflow run
       |
       v
RELEASE JOB (privileged, separate runner)
- waits for verification PASS and environment approval
- does NOT checkout or execute Gradle source
- downloads candidate from SAME trusted run
- validates checksum/commit/version
- uploads exact candidate bytes
       |
       v
GitHub Release / approved artifact destination
       |
       v
post-release checksum / provenance / audit
~~~

**Distinction:** Splitting `jobs` with `needs` is good, yet **insufficient** if they still share a self-hosted runner, Gradle User Home, secrets, network/SSH agents, or a remote cache writable by PRs. You must separate **permissions, runner state, and artifact sources**.

After this lesson, you will be able to:
- Identify trust boundaries for sources, build scripts, runners, secrets, and caches.
- Choose `pull_request`, `push` to protected branches/tags, environment approvals, and per-job token permissions.
- Understand why `pull_request_target` and `workflow_run` are dangerous when executing untrusted code or artifacts in privileged contexts.
- Use a verified Gradle Wrapper, Java 17 toolchains, dependency verification, and task graphs as verification gates.
- Create a Java 17 multi-project Gradle Kotlin DSL project with unit tests, an integration test suite, and a ZIP distribution.
- Write a GitHub Actions workflow containing a verify job and a release job, with checksums and **no Gradle execution in the release job**.
- Distinguish GitHub Release asset promotion from Maven Publish on real repositories.
- Establish policies for remote caches, branch/tag protection, OIDC, artifact attestations, auditing, and rollback.

## 2. Threat Model: What Can an Attacker Control?

| Entry Surface | How It Can Be Altered | Consequence If Privileges Are Too Broad |
| --- | --- | --- |
| PR source | Java code, tests, Gradle scripts, dependencies. | Executes code on a runner holding tokens/secrets. |
| `buildSrc` or `includeBuild(...)` | Convention/plugin code evaluated during build configuration. | Reads environment/credentials before any security task runs. |
| Gradle Wrapper JAR/script | Alters Gradle startup code. | Attacks right before Gradle loads the build. |
| Remote plugin/dependency | Swaps artifact or confuses private group with public. | Build runs malicious code / compiles tampered artifact. |
| GitHub workflow file | Modifies triggers, permissions, publish commands. | Bypasses quality gates or grants write permissions to PRs. |
| Release tag | Points `v2.3.0` to an unreviewed commit. | Publishes an unapproved artifact. |
| Gradle User Home | `init.d`, cached plugins/dependencies, credentials. | Cross-contaminates code/secrets across jobs. |
| Shared remote Build Cache | Uploads cache entry holding altered bytes. | Trusted build receives poisoned artifact `FROM-CACHE`. |
| Uploaded CI artifact | Swaps ZIP or fetches artifact from wrong run. | Releases wrong/malicious artifact. |
| Self-hosted runner | Subsequent jobs reuse workspace, daemon, Docker socket. | Crosses job/secret boundaries. |
| Publishing token | Exposed via environment/logs/processes. | Uploads/overwrites releases or accesses cloud resources. |

**Important:** GitHub-hosted ephemeral runners are a convenient starting point for untrusted PR builds, yet still require least privilege and outbound network governance. Self-hosted runners handling untrusted PRs must be isolated at the machine/VM/container level, not merely renamed per job.

## 3. Each GitHub Event Has a Different Trust Level

### `pull_request`

Used to check unmerged code. When a PR comes from a fork, GitHub normally withholds repository secrets and limits `GITHUB_TOKEN` to read-only; still declare `permissions: contents: read` explicitly.

PR workflows are permitted to compile and test code; they **must not** publish/deploy or access production Maven passwords, internal DBs, or sensitive cloud roles. Even `./gradlew help` can run code from `settings.gradle.kts`/`build.gradle.kts`.

### `push` to Protected `main`

Represents reviewed code if branch protection truly enforces checks/reviews and restricts bypasses. Can build trusted snapshots/caches, though should not automatically publish releases on every `main` push.

### `push` to Protected `vX.Y.Z` Tag

Typically triggers release verification. Protect **who may create/edit/delete tags**, ensuring tags point to reviewed commits. A `tags: ["v*"]` pattern is merely a trigger filter, **not an approval**.

### `workflow_dispatch`

Manual triggers are suitable only when actor/inputs/ref are checked, with Environment approvals and auditing. Never let an arbitrary repository/ref input control a privileged checkout that runs scripts.

### `pull_request_target` Is a Common Trap

This event runs with the base repository's trust, with potential access to repository secrets and elevated tokens. **Anti-pattern never to use in production:**

~~~yaml
on: pull_request_target

jobs:
  unsafe-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - name: Run untrusted Gradle build with release credentials
        env:
          MAVEN_PASSWORD: ${{ secrets.MAVEN_PASSWORD }}
        run: ./gradlew test
~~~

The flaw is **checking out and executing PR code under a privileged context**, not solely the trigger name. PR plugins/build scripts can read `MAVEN_PASSWORD`. Per GitHub docs, avoid `pull_request_target` unless truly necessary; labeling/triaging without executing PR code can fit, while Gradle testing should use `pull_request`.

### `workflow_run` Requires Careful Handling

A write-capable workflow can be triggered after another workflow completes. Success of the upstream job **does not prove the artifact is trustworthy**: the upstream workflow may have run on a fork PR or produced malicious data. Never download and execute PR scripts/binaries in a privileged `workflow_run`. Verify workflow ID, triggering event, repository, ref/SHA, conclusion, and provenance; whenever possible, use **two `needs` jobs inside the same trusted tag workflow** as shown in the lab.

## 4. Designing Permission, Runner, and GitHub Environment Boundaries

### 4.1. Job-Level Least Privilege

~~~yaml
permissions:
  contents: read

jobs:
  verification:
    permissions:
      contents: read

  release:
    permissions:
      contents: write
~~~

This fragment illustrates scopes only. `contents: write` suffices for GitHub CLI to create a GitHub Release without granting Maven Central publishing rights. Grant `id-token: write` only when a job actually uses OIDC/attestations; never add `actions: write` or `packages: write` "just in case."

### 4.2. Environment Protection

In repository Settings, create the `production-release` environment and, where supported by plan/visibility:
- required reviewers, optionally preventing self-review;
- deployment branch/tag restrictions;
- environment-specific secrets/variables;
- restrict bypasses / record approvals;
- branch/tag rulesets, CODEOWNERS, and required status checks.

YAML:

~~~yaml
jobs:
  release:
    environment: production-release
~~~

**Merely attaching an Environment name does not create approvals.** If the Environment lacks configured protection rules, the release job runs without pausing. GitHub availability varies across public/private repositories and plans; verify actual enforcement.

### 4.3. Choosing Runners

- **GitHub-hosted ephemeral runners:** good default starting point.
- **Shared self-hosted runners:** must not run untrusted PRs within the same trust boundary as releases; Docker sockets, credentials, and caches can persist after a job.
- **Ephemeral/reimaged self-hosted runners:** usable when hardware builds or internal networks are needed, provided isolation/reimaging, token expiry, and network segmentation are verified.
- **Release runners:** do not even need a JDK/Gradle when uploading a prebuilt ZIP; reduces attack surface.
- **Gradle User Home:** holds `init.d` init scripts, credential files, caches, and daemons; never reuse across PRs and releases.

## 5. Preparing Gradle Safely Before Running Tasks

Gradle documentation warns: build logic is not sandboxed; components running **before** tasks—such as the Wrapper, Settings, and init scripts—are attack vectors.

### 5.1. Wrapper

Track these files:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

- Pin the exact Gradle distribution HTTPS URL and version.
- Verify `gradle-wrapper.jar` against official Gradle checksums; use `gradle/actions/setup-gradle@v6` which integrates Wrapper validation.
- Declare `distributionSha256Sum` after fetching the real official checksum to verify distribution downloads.
- Never run an untrusted wrapper just to "regenerate a safe wrapper"; verify first.
- Review changes to the Wrapper and `buildSrc` as rigorously as workflow file changes.

### 5.2. Dependencies, Repositories, and Build Logic

- Pin versions; avoid dynamic versions like `1.+` in releases.
- Use content filtering/exclusive repositories for private groups to prevent dependency confusion.
- Use HTTPS repositories and proper credential policies only.
- Use dependency verification with `gradle/verification-metadata.xml` and reviewed signatures/hashes.
- Consider dependency locking across environments/CI.
- Inspect plugin dependencies, annotation processors, and included builds.
- Never download/execute remote scripts via `apply(from = "...")` without pinned content/versions.

Bootstrap verification metadata:

~~~bash
./gradlew --write-verification-metadata sha256
~~~

Run this **when setting up or changing dependencies**, then review the hash sources before committing. Never re-run the bootstrap command by default on every CI run because it could legitimize a swapped artifact. Checksum verification does not replace vulnerability scanning/CVE analysis.

### 5.3. Build Cache and Configuration Cache

- `UP-TO-DATE` differs from `FROM-CACHE` and differs from `Reusing configuration cache.`.
- PR builds must never **push** remote Build Cache entries consumed by trusted release jobs.
- The lab's release job does not run Gradle and therefore needs no Gradle caches.
- Never share `.gradle/configuration-cache`/Gradle User Home across runners of differing trust.
- The Configuration Cache can serialize sensitive configuration state; avoid reading secrets at configuration time.
- Disabling the Build Cache does not make build scripts safe when scripts can execute code during configuration.

## 6. Java 17 Lab: Source, Gradle Kotlin DSL, Unit and Integration Tests

The lab builds `:core` (Java library) and `:app` (Application). The candidate is the ZIP distribution from `:app:distZip`; that exact artifact is uploaded to a GitHub Release **after** quality gates pass.

### 6.1. Layout

~~~text
secure-gradle-ci/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── core/
│   ├── build.gradle.kts
│   ├── src/main/java/example/core/Message.java
│   └── src/test/java/example/core/MessageTest.java
├── app/
│   ├── build.gradle.kts
│   ├── src/main/java/example/app/Main.java
│   ├── src/test/java/example/app/MainTest.java
│   └── src/integrationTest/java/example/app/AppIntegrationTest.java
└── .github/workflows/secure-release.yml
~~~

Assumes the Wrapper is generated/verified, JDK 17 can resolve, the Gradle version supports the JVM Test Suite plugin (parts of this API are `@Incubating`), and Maven Central can resolve JUnit 5.11.4. `./gradlew` commands are for Unix/macOS; Windows uses `.\gradlew.bat`.

### 6.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "secure-gradle-ci"
include("core", "app")
~~~

Both modules belong to **one multi-project build**; do not use `includeBuild("core")` instead of `include("core")`.

### 6.3. Root `build.gradle.kts`

~~~kotlin
plugins {
    base
}

tasks.register("verifyAll") {
    group = "verification"
    description = "Checks core and app before packaging"
    dependsOn(":core:check", ":app:check")
}
~~~

`verifyAll` is a custom aggregator; `:build` at the root differs from the task selector `build` run from the root. When `app` depends on `core` code, `:app:build` compiles `core` but **does not run `:core:test` by default**.

### 6.4. `core/build.gradle.kts`

~~~kotlin
plugins {
    `java-library`
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
~~~

`java-library` provides Java compile/JAR/test lifecycles; the JUnit platform is explicitly configured. The library in the lab has **no** remote publish credentials; only the app ZIP is produced.

### 6.5. `core/src/main/java/example/core/Message.java`

~~~java
package example.core;

public final class Message {
    private Message() {
    }

    public static String value() {
        return "trusted-core";
    }
}
~~~

### 6.6. `core/src/test/java/example/core/MessageTest.java`

~~~java
package example.core;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class MessageTest {
    @Test
    void valueIsStable() {
        assertEquals("trusted-core", Message.value());
    }
}
~~~

### 6.7. `app/build.gradle.kts`

~~~kotlin
plugins {
    application
}

group = "dev.example"
version = providers.gradleProperty("releaseVersion")
    .orElse("1.0.0-SNAPSHOT")
    .get()

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("example.app.Main")
}

dependencies {
    implementation(project(":core"))
}

testing {
    suites {
        val test = named<JvmTestSuite>("test") {
            useJUnitJupiter("5.11.4")
        }

        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")
            dependencies {
                implementation(project())
            }
            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(test)
                    }
                }
            }
        }
    }
}

tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

- The `application` plugin creates `:app:run` and `:app:distZip`.
- `implementation(project(":core"))` puts the library on the runtime classpath; it is not just task ordering.
- The JVM Test Suite plugin configures JUnit Jupiter dependencies for the default `test` suite and the additional `integrationTest` suite.
- Additional suites **do not** automatically depend on main application outputs, hence `implementation(project())`.
- `shouldRunAfter(test)` is ordering only; `check.dependsOn(integrationTest)` ensures the suite is actually included in the quality gate.
- `releaseVersion` defaults to snapshot; the tag workflow passes a consistent version number without timestamps/random values when creating the archive.

### 6.8. `app/src/main/java/example/app/Main.java`

~~~java
package example.app;

import example.core.Message;

public final class Main {
    private Main() {
    }

    public static String result(String target) {
        return "SECURE_CI=" + Message.value() + ":" + target;
    }

    public static void main(String[] args) {
        String target = args.length == 0 ? "local" : args[0];
        System.out.println(result(target));
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

### 6.9. `app/src/test/java/example/app/MainTest.java`

~~~java
package example.app;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {
    @Test
    void verifiesResult() {
        assertEquals(
            "SECURE_CI=trusted-core:CI",
            Main.result("CI")
        );
    }
}
~~~

### 6.10. `app/src/integrationTest/java/example/app/AppIntegrationTest.java`

~~~java
package example.app;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppIntegrationTest {
    @Test
    void appAndLibraryWorkTogether() {
        assertEquals(
            "SECURE_CI=trusted-core:release",
            Main.result("release")
        );
    }
}
~~~

This is a **module integration smoke test**, not a live production network/database test. Its goal is proving the suite runs separately and verifies `app` consuming `core`. Real systems may add Testcontainers/HTTP/DB test infrastructure without injecting production credentials into PR runners.

### 6.11. Running Gradle Checks

~~~bash
./gradlew --version
./gradlew projects

./gradlew :core:compileJava :app:compileJava
./gradlew :core:test :app:test
./gradlew :app:integrationTest
./gradlew :core:check :app:check
./gradlew :verifyAll

./gradlew :app:distZip
./gradlew :app:installDist
./gradlew :app:run --args="CI"
./app/build/install/app/bin/app CI
~~~

PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat :core:check :app:check
.\gradlew.bat :app:integrationTest
.\gradlew.bat :app:distZip
.\gradlew.bat :app:run --args="CI"
.\gradlew.bat :app:installDist
.\app\build\install\app\bin\app.bat CI
~~~

**Exact Java stdout when passing `CI`:**

~~~text
SECURE_CI=trusted-core:CI
ARG_COUNT=1
~~~

Gradle `> Task` lines and daemon/warnings are not part of Java main's stdout.

### 6.12. Compiling/Running Java 17 Independently of Gradle

Linux/macOS:

~~~bash
mkdir -p build/manual/core build/manual/app

javac -encoding UTF-8 -d build/manual/core \
    core/src/main/java/example/core/Message.java

javac -encoding UTF-8 -cp build/manual/core \
    -d build/manual/app \
    app/src/main/java/example/app/Main.java

java -cp build/manual/core:build/manual/app example.app.Main CI
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual/core | Out-Null
New-Item -ItemType Directory -Force build/manual/app | Out-Null
javac -encoding UTF-8 -d build/manual/core core/src/main/java/example/core/Message.java
javac -encoding UTF-8 -cp build/manual/core -d build/manual/app app/src/main/java/example/app/Main.java
java -cp "build/manual/core;build/manual/app" example.app.Main CI
~~~

Java stdout remains:

~~~text
SECURE_CI=trusted-core:CI
ARG_COUNT=1
~~~

`javac` does not validate Gradle plugins/testing/CI jobs; it simply isolates Java source errors from build environment issues. Java's classpath separator is `:` on Unix and `;` on Windows.

### 6.13. Candidate Distribution

With `-PreleaseVersion=2.3.0`, `:app:distZip` creates the file per convention:

~~~text
app/build/distributions/app-2.3.0.zip
~~~

The Application plugin ZIP contains the app JAR, runtime library JARs, and launcher scripts; **it does not bundle a Java 17 JRE**. A plain `:app:jar` is not by default a standalone runnable fat JAR with `java -jar`.

## 7. Complete Workflow: PRs Verify Only; Tags Release the Exact Tested Artifact

Design a workflow with two jobs:
- `verify-and-package` runs on PRs, protected `main`, and tags; read-only permissions, runs Gradle tasks, uploads the candidate.
- `release` runs only on pushing a `vMAJOR.MINOR.PATCH` tag, depends on verification passing, is protected by a GitHub Environment, has `contents: write`, and **does not check out or execute Gradle**.

### 7.1. `.github/workflows/secure-release.yml`

~~~yaml
name: Safe Gradle CI and Release

on:
  pull_request:
  push:
    branches: [main]
    tags: ["v*"]

permissions:
  contents: read

jobs:
  verify-and-package:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - name: Checkout triggering commit
        uses: actions/checkout@v4

      - name: Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Validate Gradle Wrapper and set up Gradle
        uses: gradle/actions/setup-gradle@v6

      - name: Select one version for all Gradle tasks
        shell: bash
        run: |
          set -euo pipefail
          if [[ "$GITHUB_REF_TYPE" == "tag" ]]; then
            version="${GITHUB_REF_NAME#v}"
            if ! [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
              echo "Expected tag vMAJOR.MINOR.PATCH" >&2
              exit 1
            fi
          else
            version="1.0.0-SNAPSHOT"
          fi
          echo "ORG_GRADLE_PROJECT_releaseVersion=$version" >> "$GITHUB_ENV"

      - name: Compile
        run: ./gradlew :core:compileJava :app:compileJava --stacktrace --console=plain

      - name: Unit tests
        run: ./gradlew :core:test :app:test --stacktrace --console=plain

      - name: Integration tests
        run: ./gradlew :app:integrationTest --stacktrace --console=plain

      - name: Full verification gate
        run: ./gradlew :core:check :app:check --stacktrace --console=plain

      - name: Package application distribution
        run: ./gradlew :app:distZip --stacktrace --console=plain

      - name: Record immutable candidate checksum and identity
        shell: bash
        run: |
          set -euo pipefail
          cd app/build/distributions
          shopt -s nullglob
          zips=(app-*.zip)
          if [[ "${#zips[@]}" -ne 1 ]]; then
            echo "Expected exactly one app ZIP" >&2
            exit 1
          fi
          printf 'COMMIT=%s\nVERSION=%s\n' \
            "$GITHUB_SHA" "$ORG_GRADLE_PROJECT_releaseVersion" > BUILD-INFO.txt
          sha256sum "${zips[0]}" > SHA256SUMS
          sha256sum --check SHA256SUMS

      - name: Archive verified candidate data
        uses: actions/upload-artifact@v4
        with:
          name: candidate-${{ github.run_id }}
          path: app/build/distributions/
          if-no-files-found: error
          retention-days: 14

      - name: Save test evidence on failure
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: failed-test-reports-${{ github.run_id }}
          path: |
            core/build/reports/tests/**
            core/build/test-results/**
            app/build/reports/tests/**
            app/build/test-results/**
          if-no-files-found: ignore
          retention-days: 7

  release:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    needs: verify-and-package
    runs-on: ubuntu-latest
    environment: production-release
    permissions:
      contents: write

    steps:
      - name: Download candidate from this exact workflow run
        uses: actions/download-artifact@v4
        with:
          name: candidate-${{ github.run_id }}
          path: release-assets

      - name: Validate checksum and source identity
        shell: bash
        run: |
          set -euo pipefail
          cd release-assets
          sha256sum --check SHA256SUMS
          grep -Fx "COMMIT=$GITHUB_SHA" BUILD-INFO.txt

          version="${GITHUB_REF_NAME#v}"
          if ! [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
            echo "Invalid tag version" >&2
            exit 1
          fi
          grep -Fx "VERSION=$version" BUILD-INFO.txt

          shopt -s nullglob
          zips=(app-*.zip)
          if [[ "${#zips[@]}" -ne 1 ||
                "${zips[0]}" != "app-$version.zip" ]]; then
            echo "Candidate ZIP does not match release version" >&2
            exit 1
          fi

      - name: Create GitHub Release with exact checked ZIP
        shell: bash
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          set -euo pipefail
          shopt -s nullglob
          assets=(release-assets/app-*.zip)
          if [[ "${#assets[@]}" -ne 1 ]]; then
            echo "Missing unique validated asset" >&2
            exit 1
          fi
          gh release create "$GITHUB_REF_NAME" "${assets[0]}" \
            --verify-tag --generate-notes
~~~

**Runnability notes:**
- Uses GitHub-hosted `ubuntu-latest` with `bash`, `sha256sum`, and GitHub CLI `gh`. On self-hosted runners, install/verify equivalents.
- Gradle Wrapper must exist with executable permissions committed on `gradlew`.
- Source tree must match the lab, and dependencies must resolve from Maven Central.
- Tag push must point to the build commit and match `vX.Y.Z`. Release assets come from same-run GitHub Actions artifact storage.
- `environment: production-release` **only pauses for approval if admins configured required reviewers/protection rules**.
- `contents: write` in the release job is required for GitHub CLI to create a release; repo/org policy must allow it.
- `gh release create` **is not idempotent** if the release already exists; have a runbook to check state before rerunning.

### 7.2. Role of Each Protection Mechanism

1. `on: pull_request`: PRs can run tests without receiving release secrets.
2. `permissions: contents: read`: reduces default `GITHUB_TOKEN` privileges.
3. `setup-gradle@v6`: Wrapper validation and cache management per Gradle docs.
4. Separate test steps make compile/unit/integration failures easy to distinguish.
5. `:core:check :app:check` serves as the quality gate, with the integration suite wired into `:app:check`.
6. Candidate ZIP is built only after verification passes (within the same job).
7. SHA-256 and `BUILD-INFO.txt` bind the artifact to the run's commit/version.
8. `actions/upload-artifact@v4` stores data rather than "releasing"; the release job downloads the exact artifact named with `github.run_id`.
9. `needs: verify-and-package` blocks release if verification fails.
10. `if: ... refs/tags/v` narrows triggers, though it **must** be paired with protected tag rules.
11. `production-release` can block the job until approvers consent; approval rules are server-side config.
12. The release job **has no `checkout`, no JDK, and never runs `./gradlew`**, so build scripts cannot read write tokens inside the privileged job.
13. `sha256sum --check` fails if candidate ZIP bytes differ from the manifest.
14. `grep -Fx COMMIT/VERSION` validates identity before creating the release.
15. `gh release create --verify-tag` does not create a new Git tag; it only publishes on an existing tag.
16. The write-capable job only uploads the ZIP without extracting and executing files from the candidate.

### 7.3. CI Artifact Digest Does Not Equal Build Provenance

GitHub `upload-artifact`/`download-artifact` v4 includes automatic SHA-256 digest checks. Per GitHub docs, a mismatch may only emit a **warning** rather than always failing the workflow. Therefore, an explicit `sha256sum --check` in the release job provides a hard exit-code gate.

Still, both the manifest and ZIP were created by **the same verification producer**. If an attacker controls that producer, they can forge both. Never treat a checksum check alone as turning a PR artifact into a trusted artifact. Trust also depends on **protected tags, trusted sources, workflow review, approvals, and signing/attestations**.

### 7.4. Why Not Reuse a PR Artifact for Release?

A PR job can upload a ZIP built by the PR's own code. The workflow above releases **only when the verify job re-runs on a trusted tag event**, never fetching a "latest candidate" from a PR. The release job pulls the **same-run** artifact (keyed by run ID), never picking a different run merely by matching names.

If using `workflow_run` to fetch artifacts from another run, check run origin/ref/SHA/conclusion and never execute untrusted payloads in privileged contexts. For straightforward use cases, same-run `needs` is cleaner.

## 8. GitHub Configuration Outside the Workflow: Cannot Be Skipped

Syntactically valid YAML alone is not secure. Verify:

1. **Branch ruleset** for `main`: required checks, minimum reviews, CODEOWNERS for workflow/build files, restricting force pushes and bypasses.
2. **Tag ruleset** for `v*`: only release bots/authorized maintainers can create/edit/delete; tags cannot point to unreviewed commits.
3. **`production-release` Environment**: required reviewers/approvals when repo plan permits; optionally prevent self-review, restrict deployment branches/tags, and restrict bypasses.
4. **Secret policy**: main workflow needs no release passwords; release job `GITHUB_TOKEN` has `contents: write` only. If publishing to Maven/cloud, grant secrets/OIDC strictly in release scope.
5. **Workflow settings** for allowed actions and `GITHUB_TOKEN` permissions at org/repo level.
6. **Artifact retention** long enough for approvers to review; expired downloads will fail—never "fix" that by rebuilding Gradle inside the privileged job.
7. **Trusted actions**: production can pin `uses: owner/action@commitSHA` to reviewed SHAs rather than mutable tags.
8. **Auditing**: actor/tag/commit/workflow run/approver and release asset SHA are recorded.

GitHub Environments and required reviewers have availability limits by plan/visibility. If a private repo lacks required reviewers under its current plan, use external release approvals and separate roles/identities appropriately; **never claim a job has approvals merely because it names an environment**.

## 9. Comparing Job States

| Event | Verification | Release | Publish Permissions |
| --- | --- | --- | --- |
| PR from fork | Runs compile/test/ZIP on read-only runner. | Skipped. | None. |
| Internal PR | Runs similarly. | Skipped. | None. |
| Push to reviewed `main` | Runs; builds snapshot candidate. | Skipped. | None. |
| Protected tag `v2.3.0` | Runs, builds `app-2.3.0.zip`, records checksum. | After PASS/approval, downloads ZIP and uploads. | Release job only. |
| Tag `v2.3.0-rc1` under sample YAML | Version regex fails. | Skipped because `needs` failed. | None. |
| Tag blocked by GitHub tag rules | Trigger never fires. | None. | None. |
| Bad candidate SHA | Verification or release checksum fails. | Not published. | Unused. |

**Do not confuse** `BUILD SUCCESSFUL` with guaranteeing every test ran: `NO-SOURCE`, `SKIPPED`, `UP-TO-DATE`, and `FROM-CACHE` mean different things. CI only runs the Gradle tasks actually selected; unwired unit/integration suites will not gate releases even on a green build.

## 10. Artifact Integrity and Provenance

### 10.1. Layers of Evidence

| Mechanism | Checks | Does Not Check |
| --- | --- | --- |
| SHA-256 and manifest | ZIP bytes match the manifest. | Who created the manifest. |
| GitHub Actions artifact digest | Uploaded/downloaded bytes match. | Whether the upstream commit is trusted. |
| Git tag protection | Who may choose commits/versions. | Whether dependencies have CVEs. |
| Environment approval | Release gate approved by a reviewer. | Whether bytes are safe if the reviewer missed something. |
| Signed attestation | Artifact digest and build workflow identity cryptographically bound. | That the program has no logic bugs/malware. |
| SBOM | Lists declared/analyzed software components. | Does not fix vulnerabilities on its own. |
| Reproducible build | Identical inputs yield identical bytes. | Does not verify publisher identity on its own. |

### 10.2. GitHub Attestations

When supported by the repository/plan, GitHub `actions/attest@v4` can generate provenance attestations for the ZIP. Example job permissions/step snippet:

~~~yaml
permissions:
  contents: read
  id-token: write
  attestations: write

steps:
  - uses: actions/attest@v4
    with:
      subject-path: app/build/distributions/app-*.zip
~~~

This is an **illustrative snippet** to place inside a **trusted artifact-producing job**, not to paste raw into existing YAML. `id-token: write`/`attestations: write` are the matching permissions; since permissions apply **per job**, design a separate trusted tag job if you do not want to grant those permissions to PR verification jobs. Check GitHub docs for public/private repo support and verification via `gh attestation verify`.

### 10.3. Reproducibility

Two runners can produce JARs/ZIPs with different SHAs from the same source if timestamps, toolchains, generated file order, locale, or plugin logic differ. Gradle 9.x has solid archive reproducibility defaults, though it cannot fix custom generators automatically. You can configure:

~~~kotlin
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

Optional Gradle Kotlin DSL snippet to place in appropriate projects and test against your actual Gradle version. If true bit-for-bit reproducibility is needed, build in two clean workspaces and compare digests. **The hardened lab avoids rebuild drift** by never regenerating the ZIP inside the release job.

### 10.4. Post-Release GitHub Verification

After a real release:

~~~bash
gh release view v2.3.0
gh release download v2.3.0 \
  --pattern "app-2.3.0.zip" \
  --dir downloaded-release

sha256sum downloaded-release/app-2.3.0.zip
~~~

Compare the digest against the trusted candidate artifact's `SHA256SUMS`. These commands are for a repo that already has release `v2.3.0`, not guaranteed simulated stdout.

## 11. Maven Repositories: Two Options with Different Security Profiles

Projects releasing Java libraries to Maven repositories typically use Gradle `maven-publish`. Yet running `./gradlew publish` in a privileged job carries a risk: **it executes Gradle build logic while credentials are present**.

### 11.1. Safe Staging Maven Publication Pattern

To publish `:core`, add `maven-publish` to `core/build.gradle.kts` and configure the publication:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "dev.example"
version = providers.gradleProperty("releaseVersion")
    .orElse("1.0.0-SNAPSHOT").get()

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            artifactId = "safe-core"
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "localStaging"
            url = uri(layout.buildDirectory.dir("local-staging"))
        }
    }
}
~~~

This is an **alternative/extended configuration**; keep `core`'s repositories/toolchain/test dependencies from the lab and do not duplicate `plugins` twice in the same file. It creates a file-based staging Maven repository:

~~~bash
./gradlew :core:publishMavenJavaPublicationToLocalStagingRepository
~~~

This requires no release credentials and can run inside the trusted verification job. Staging artifacts include the Java component JAR/POM/Gradle Module Metadata and checksums/metadata per publication.

### 11.2. Simpler Model: Trusted Release Rebuild + Publish

Configure the remote repo with `maven-publish`; the release job checks out the approved tag and runs `:core:publishMavenJavaPublicationToReleaseRepository` with typed credentials. Advantage: easy Gradle usage; disadvantage: Gradle scripts/plugins run alongside secrets and artifacts may be rebuilt with bytes differing from what was tested. Use only when tags/workflows are reviewed, runners are completely trusted, dependencies are verified, and version immutability and secret policies are clear.

Remote repository Kotlin DSL snippet:

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials

val releaseRepoUrl = providers.gradleProperty("releaseRepoUrl")

if (releaseRepoUrl.isPresent) {
    publishing {
        repositories {
            maven {
                name = "release"
                url = uri(releaseRepoUrl.get())
                credentials(PasswordCredentials::class)
            }
        }
    }
}
~~~

Put the `import` at the top of the file; do not paste this snippet verbatim into `core/build.gradle.kts` if another `plugins` block already exists without merging cleanly.

Gradle looks up username/password by repository name `release`:

~~~text
releaseUsername
releasePassword
ORG_GRADLE_PROJECT_releaseUsername
ORG_GRADLE_PROJECT_releasePassword
ORG_GRADLE_PROJECT_releaseRepoUrl
~~~

Never put passwords in tracked `gradle.properties` or print them to the console. With CI secret env injection, the Gradle publication task:

~~~bash
./gradlew :core:publishMavenJavaPublicationToReleaseRepository \
  -PreleaseVersion=2.3.0
~~~

runs only in a trusted environment with a real URL/server/secret. The main GitHub Release lab **does not** run this remote task.

### 11.3. Stricter Model: Stage → Promote Exact Tested Maven Bytes

When policy requires "publishing the exact tested JAR/POM":
1. A trusted no-secret builder creates the Maven publication into an immutable staging namespace.
2. Verify GAV, POM, Gradle Module Metadata, checksums/signatures, and external consumer resolution.
3. Record provenance per commit/tag/build run.
4. The privileged publisher calls only the **repo-manager-specific promotion API** to promote the exact bytes.
5. Never run Gradle build scripts/`maven-publish` alongside secrets inside the privileged job.
6. Consumers fetch from the release repository and verify checksums/signatures.

Nexus, Artifactory, GitHub Packages, and Maven Central Portal have different APIs/policies; **there is no single universal Maven promotion syntax**. For Maven Central, do not blindly use legacy OSSRH endpoints: Central Portal has its own current workflow. The GitHub Release lab uses GH CLI because it cleanly supports ZIP promotion.

## 12. Secret Handling, OIDC, and Supply-Chain Protection

### 12.1. Preventing Secret Exposure

- Inject secrets strictly in the release job/step, after Environment approvals if configured.
- Never write tokens into code/scripts/shared Gradle User Homes.
- Never print raw tokens to Gradle logs, `--debug`, test reports, Gradle Build Scans, or artifacts.
- Use typed credential APIs, masked CI variables, or short-lived tokens.
- For cloud auth, prefer OIDC federation/short-lived credentials where supported by the provider instead of long-lived keys.
- `GITHUB_TOKEN` is scoped by workflow/job permissions; it is not an unlimited-privilege secret.
- Never expose secrets in shell arguments that process lists/logs can capture.

### 12.2. OIDC Does Not Make Untrusted Code Trusted

`id-token: write` permits requesting an identity token per policy; if granted to an untrusted PR job and the cloud role trusts any subject, an attacker can still obtain cloud credentials. Cloud trust policies must constrain **repository, branch/tag, environment, workflow identity, and audience**. Enable OIDC only in jobs genuinely requiring external credentials.

### 12.3. Action/Version Pinning

Examples use `actions/checkout@v4`, `actions/setup-java@v4`, `gradle/actions/setup-gradle@v6`, `actions/upload-artifact@v4`, and `actions/download-artifact@v4` for readability. In production, verify current major versions, pin the **full commit SHA** of reviewed actions, and update via PR review. Action tags can be moved; pinning SHAs reduces supply-chain drift.

### 12.4. Immutable Releases, Retries, and Rollback

`gh release create` may create a draft, upload assets, and publish across multiple API calls. On mid-way timeouts/rate limits, do not blindly retry—first check:
- Does the release already exist?
- Is there an incomplete draft/asset upload?
- Does the asset digest match canonical bytes?
- Does the tag still point to the protected SHA?
- Does the repository enforce release immutability policies?

If an artifact is wrong, block promotion; releasing a new version may need to follow incident processes rather than overwriting the old one. If already deployed, roll the service back to a known-good release; **publishing differs from deployment**.

## 13. Cache Poisoning, Isolated Builds, and Gradle User Home

### 13.1. Build Cache Is Not Artifact Signing

`FROM-CACHE` says task outputs were restored by cache key, not that the producer was trustworthy. An attacker with remote cache write permissions can place malicious outputs in a namespace reused by trusted builds.

Controls:
- PRs: no shared remote writes, separate namespace, or read-only trusted cache.
- Trusted main/tag CI: push per ACLs and test cache correctness.
- Proper remote cache HTTPS/auth/retention.
- When suspicious: run `--no-build-cache --rerun-tasks` as a control, compare SHAs/declared inputs.
- Never rely on `--no-build-cache` as a defense against malicious Gradle code.

### 13.2. Configuration Cache and Secrets

The Configuration Cache saves the task graph/configuration state on disk and can hold sensitive config values if plugins read credentials at configuration time. Never copy `.gradle/configuration-cache` from releases into PRs or through shared artifact caches. Use Providers/secrets at execution time and avoid eager `.get()` calls where possible.

### 13.3. Gradle Daemon and Init Scripts

`GRADLE_USER_HOME` holds init scripts/daemon/caches capable of affecting any build for that user. Never share it on self-hosted runners between PRs and releases; when shared hardware is unavoidable, isolate users/VMs/containers and wipe/reimage. `./gradlew --stop` stops the daemon; it **does not** replace an isolation boundary or scrub contaminated caches.

## 14. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| PR job has Maven password | Secret set at workflow level or privileged event used. | Move secrets to release job/env only; use unprivileged `pull_request`. |
| `pull_request_target` checks out PR head and runs Gradle | PR code inherits base repository secrets. | Never execute PR code in this context. |
| Environment does not wait for approval | Required reviewers unconfigured or plan unsupported. | Check repo Settings/protection rules. |
| Tag `v2.3.0` triggers unreviewed release | Tag trigger is not tag authorization. | Protected tag/branch rules and approvals. |
| `GITHUB_TOKEN` gets 403 creating GitHub Release | Release job lacks `contents: write` or repo policy blocks it. | Check scopes/policy; never widen PR permissions. |
| ZIP does not exist | `:app:distZip` failed or wrong version path. | Inspect task outcomes and `app/build/distributions`. |
| Release downloads wrong ZIP | Downloaded artifact from another run or skipped version validation. | Same-run named candidate + COMMIT/VERSION/digest check. |
| SHA mismatch | Candidate file altered/transfer corrupted or manifest wrong. | Hard fail, do not publish; trace producer. |
| SHA passes yet code is malicious | Both producer and manifest were controlled. | Source trust, signatures/attestations, review. |
| Tag `v2.3.0-rc1` fails | Sample regex matches `X.Y.Z` only. | Adjust policy or use stable tag. |
| Release step says tag does not exist | `--verify-tag` blocks auto-creating tags. | Create protected tag beforehand. |
| `gh release create` says release already exists | Rerun/partial previous publish. | Inspect assets/checksums before retrying. |
| App JAR does not run standalone | Plain `jar` does not bundle runtime deps/scripts. | `distZip`/`installDist` and Java 17 runtime. |
| `integrationTest` not found | JVM Test Suite not registered or incompatible Gradle version. | Check `testing.suites` and Gradle docs. |
| App integration test lacks production classes | Additional suite missing `implementation(project())`. | Declare dependency on the suite. |
| `:app:build` passes yet `core` tests did not run | Project dependency is not equivalent to `core` verification. | Explicitly invoke `:core:check` and `:app:check`. |
| Fork PR runs on persistent self-hosted runner | Runner holds shared sockets/credentials/caches. | Ephemeral isolated runner and no prod network. |
| Build Cache entry poisoned | Untrusted push into shared cache. | Trusted writers, namespace isolation, cache audit. |
| Maven publish repo fails while file staging passes | Different remote URL/credentials/protocol/policy. | Test release repo via safe staging, right task+auth. |
| Test reports upload fails on compile error | Reports not yet created while upload expects files. | Use `if: failure()` and `if-no-files-found: ignore`. |
| Artifact download warns on digest yet job passes | Action digest check may only warn. | Require explicit `SHA256SUMS` verification. |
| Build script leaks secret via `--debug` | Logs not redacted. | Revoke/rotate, fix secret handling, audit logs. |

## 15. Pre-Enablement Checklist for Real Releases

- [ ] PR jobs run read-only; no access to secrets/production network.
- [ ] Ephemeral runners; never share Docker socket or Gradle User Home with releases.
- [ ] Workflow never uses `pull_request_target` to execute PR build scripts.
- [ ] No privileged `workflow_run` trusting PR artifacts as executable code.
- [ ] Protected branch/tag rules and CODEOWNERS protect source/workflow changes.
- [ ] GitHub Environment required reviewers/conditions actually enabled.
- [ ] Default token `contents: read`; release `contents: write` only.
- [ ] Gradle Wrapper/JAR/distribution pinned and validated.
- [ ] Java 17 toolchain and Gradle version sufficient for all tests.
- [ ] Dependency verification and repository source trust policy reviewed.
- [ ] Unit/integration tests included in actual task graph, not silently skipped.
- [ ] `:app:distZip` inspected and distribution smoke-tested.
- [ ] Candidate built once on exact trusted tag commit.
- [ ] Manifest holds commit SHA, release version, and ZIP SHA-256.
- [ ] Release job downloads same-run artifact and validates bytes/version.
- [ ] Privileged release job does not run Gradle or PR source.
- [ ] GitHub Actions action versions controlled; SHA-pinned in production.
- [ ] Artifact retention long enough that approvals do not expire.
- [ ] Post-release checksums/provenance available for external audit and verification.
- [ ] If using Maven: stage→promote/typed credentials and immutable GAVs defined.
- [ ] On failures, never blindly retry publishes or overwrite released artifacts.
- [ ] Incident runbooks exist for token leaks, wrong assets, cache poisoning, and unauthorized tags.

## 16. Self-Check Questions

1. Why are Gradle build scripts executable code?
2. How does a CI verification job differ in permissions from a release job?
3. Do two jobs running on the same self-hosted runner always isolate secrets?
4. How do `pull_request` and `pull_request_target` differ?
5. Why does `workflow_run` not automatically make PR artifacts trusted?
6. Does a GitHub Environment automatically enable required reviewers just by typing its name?
7. Why must permissions to create/edit `v*` tags be protected?
8. Is `contents: read` enough for a job creating a GitHub Release?
9. When is `contents: write` needed?
10. Why does the lab's release job avoid checking out and re-running Gradle?
11. What kind of error does `sha256sum --check` protect against?
12. If an attacker controls both the producer and `SHA256SUMS`, is the hash enough?
13. How do GitHub artifact digests relate to attestations?
14. Why is uploading a ZIP not equivalent to deployment?
15. Why does an additional JVM integration suite need `implementation(project())`?
16. Does `:app:check` run `integrationTest` without wiring `dependsOn`?
17. Does `:app:build` automatically run `:core:test` due to the project dependency?
18. Does the Application plugin ZIP automatically bundle JDK 17?
19. How can a Remote Build Cache become a poisoning vector?
20. Where can the Configuration Cache cause a secret leak?
21. How does `distributionSha256Sum` differ from the Wrapper JAR checksum?
22. Why do releases still need branch/tag rules even when the workflow `if` is right?
23. What risk arises when Maven Publish runs on a privileged runner?
24. When should repository-side promotion be chosen over Gradle republishing?
25. Why not blindly retry `gh release create`?
26. Does `--no-build-cache` prevent build scripts from reading the environment?
27. What is the minimum response when a Maven token leaks?
28. Why should action versions be pinned by SHA?
29. If tag `v2.3.0-rc1` fails the regex, should you disable the entire release gate?
30. What is the ultimate goal of this model? **The right artifact, passing all gates, bound to a commit/version, and released with controlled permissions without ever handing secrets to untrusted code.**

## 17. Official Documentation

- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): Wrapper, init scripts, `buildSrc`, Gradle User Home, caches, daemon, and untrusted sources.
- [Gradle — Securing Gradle Builds](https://docs.gradle.org/current/userguide/security.html): repository, dependency, and build-tool boundaries.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): HTTPS, content filters, dependency confusion.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/signature metadata.
- [Gradle — GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html): `gradle/actions/setup-gradle@v6`, Wrapper validation/caching.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): `integrationTest`, `implementation(project())`, `check`.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): JUnit/tasks/reports.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `installDist`, `distZip`.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, remote publishing, and task names.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cache correctness and remote cache.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): persisted state and secrets.
- [GitHub — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): privileged event risks.
- [GitHub — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): token permissions, workflows, untrusted data.
- [GitHub — Managing Environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments): required reviewers, protection rules, secrets.
- [GitHub — Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): triggers, conditions, permissions, `needs`.
- [GitHub — Storing and sharing workflow data](https://docs.github.com/en/actions/tutorials/store-and-share-data): artifact upload/download, digest.
- [GitHub — Artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations): signed provenance via `actions/attest`.
- [GitHub CLI — gh release create](https://cli.github.com/manual/gh_release_create): `--verify-tag` and release asset upload.
