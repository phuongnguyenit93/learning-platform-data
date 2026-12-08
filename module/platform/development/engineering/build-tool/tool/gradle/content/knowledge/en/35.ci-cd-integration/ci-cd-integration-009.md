# Granting Secrets and Release Permissions Only to Valid Branches and Events in Gradle CI/CD

## 1. Why Does a Passing Build Not Mean Release Is Permitted?

A Java library can be compiled and tested from any pull request, including PRs coming from forks. Yet credentials to write to a Maven repository, private signing keys, cloud identities, or permissions to create a GitHub Release **must not be granted to every build**. Gradle scripts and Gradle plugins are executable code: when CI runs `./gradlew check`, code inside `settings.gradle.kts`, `build.gradle.kts`, `buildSrc`, or external plugins can read environment variables, spawn processes, and make network calls.

If a pipeline puts `PUBLISH_PASSWORD` into the environment of a job running unreviewed PR code, an attacker can add build logic that exfiltrates the credential. The fact that the job only invokes `check` rather than `publish` **does not protect the credential** once the secret has been exposed to a process executing untrusted code.

The principle of this lesson:

> **Verify authorization before supplying secrets; separate secret-free build/test jobs from release jobs; protect source code, Git refs, CI environments, and repository write ACLs as independent control layers.**

This lesson belongs to the **CI/CD Integration with Gradle** group. Its focus is checking **branch, tag, event, source commit, review/approval, and identity** before allowing Maven publishing—not storing tokens in a project.

### 1.1. Desired Flow

```text
Untrusted fork PR / branch
  -> verify job: read-only checkout + Gradle check
  -> no release secrets, no signing key, no remote publication

Reviewed PR merged to protected main
  -> required status checks pass
  -> maintainer/release bot creates protected v1.2.3 tag

Release tag push
  -> verify event/ref/repository/source commit
  -> Gradle compile/test/check
  -> protected environment requires approval
  -> issue scoped publisher credentials or OIDC identity
  -> publish exact approved artifact/version
  -> verify Maven GAV, checksum, signature and provenance
```

If any step fails, the system **fails closed**: never silently fall back to another token, never push a stable release into a test repository as a "workaround", and never issue credentials for a disallowed event.

## 2. Trust Matrix by Event

| Event / Context | Can Run Gradle Tests? | Allowed to Publish Stable Artifact? |
| --- | --- | --- |
| `pull_request` from fork | Yes, but read-only token and no publishing secrets. | **No**. |
| `pull_request` from internal branch | Yes; code is still unreviewed/unmerged. | **No**. |
| Push to feature branch | Yes, per CI filter. | **No**. |
| Push to protected `main` | Yes, can build verification artifacts. | Does not auto-publish stable per example policy. |
| Unprotected tag `v1.2.3` | Can verify. | **No**, not just because the tag looks nice. |
| Protected tag, commit not on reviewed `main` | Can verify and catch the mismatch. | **No**. |
| Valid tag yet checks fail | Verification fails. | **No**. |
| Valid tag, awaiting environment reviewer | Verification complete. | **Not yet**. |
| Valid tag, valid source, checks and approval pass | Yes. | Yes, **if** the backend grants the identity write access. |
| Manual `workflow_dispatch` | Depends on user/ref; needs validation. | Not permitted by default. |
| `pull_request_target` | Extreme caution with untrusted PR code. | Never run PR code with secrets. |
| `workflow_run` receiving artifact from PR | Usable after validation. | Never treat untrusted artifacts as executable/published bytes without provenance. |

**No single attribute is sufficient.** `github.base_ref == 'main'` only says the PR **targets `main`**, not that the PR has been reviewed. `refs/tags/v1.2.3` is a tag name, not proof the tag creator is trusted. `github.event_name == 'push'` does not prove the commit passed branch protection.

## 3. Three Independent Enforcement Layers

### 3.1. Workflow/Job Filter Layer

CI verifies valid event, ref, repository identity, and release version before creating the publish job. GitHub Actions uses `on.push.tags` and `jobs.publish.if`; GitLab uses `rules:if` with `CI_PIPELINE_SOURCE`, `CI_COMMIT_TAG`, and `CI_COMMIT_REF_PROTECTED`.

### 3.2. Secrets/Environment Approval Layer

The `maven-release` environment enforces protected deployment tag rules and required reviewers. Only the publish job references this environment and receives secrets only after rules pass. In GitLab, `Protected` variables and protected environments/runners are configured accordingly. Never put `PUBLISH_PASSWORD` in workflow-level `env` or across all jobs.

### 3.3. Write-Permission Layer at the Artifact Repository

The Maven/Nexus/Artifactory/GitHub Packages/IAM server enforces permissions:
- Read-only dependency consumer.
- Snapshot writer if workflows require snapshots.
- Stable release writer allowed to write only to the release namespace.
- No redeploying/overwriting stable GAVs; no admin/delete credential privileges.

Even if YAML has a bug, the backend must reject `PUT` requests from unauthorized identities. Never treat a shell `if` as the final security boundary.

## 4. Identifying Events and Git Refs in GitHub Actions

| Variable/Context | Example | Purpose |
| --- | --- | --- |
| `github.event_name` | `push`, `pull_request`, `workflow_dispatch` | Actual event type. |
| `github.ref` | `refs/heads/main` | Full branch ref on push event. |
| `github.ref` | `refs/tags/v1.2.3` | Full tag ref on tag push. |
| `github.ref` on PR | `refs/pull/24/merge` | Normally not a protected release ref. |
| `github.ref_name` | `v1.2.3` | Short name only; can collide between branches/tags. |
| `github.repository` | `demo-org/release-gates` | Ensures the exact repository authorized to publish. |
| `github.base_ref` | `main` | PR target; does not prove source code is trusted. |
| `github.head_ref` | `feature/new-feature` | Source branch potentially controlled by PR author. |
| `github.sha` | Event-associated commit | On PRs, may be a platform-generated merge commit. |
| `secrets.MAVEN_PASSWORD` | Environment secret | Unavailable in unauthorized jobs. |
| `vars.MAVEN_RELEASE_URL` | Environment variable | URL configuration, not authorization. |

