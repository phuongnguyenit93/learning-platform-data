# Trust Boundaries of Pull Requests, Plugins, and External Repositories in Gradle

## 1. A Successful Build Does Not Prove a Trusted Build

In a Java project using Gradle, `./gradlew test`, `./gradlew build`, or `./gradlew publish` can execute code from the **Gradle Wrapper**, `settings.gradle.kts`, `build.gradle.kts`, plugin implementations, `buildSrc`, included `build-logic`, Java annotation processors, custom code generators, shell scripts, test code, and external tools. An unreviewed pull request (PR) can modify many of these.

A **trust boundary** is where data or code from a less-trusted source enters a higher-privilege environment. Three boundaries must be explicitly designed:

1. **PR → CI runner:** PR authors can modify code and build scripts; the runner must not be given signing keys, publish tokens, or unnecessary cloud permissions.
2. **Plugin/Wrapper → Gradle process:** plugins and the Wrapper are executable code; version pinning, checksum verification, source review, and isolation are complementary controls.
3. **Repository → dependency graph:** metadata, JARs, transitive dependencies, or plugin artifacts coming from repositories must have source restrictions, integrity/provenance verification, and vulnerability assessment.

Goal of this lesson: know **who can modify an input**, **which code will execute**, **what privileges that code receives**, how to keep untrusted PRs in a low-privilege environment, and how to use only approved artifacts during release. No single Gradle flag replaces authorization, code review, or runner sandboxing.

## 2. Threat Model: Where Does Data Come From and Where Does It Flow?

~~~text
External contributor / unreviewed PR
               |
               v
Java sources + settings/build scripts + Wrapper + workflow + catalog
               |
               v
     Isolated, low-privilege PR CI
               |
               +--> Gradle Wrapper (runs before build logic)
               +--> settings & plugin resolution
               +--> compilation, tests, codegen
               +--> external repositories and cache
               |
               v
      Test reports / generated JARs
             (UNTRUSTED)
               |
               | Must not silently cross trust boundary
               v
Protected branch + reviews + required checks
               |
               v
Trusted release build on protected ref
               |
               v
Sign / publish / deploy with scoped credentials
~~~

| Surface | Who can influence it | What can be affected | Control |
| --- | --- | --- | --- |
| PR modifies Java source/tests | PR author | Test execution, app behavior | Ephemeral CI, no secrets |
| PR modifies `build.gradle.kts` | PR author | Arbitrary build-time execution | Code review, sandbox, minimal token |
| PR modifies `settings.gradle.kts` | PR author | Plugin & repository policy | Trusted CI constraints outside PR |
| PR modifies Wrapper JAR/script | PR author | Code running before Gradle | Official checksum validation |
| PR modifies version catalog/locks | PR author | Dependency versions | Lock/verification diff review |
| PR modifies `verification-metadata.xml` | PR author | Trust anchors/hashes | Independent artifact/hash verification |
| Third-party plugin | Compromised publisher or repo | Gradle process, host secrets | Pin, verify, allowlist sources |
| Maven package from external repo | Publisher/upstream/repo | Compile/runtime code | Content filtering, integrity, scanning |
| Internal group on public registry | Attacker | Dependency confusion | `exclusiveContent` |
| PR-built artifact | Untrusted build process | Release supply chain | Rebuild protected ref |
| Shared remote build cache | Cache write principal | Trusted task outputs | Cache trust partition, write ACL |
| Persistent runner | PR code | Credentials/files/docker/cloud metadata | Isolated runner, no privileged mounts |
| Privileged workflow trigger | Workflow context | `GITHUB_TOKEN`/OIDC | Permission minimization & ref controls |

Distinguish **integrity** (bytes match expected checksum), **provenance** (who signed/built the artifact), **vulnerability status** (whether known CVEs exist), and **authorization** (where code is allowed to run). None of these terms fully replaces another.

## 3. Files a PR Can Use to Execute Build Code

Not just `src/main/java`:

- `gradlew`/`gradlew.bat`: shell/batch scripts.
- `gradle/wrapper/gradle-wrapper.jar`: Java executable.
- `gradle/wrapper/gradle-wrapper.properties`: distribution URL/version/checksum.
- `settings.gradle(.kts)`: settings plugins, plugin management, repository resolution.
- Root/subproject `build.gradle(.kts)`: plugin application, task configuration/actions.
- `buildSrc/**`, `build-logic/**`, and composite/included builds.
- `gradle/libs.versions.toml`: plugin/dependency aliases and requested versions.
- `gradle/verification-metadata.xml`: checksum/signature trust metadata.
- `gradle.lockfile` or dependency constraint files.
- `.github/workflows/**`, shell scripts, Dockerfiles, CI action definitions.
- Tests, annotation processors, generated scripts, and executed task inputs.

If a PR "only updates a dependency version" but bumps a plugin that can read the environment, the risk happens **during the build itself**, not only when running the production app.

### 3.1. `./gradlew help` Is Not a Safe Inspection Mode

Although the `help` task does not compile sources, Gradle still runs the Wrapper, processes initialization/settings, resolves/applies plugins, and configures the build as needed. A malicious build script can act during the configuration phase. IDE import/Gradle sync can also trigger build logic. Therefore, do not run an unfamiliar checkout on a laptop holding cloud credentials thinking `help` only reads metadata.

### 3.2. Passing PR Tests Does Not Mean the PR Is Benign

Unit tests only check the assertions that were written. They do not prove a plugin did not send a network request, a script did not read secrets, or a generated JAR was not injected with code. Functional tests and supply-chain review must be separate verification layers.