For the `push` event, GitHub workflow syntax allows:

```yaml
on:
  pull_request:
  push:
    branches:
      - main
    tags:
      - 'v*'
```

`v*` is a **glob**, not a SemVer regular expression. It can match `vtest` or `vabc`; use it only as a coarse filter. The publisher job must validate the version more strictly.

## 5. `GITHUB_TOKEN` Permissions and Least Privilege

Set a narrow default:

```yaml
permissions:
  contents: read
```

For normal checkout/build/test, `contents: read` usually suffices. Never habitually grant `contents: write`, `packages: write`, `actions: write`, or `id-token: write` to every job.

When publishing to **GitHub Packages**, only the publish job may need `packages: write`. When uploading to an internal Maven server using separate username/password credentials, `GITHUB_TOKEN` can still stay `contents: read`. When using OIDC, add `id-token: write` **only** to the job exchanging the OIDC token for short-lived credentials, and enforce an IAM trust policy binding repo/ref/environment.

GitHub normally does not pass regular repository secrets to workflows from fork PRs; admin exceptions/token permission configurations still exist. **Do not rely solely on default fork behavior**: the publisher job needs its own event/ref/environment/server-side controls.

## 6. Java 17 and Gradle Maven Publish Demo: Testable Without Secrets

This example intentionally separates a credential-free **LocalStaging repository** from a credentialed **ReleaseRepo** registered only when remote publication is explicitly enabled. It shows that developers/PRs can compile/test and validate the publication model without holding release privileges.

### 6.1. Directory Tree

```text
release-gates/
├── settings.gradle.kts
├── gradle.properties
├── build.gradle.kts
├── tools/
│   └── ReleaseGateDemo.java
├── src/
│   ├── main/java/demo/Greeting.java
│   └── test/java/demo/GreetingTest.java
└── .github/workflows/release.yml
```

Besides the listed files, you need the Gradle Wrapper `gradlew`, `gradlew.bat`, and `gradle/wrapper/` generated/committed using a Gradle version supporting Java 17. The sample uses JDK 17+ and JUnit Jupiter from Maven Central or an available cache/mirror.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "release-gates"
```

**`gradle.properties`:**

```properties
org.gradle.warning.mode=all
```

Never store passwords/tokens/private signing keys in this file in Git. `releaseVersion` is supplied from the tag by release CI, while local builds default to `0.1.0-SNAPSHOT`.

### 6.2. Complete `build.gradle.kts`

```kotlin
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `java-library`
    `maven-publish`
}

group = "org.example.training"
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

val enableRemote = providers
    .gradleProperty("enableRemotePublication")
    .map { it == "true" }
    .orElse(false)
    .get()

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            pom {
                name.set("Release Gates Example")
                description.set("A gated Gradle publication")
                url.set("https://example.org/release-gates")
            }
        }
    }

    repositories {
        maven {
            name = "LocalStaging"
            url = uri(
                layout.buildDirectory.dir("publication-staging")
            )
        }

        if (enableRemote) {
            maven {
                name = "ReleaseRepo"
                url = uri(
                    providers.gradleProperty("releaseRepoUrl").get()
                )

                credentials {
                    username = providers
                        .environmentVariable("PUBLISH_USER").orNull
                    password = providers
                        .environmentVariable("PUBLISH_PASSWORD").orNull
                }
            }
        }
    }
}
```

**Meaning of each layer:**

- `repositories { mavenCentral() }` **downloads dependencies**; `publishing.repositories` is the **upload target**.
- `LocalStaging` is a file-based Maven repo under `build/publication-staging` for local QA. It grants no remote permissions.
- `enableRemotePublication` defaults to `false`, so local `check` or `publishMavenJavaPublicationToLocalStagingRepository` **requires no secrets**.
- Only when `enableRemotePublication=true` does Gradle register `ReleaseRepo` and task `publishMavenJavaPublicationToReleaseRepoRepository`.
- `releaseRepoUrl` must point to an authorized Maven-compatible releases endpoint. `example.org` in the POM is merely illustrative metadata, not a real release service.
- Username/password come from `PUBLISH_USER`/`PUBLISH_PASSWORD` environment variables, never saved in Gradle source.
- `maven-publish` does not automatically run `check` before every targeted publish task. CI must verify checks pass before publishing.
- The `enableRemote` condition is a helpful defense-in-depth safeguard, **not** an independent policy: Gradle code can be modified. Never execute untrusted code in an environment holding secrets.

### 6.3. Java 17 Source

**`src/main/java/demo/Greeting.java`:**

```java
package demo;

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

Compile/run **independently of Gradle** with JDK 17:

```bash
mkdir -p manual-out
javac --release 17 -d manual-out src/main/java/demo/Greeting.java
java -cp manual-out demo.Greeting
```

Exact stdout:

```text
Hello, Release!
```

This is Java 17-compatible source requiring no external libraries. Use `java -cp` instead of `java -jar`: the Java Library plugin does not automatically place a `Main-Class` entry in the JAR manifest.

### 6.4. Real Test Inside the `check` Task

**`src/test/java/demo/GreetingTest.java`:**

```java
package demo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

public class GreetingTest {
    @Test
    void removesPadding() {
        assertEquals(
            "Hello, Release!",
            Greeting.message(" Release ")
        );
    }
}
```

**Build/test without publishing secrets:**

```bash
./gradlew --version
./gradlew clean check
./gradlew -PreleaseVersion=1.2.3 \
  publishMavenJavaPublicationToLocalStagingRepository
```

When running local publication, the artifact path is:

```text
build/publication-staging/
  org/example/training/release-gates/1.2.3/
    release-gates-1.2.3.jar
    release-gates-1.2.3.pom
    release-gates-1.2.3-sources.jar
    release-gates-1.2.3-javadoc.jar
    ...
```

`.module`/checksum files may appear depending on Gradle version/repository behavior. Do not infer that a local `publish` uploaded to Maven Central. `clean` may delete `build/publication-staging`.

To test the Java class from the output JAR:

```bash
java -cp build/libs/release-gates-1.2.3.jar demo.Greeting
```

Stdout:

```text
Hello, Release!
```

## 7. GitHub Actions: Broad Verify Workflow, Very Narrow Publisher

Create **`.github/workflows/release.yml`**. Concept:
1. `verify` runs on PR/push to `main`/tag, strictly read-only.
2. `publish` has `needs: verify` yet **does not rely solely on tests passing**.
3. The publisher requires `push` event, full ref `refs/tags/v...`, and exact repository match.
4. The publisher runs inside the protected `maven-release` environment requiring approval.
5. A shell step verifies the tag is a stable version and the commit belongs to `main`.
6. Secrets appear only in the step needing them after all gates pass.
7. Remote Gradle publication is enabled explicitly, using no local credentials.

### 7.1. Complete `release.yml`

```yaml
name: Verify and publish Gradle library

on:
  pull_request:
  push:
    branches: [main]
    tags:
      - 'v*'

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - uses: gradle/actions/setup-gradle@v4

      - name: Compile and test without release secrets
        run: ./gradlew --no-daemon clean check

  publish:
    needs: verify
    if: >-
      github.event_name == 'push' &&
      startsWith(github.ref, 'refs/tags/v') &&
      github.repository == 'demo-org/release-gates'

    runs-on: ubuntu-latest
    environment: maven-release

    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - uses: gradle/actions/setup-gradle@v4

      - name: Validate tag and reviewed source
        id: version
        shell: bash
        run: |
          set -euo pipefail
          tag="${GITHUB_REF#refs/tags/}"

          if [[ ! "$tag" =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]]; then
            echo "Invalid stable release tag" >&2
            exit 1
          fi

          git fetch --no-tags origin main
          git merge-base --is-ancestor HEAD FETCH_HEAD

          echo "version=${tag#v}" >> "$GITHUB_OUTPUT"

      - name: Validate repository configuration
        shell: bash
        env:
          PUBLISH_USER: ${{ secrets.MAVEN_USERNAME }}
          PUBLISH_PASSWORD: ${{ secrets.MAVEN_PASSWORD }}
          MAVEN_RELEASE_URL: ${{ vars.MAVEN_RELEASE_URL }}
        run: |
          set -euo pipefail
          test -n "$PUBLISH_USER"
          test -n "$PUBLISH_PASSWORD"
          test -n "$MAVEN_RELEASE_URL"

      - name: Publish approved Maven GAV
        env:
          PUBLISH_USER: ${{ secrets.MAVEN_USERNAME }}
          PUBLISH_PASSWORD: ${{ secrets.MAVEN_PASSWORD }}
          ORG_GRADLE_PROJECT_releaseVersion: ${{ steps.version.outputs.version }}
          ORG_GRADLE_PROJECT_enableRemotePublication: 'true'
          ORG_GRADLE_PROJECT_releaseRepoUrl: ${{ vars.MAVEN_RELEASE_URL }}
        run: |
          ./gradlew --no-daemon \
            publishMavenJavaPublicationToReleaseRepoRepository
```

**Mandatory customization before applying:** `demo-org/release-gates` is an illustrative repository. In GitHub Settings → Environments, create `maven-release`, configure **required reviewers** and **selected deployment tags**, and create environment secrets `MAVEN_USERNAME`, `MAVEN_PASSWORD` and environment variable `MAVEN_RELEASE_URL`. Never use the example for real publishing unless repository/artifact metadata and security policies are approved.

The `@v4` action versions are usable examples in compatible environments, **not guaranteed to be the latest versions**. Production supply-chain policy should pin actions by **reviewed full commit SHA**, verify action provenance, and upgrade versions through an approved process.

### 7.2. Why Does the `verify` Job Receive No Secrets?

The `verify` job performs only checkout, JDK setup, Gradle setup, and `./gradlew check`. It **does not reference the `maven-release` environment** and receives no Maven publishing secrets. PR code can execute inside that job without holding tokens able to write stable artifacts.

If private dependencies are genuinely required for tests, use a **separate read-only registry credential**, scope the namespace, and never reuse the publishing token. Never turn the verify job into a hidden publisher.

### 7.3. Why Is `publish.if` Not Enough?

`jobs.publish.if` filters event/ref/repository, **yet is not an immutable permission**. Anyone able to edit workflows in a trusted source or create unprotected tags could alter the condition. You still need GitHub branch protection/rulesets, tag protection, CODEOWNERS/reviews, environment approvals, and Maven server ACLs.

`needs: verify` ensures the verification job passed per GitHub Actions dependency semantics; however, a PR can also pass tests. Therefore the publish job must **independently** validate event/ref/source and permissions.

### 7.4. Environments Must Be Configured, Not Just Named

A job having:

```yaml
environment: maven-release
```

does not automatically create reviewer/branch/tag restrictions. GitHub can auto-create a nonexistent environment when referenced, in some cases **with no protection rules**. Therefore:
- Configure **Required reviewers** on the environment.
- Choose **Selected branches and tags**, adding a **Tag** pattern rule `v*` per policy.
- Place secrets at the environment level rather than global repository level so only the publisher can receive them.
- Protect workflow edits and branch/tag creation.
- Verify the actual repository/plan settings; some environment features depend on plan and visibility.