## 4. Three Trust Levels for CI

| Level | Source | Appropriate Privileges |
| --- | --- | --- |
| **Untrusted PR** | Fork PR or unreviewed source/build code | Read-only repo token, ephemeral sandbox, no signing/publishing/deploy secrets |
| **Reviewed merge** | Commit that passed code review and protected branch policy | Build, test, scan, and prepare release |
| **Privileged release** | Approved protected ref/tag and deployment environment | Short-lived scoped publish/deploy credentials, signing, provenance |

There is no rule that "all PRs are identical." A fork PR with a `pull_request` trigger usually has restricted secrets, whereas a PR from a branch in the same repository or another workflow trigger may have a different permission model. Examine **the trigger, checked-out ref, token scopes, and runner environment**, not just the PR label.

**Do not auto-escalate privileges:** a green PR check or uploaded artifact is not a license to execute it inside a release job that holds secrets.

## 5. GitHub Actions: pull_request vs. pull_request_target

| Event | Context | Security consequence |
| --- | --- | --- |
| `pull_request` | Usually checks out PR merge commit by default action behavior; fork restrictions | Suitable for running tests on untrusted PRs with low privileges |
| `pull_request_target` | Workflow belongs to base branch, can have elevated privileges | Do not check out/execute PR head in a privileged job |
| `workflow_run` | Runs after another workflow | Artifacts from an upstream PR remain untrusted |
| `push` protected branch | Merged code | Can feed a trusted release workflow |
| `workflow_dispatch` | Manual invocation | Must check actor, ref, environment, and token permissions |

GitHub Docs note that fork PRs with `pull_request` generally receive a read-only token and do not receive repository secrets by default, subject to repository/org policies. However, a self-hosted runner with secrets in files/env is still dangerous; GitHub token restrictions do not automatically remove secrets on the host.

### 5.1. Least-Privilege PR Check Workflow Template

**File `.github/workflows/pr-check.yml`:**

~~~yaml
name: PR Java Gradle checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  check:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout PR code
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Use Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Prepare Gradle and validate Wrapper
        uses: gradle/actions/setup-gradle@v4
        with:
          cache-read-only: true

      - name: Run unprivileged tests
        run: ./gradlew --no-daemon test --stacktrace
~~~

**Scope:** this is an educational sample showing low privileges, not proof that an entire organization is secure. `@v4` is a version tag; production CI should pin actions to a **reviewed immutable commit SHA** and update them in a controlled manner. Do not put a fabricated SHA in documentation.

Explanation:

- `permissions: contents: read` narrows `GITHUB_TOKEN`, requiring neither package write nor `id-token: write`.
- `persist-credentials: false` reduces credential persistence in the checkout Git config.
- No publish/deploy env/secrets are provided.
- The Gradle setup action supports Wrapper validation; verify the exact version/action used.
- `cache-read-only: true` prevents the PR job from writing to the setup-gradle cache in this template.
- Hosted ephemeral runners are preferred over long-lived privileged self-hosted runners.
- `timeout-minutes` reduces resource abuse but does not replace sandboxing/egress policy.

**Residual risk:** the PR can still modify Java/build logic executed by `./gradlew test`. Sandboxing and least privilege limit the blast radius if that code behaves unexpectedly; they do not turn PR code into trusted code.

## 6. Why pull_request_target + PR Head Is an Anti-Pattern

`pull_request_target` runs in the base context and may be granted comment/label/write permissions or secrets. If this job checks out the PR head/merge commit and then runs `./gradlew build`, `npm install`, or a shell script from the PR, it crosses the trust boundary.

A dangerous flow:

~~~text
pull_request_target (base workflow, privileged token)
     |
     +--> checkout PR head (untrusted)
     |
     +--> execute ./gradlew (untrusted build logic)
     |
     +--> secrets/token exposed to code from PR
~~~

An attacker does not need to touch Java production sources; modifying settings/plugin/build scripts suffices to create the exposure.

**Recommendation:** use `pull_request` for PR compilation/tests. Use `pull_request_target` only when genuinely needed to manipulate PR metadata in the base context; do not download/execute PR code. PR title, branch name, body, and labels are still untrusted strings; do not interpolate them into shell code without safe quoting/validation.

### 6.1. Do Not Mistake "Workflow File from Base" for "Safe"

A workflow can still execute PR-controlled shell scripts, Gradle plugins, JARs, test binaries, or artifacts. The boundary lies in **what actually executes and process privileges**, not solely which branch the YAML file was read from.

## 7. workflow_run and Untrusted Artifacts

A downstream workflow can run after a PR workflow finishes. If the downstream job has elevated privileges, it **must not execute artifacts/scripts** downloaded from an untrusted PR run.

Example:

~~~text
Untrusted pull_request job:
    builds report.zip
         |
         v
Privileged workflow_run:
    downloads report.zip
    parses trusted?  <-- WRONG if contents are automatically treated as trusted
    executes script  <-- RISK
~~~

If a PR summary comment is needed, retrieve a **data-only report** and parse it safely, validate schema/run ID/size/content type, prevent path traversal on unzip, never run shell commands from the archive, and never pass PR filenames/metadata as commands.

**Release:** check out a reviewed protected commit/tag and **rebuild the artifact** in a trusted release context rather than taking a PR JAR and directly signing/releasing it.

## 8. The Gradle Wrapper Is Executable Code Before In-Build Controls

The Wrapper consists of:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

- `gradlew`/`gradlew.bat` scripts run immediately upon invocation.
- The Wrapper JAR runs before `settings.gradle.kts`.
- `distributionUrl` specifies the distribution to download if needed.
- `distributionSha256Sum` verifies the exact bytes of the downloaded distribution ZIP.