Never select "Protected branches only" and assume it also permits tags; branches and tags have separate deployment policy semantics.

### 7.5. Tag Filter Is a Glob; Shell Step Validates Strict Version

`tags: ['v*']` can trigger the workflow for `vtest`. The publisher runs a Bash regex check for **stable `vMAJOR.MINOR.PATCH`**, e.g., `v1.2.3`; rejecting `v1.2`, `vabc`, `v01.2.3`, or `v1.2.3-rc.1`.

`git merge-base --is-ancestor HEAD FETCH_HEAD` verifies the checked-out source commit is an ancestor of the currently fetched `main`. This is **defense-in-depth**; it does not verify a signed tag or check who created the tag. If policy allows releases only from the **tip of `main`**, require equality `HEAD == origin/main` instead of ancestry.

### 7.6. Recording Version from Tag Without Losing Provenance

Bash:
```bash
tag="${GITHUB_REF#refs/tags/}"
version="${tag#v}"
echo "version=$version" >> "$GITHUB_OUTPUT"
```

The producer `build.gradle.kts` reads `releaseVersion` via `providers.gradleProperty`. The GitHub job passes it via `ORG_GRADLE_PROJECT_releaseVersion` using Gradle's environment-to-project-property mapping. The generated POM/GAV must match the tag. Never hard-code the stable version in multiple places and skip consistency checks.

## 8. Why Not Use `pull_request_target` to Run Gradle with Secrets?

GitHub's `pull_request_target` runs the workflow in the **base repository context**. If a privileged job checks out the PR head and executes build scripts, the PR author can execute arbitrary code with tokens/credentials.

**Anti-pattern to avoid:**

```yaml
on:
  pull_request_target:

jobs:
  unsafe:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: ./gradlew check
        env:
          PUBLISH_PASSWORD: ${{ secrets.MAVEN_PASSWORD }}
```

This is an **unsafe example that must never be used**. An attacker only needs to edit `build.gradle.kts` or `settings.gradle.kts` to read the environment. Instead, use `pull_request` with `contents: read` and zero publishing secrets. If a privileged step like commenting/labeling is genuinely needed, isolate it into a workflow that **never executes untrusted PR code**.

### 8.1. `workflow_run` Carries Trust-Bridge Risks

A PR workflow can upload an artifact whose contents are controlled by the attacker. A subsequent `workflow_run` running with higher-privilege tokens that downloads and **executes/extracts it as a trusted executable** becomes a dangerous trust bridge. Verify source repo/ref/SHA, artifact integrity/format, and workflow identity, and never execute untrusted contents inside the publisher.

### 8.2. `workflow_dispatch` Is Not Permitted to Publish by Default

A manual run can select an arbitrary ref or unvalidated inputs. If enabling `workflow_dispatch` in a release workflow, enforce ref allowlists, repository checks, actor/role checks, environment approvals, tag/commit validation, and backend ACLs. The lab intentionally **omits manual releases** to avoid opening another publishing path needing guards.

### 8.3. Never Use `github.base_ref` to Grant Release Tokens

`github.base_ref == 'main'` is also true when a fork PR targets `main`. It checks the **PR target**, not whether source code was merged. Likewise, `github.ref_name == 'main'` does not distinguish branches from tags. Combine event type and full ref with reviewed-source policies.

## 9. Java 17 Standalone Policy Simulator: Testing Deny-by-Default

A small model helps test the **logic of a release gate** without real secrets. It does not replace GitHub/GitLab permissions or server ACLs.

**`tools/ReleaseGateDemo.java`:**

```java
import java.util.regex.Pattern;

public final class ReleaseGateDemo {
    private static final Pattern STABLE_TAG = Pattern.compile(
        "refs/tags/v(0|[1-9][0-9]*)\\."
            + "(0|[1-9][0-9]*)\\."
            + "(0|[1-9][0-9]*)"
    );

    private ReleaseGateDemo() {
    }

    static boolean mayPublish(
        String event,
        String repository,
        String ref,
        boolean protectedRef,
        boolean approved
    ) {
        return "push".equals(event)
            && "demo-org/release-gates".equals(repository)
            && STABLE_TAG.matcher(ref).matches()
            && protectedRef
            && approved;
    }

    public static void main(String[] args) {
        String repo = "demo-org/release-gates";

        System.out.println("FORK_PR=" + mayPublish(
            "pull_request", repo,
            "refs/pull/12/merge", false, false
        ));
        System.out.println("MAIN_PUSH=" + mayPublish(
            "push", repo, "refs/heads/main", true, true
        ));
        System.out.println("UNPROTECTED_TAG=" + mayPublish(
            "push", repo, "refs/tags/v1.2.3", false, true
        ));
        System.out.println("PENDING_APPROVAL=" + mayPublish(
            "push", repo, "refs/tags/v1.2.3", true, false
        ));
        System.out.println("TRUSTED_RELEASE=" + mayPublish(
            "push", repo, "refs/tags/v1.2.3", true, true
        ));
        System.out.println("BAD_TAG=" + mayPublish(
            "push", repo, "refs/tags/vtest", true, true
        ));
    }
}
```

Compile/run with JDK 17:

```bash
mkdir -p policy-out
javac --release 17 -d policy-out tools/ReleaseGateDemo.java
java -cp policy-out ReleaseGateDemo
```

**Exact stdout:**

```text
FORK_PR=false
MAIN_PUSH=false
UNPROTECTED_TAG=false
PENDING_APPROVAL=false
TRUSTED_RELEASE=true
BAD_TAG=false
```

This is a **decision simulation**, not real verification of whether a tag is protected or an environment was approved by a reviewer. Those booleans are arbitrary inputs; an attacker could call the function with `true`. Only GitHub/GitLab rules and server-side IAM/ACLs enforce permissions.

## 10. GitLab CI: Protected Variables, Protected Tags, and Rules

GitLab exposes useful variables:
- `CI_PIPELINE_SOURCE`: pipeline type, e.g., `push` or `merge_request_event`.
- `CI_COMMIT_TAG`: tag name in tag pipelines.
- `CI_COMMIT_REF_PROTECTED`: string `"true"` when the ref is considered protected.
- **Protected CI/CD variables**: by default passed only to protected branch/tag pipelines, with specific rules for certain merge request/merged-results cases.
- **Protected environments**: control who is permitted to execute deployments.

### 10.1. Illustrative `.gitlab-ci.yml`

```yaml
stages:
  - verify
  - publish

verify:
  stage: verify
  image: eclipse-temurin:17-jdk
  script:
    - ./gradlew --no-daemon clean check

publish_release:
  stage: publish
  image: eclipse-temurin:17-jdk
  needs:
    - verify
  environment:
    name: maven-release
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: on_success
    - when: never
  script:
    - 'test -n "$PUBLISH_USER" && test -n "$PUBLISH_PASSWORD"'
    - 'test -n "$MAVEN_RELEASE_URL"'
    - 'export ORG_GRADLE_PROJECT_releaseVersion="${CI_COMMIT_TAG#v}"'
    - 'export ORG_GRADLE_PROJECT_enableRemotePublication=true'
    - 'export ORG_GRADLE_PROJECT_releaseRepoUrl="$MAVEN_RELEASE_URL"'
    - './gradlew --no-daemon publishMavenJavaPublicationToReleaseRepoRepository'
```

Mark `PUBLISH_USER` and `PUBLISH_PASSWORD` as **Protected, Masked/Hidden** (per available features and policy), and `MAVEN_RELEASE_URL` as a managed variable. Protect `v*` tags, the `maven-release` protected environment, and runner identities; the publisher must never be allowed to run on an untrusted feature branch.

The GitLab rules regex above permits leading zeros in versions (e.g., `v01.2.3`). If strict SemVer is required, add a validation script like the GitHub demo rather than relying on the basic regex as full policy. Also check that the tagged commit belongs to reviewed `main` per governance.

### 10.2. Protected Differs from Masked

- **Protected** restricts which ref/pipeline contexts receive the variable.
- **Masked** obscures some occurrences of the secret in logs; does not protect against active exfiltration.
- **Hidden** restricts displaying the secret value in the UI.
- **Protected environment** controls deployments/approvers.
- **Runner isolation** reduces the risk of another job's process/workspace/cache seeing secrets.

GitLab docs note that merge request pipelines **can** receive protected variables when both source and target refs are protected and permissions allow. Hence never claim "no MR ever gets protected variables"; publisher `rules` must still exclude `merge_request_event` and every event other than protected tag pushes.

## 11. Gradle Groovy DSL Equivalent to `build.gradle.kts`

If the project uses Groovy DSL, keep `Greeting.java` and `GreetingTest.java`. Replace `settings.gradle.kts` with:

```groovy
rootProject.name = 'release-gates'
```

Replace **`build.gradle.kts`** with:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'org.example.training'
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

def enableRemote = providers
    .gradleProperty('enableRemotePublication')
    .map { it == 'true' }
    .orElse(false)
    .get()

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            pom {
                name = 'Release Gates Example'
                description = 'A gated Gradle publication'
                url = 'https://example.org/release-gates'
            }
        }
    }

    repositories {
        maven {
            name = 'LocalStaging'
            url = layout.buildDirectory.dir('publication-staging')
        }
        if (enableRemote) {
            maven {
                name = 'ReleaseRepo'
                url = uri(providers.gradleProperty('releaseRepoUrl').get())
                credentials {
                    username = providers
                        .environmentVariable('PUBLISH_USER').orNull
                    password = providers
                        .environmentVariable('PUBLISH_PASSWORD').orNull
                }
            }
        }
    }
}
```

Both Kotlin and Groovy versions enforce the same policy: the remote repository is registered only when `enableRemotePublication=true`, credentials are read from the environment, and local staging requires no token. **Never mix Kotlin and Groovy syntax in the same script.**

## 12. Version from Tag, Commit, and Maven GAV Must Align

A controlled release must link:

```text
Protected Git tag:       v1.2.3
Reviewed source commit:  full Git SHA
Gradle version:          1.2.3
Maven GAV:
  org.example.training:release-gates:1.2.3