Three things to verify independently:

1. Does the **Wrapper JAR** SHA-256 belong to the official Gradle releases?
2. Do the **scripts and distribution URL** match an approved version/HTTPS mirror?
3. Is the **distribution checksum** from an independent official source and matching the exact ZIP version?

### 8.1. Checking the JAR Without Executing It

Linux:

~~~bash
sha256sum gradle/wrapper/gradle-wrapper.jar
~~~

macOS:

~~~bash
shasum -a 256 gradle/wrapper/gradle-wrapper.jar
~~~

Windows PowerShell:

~~~powershell
(Get-FileHash gradle\wrapper\gradle-wrapper.jar -Algorithm SHA256).Hash.ToLower()
~~~

Compare the hash against <https://gradle.org/release-checksums/> **independently of the PR**. Do not treat a "checksum file added by the PR itself" as a trusted source; whoever modified the JAR could have updated the hash in the PR as well.

### 8.2. distributionSha256Sum Must Be the Real Official Release SHA

In `gradle/wrapper/gradle-wrapper.properties`, set `distributionSha256Sum` to the full official **64-character hex SHA-256** of the exact distribution ZIP (note the difference between binary and all ZIPs). Do not hash a suspect artifact and treat the measured hash as the source of truth.

According to the Gradle Wrapper docs, verification occurs when the distribution needs to be **downloaded**; if a cached distribution already exists, do not assume it is re-verified on every run. Control write permissions on the cache/GRADLE_USER_HOME and use fresh runners where needed.

### 8.3. Do Not Use an Unverified Wrapper to "Self-Regenerate"

Running `./gradlew wrapper` already executes the checkout's script/JAR. Do not run it on a checkout suspected of compromise to fix the Wrapper. Use a trusted CI wrapper-validation action or an independent checksum tool first, and only then use a trusted Gradle installation to regenerate if needed.

## 9. Plugins and Build Logic: Execution from Many Sources

| Source | Execution point |
| --- | --- |
| `settings.gradle.kts`, settings plugins | Initialization/settings evaluation |
| Root/subproject `build.gradle.kts` | Build configuration and task actions |
| External Gradle plugin | When applied, when task actions run |
| `buildSrc` | Build logic compiled/loaded into the build |
| Included `build-logic`, convention plugins | Plugin build and implementation code |
| Init scripts | Global/user/CI initialization hook |
| Annotation processor | Java compilation |
| Test engine/tests | Gradle Test process |
| Custom `JavaExec`/`Exec`/code generator | External JVM/process/tool |
| Gradle Wrapper | Before project build logic |

Thus, a PR modifying a plugin version/catalog/buildSrc can run code on CI without a single change in `src/main/java`.

### 9.1. Plugin Version Pinning Is Only One Layer

A plugin declaration like the following **is example notation, not a real plugin to install**:

~~~kotlin
plugins {
    id("com.example.audit") version "2.3.0"
}
~~~

Pinning `2.3.0` makes resolution more stable than a dynamic version, but does not prove the publisher is trustworthy or that the JAR was not swapped. You need trusted plugin repositories, dependency verification, and review of the plugin's privileges.

### 9.2. Plugin Repositories Differ from Dependency Repositories

`plugins { id(...) version(...) }` typically resolves via `pluginManagement.repositories` and plugin marker artifacts. Library JARs in `dependencies { ... }` resolve via `dependencyResolutionManagement.repositories` or project repositories according to policy. **Harden both.** Do not assume having `mavenCentral()` means all plugins are already safely governed.

## 10. Reviewing PRs That Modify Plugins, Scripts, and Workflows

Focused review checklist:

1. Inspect all diffs in `gradlew`, Wrapper JAR, `settings`, build scripts, `buildSrc`, `build-logic`, version catalogs, verification metadata, lockfiles, and workflow YAML.
2. Identify plugin publisher/group/id/version and the repo serving metadata/JARs.
3. Check for `Exec`, `ProcessBuilder`, remote scripts, dynamic versions, or unexpected added Maven repositories.
4. Verify internal groups are never queried on public registries.
5. Verify changes to dependency verification keys/hashes have independent evidence.
6. Inspect CI permissions, `pull_request_target`, `workflow_run`, and checkout ref.
7. Trace how PR artifacts enter trusted workflows.
8. Check remote cache write credentials and secrets in env/Gradle User Home.
9. Run builds on an unprivileged runner, never on a laptop holding production credentials.
10. For security-sensitive changes, require CODEOWNERS or dedicated reviewers and update policies after merge.

"Dependency-only" PRs may be generated automatically by bots, but bot identity does not make external plugins or artifacts automatically trusted.

## 11. External Repositories: Which Repository May Serve Which Artifact?

A Maven repository can return JARs, POMs, Gradle Module Metadata, or transitive dependencies. A plugin repository can return plugin markers and implementation binaries. Every URL is a **trust decision**.

Two typical risks:

- **Dependency confusion:** an internal module (group/name) is published by an attacker to a public registry; Gradle resolves from the unexpected source.
- **Compromised upstream/mirror:** an artifact at the same coordinates is swapped or the publisher is compromised.

Merely placing the internal repo first in the list is sometimes insufficient to guarantee internal modules are **never** queried on public registries. Use repository content filtering or `exclusiveContent` by group.

### 11.1. HTTPS Is Necessary, Not Proof of Publisher

Reject HTTP repositories or `isAllowInsecureProtocol = true` except under a controlled security exception; prefer an HTTPS proxy/mirror. TLS reduces in-transit tampering risk but does not prove the artifact belongs to a reviewed release.

## 12. Centralizing Repository Configuration in Settings

A base Kotlin DSL settings file usable for the demo project:

**`settings.gradle.kts`:**

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "secure-gradle-lab"
~~~

- `pluginManagement.repositories` is for plugin resolution.
- `dependencyResolutionManagement.repositories` is for libraries.
- `FAIL_ON_PROJECT_REPOS` prevents projects/plugins from adding project-scoped dependency repositories against policy.
- Application/Java plugins belong to Gradle core, requiring no arbitrary plugin repo.

**Security limitation:** if an attacker controls a PR editing `settings.gradle.kts`, they can also remove `FAIL_ON_PROJECT_REPOS` or add repos. This setting is hygiene for a reviewed repo, **not an immutable defense** against PR code. CI/egress/runner restrictions must live in infrastructure outside the untrusted checkout.

## 13. exclusiveContent for Internal Groups

When an organization owns the internal group `com.acme.internal`, do not let public registries receive requests for that group.

An **illustrative** settings policy, to be used only after replacing the domain with a real approved internal repository:

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    name = "internal"
                    url = uri("https://repo.company.example/maven")
                    credentials(PasswordCredentials::class)
                }
            }

            filter {
                includeGroupAndSubgroups("com.acme.internal")
            }
        }

        mavenCentral()
    }
}
~~~

This snippet is an **alternative** for `dependencyResolutionManagement` in Section 12, not to be pasted alongside it. `repo.company.example` is an illustrative domain; without a corresponding server/credentials it will not resolve. Prefer read-only repository credentials provided via environment/secret manager or Gradle credential APIs.

**Differences:**

- `content { includeGroup(...) }` on a single repo restricts what that repo is allowed to serve.
- `exclusiveContent` also excludes other repositories from serving coordinates matching the filter.
- `includeGroupAndSubgroups` includes the root group and subgroups such as `com.acme.internal.api`.

This policy reduces dependency confusion and internal module name leakage. Plugin repositories have a similar mechanism with separate constraints; `exclusiveContent` in `pluginManagement` affects the ability to add repositories via `buildscript`, so read the docs before applying.

### 13.1. An Internal Mirror Is Not Automatically a Trust Anchor

A mirror can cache compromised artifacts if it does not verify on ingest. Restrict publish permissions, verify checksums/signatures from independent upstream sources, and audit mirror logs/ACLs. Do not disable dependency verification just because a mirror URL is internal.

## 14. Dependency Verification: Checksums and Signatures

Gradle supports `gradle/verification-metadata.xml` to verify artifacts from the dependency engine, including external libraries, metadata, and plugins.

| Control | Answers | Leaves Unresolved |
| --- | --- | --- |
| SHA-256/SHA-512 checksum | Do bytes match expected fingerprint? | Who is a trusted publisher? |
| PGP signature | Was the artifact signed by a trusted key? | Does the code have vulnerabilities or malice? |
| Dependency locking | Do resolved versions match lock state? | Were artifact bytes swapped? |
| Vulnerability scanning | Are there known CVEs? | Is there unknown malware? |
| Repository filtering | Was the module fetched from the right source? | Is that repo completely trustworthy? |
| Artifact provenance/attestation | Who, what workflow, which source built it? | Was the code adequately reviewed? |

**A checksum is not identity authentication.** Recording the checksum of an attacker-supplied artifact still verifies those malicious bytes. Signatures are also only useful when the trusted key/publisher identity has been verified.

### 14.1. Bootstrapping Verification Metadata from a Trusted Source

After reviewing source/repositories/versions, on a **trusted protected branch**:

~~~bash
./gradlew --write-verification-metadata sha256,pgp build
~~~

Gradle can generate `gradle/verification-metadata.xml` containing inferred artifact fingerprints/keys. Carefully review:

- `group:name:version` and transitive dependencies;
- plugin JARs/markers;
- SHA-256 sources/expected values;
- trusted and ignored PGP keys;
- modules not resolved by the `build` task;
- differences from the previously committed metadata file;
- repository sources and reasons for updates.

**Do not run bootstrap and auto-accept the result in a PR.** If a dependency/repo is already compromised, the bootstrap command can store the checksum of the malicious bytes. Verify independent sources for critical artifacts.

### 14.2. When Verification Fails

- Stop the build.
- Record artifact coordinates, repo source, and expected/actual fingerprints.
- Check the official release, publisher, key, and mirror/cache.
- Do not disable verification or change the checksum to the observed value just to get "green."
- Update metadata only after investigation and review.
- If a runner/token is suspected of exposure, switch to incident response and rotate credentials.

### 14.3. An Important Exception in Composite Builds

According to Gradle documentation, dependency verification of the **current build invocation** is global across root, subprojects, `buildSrc`, and included builds. When an included build has its own verification metadata file, the current build's file is used for the composite invocation rather than each included build applying its own separate allowlist.

This **differs** from `settings`/catalogs/repositories in general, which each included build defines on its own. When including `build-logic`, you must update the trusted verification metadata of the running build. This exception should not be overlooked when reviewing trust boundaries.

### 14.4. Verification Does Not Detect Every CVE

An artifact with the right fingerprint can still contain vulnerabilities or unwanted behavior. Combine it with software composition analysis (SCA), SBOMs, vulnerability advisory monitoring, code review, license policy, and an update/release process.

## 15. Dependency Locking Fixes Versions, Not Bytes

Gradle supports lock state for resolvable configurations. In a project where this should apply:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

On a trusted branch:

~~~bash
./gradlew dependencies --write-locks
~~~