Artifact SHA-256:        hash of published bytes
CI run ID:               exact verified workflow run
Environment approval:    reviewer + time + policy
```

**A Git tag name does not replace the source commit SHA**. Tags can be moved if unprotected; the same source SHA may also not produce byte-identical JARs if toolchain/dependency/plugin versions change. Therefore record **artifact hashes, Gradle Wrapper/JDK, CI provenance, and repository audit logs**.

If the tag is `v1.2.3` while the generated POM declares `0.1.0-SNAPSHOT`, the release must **fail**. If a stable GAV already exists, the repository must reject redeploying it; to fix a bug, release `v1.2.4`.

### 12.1. Source Ancestry Differs from Source Equality

`git merge-base --is-ancestor HEAD FETCH_HEAD` only requires the tagged commit to be an ancestor of `main`'s tip, allowing tagging an older merged commit. If governance requires releasing exclusively from the **tip** of `main`, check **full SHA equality** with current reviewed `main`. Either way, tag creation policies and required checks still must be enforced.

### 12.2. Stable Tags vs Prerelease Tags

The release sample accepts only `vMAJOR.MINOR.PATCH`. If the team wants `v2.0.0-rc.1`, define a dedicated policy:
- Allow SemVer-compliant prereleases.
- Separate a staging/prerelease repository if appropriate.
- Never tag as stable or advance a `latest` tag improperly.
- Apply protected tag rules and source verification equivalent to stable releases.
- Never reuse the same GAV once published.

`-SNAPSHOT` is a different Maven convention from stable releases; never let snapshot branch jobs access stable release credentials.

## 13. Pass Secrets Only to the Exact Process That Needs Them

In the example, Gradle reads:
- `providers.gradleProperty("releaseVersion")` from `ORG_GRADLE_PROJECT_releaseVersion`.
- `providers.gradleProperty("releaseRepoUrl")` from `ORG_GRADLE_PROJECT_releaseRepoUrl`.
- `providers.environmentVariable("PUBLISH_USER")` and `...("PUBLISH_PASSWORD")` inside the publisher step.

**Never pass passwords on the command line:**

```bash
# ANTI-PATTERN: risks leaking into process listings/CI logs.
./gradlew publish -PpublishPassword=real-secret-value
```

**Never commit secrets to source:**

```properties
# ANTI-PATTERN:
publishPassword=real-secret-value
```

**Never print secrets during Gradle configuration:**

```kotlin
// ANTI-PATTERN:
println(providers.environmentVariable("PUBLISH_PASSWORD").get())
```

These are **examples not to use**. Environment variables can still be read by code executing within that process; security must begin **before the job receives secrets**. CI log masking is an auxiliary layer and does not defend against malicious network requests or cached artifacts containing secrets.

### 13.1. Fail When Secrets Are Missing

The GitHub sample uses `test -n` to confirm secrets/config exist without **printing values**. If a secret is empty, upload must not proceed. Gradle itself can fail when a task requires credentials, yet checking early yields clearer errors.

Never fall back to `mavenLocal()`, anonymous uploads, or a shared admin token when credentials are invalid. That alters security policy rather than recovering from an error.

## 14. OIDC: Reduces Static Secrets, Does Not Replace Trust Conditions

When cloud/artifact providers support OIDC identity federation, a release job can obtain a **short-lived identity token** and exchange it for temporary credentials. Advantage: avoids storing long-lived static passwords.

Yet the IAM trust policy must constrain:
- Repository/organization identity.
- Workflow/job identity.
- Protected ref/tag or environment.
- Token audience, issuer, and lifetime.
- Scoped role authorized only to upload to the exact repository/path.

A GitHub job using OIDC needs `permissions: id-token: write` **only on that job**. Never grant this permission to all PR jobs by default. If the Maven backend only supports Basic/token auth, never invent a custom OIDC exchange endpoint; use static scoped credentials inside a protected environment with rotation.

### 14.1. Comparing Static Tokens and OIDC

| Property | Static Maven Token | Short-Lived OIDC |
| --- | --- | --- |
| Secrets in CI | Must store token/password. | Avoids storing long-lived cloud credentials. |
| Lifetime | Can be long; requires rotation. | Short, usually per job/session. |
| Permissions | Backend user/ACL. | IAM role/claims/ACL. |
| Risk | If leaked, usable until revoked. | Untrusted job receiving a strong role remains dangerous. |
| Suitable for | Nexus/Artifactory supporting only user/token. | Providers supporting OIDC federation. |

## 15. Gradle Signing and Maven Central Require Separate Gates

If release policy requires OpenPGP signatures, the private key/passphrase must exist only in the trusted publisher job after approval. Gradle's `signing` plugin supports in-memory keys via `useInMemoryPgpKeys`.

**Additional Kotlin DSL snippet** (merge only into a project that already defines `publishing.publications["mavenJava"]`):

```kotlin
plugins {
    `signing`
}

signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers
        .gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

Pass `ORG_GRADLE_PROJECT_signingKey` and `ORG_GRADLE_PROJECT_signingPassword` from protected secrets once the release job is approved. **Never use a real key in PR verification**. If signing is mandatory, missing keys must fail rather than silently publishing unsigned artifacts.

**Maven Central note:** as of 2025-06-30, the legacy OSSRH Maven deployment protocol is no longer supported by Central; a Central Publisher Portal-compatible publishing flow/plugin is required alongside POM metadata, namespace, license, SCM, and signatures. The demo `ReleaseRepo` is a Maven-compatible endpoint **distinct from Central**, and we do not claim a simple Maven Publish task can upload directly to Central Portal.

## 16. Risks of Caches and Artifacts Crossing Trust Boundaries

An untrusted PR can produce:
- Gradle Build Cache outputs.
- CI uploaded artifacts/test reports.
- Workspace JARs.
- Files altering build metadata.

If a trusted release job downloads an **untrusted JAR** or uses a remote Build Cache entry writable by PRs, an attacker can inject bytes not matching reviewed source into the publication. Principles:
1. Only trusted CI may push into cache namespaces used by releases; PRs stay pull-only or isolated.
2. Artifacts downloaded from another workflow must have verified source/run/digest.
3. The producer verify job records the source SHA and artifact SHA-256.
4. After approval, the publisher **promotes the exact verified bytes**, avoiding arbitrary rebuilds inside secret-holding environments where the platform permits.
5. Maven backend prevents overwriting stable GAVs.
6. Never cache private keys/tokens inside task outputs.

**A Gradle Build Cache credential is not a Maven publication credential**. Avoid sharing tokens or namespaces between the two functions.

## 17. Jenkins and Other CIs: Same Principles

A Jenkins declarative pipeline can use `when { buildingTag() }` and `withCredentials` to scope secrets. Yet `buildingTag()` only means it is a tag build—it does not verify protection/ref/source/approval.

**Illustrative stage example, not a complete `Jenkinsfile`:**