Review `gradle.lockfile` files and commit deliberately. In a multi-project build, `dependencies` normally applies only to the selected project; ensure all critical configurations are resolved/locked. Dynamic selectors like `1.+` or `latest.release` reduce reproducibility; exact versions are recommended for releases.

### 15.1. Version Catalogs Are Not Lockfiles

`gradle/libs.versions.toml` declares **requested versions**, while dependency conflict resolution/platform constraints can select another version. Lockfiles record resolved versions; verification metadata records fingerprints/keys. The three serve different purposes.

## 16. Runnable Java 17 Example Requiring No External Build Plugins

The `secure-gradle-lab` demo consists of a Java CLI and one JUnit test. It uses only the built-in Application plugin, Maven Central for JUnit, and no secrets or publishing config.

### 16.1. Structure

~~~text
secure-gradle-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/demo/SafeGreeting.java
    └── test/java/demo/SafeGreetingTest.java
~~~

Use `settings.gradle.kts` **from Section 12**. The Wrapper must be an official verified Wrapper compatible with the JDK/Gradle version; do not create a fake `gradlew`.

### 16.2. build.gradle.kts

~~~kotlin
plugins {
    application
}

group = "org.example.training"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}

application {
    mainClass.set("demo.SafeGreeting")
}
~~~

Explanation: Java toolchain 17, JUnit on test classpath only, no release tasks, repo policy in settings. JUnit versions are pinned versions for the **example**, not claimed to be the latest. If strict dependency verification is enabled, valid metadata for JUnit and transitive modules is required before testing.

### 16.3. src/main/java/demo/SafeGreeting.java

~~~java
package demo;

public final class SafeGreeting {
    private SafeGreeting() {
    }

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Gradle" : args[0];
        System.out.println(greet(name));
    }
}
~~~

### 16.4. src/test/java/demo/SafeGreetingTest.java

~~~java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class SafeGreetingTest {
    @Test
    void greetsAda() {
        assertEquals("Hello, Ada!", SafeGreeting.greet("Ada"));
    }

    @Test
    void greetsDefaultName() {
        assertEquals("Hello, Gradle!", SafeGreeting.greet("Gradle"));
    }
}
~~~

### 16.5. Running Gradle

Linux/macOS:

~~~bash
./gradlew test
./gradlew run --args="Ada" --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat test
.\gradlew.bat run --args="Ada" --quiet
~~~

**Stdout from Java Main:**

~~~text
Hello, Ada!
~~~

With no args: `./gradlew run --quiet` produces:

~~~text
Hello, Gradle!
~~~

Gradle/JVM may emit separate warnings/logs. These two lines are the output of Java Main, not a full Gradle console transcript.

### 16.6. Running Java 17 Directly with javac/java

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
    -d out src/main/java/demo/SafeGreeting.java
java -cp out demo.SafeGreeting Ada
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\SafeGreeting.java
java -cp out demo.SafeGreeting Ada
~~~

**Exact stdout:**

~~~text
Hello, Ada!
~~~

The `javac/java` commands prove the Java source works standalone. They **do not** download JUnit, run Gradle plugins, check Wrapper integrity, or verify CI permissions. Do not treat this as proof that security controls passed.

## 17. Distinguishing Build-Time Code from Runtime Libraries

An `implementation("group:module:version")` dependency may only be loaded when the program runs; an annotation processor, plugin, or test engine can **execute right during the CI build**.

**Illustrative** notation example, with no guarantee of a real module:

~~~kotlin
dependencies {
    annotationProcessor("com.example.tools:codegen:1.2.3")
}
~~~

An annotation processor runs in the compiler context, so its source/publisher/version/verification must be reviewed like a plugin. A test JAR can be loaded when the Test task runs; do not assume test-only dependencies are harmless by default.

**Do not treat "compiled successfully" as proof a processor/plugin did not read env.** Process isolation, secret availability, and trusted source review are separate defenses.

## 18. PR Artifacts and Release Artifacts Belong to Two Trust Levels

A PR can build a valid JAR and upload it to CI. However:

- The PR author can modify the Java code the artifact contains.
- The PR author can modify build logic/packaging.
- The PR author can modify CI upload scripts and metadata.
- An upload action does not automatically prove source trust.
- Passing unit tests only checks logic defined by the tests.

**Sound release design:**

1. Low-privilege PR CI: compile/test/security scan.
2. Required code-owner/security reviews if build logic/Wrapper/dependencies change.
3. Merge into a protected branch.
4. Trusted release workflow checks out the verified commit.
5. Rebuild, verify dependencies/checksums, check tests and SBOM/provenance.
6. Publish/sign with short-lived scoped credentials and an approval policy.

If bit-for-bit reproducibility is required, reproducible builds and digest comparison can be added, though they do not replace authorization.

## 19. Remote Build Cache and Gradle User Home

A Remote Build Cache can serve task outputs to multiple builds. If a PR runner has write access to the same trusted cache that a release job reads from, there is a risk of **cache poisoning** or credential leakage.

Policy should be:

- PR jobs only read an approved cache or use a separate cache namespace.
- Trusted cache writes come only from protected branches/identities.
- Remote cache write credentials are absent from untrusted jobs.
- Outputs do not contain secrets or hidden runtime state.
- ACL/audit/integrity checks on the cache service.
- Cache keys/input modeling are reviewed; a cache hit is not by itself a security attestation.

`GRADLE_USER_HOME`/`~/.gradle` holds cached JARs, init scripts, repository metadata, global properties, and sometimes credentials. Do not let untrusted PRs share a persistent Gradle User Home with privileged jobs on a self-hosted runner.