```groovy
stage('Publish approved release') {
    when {
        buildingTag()
    }
    steps {
        withCredentials([
            usernamePassword(
                credentialsId: 'release-maven',
                usernameVariable: 'PUBLISH_USER',
                passwordVariable: 'PUBLISH_PASSWORD'
            )
        ]) {
            sh './gradlew publishMavenJavaPublicationToReleaseRepoRepository'
        }
    }
}
```

A real pipeline needs branch/tag protection, strict version validation, commit identity checks, approvals, permission-scoped Jenkins agents, CI tests, and Maven ACLs. Never lift `withCredentials` to a global block, and never run untrusted PR `Jenkinsfile`/Gradle code on the same agent holding production credentials.

## 18. Why Review Both Workflows and Gradle Source?

Executable code in CI often lives outside `src/main/java`:
- `.github/workflows/*.yml`, `.gitlab-ci.yml`, `Jenkinsfile`.
- `settings.gradle(.kts)` and `build.gradle(.kts)`.
- `buildSrc`, `build-logic`, precompiled script plugins, custom tasks.
- Gradle init scripts, Wrapper distribution, external plugin coordinates.
- Shell scripts called by CI, code generation, and tests.

A PR changing only `buildSrc/src/main/java/...` can execute `System.getenv("PUBLISH_PASSWORD")`. Therefore **CODEOWNERS/review rules must cover build logic**, not only workflow YAML. For third-party plugins/actions, pin versions/commits, inspect sources, and upgrade through a controlled workflow.

## 19. Verifying Permissions: Test Negative Paths Without Real Secrets

A testing strategy includes:
- Java `ReleaseGateDemo` testing simulated event/ref inputs.
- YAML linters/policy scanners catching missing `environment` or overly broad token permissions.
- PR CI running `./gradlew check` with zero publisher secrets.
- Dry-run `LocalStaging` Maven publication validating JAR/POM/GAV without remote uploads.
- Unprotected branches/tags must either skip the publish job or be rejected by gates.
- Invalid version tags rejected by validation.
- Protected tags without approval must not release secrets.
- Missing secrets must fail before network upload.
- A read-only remote repo identity must receive `403` when attempting `PUT` on a **controlled test endpoint**.
- Existing stable GAVs must be rejected by the server against overwrites.
- Post-release, download the JAR from remote and compare SHA-256 against the manifest.

Never test "can a PR exfiltrate a production secret?" using a real secret. Use dummy credentials, test repositories, or isolated environments for authorized penetration testing.

### 19.1. Local Check First

```bash
./gradlew clean check
./gradlew -PreleaseVersion=1.2.3 \
  publishMavenJavaPublicationToLocalStagingRepository

java -cp build/libs/release-gates-1.2.3.jar demo.Greeting
```

Java output:
```text
Hello, Release!
```

This verifies Java/tests/publication within the project, **not** actual permissions of a GitHub/GitLab environment. To verify platform guards, inspect repository settings/audits and test real events with no production credentials.

## 20. Troubleshooting and Incident Table

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| PR runs the publish job | Missing event/ref in job `if` or modified workflow | Disable publisher, check rules, revoke tokens if exposed |
| Secret present in verify job | Placed in workflow-level/global env or inherited secrets | Scope down to protected publisher environment |
| `pull_request_target` runs Gradle code from fork | Privileged execution of untrusted source | Split workflow; never check out/execute PR head with credentials |
| Push to `main` accidentally publishes stable | Checked only branch without tag/version policy | Require explicit protected release tags in publisher |
| Tag `vtest` published | Treated `v*` glob as SemVer | Enforce strict version validation in job/script |
| Protected tag yet unreviewed source | Unchecked tag creator/ref protection/ancestry | Verify source SHA belongs to `main`, tighten tag rights |
| Environment job doesn't wait for approval | Environment lacks required reviewer rules | Configure real environment rules, not just the name |
| GitHub environment doesn't inject secrets | Rules failed, secrets unset, plan/visibility limits | Check job/environment settings; do not bypass |
| GitLab masked variable leaked | Masking cannot stop malicious code/network calls | Revoke secret, restrict to protected refs, review pipeline |
| GitLab `CI_COMMIT_REF_PROTECTED` is false | Tag/branch not protected | Configure protected tag/ruleset; do not bypass |
| Gradle lacks `ReleaseRepo` task | `enableRemotePublication` false or remote repo unregistered | Inspect authorized publisher job env |
| Missing `releaseRepoUrl` | Publish property not supplied | Fail closed; supply variable in right environment/role |
| Maven `401 Unauthorized` | Wrong/expired token/secret | Rotate/reissue scoped credential |
| Maven `403 Forbidden` | Backend ACL rejected request | Verify repo/path permissions; do not escalate to admin |
| Maven conflict/artifact exists | Stable GAV already exists | Compare hashes; never redeploy/overwrite |
| Signing lacks private key | Signing secrets not provided to release environment | Supply only after approval; fail gate if missing |
| `java -jar` fails to run | Library JAR lacks `Main-Class` manifest | Use `java -cp <jar> demo.Greeting` |
| Release code differs from verified SHA | Publisher checked out/rebuilt a different source | Stop promotion, compare full commit SHAs/artifact hashes |
| Gradle tests need publisher token | Separate read dependency credential and write publish credential | Refactor verify/build setup |
| `workflow_run` publishes untrusted artifact | Trust bridge lacks provenance/checksum verification | Reject unvalidated artifacts; use exact source/run |
| OIDC token granted to PR | IAM trust policy too permissive | Bind repo/ref/environment/audience/TTL and revoke role |
| Reused runner retains residual secrets | Weak isolation/workspace cleanup | Use isolated trusted runners, revoke secrets, audit |

### 20.1. Incident Procedure When Credential Exposure Is Suspected