**`--offline` is not a safe mode:** Gradle can still execute malicious plugins already present in the local cache. It only restricts dependency resolution network access.

## 20. Secrets: Placing Privileges in the Right Place

Common sources of secret exposure:

- CI `env` and secret variables.
- Gradle User Home `gradle.properties`.
- Registry publishing credentials.
- Signing keys or cloud auth files.
- SSH agent, Git credentials.
- Docker socket/instance metadata.
- Tokens in CLI arguments/logs.
- Build scans or generated artifacts.

Recommendations:

1. PR jobs have no publish/deploy/signing secrets.
2. Dependency resolution uses read-only credentials only if needed.
3. Release credentials are granted only in the privileged release workflow.
4. Use short-lived OIDC with cloud trust policies restricted by ref/environment where appropriate.
5. Do not commit passwords/API keys to build scripts, TOML, or source-controlled properties.
6. Do not print secrets via logger/println/`--debug` or artifact reports.
7. Do not write secrets into cacheable task outputs.
8. Keep runners ephemeral or in a sandbox/VM with minimal filesystem/network access.

### 20.1. Provider APIs Do Not Change Access Privileges

In Gradle Kotlin DSL, you can use providers:

~~~kotlin
val repositoryUser =
    providers.environmentVariable("REPO_READ_USERNAME")
val repositoryPassword =
    providers.environmentVariable("REPO_READ_PASSWORD")
~~~

This is an **illustrative snippet for creating Providers**; wire it into a valid credential configuration in real use. Do not print `repositoryPassword.get()`. Providers make lookup/configuration cleaner, but if PR code executes in a process with an env secret, it **can still read that secret**. Low CI privileges are the real safeguard.

### 20.2. OIDC Is Not Safe If Granted to Untrusted Code

If a PR job has `id-token: write` and the cloud trust policy is too broad, PR code can request a short-lived token and use cloud permissions. OIDC reduces static-credential risk when configured properly, but does not make PR code trustworthy. Restrict OIDC claims to protected branches/environments and issue tokens only in a trusted release context.

## 21. BuildService and Locks: Contention Management, Not a Security Boundary

Gradle `BuildService` with `maxParallelUsages` can limit how many tasks **within the same invocation** use a resource, such as a license server or an integration test database. That mechanism avoids excessive race/concurrency issues, but **does not stop malicious PR code from accessing the network or secrets**.

Tasks register a shared Gradle service via `usesService`; if `maxParallelUsages=1`, Gradle schedules tasks using the service within that quota. However, untrusted code does not have to use the service, and other CI jobs are outside the invocation. Thus, resource scheduling **is not** authorization/security sandboxing.

Similarly, `maxParallelForks=1` can avoid flaky tests sharing a DB, but does not ensure test code does not send malicious requests. Do not treat task ordering or worker caps as a defense against supply-chain execution.

## 22. Inspecting the Dependency Graph After Isolating the Checkout

Commands to inspect resolved artifacts:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight \
    --configuration testRuntimeClasspath \
    --dependency junit-jupiter
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat dependencyInsight --configuration testRuntimeClasspath --dependency junit-jupiter
~~~

These reports help explain resolved versions/conflicts, but **these commands themselves still execute Wrapper/settings/plugin code**. Run them only in a trusted environment or unprivileged sandbox, after validating the Wrapper. `dependencyInsight` does not check for malware/provenance; you need verification metadata/registry policy.

### 22.1. Reviewing Git Diffs of Build Files

In a Git repo, compare the PR commit against the trusted base to inspect script/workflow changes:

~~~bash
git diff --name-status main...HEAD
~~~

This command is an example when `main` is the appropriate base branch and local refs are up to date; do not apply it blindly to every repository. Do not just read filenames: inspect content diffs and the checksum of the binary Wrapper JAR. If a PR changes branch protection/workflow permissions, require a reviewer authorized to evaluate policy.

## 23. Situations Where You Must Stop and Investigate

| Signal | Safe Action |
| --- | --- |
| Wrapper JAR does not match official checksum | Do not run the Wrapper; verify source |
| Distribution SHA mismatch | Stop, check upstream official checksum/mirror |
| HTTP repository or unfamiliar URL appears | Require security review |
| Internal package resolves from public registry | Fix `exclusiveContent`, assess compromise |
| Dependency verification fails | Investigate artifact/key; do not disable verification |
| PR adds trusted PGP key/checksum without explanation | Do not auto-approve |
| PR adds new plugin from unreviewed publisher | Pin source/version, inspect plugin code and trust |
| `pull_request_target` checks out PR head and runs Gradle | Block privileged execution |
| `workflow_run` executes file from PR artifact | Block or parse data safely only |
| PR job uses privileged self-hosted runner | Move to an isolated runner |
| PR has unnecessary `packages: write`, `id-token: write` | Narrow permissions |
| PR has remote cache release write credentials | Separate cache/credential scopes |
| Build logic reads a secret and sends a request | Investigate incident and rotate tokens |
| Build Scan/log contains a token | Revoke/rotate secret and fix logging policy |
| Artifact released from unreviewed PR output | Stop release, rebuild from protected ref |

Do not assume malice by the author; many mistakes come from misconfiguration due to lack of awareness. Nevertheless, stop trust-boundary crossings **before** verification.

## 24. Incident Response When Supply-Chain Compromise Is Suspected

Once a suspicious Wrapper/plugin/dependency has been executed:

1. Halt releases/deploys and pipelines using the related artifacts.
2. Isolate the runner/CI host, preserve logs and evidence per policy, and avoid continuing to run suspected code.
3. Revoke or rotate secrets and registry/cloud tokens that may have been accessed.
4. Identify the commit/PR, plugin coordinates, Wrapper version, repository URLs, and artifact hashes.
5. Inspect Gradle User Home, remote cache writes, published artifacts, and downstream consumers.
6. Distinguish a changed artifact, trusted key issue, compromised publisher, and security misconfiguration.
7. Rebuild on a trusted fresh runner with verified sources/dependencies.
8. Compare digests/SBOM/provenance and decide whether to yank/re-release if necessary.
9. Notify security owners/affected users per incident policy.
10. Add regression controls at the CI/runner/repository scope afterward.

Do not wipe all cache/host logs before preserving the evidence needed for investigation.

## 25. Anti-Patterns to Avoid

**A — "The PR only runs tests so it is safe."** Test/build scripts are still executable code.

**B — "A plugin is just a configuration line."** Plugins execute inside the Gradle process.

**C — "A checksum written by the PR is trusted."** An attacker can swap the artifact and checksum at the same time.

**D — "HTTPS is enough to prove an artifact."** It only protects transport; it does not verify publisher/release identity.

**E — "Pinning a version locks the bytes."** Version and artifact content are two different layers.

**F — "Lockfiles replace dependency verification."** Locks record resolved versions, not SHAs/signatures.

**G — "The checksum matches so no CVE scan is needed."** A legitimate artifact can still have vulnerabilities.

**H — "Putting the internal repo before public is enough."** Use `exclusiveContent` for internal groups.

**I — "`FAIL_ON_PROJECT_REPOS` protects even if a PR edits settings."** A PR can edit that policy file itself.

**J — "`pull_request_target` runs the base workflow so executing the PR head is safe."** That is a privilege-boundary violation.

**K — "The `workflow_run` artifact passed so it can be signed/published."** The artifact is still untrusted input.

**L — "A self-hosted runner has no GitHub secrets so it has no secrets."** Files/env/cloud metadata can still hold privileges.

**M — "A build cache key proves an artifact is trusted."** You need cache ACLs, integrity, and trust partitioning.

**N — "`--offline` blocks malicious code."** Cached binaries can still run.

**O — "`gradle help` is a read-only forensic command."** Wrapper/settings/plugins can still execute.

**P — "With OIDC, any PR code can run."** OIDC tokens still grant privileges when the cloud trust policy is misconfigured.

**Q — "Turn off verification to get CI green faster."** Removes an integrity control instead of investigating.

**R — "Once a commit is merged, any new dependency is surely safe."** Merge/review is an authority boundary that must be paired with repository controls/scanning.

## 26. Exercises with Answers

**Q1.** Why is `./gradlew help` unsafe on an untrusted checkout that has secrets?  
**Answer:** Wrapper/settings/plugins can execute before any task action.

**Q2.** Against which source should the Wrapper JAR checksum be compared?  
**Answer:** Official Gradle release checksums independent of the PR.

**Q3.** Does `distributionSha256Sum` check the Wrapper JAR?  
**Answer:** No, it checks the downloaded distribution ZIP.

**Q4.** If a distribution is already cached, can you assume it is re-verified on every invocation?  
**Answer:** No; cache/runner integrity must be managed.

**Q5.** Do fork PRs with `pull_request` usually receive secrets?  
**Answer:** Repository secrets are generally withheld per GitHub policy; still check permissions/runner environment.

**Q6.** Should `pull_request_target` build a PR head in a privileged job?  
**Answer:** No; that risks crossing a trust boundary.

**Q7.** Is a PR artifact from `workflow_run` automatically trusted?  
**Answer:** No; treat it as untrusted data.

**Q8.** Does `permissions: contents: read` remove cloud credentials from a self-hosted runner?  
**Answer:** No; the runner must be isolated.

**Q9.** What does the `SafeGreeting` Java demo print with `Ada`?  
**Answer:** `Hello, Ada!`.

**Q10.** Does running plain `javac/java` verify Gradle plugins?  
**Answer:** No; it only tests Java source.

**Q11.** An internal group is published by an attacker on a public repo: which control?  
**Answer:** `exclusiveContent` restricts the source of internal coordinates.

**Q12.** How does `includeGroupAndSubgroups` differ from `includeGroup`?  
**Answer:** It also includes the subgroup hierarchy.

**Q13.** Is `FAIL_ON_PROJECT_REPOS` enough when a PR edits `settings` itself?  
**Answer:** No; trusted infra policies outside the checkout are needed.

**Q14.** Can a fixed plugin version be malware?  
**Answer:** Yes; publisher review and artifact verification are required.

**Q15.** Can an artifact with a valid SHA-256 still have a CVE?  
**Answer:** Yes; scanning is needed.

**Q16.** Does a lockfile verify a JAR's SHA?  
**Answer:** No; locks hold versions.

**Q17.** Why not auto-accept verification metadata freshly bootstrapped from a PR?  
**Answer:** It could record the checksum of a compromised artifact.

**Q18.** Is `buildSrc` executed during a build?  
**Answer:** Yes, Gradle compiles/loads build logic before tests.

**Q19.** Does an annotation processor pose a code-execution risk in CI?  
**Answer:** Yes, in the compiler context.

**Q20.** Does the root current build's verification metadata apply to included builds?  
**Answer:** Yes, under Gradle composite verification rules.

**Q21.** Does a version catalog alias guarantee the resolved version matches the alias value?  
**Answer:** No; resolution may pick a different version.

**Q22.** Should a publish token be placed in a PR workflow just to test a `publish` dry-run task?  
**Answer:** No; separate release authorization.