1. Halt the affected release pipeline and block credential and tag manipulation.
2. Revoke/rotate affected tokens/private signing keys; invalidate sessions if supported by the backend.
3. Audit CI job logs, runners/workspaces, repo/proxy audit logs, and artifact upload history.
4. Verify published Maven GAVs/SHA-256s; mark/revoke affected artifacts per incident policy.
5. Inspect workflow/Gradle source diffs and who had bypass rights.
6. Split credentials by read/write/namespace and add negative regression tests.
7. Resume releases via a new protected source/tag after security checks pass.

Never record plaintext secrets in incident reports. If a release was already published under a stable GAV, never force-overwrite it with new bytes; release a new version and follow disclosure procedures.

## 21. Complete Release-Gating Checklist

### Source and Git References

- [ ] `main` enforces required reviews/status checks/branch protection?
- [ ] CODEOWNERS or review policies cover CI YAML, Gradle scripts, `buildSrc`, and plugin code?
- [ ] Release tags `v*` are protected against unauthorized creation/edits/deletion?
- [ ] Tag source commit belongs to the reviewed branch per release policy?
- [ ] Strict stable version validation beyond the `v*` glob?
- [ ] No unauthorized manual/fork/`workflow_run` publishing paths enabled?

### CI Events and Permissions

- [ ] Verify job runs PRs **without** publisher secrets?
- [ ] Publish job requires `push` event + full tag ref + repository identity?
- [ ] `needs: verify` and required status checks pass?
- [ ] `GITHUB_TOKEN` uses least privilege; non-publish jobs lack `packages: write`?
- [ ] OIDC `id-token: write` granted only to the job genuinely needing it?
- [ ] Protected environment `maven-release` has real rules and required reviewers?
- [ ] GitLab variables are protected and publisher `rules` block MR/non-tag contexts?
- [ ] Trusted runners separated from untrusted PR runners when needed?

### Secrets and Gradle

- [ ] Credentials never appear in source, workflow/global env, or CLI args?
- [ ] Only the publisher job reads `PUBLISH_USER`/`PUBLISH_PASSWORD`?
- [ ] `enableRemotePublication` defaults to `false` and the remote task registers only in authorized jobs?
- [ ] Missing credentials/release URL fail before upload?
- [ ] Gradle Wrapper/JDK/plugins/dependencies are pinned/verified?
- [ ] Java/test/quality gates pass before publishing?
- [ ] Source SHA, tag, GAV, POM version, and artifact checksum align?
- [ ] Signing keys provided only in protected release contexts if required?
- [ ] Maven backend blocks non-publishers and stable GAV overwrites?

### Post-Release

- [ ] CI records approval, run ID, source SHA, release tag, and task results?
- [ ] Remote GAV and SHA-256/signature/provenance verified?
- [ ] Secrets never appear in Build Cache/artifacts/logs?
- [ ] Credential rotation/revocation and hotfix version release procedures exist?
- [ ] Deny cases tested using dummy secrets, never production credentials?

## 22. Knowledge Self-Check

1. **Can a fork PR run Gradle `check`?** — Yes, with read-only permissions and zero publishing secrets.
2. **Is a PR targeting `main` a trusted source?** — No; `github.base_ref` is only the PR target.
3. **Does `tags: ['v*']` enforce strict SemVer?** — No, GitHub uses glob matching.
4. **Is `if: startsWith(github.ref,'refs/tags/v')` alone enough?** — No; event, repo, source, protected tag, environment approval, and backend ACL are all needed.
5. **Does naming an environment enable required reviewers automatically?** — No; admins must configure rules.
6. **Is a masked secret safe when untrusted Gradle code executes?** — No; code can read/exfiltrate the secret.
7. **Does `maven-publish` automatically run tests before upload?** — Never assume so; CI must enforce an explicit check gate.
8. **Why separate `LocalStaging`/`ReleaseRepo`?** — Local tests need no credentials; remote exists only in the release context.
9. **Does OIDC make PR jobs automatically safe?** — No; the IAM trust policy must bind source/ref/environment.
10. **Can you keep the same GAV and swap the JAR after a bug?** — No, release a new version/tag.
11. **Is `pull_request_target` running PR source with publisher secrets safe?** — No.
12. **What is the first step when an upload token leaks?** — Revoke/rotate it and halt the exposed release path.

**Conclusion:** In Gradle CI/CD, checking a branch or tag is necessary yet **not sufficient** for granting secrets or publishing rights. All untrusted build/test code must run without publishing credentials; release jobs may run only from valid events/refs/sources, after verification and approval, with writes enforced by the backend. Combine protected branches/tags, workflow job conditions, environment secrets, least-privilege tokens/OIDC, immutable Maven GAVs, and artifact provenance to protect the delivery chain from Git commit to final JAR.

### Official References

- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): push branch/tag globs, job `if`, permissions.
- [GitHub Actions — Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): fork PRs, environment secrets, handling.
- [GitHub — Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments): environment gates and deployment branch/tag rules.
- [GitHub — Managing environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments): required reviewers and selected tags.
- [GitHub — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using_pull_request_target): elevated context and untrusted code risks.
- [GitHub — OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect): federation and short-lived identities.
- [GitLab — CI/CD variables](https://docs.gitlab.com/ci/variables/): protected, masked, hidden, MR caveats.
- [GitLab — CI/CD pipelines](https://docs.gitlab.com/ci/pipelines/): protected branches and runner security.
- [Gradle — Maven Publish](https://docs.gradle.org/current/userguide/publishing_maven.html): publication tasks, repositories, and Maven Central.
- [Gradle — Supported repository protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): credentials and conditional requirements.
- [Gradle — Build environment](https://docs.gradle.org/current/userguide/build_environment.html): Gradle properties/environment variable mapping.
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): OpenPGP signing and in-memory keys.
- [Gradle — Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html): downloaded artifact integrity.