**Q23.** Should a Remote Build Cache PR job have write access to the release cache?  
**Answer:** No; separate trust scopes/ACLs.

**Q24.** Does `--offline` stop cached plugins from running?  
**Answer:** No.

**Q25.** Does `BuildService.maxParallelUsages` sandbox a PR from cloud credentials?  
**Answer:** No; it limits concurrency, not permissions.

**Q26.** Can OIDC `id-token: write` be risky with PR code?  
**Answer:** Yes, if the trust policy grants cloud privileges.

**Q27.** Are PR title/body trusted in a privileged metadata workflow?  
**Answer:** No; data must be escaped/parsed properly.

**Q28.** Which artifact should a release workflow use?  
**Answer:** Rebuild from a protected reviewed commit/tag on a trusted runner.

**Q29.** A plugin repository differs from Maven Central; where is it configured?  
**Answer:** `pluginManagement.repositories` in settings.

**Q30.** Does a passing JUnit build prove no secrets were leaked?  
**Answer:** No; tests do not replace security controls.

**Q31.** Is a runner holding a shared Docker socket automatically isolated just because it runs in a container?  
**Answer:** No; the Docker socket can grant host-level privileges.

**Q32.** On a verification mismatch, should you change the checksum to the actual hash so the build turns green?  
**Answer:** No; verify independent sources and review.

## 27. Checklist for Protecting Builds and Releases

- [ ] Are PR code and build logic treated as untrusted before review?
- [ ] Does the PR workflow use appropriate events/permissions and a read-only token?
- [ ] Are cloud/publish/sign secrets omitted from PR jobs?
- [ ] Are runners ephemeral or sandboxed without persistent credentials?
- [ ] Are Wrapper scripts/JAR verified against official checksums before running?
- [ ] Is the distribution URL HTTPS, version-pinned, with an official `distributionSha256Sum`?
- [ ] Are plugin/version/catalog/buildSrc/build-logic diffs reviewed?
- [ ] Are plugin sources/publishers/repositories and transitive graphs verified?
- [ ] Are both plugin management and dependency repository policies governed?
- [ ] Do internal groups have `exclusiveContent`/equivalent?
- [ ] Is `FAIL_ON_PROJECT_REPOS` in trusted settings, and not treated as immutable against PRs?
- [ ] Are insecure HTTP repos avoided rather than used to fix resolution errors?
- [ ] Is dependency verification metadata committed and reviewed?
- [ ] Do verification mismatches trigger investigation rather than disabling the control?
- [ ] Are lockfiles used for the resolved graph, not confused with hash verification?
- [ ] Are SCA/vulnerability scans and SBOMs used where appropriate?
- [ ] Does `pull_request_target` avoid checking out/executing PR heads?
- [ ] Does `workflow_run` avoid executing PR artifacts?
- [ ] Are PR artifacts prevented from being signed/released directly?
- [ ] Are actions in production workflows pinned to reviewed immutable SHAs?
- [ ] Do releases rebuild from a protected branch/tag with approval?
- [ ] Are OIDC/environment secrets limited to trusted release contexts?
- [ ] Are PR jobs prevented from writing to privileged remote Build Caches?
- [ ] Are Gradle User Home and runner filesystems prevented from sharing secrets?
- [ ] Are external artifact outputs and downloaded archives handled as untrusted data?
- [ ] Is PR metadata/shell interpolation properly parsed/quoted/validated?
- [ ] Do security-sensitive changes require CODEOWNERS/dedicated reviewers?
- [ ] Are incident response, token rotation, and cache invalidation policies ready?
- [ ] Are functional tests and supply-chain controls verified independently?

## 28. Official Documentation

- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): Wrapper JAR/distribution verification and security practices.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): untrusted checkouts, Wrapper risk, IDE sync, and build logic.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): checksums, official JAR checks, distribution downloads.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/PGP, metadata bootstrapping, included builds, and errors.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html): integrity/provenance vs. vulnerability.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): HTTPS, content filtering, `exclusiveContent`, and dependency confusion.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): resolved version lockfiles and updates.
- [Gradle — Centralizing Repositories](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` and repository mode.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): requested dependency/plugin aliases.
- [Gradle — Plugin Management](https://docs.gradle.org/current/userguide/plugins_intermediate.html): plugin DSL and plugin resolution.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): included builds and build boundaries.
- [GitHub — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): untrusted workflows, permissions, and supply-chain risks.
- [GitHub — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): privileged PR events and untrusted checkouts.
- [GitHub — Compromised runners](https://docs.github.com/en/actions/concepts/security/compromised-runners): fork restrictions, runner secrets, and compromise.
- [GitHub — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): permissions, events, environment.
- [Gradle — Official Release Checksums](https://gradle.org/release-checksums/): independent trusted SHA values for Wrapper and Gradle distributions.

**Conclusion:** The Gradle Wrapper, build scripts, and plugins **can execute code** before Java tests start. Therefore, unreviewed PR code must run on a **low-privilege runner**, release credentials must not enter that context, and PR artifacts do not automatically become trusted releases. For external repositories, use HTTPS/trusted sources, `exclusiveContent` for internal groups, pinned/locked versions, dependency verification, and vulnerability scanning to govern both artifact sources and contents. With GitHub Actions, separate read-only `pull_request` workflows from release workflows, and never execute a PR head in `pull_request_target` or PR artifacts in a privileged `workflow_run`. **Trust boundaries must be enforced via CI permissions, runner isolation, repository policy, and independent review; a single `BUILD SUCCESSFUL` line is not enough.**
