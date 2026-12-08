# Rollback Planning and Managing Lockfile and Verification Metadata Changes in Gradle

## 1. Why Must a Gradle Upgrade Have a Rollback Plan?

A dependency-upgrade pull request (PR) typically alters several things at once: declared versions in `build.gradle` or a version catalog, resolved transitive modules in `gradle.lockfile`, checksums/signatures in `gradle/verification-metadata.xml`, and sometimes the Gradle Wrapper, plugin versions, and Java toolchains. Reverting only one file can leave the build broken or, worse, silently accept an untrusted artifact.

**Rollback** means returning the system to a **known, verified, deployable state**—not deleting the failing file or switching verification to `lenient`/`off` just to make Gradle finish. **Change management** keeps the dependency graph, artifact trust baseline, build logic, CI, and deployment aligned with one cohesive upgrade or downgrade decision.

This lesson belongs to **Build Tool Gradle → Upgrades and Migration**. After this lesson, you will be able to:

1. Distinguish the roles of `gradle.lockfile` and `gradle/verification-metadata.xml` in reproducibility and integrity.
2. Design a “known-good” baseline encompassing source commit, Gradle Wrapper, JDK/plugin matrix, dependencies, lockfiles, verification metadata/keyrings, CI results, and release artifacts.
3. Update lockfiles using `--write-locks` or `--update-locks` without accidentally rewriting unrelated parts of the graph.
4. Add/check verification entries via `--write-verification-metadata sha256`, `sha256,pgp`, and `--dry-run` previews with mandatory review.
5. Distinguish failures caused by **version graph mismatch**, **missing verification entry**, **incorrect SHA/signing key**, and **Gradle/plugin/JDK incompatibility**.
6. Execute a rollback runbook via `git revert` on a new branch, reviewing all affected files and validating with `--dependency-verification strict`, tests, and release checks.
7. Recognize when you **must not roll back to an old version** (compromised/CVE-affected version, changed security policy) and choose a safe **forward fix**.
8. Distinguish rolling back **source/build definitions**, rolling back **CI runtime**, and rolling back **deployed artifacts**.
9. Run a hands-on Java 17+ lab using Gradle Groovy DSL, Commons Lang, and JUnit Jupiter, upgrading from `3.16.0` to `3.17.0` and simulating a clean rollback.
10. Produce checklists and evidence so reviewers and CI can verify the rollback restored a consistent state.

**Security boundary:** Lockfiles pin **resolved versions**, verification metadata checks **artifact bytes/metadata/signatures**, and Wrapper checksums check the **Gradle distribution**. None of these replace code review, vulnerability scanning, repository policies, credential hygiene, or release governance.

## 2. Two Core Files: Different Jobs, Synchronized Changes

| Component | What It Stores | What It Helps With | What It Does Not Cover |
| --- | --- | --- | --- |
| `gradle.lockfile` | Resolved `group:name:version` and configurations containing that module. | Prevents the resolved version graph from drifting beyond the reviewed state. | Does not store SHA-256s; does not verify artifact bytes. |
| `gradle/verification-metadata.xml` | Expected checksums, trusted PGP keys, signatures/exceptions, and verification policy for dependencies/artifacts/metadata. | Detects artifact/POM bytes deviating from the approved baseline; verifies signatures per trust configuration. | Does not pin dynamic versions; does not prove the baseline came from a clean source. |
| `build.gradle`/`libs.versions.toml` | Declared dependencies, aliases, constraints, platforms, and plugin requests. | Expresses build **intent**. | Does not record full transitive graphs or hash JARs. |
| `gradle-wrapper.properties`/Wrapper JAR | Distribution URL/version, `distributionSha256Sum`, and launcher. | Pins and verifies the Gradle tool itself. | Does not replace dependency verification; ZIP checksum does not verify the Wrapper JAR. |
| Signing keyring (if used) | Exported public PGP keys, e.g., `gradle/verification-keyring.gpg`. | Reduces keyserver reliance and supports signature verification. | Does not independently validate fingerprints or trust policies. |

**Dependency change example:** an app declares `commons-lang3:3.16.0`, the lockfile records 3.16.0, and verification metadata holds the JAR/POM SHAs for 3.16.0. If a developer changes only the declaration to `3.17.0`:

- Existing lock state may still force 3.16.0 or fail resolution due to strict lock constraints.
- If the resolver picks 3.17.0 without matching verification entries, **strict verification** will fail.
- Blindly replacing the XML checksum with bytes downloaded from an untrusted source lets CI PASS with a malicious artifact.
- Disabling verification or locking to ship 3.17.0 removes security controls precisely when they matter most.

Reviewers need **one coherent change set**, not an isolated file edit.

### 2.1. The “Three-State” Model

```text
SOURCE STATE (Git)
  build.gradle / version catalogs / settings / plugin versions
  per-project gradle.lockfile
  gradle/verification-metadata.xml and public PGP keyring
  Gradle Wrapper files / Gradle properties / CI configuration
                       |
                       v
RESOLUTION + BUILD STATE
  Selected versions per configuration
  External artifact bytes/signatures
  Gradle/JDK/compiler/plugin runtime
  Tests, build reports, published JARs
                       |
                       v
DEPLOYED STATE
  Release artifact identifier/digest
  Environment, config, feature flags, compatible DB schema
  Runtime monitoring, user impact
```

Reverting Git **does not automatically roll back** deployed artifacts, database migrations, or rotated secrets/keys. Separate these three states in your runbook so operators never equate “CI passes on the old commit” with “production has rolled back.”

## 3. Known-Good Baseline: What Information Must Be Locked Down?

Before editing dependencies or the Gradle Wrapper, record a **baseline manifest**. Never invent versions or checksums: collect them via commands once the Wrapper and repositories are verified.

| Category | Must Record | Why |
| --- | --- | --- |
| Source control | Git commit SHA, protected branch/tag, PR/release ID. | Return to **the exact state** instead of vaguely guessing “yesterday's build.” |
| Gradle Wrapper | `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, properties, and pinned ZIP SHA. | Different Gradle versions/scripts alter resolution and execution. |
| JVM & toolchains | Daemon JVM, Java toolchain target, JDK vendor/version, CI runner. | Reverted build files can still fail if runners/JDKs changed. |
| Plugins/build logic | Plugin IDs/versions, `pluginManagement`, included builds, `buildSrc`, init scripts. | Plugin incompatibilities may sit outside dependency lockfiles. |
| Declared deps | Build scripts, version catalogs, BOMs, constraints, and repositories. | Explains why version selection changed. |
| Resolved graph | Each project's `gradle.lockfile`, buildscript lockfiles if present. | Baseline versions, direct and transitive. |
| Artifact trust | `gradle/verification-metadata.xml` and PGP keyrings/policies if used. | Baseline checksums/trusted keys. |
| CI evidence | `test`, `check`, integration/functional tests, strict verification, target JDK/OS. | Proves the baseline was actually **tested**. |
| Release artifact | Build artifact digest, registry/tag, publish job, deployment revision. | Deployment rollback does not depend on non-byte-identical rebuilds. |
| Security review | Publisher/repo provenance, vulnerability/license decisions, change approval. | “Known-good” must be **authorized**, not merely compilable. |

### 3.1. Commonly Involved Files and Folders

```text
repo/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradle.lockfile
├── gradle/
│   ├── libs.versions.toml
│   ├── verification-metadata.xml
│   ├── verification-keyring.gpg           (if used)
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
├── app/
│   ├── build.gradle
│   └── gradle.lockfile
├── build-logic/                             (if included build)
└── .github/workflows/                       (if using GitHub Actions)
```

This is an **example layout**; not every Gradle project contains all of these files. Do not fabricate a dummy keyring if using checksums only. In composite/multi-project builds, verification metadata resides in the **current/main build**, whereas lockfiles are per **project/configuration**; do not assume a single global lockfile.

### 3.2. Capturing Snapshots via Git and Evidence

Linux/macOS:

```bash
git status --short
git rev-parse HEAD
git log -1 --format='%h %s'
./gradlew --version
./gradlew projects --console=plain
./gradlew help --warning-mode=all --console=plain
```

Windows PowerShell:

```powershell
git status --short
git rev-parse HEAD
git log -1 --format='%h %s'
.\gradlew.bat --version
.\gradlew.bat projects --console=plain
.\gradlew.bat help --warning-mode=all --console=plain
```

**Run Gradle commands only after verifying the checkout and Wrapper**: `help` and `projects` still execute build configuration code. `git status` shows untracked or dirty changes; record whether the worktree is clean before interpreting results.

A “successful build” on a developer laptop **does not replace** the CI matrix or release acceptance. Save actual commands, requested tasks, Gradle/JDK versions, dependency graphs, and test reports. Never label a baseline `PASS` without actually running its tests.

## 4. Dependency Locking: Mechanism and Rollback Scope

### 4.1. Enabling Locking at the Right Scope

In a project's `build.gradle` (Groovy DSL):

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

This marks the project's **resolvable configurations** for locking. `implementation` is a declaration bucket, whereas `compileClasspath`, `runtimeClasspath`, and `testRuntimeClasspath` are the typical resolvable configurations created by the Java plugin.

In multi-project builds:

- `app/gradle.lockfile` and `lib/gradle.lockfile` can differ.
- Enable locking in every relevant subproject (e.g., via a convention plugin); root configuration **does not automatically cover subprojects**.
- `./gradlew dependencies --write-locks` at root resolves **the root project's** configurations, not `:app:dependencies` or included-build tasks automatically.
- Legacy `buildscript.classpath` may require separate `resolutionStrategy.activateDependencyLocking()`, generating `buildscript-gradle.lockfile`.
- `plugins { id '...' version '...' }` relies on plugin management/version declarations; project lockfiles do not govern plugin version policy.

### 4.2. `--write-locks` Is a Broad Operation

```bash
./gradlew dependencies --write-locks --console=plain
```

Per Gradle docs, this command **writes lock state for every configuration resolved during the invocation**, overwriting existing entries. It suits initial bootstrapping or broad approved dependency upgrades, yet is **risky** when a PR intends to touch just one module.

In a 20-module build, a single root `dependencies` invocation will not lock every module. Likewise, configurations resolved **only during task execution** are missed by standard reporting commands. List projects, tasks, and configurations to ensure complete coverage.

### 4.3. `--update-locks` Is Targeted

```bash
./gradlew dependencies \
  --update-locks org.apache.commons:commons-lang3 \
  --console=plain
```

Gradle preserves existing lock state for everything else while updating only the specified modules. Multiple modules can be comma-separated per docs:

```bash
./gradlew dependencies \
  --update-locks org.apache.commons:commons-lang3,org.slf4j:slf4j-api \
  --console=plain
```

**Never promise a one-line diff.** Bumping one module can pull in transitive constraints, variants, BOM alignments, and conflict resolutions across multiple graph edges. Inspect **added lines, removed lines, and affected configurations**.

### 4.4. `STRICT` Mode and Lock Semantics

Once the baseline is completely bootstrapped, you can enforce:

```groovy
dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
```

This is an **alternative replacement** for the earlier block—do not paste both side by side. Besides enforcing locked versions, `STRICT` **fails if any locked configuration lacks lock state**. Do not enable `STRICT` assuming every configuration has already been bootstrapped.

Per Gradle docs, a locked version acts as a strict constraint: a lower declared version may be **upgraded to the locked version**, while a higher declared version **causes resolution to fail**. Thus “reverting `build.gradle` to the old version” while forgetting the lockfile does not guarantee the resolver selects the old version.

### 4.5. Version Catalogs, BOMs, and `SNAPSHOT`s Do Not Replace Locking

- `libs.versions.toml` centralizes **requested versions/aliases**; lockfiles capture **actually selected versions**.
- BOMs/`platform` impose version constraints without persisting all resolved versions.
- Version ranges or `1.+` can resolve differently over time; locking freezes approved versions.
- `SNAPSHOT`/changing modules can republish **the same coordinates** with new bytes; lockfiles cannot enforce byte-for-byte identity. Gradle docs advise against changing modules whenever immutability/reproducibility is required.
- Dependency substitutions, project dependencies, and locally generated artifacts sit outside lockfiles' guarantees for external immutable modules.

## 5. Dependency Verification: Managing Trust Metadata Across Changes

### 5.1. What Does `verification-metadata.xml` Protect?

When `gradle/verification-metadata.xml` exists in the root build, Gradle enables dependency verification per its configuration. It can check:

- JAR/ZIP artifacts from Gradle dependency management.
- POM/Ivy descriptors / Gradle Module Metadata.
- Settings/project plugin artifacts (plugin markers/implementation metadata when resolved by Gradle).
- Artifacts resolved via advanced dependency management APIs.

**Limitations:** Gradle does not verify changing dependencies like `SNAPSHOT`s or locally produced artifacts under the same model. Leaving an empty XML file when external dependencies exist is not “stricter security”: strict verification fails for missing hashes.

Dependency verification defaults to **strict** when enabled. `lenient` or `off` modes can help debug locally, never as a release policy.

### 5.2. Bootstrapping Is Not Publisher Authentication

```bash
./gradlew help \
  --write-verification-metadata sha256 \
  --console=plain
```

Gradle resolves detectable artifacts and generates/updates `gradle/verification-metadata.xml`. Per docs, generated checksums include:

`origin="Generated by Gradle"`

This means the hash was **computed from the downloaded artifact**, not verified against a trusted publisher. If a repository was compromised during bootstrapping, the XML records the malicious file's hash.

Review requires:

1. Identifying the new `group`/`name`/`version` and `.jar`/`.pom`/`.module` artifacts.
2. Checking repository provenance/allowlists and expected publishers.
3. Cross-checking publisher checksums/signing keys via an independent channel where available.
4. When using PGP, verifying key fingerprints and trust relationships—never trusting a key solely because a keyserver hosts it.
5. Auditing `ignored-keys`, `trusted-keys`, and `trusted-artifacts` exceptions; never widen wildcards to silence errors.
6. Documenting rationale/approver in the PR or policy file.
7. Changing to `origin="Verified"` only after genuine review if policy uses it. **Editing the `origin` string is purely an annotation and performs no cryptographic check.**

### 5.3. Updating Metadata Incrementally

```bash
./gradlew help \
  --write-verification-metadata sha256 \
  --console=plain
```

Per Gradle docs, bootstrapping is **incremental**: it adds missing metadata while keeping existing entries, and **does not automatically detect and prune obsolete artifact versions**.

Implications for management/rollback:

- After upgrading from `3.16.0` to `3.17.0`, the XML may contain entries for **both**.
- Keeping old entries aids immediate rollback, yet grows the trust surface and file size without a retention policy.
- Pruning old entries requires review: other configurations/builds or the rollback window may still rely on them.
- Never “auto-regenerate everything from scratch,” wiping manually curated checksums/PGP trust policies and destroying reviewed trust anchors.
- Once the rollout/rollback window closes, prune unused entries in a dedicated PR checked against the organization's full dependency graph.

### 5.4. SHA-256 and PGP Signatures

If your team requires PGP:

```bash
./gradlew help \
  --write-verification-metadata sha256,pgp \
  --console=plain
```

Gradle may auto-populate trusted/ignored PGP keys during bootstrapping; **always review them**. A mathematically valid PGP signature proves only consistency with that key, not that the intended publisher owns it. To ensure integrity even for weakly signed or unsigned artifacts, require strong SHA-256/SHA-512 digests and review trust.

Export the public keyring (if policy uses one) via:

```bash
./gradlew --export-keys
```

This is a management helper; a public keyring stores keys **without validating fingerprints itself**. If committing `.gpg` or `.keys`, standardize on one format and review key diffs alongside XML changes.

### 5.5. Previewing XML Changes with Dry-Run

Gradle supports:

```bash
./gradlew help \
  --write-verification-metadata sha256 \
  --dry-run --console=plain
```

Per documentation, this writes `gradle/verification-metadata.dryrun.xml` for **preview** instead of modifying `verification-metadata.xml` directly. Here “dry-run” does not mean “skip initialization/configuration or write nothing to disk”; it produces the preview file.

Limitation: `--dry-run` skips task actions, so dependency resolutions triggered **only during task execution** may be missed. After reviewing and bootstrapping for real, run full tasks to surface any remaining verification failures.

### 5.6. Treat XML Diffs as Security-Sensitive

| XML Diff | What to Inspect |
| --- | --- |
| Added SHA for a new artifact version | Publisher, artifact coordinates, JAR/POM origin, and expected digest. |
| Changed SHA for **the same coordinate/version** | Republish, corruption, or tampering? For immutable releases, treat as a **security incident**, not a routine update. |
| Added `trusted-key` or changed fingerprint | Signer identity/provenance, group/module scope, and key rotation evidence. |
| Added `ignored-key` | Why skip signature checks? Are strong fallback checksums enforced? |
| Added broad `trusted-artifacts` rule | Could it accidentally exempt an entire artifact group? Enforce strict scoping. |
| Changed `verify-metadata` from `true` to `false` | Drops POM/module metadata protection; demands high security approval. |
| Changed `verify-signatures` from `true` to `false` | Weakens trust policy; never bundle casually into a routine update. |
| Deleted old artifact entry | Still needed by another config, included build, consumer, or rollback window? |
| Added repository/plugin artifact | Is the source allowlisted? Plugin code runs inside Gradle with broader impact than app JARs. |

**Never resolve a checksum mismatch by overwriting the expected SHA with the actual SHA right away.** That can validate a poisoned artifact and defeat verification.

## 6. Scope in Multi-Project and Composite Builds

### 6.1. Lockfiles Are Typically Per-Project

Example:

```text
workspace/
├── settings.gradle
├── gradle.lockfile
├── app/gradle.lockfile
├── api/gradle.lockfile
└── build-logic/
    ├── settings.gradle
    ├── build.gradle
    └── gradle.lockfile
```

- The root lockfile does not represent `app` or `api` when each project holds its own configurations.
- Included build `build-logic` forms its own build boundary and can maintain its own lockfiles.
- Legacy `buildscript` classpath locking can produce `buildscript-gradle.lockfile`.
- Upgrading JUnit, Kotlin/AGP, or a build plugin can modify more than one lockfile; PRs must enumerate all affected scopes.
- If release CI runs only `:app:build`, add verification coverage for remaining modules if rollback is expected to cover the whole monorepo.

### 6.2. Verification Metadata Belongs to the Current Build

Per Gradle docs, dependency verification configuration in the root/current build governs subprojects and `buildSrc`. With `includeBuild`, the **outer/current build's verification metadata** applies during the composite invocation, while the included build's own XML is ignored in that context. When an included build runs standalone, it uses its own root metadata.

Therefore, when a PR adds an included build:

- Read new build scripts and plugin repositories before executing.
- Verify external artifacts resolved by the included build have trusted entries in the **outer build**.
- Check the included build's own lockfiles per its build logic.
- Never commit only `build-logic/gradle/verification-metadata.xml` assuming it protects the outer composite build.

## 7. Standard Change Workflow: Baseline → Upgrade → Review → Rollout

### 7.1. Phase 0 — Lock Down a Safe Baseline

- Record baseline Git SHA / approved release tag and **actual artifact digest** running in production.
- Confirm tests, CI, and Gradle Wrapper/JDK/plugin compatibility at baseline.
- Verify lockfiles and verification XML match the commit cleanly.
- Audit vulnerability status: **known-good must never mean known-vulnerable**.
- Define who approves rollbacks, old-version support windows, artifact retention, and monitoring signals.
- Check whether rollback impacts database/event schemas, feature flags, or release configs.
- Never build a baseline by disabling verification just to achieve a green build.

### 7.2. Phase 1 — Constrained Change in a Branch/PR

Recommended order:

1. Update version declaration / approved catalog / platform constraint.
2. Resolve and **selectively** update affected lock states.
3. Preview and bootstrap checksums/signatures for new artifacts.
4. Review diffs, provenance, key fingerprints, and exceptions.
5. Run relevant tasks to catch execution-time dependency resolution.
6. Run strict verification and locking; execute build/test + targeted CI tasks.
7. Commit the complete cohesive change set without unrelated edits.
8. Route PR to source/build/security reviewers whenever supply-chain files change.

### 7.3. Phase 2 — Gated Rollout

- Run CI on a clean checkout with locked versions using trusted repositories/Gradle caches.
- Validate Wrapper ZIP/JAR/signed releases if the Wrapper changed.
- Enforce strict dependency verification; never allow `off`/`lenient`.
- Reconcile declared vs resolved versions via `dependencyInsight` and expected lockfiles.
- Run `test`, `check`, integration/functional tests, and plugin tests if present.
- Check security advisories, licenses/compliance, provenance, and artifact signatures.
- Publish immutable build artifacts to the registry with digests/attestations.
- Roll out to canary/staging and monitor error rates, startup, latency, security flags, and deployment health.

### 7.4. Phase 3 — Explicit Rollback Criteria

Classify triggers:

| Trigger | First Action | Should You Roll Back Immediately? |
| --- | --- | --- |
| Verification checksum mismatch on same immutable coordinate | **Halt** release, quarantine artifact, check origin/checksum, alert security. | Only to a **verified safe** baseline; never bypass. |
| New dependency version causes test/runtime regressions | Halt rollout, collect logs and diffs. | Can revert the full change set to the previously tested version. |
| Plugin/Gradle/JDK incompatibility | Compare Wrapper/toolchain/plugin versions. | Can revert Wrapper/plugins/build logic together; verify release compatibility. |
| Lock mismatch due to incomplete update | Inspect scopes/configurations, constraints/BOMs. | Fix inside PR before merge; no runtime rollback needed if undeployed. |
| New release has critical CVE/compromise | Suspend deployment, run security triage. | Do not revert to baseline if baseline is also vulnerable/compromised. |
| Production data schema changed non-backward-compatibly | Freeze rollout, assess data migration. | **Must not** blindly revert the binary; execute a data plan first. |
| Verification metadata unexpectedly auto-edited in CI | Stop pipeline and inspect job/source. | Never trust auto-edited XML; restore reviewed baseline. |
| Remote repository outage | Check offline artifact availability / mirror provenance. | Never delete verification/locks to work around an outage. |

A trigger never justifies running `git reset --hard` on a shared branch. Evaluate impact and data state first.

## 8. Runnable Lab: Java 17+ with Gradle Groovy DSL

### 8.1. Experiment Goal

Build a small app using **Commons Lang 3.16.0** as the baseline and JUnit Jupiter BOM **5.11.4** for testing. We will:

- Generate `gradle.lockfile` and `verification-metadata.xml` from trusted repositories.
- Record a baseline Git commit.
- Upgrade Commons Lang to **3.17.0**, update lockfile/verification metadata, test, and commit.
- On a **new simulation branch**, use `git revert` to create a rollback commit for the **entire update** without rewriting history.
- Compare versions, metadata, JUnit results, and stdout before and after.

These two Commons Lang versions serve **strictly as a technical experiment**, with no claim that they are the latest or production-safe at all times. On real projects, run security/vulnerability checks before picking any version.

### 8.2. Prerequisites

- JDK 17+ and a Gradle Wrapper compatible with your JDK (e.g., pinned/verified Gradle 9.9.0).
- Git (with user name/email configured to commit) and Internet/trusted Maven Central for initial bootstrap.
- A **dedicated demo workspace**—never run experimental `git revert` commands on a real project's production branch.
- Reviewer/owner sign-off for checksums and publisher provenance outside demos.

Structure:

```text
gradle-rollback-lab/
├── .gitignore
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── verification-metadata.xml         (generated during bootstrap)
├── gradle.lockfile                         (generated during bootstrap)
└── src/
    ├── main/java/example/ReleaseApp.java
    └── test/java/example/ReleaseAppTest.java
```

**Generate the Wrapper from a trusted Gradle installation** using `gradle wrapper`/`gradle init` first; writing `build.gradle` alone does not create Wrapper files. When inspecting an unfamiliar repo, verify `gradle-wrapper.jar`/scripts and distribution SHA before executing.

### 8.3. `.gitignore`

```gitignore
.gradle/
build/
**/build/
```

Do not ignore `gradle.lockfile`, `gradle/verification-metadata.xml`, or the Wrapper JAR. Those files must be committed and tracked in history.

### 8.4. `settings.gradle`

```groovy
rootProject.name = 'gradle-rollback-lab'
```

### 8.5. Complete Baseline `build.gradle`

```groovy
plugins {
    id 'application'
}

group = 'example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.16.0'

    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application {
    mainClass = 'example.ReleaseApp'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

dependencyLocking {
    lockAllConfigurations()
}
```

Explanation:

1. `application` is a Gradle core plugin providing `run`, `compileJava`, `test`, and `build`.
2. `commons-lang3:3.16.0` is an **external Java library** requiring locking and verification.
3. JUnit BOM `5.11.4` constrains JUnit modules without **replacing lockfiles**.
4. `junit-platform-launcher` enables Gradle to execute tests on JUnit Platform.
5. `java.toolchain=17` selects a JDK 17 compiler/launcher when detected or validly provisioned.
6. `options.release=17` targets Java 17 APIs/bytecode without downloading JDKs itself.
7. `lockAllConfigurations()` enables locking for resolvable configurations in this **single project**.
8. The baseline does not fabricate SHAs: Gradle populates the XML from real artifacts for team review.

### 8.6. `src/main/java/example/ReleaseApp.java`

```java
package example;

import org.apache.commons.lang3.StringUtils;

public final class ReleaseApp {
    private ReleaseApp() {
    }

    public static String message(String recipient) {
        String normalized = StringUtils.trimToEmpty(recipient);
        if (normalized.isEmpty()) {
            normalized = "visitor";
        }
        return "Release: " + StringUtils.capitalize(normalized);
    }

    public static void main(String[] args) {
        String recipient = args.length == 0 ? "gradle" : args[0];
        System.out.println(message(recipient));
    }
}
```

`StringUtils.trimToEmpty` normalizes null/whitespace to empty and `StringUtils.capitalize` capitalizes the first letter.

### 8.7. `src/test/java/example/ReleaseAppTest.java`

```java
package example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReleaseAppTest {
    @Test
    void defaultRecipient() {
        assertEquals("Release: Gradle", ReleaseApp.message("gradle"));
    }

    @Test
    void customRecipient() {
        assertEquals("Release: Team", ReleaseApp.message("team"));
    }

    @Test
    void emptyRecipient() {
        assertEquals("Release: Visitor", ReleaseApp.message("  "));
    }
}
```

These are **3 JUnit Jupiter tests**. None depend on clocks, randomness, or the network. The Java app still needs the Maven dependency at compile time; passing tests do not prove artifact publisher trustworthiness—that is the job of verification review.

### 8.8. Bootstrapping Known-Good Lockfiles

Once the Wrapper is verified, run on Linux/macOS:

```bash
./gradlew dependencies --write-locks --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat dependencies --write-locks --console=plain
```

Gradle generates `gradle.lockfile` for resolved lockable configurations. Read the real file rather than copying an abridged example; JUnit test/runtime resolves multiple transitive modules.

**Important:** on real projects where some configurations resolve only during task execution, `dependencies` may not cover every configuration. This single-project lab is straightforward; production builds must enumerate additional tasks/configurations.

### 8.9. Bootstrapping Verification Metadata and Reviewing

```bash
./gradlew help --write-verification-metadata sha256 \
  --console=plain
```

On Windows:

```powershell
.\gradlew.bat help --write-verification-metadata sha256 --console=plain
```

Then inspect:

```bash
git status --short
git diff -- build.gradle
```

If the XML/lockfile is **new and untracked**, `git diff` will not display its contents; open the files directly or use `git add -N` / deliberate staging after review. Cross-check group/name/version, SHAs, and repositories/publishers; Gradle builds the baseline from current bytes and **cannot itself prove a publisher is safe**.

### 8.10. Running Baseline Build Under Strict Verification

```bash
./gradlew clean check \
  --dependency-verification strict \
  --console=plain
./gradlew -q run --args="team" \
  --dependency-verification strict
```

Windows:

```powershell
.\gradlew.bat clean check --dependency-verification strict --console=plain
.\gradlew.bat -q run --args="team" --dependency-verification strict
```

**Java main stdout alone**:

```text
Release: Team
```

Running without arguments:

```bash
./gradlew -q run --dependency-verification strict
```

**Java main stdout alone**:

```text
Release: Gradle
```

Gradle may also print diagnostics or task messages. All 3 tests should pass if dependencies and environment are valid; mark CI `PASS` only after **actually executing them**.

### 8.11. Creating the Baseline Git Commit

After reviewing files, inside the **dedicated demo repo**:

```bash
git add .gitignore settings.gradle build.gradle \
  src/main/java/example/ReleaseApp.java \
  src/test/java/example/ReleaseAppTest.java \
  gradlew gradlew.bat \
  gradle/wrapper/gradle-wrapper.jar \
  gradle/wrapper/gradle-wrapper.properties \
  gradle.lockfile gradle/verification-metadata.xml

git diff --cached --stat
git diff --cached -- build.gradle gradle.lockfile \
  gradle/verification-metadata.xml
git commit -m "baseline: trusted Java build with dependency locks"
git rev-parse HEAD
```

In PowerShell 5.1, run `git add` on **one line** or use PowerShell backtick continuation rather than Bash backslashes (the snippet above is **Bash**).

If committing fails due to missing Git identity or hooks, resolve the root error properly rather than bypassing security reviews. **Never run `git add -A` carelessly in repositories holding unrelated edits.**

### 8.12. Controlled Commons Lang Upgrade

On a **new upgrade branch**, edit one line in `build.gradle`:

- Baseline: `implementation 'org.apache.commons:commons-lang3:3.16.0'`.
- Upgrade: `implementation 'org.apache.commons:commons-lang3:3.17.0'`.

After editing:

```bash
./gradlew dependencies \
  --update-locks org.apache.commons:commons-lang3 \
  --console=plain

./gradlew help \
  --write-verification-metadata sha256 \
  --console=plain
```

Inspect diffs:

```bash
git diff -- build.gradle gradle.lockfile \
  gradle/verification-metadata.xml
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
./gradlew clean check \
  --dependency-verification strict --console=plain
```

**Key takeaway:** the lockfile version should reflect the approved new graph, and the XML should contain the matching verification entries. The XML **may retain 3.16.0** due to incremental bootstrapping. Do not strip old entries if the rollback window or another configuration still needs them, yet do not let the file grow unchecked without review.

If also upgrading JUnit/platform plugins, audit every affected configuration and file. Once reviewed, commit the upgrade as **one cohesive change set** in the demo; never commit checksums/generated metadata prior to approval.

### 8.13. Simulating Rollback with `git revert`

Assuming you committed the upgrade **as one new commit** and are currently on that final upgrade commit, create a **demo-only** branch without touching `main`:

Linux/macOS:

```bash
# Run only inside the isolated lab repository,
# when HEAD is exactly the upgrade commit and worktree is clean.
baseline_commit=$(git rev-parse HEAD~1)
git switch -c demo-rollback
git revert --no-edit HEAD

# A simple one-commit upgrade should now restore baseline file content.
git diff --exit-code "$baseline_commit" HEAD -- \
  build.gradle gradle.lockfile gradle/verification-metadata.xml
```

Windows PowerShell:

```powershell
# Run only inside the isolated lab repository,
# when HEAD is the upgrade commit and worktree is clean.
$baselineCommit = (git rev-parse HEAD~1).Trim()
git switch -c demo-rollback
git revert --no-edit HEAD
git diff --exit-code $baselineCommit HEAD -- build.gradle gradle.lockfile gradle/verification-metadata.xml
```

Explanation:

- `git revert` **creates an inverse commit** instead of rewriting history or force-pushing shared branches.
- `git diff --exit-code` produces no diff and exits **0** when the listed files match baseline; nonzero if differences remain.
- This handles a **single-commit upgrade**. Multi-commit or interleaved upgrades require identifying the exact commit set/dependencies, reverting in the right order, resolving conflicts, and reviewing.
- If Wrapper, plugins, catalogs, or CI scripts also changed in the upgrade, **inspect and revert them too**—not just the three lab files.
- If a PR mixed unrelated source changes, do not blindly revert everything when other changes must stay.
- `git revert` does not roll back published artifacts, production DBs, or external releases.

After reverting, re-verify:

```bash
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
./gradlew clean check --dependency-verification strict --console=plain
./gradlew -q run --args="team" --dependency-verification strict
```

Java main stdout alone remains:

```text
Release: Team
```

**Note:** identical stdout does not prove dependency versions rolled back. Check `dependencyInsight`, lockfiles, verification XML, Git diff/commit, and CI. That is precisely why change management never relies solely on whether the app still runs.

## 9. Production Rollback Runbook

### 9.1. Decision Tree

```text
Observed failure / release incident
           |
           v
Security integrity incident? (checksum mismatch / suspicious publisher)
        /          \
       Yes          No
       |             |
Stop release,        Is issue caused by the new dependency/plugin/runtime?
preserve evidence     /                  \
quarantine input    Yes                  No
review provenance    |                    |
and safe versions   Check rollback       Investigate unrelated
       |            compatibility       root cause, do not revert blindly
       |               |
       +-------+-------+
               |
               v
Is old baseline actually safe and deploy-compatible?
           /                  \
         Yes                   No
          |                     |
Revert coherent Git          Select a forward fix:
change set and/or            patched artifact/version,
redeploy trusted prior       isolated hotfix, feature flag,
artifact with approvals      migration/recovery plan
          |                     |
          +-----------+---------+
                      |
                      v
Strict verification + locking + tests + deployment checks
                      |
                      v
Monitor, document, close incident only after validation
```

**There is no “disable verification for speed” branch.** In suspected compromise incidents, establish a trusted root of trust and use verified artifacts—never merely pick a lower version number.

### 9.2. Pre-Rollback Procedure

1. **Freeze changes:** pause related merge/deploy jobs if failure could spread.
2. Identify the **currently deployed release digest**, Git commit, Gradle Wrapper/JDK, plugin versions, and lockfiles/XML used to build that artifact.
3. Inventory the **upgrade changeset**, including direct/transitive versions, hash/key edits, new repositories, scripts, toolchains, and CI configs.
4. Assess **security:** does the old version carry a CVE? Was it yanked, compromised, or unsigned?
5. Assess **runtime/deployment compatibility:** DB schemas, API contracts, messages, feature flags, external configuration.
6. Confirm the **rollback owner**, approvals, canary/monitoring thresholds, artifact location, and contingency.
7. Retain logs, CI evidence, and artifact hashes in restricted storage; never paste secrets into public tickets.

### 9.3. Choosing the Rollback Type

| Type | When to Use | Required Actions |
| --- | --- | --- |
| **Pre-merge PR correction** | Upgrade not yet merged/deployed. | Revert/fix changes on PR branch; review dependency graph and trust XML. |
| **Git revert of upgrade commit** | Upgrade merged; safe known-good baseline exists. | Open revert PR/commit on a new branch; synchronously revert declarations, locks, XML, Wrapper/plugins/CI if part of the change set. |
| **Deploy previous artifact** | Production regression; trusted pre-built artifact exists. | Redeploy **exact digest** from registry/release storage rather than assuming a fresh rebuild from the old commit is byte-identical. |
| **Forward fix** | Old version has a CVE/compromise or schema cannot roll back. | Pick patched version/hotfix/feature flag; update locks/verification metadata under review. |
| **Environment/JDK rollback** | New runner/daemon/toolchain caused incompatibility. | Restore runner image/JDK/toolchain alongside source; validate Gradle/plugin compatibility. |
| **Repository/mirror restore** | Maven proxy served abnormal bytes/metadata. | Quarantine compromised source; switch to approved mirror or wait for remediation; never update expected hashes blindly. |

### 9.4. Reverting a Group of Files

**When reverting a dependency declaration**, also revert:

- `build.gradle(.kts)` and/or `gradle/libs.versions.toml` and dependency constraints/BOMs.
- `gradle.lockfile` in every affected project.
- `gradle/verification-metadata.xml` and PGP keyrings/policies altered by the upgrade.
- Plugin versions/resolution settings if plugins also upgraded.
- Gradle Wrapper files and `distributionSha256Sum` if the Gradle upgrade is within rollback scope.
- Build logic, CI toolchain settings, and test configs changed in the same change set.

If leaving **one file** un-reverted is justified, the PR must document evidence that remaining files still yield a consistent resolved graph and trust policy. **You do not always have to delete every old/new verification entry on rollback** if other scopes legitimately use them; however, keeping a broader trust allowlist requires security review and a cleanup plan.

### 9.5. Never Use `reset --hard` / Force Push on Protected Branches

**Avoid** `git reset --hard` and `git push --force` to “restore `main`”: they can destroy uncommitted work, rewrite shared history, and impair auditing.

Prefer a **revert commit** passing review, CI, and approvals like any other PR. For merge commits, `git revert -m` has specific semantics (choosing the mainline parent); never apply templates blindly without inspecting commit history and graphs.

## 10. Automated Verification Gates in CI

### 10.1. Separating Generator Jobs from Verifier Jobs

A release pipeline should separate:

- **Update/generator job** (purposeful branches with reviewers only): may run `--write-locks`, `--update-locks`, `--write-verification-metadata`, opening a diff for human review.
- **Enforcer/verification CI job** (runs on PRs/releases): checks against checked-in lockfiles and XML **in read-only verification mode**, never auto-updating checksums/versions and declaring success.

Why? If CI automatically records new SHAs from downloaded artifacts, a poisoned artifact gets blessed as an approved hash within the same job. That is the **trust-on-first-use problem**, not harmless automation.

### 10.2. Sample CI Commands (After Wrapper Validation)

Linux/macOS:

```bash
./gradlew --version
./gradlew help --warning-mode=all --console=plain
./gradlew clean check \
  --dependency-verification strict --console=plain

# Detect unintended modifications to previously committed control files.
git diff --exit-code -- \
  gradle.lockfile gradle/verification-metadata.xml \
  gradle/wrapper/gradle-wrapper.properties
```

That `git diff --exit-code` check applies to **a clean checkout of the tested commit**; it catches **tracked working-tree modifications caused by tasks**, rather than diffing the PR against the base branch. For multi-project repos, include all relevant lockfiles; for untracked generated files, use `git status` or dedicated policy checks.

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat help --warning-mode=all --console=plain
.\gradlew.bat clean check --dependency-verification strict --console=plain
git diff --exit-code -- gradle.lockfile gradle/verification-metadata.xml gradle/wrapper/gradle-wrapper.properties
```

**These commands do not automatically exercise integration, publishing, or Android release tasks**; add project-specific tasks as needed. Where dependency resolution triggers only during task execution, running `help` or `dependencies` alone misses artifacts that need verification.

### 10.3. PR Policy Rules

| Rule | Meaning |
| --- | --- |
| Mandatory diff review of lockfiles/XML | Every transitive shift and trusted hash/key has a reviewer. |
| Allow only approved repositories | Never silently switch to unvetted domains/mirrors. |
| Never relax strict verification | Reject `off`, `lenient`, or trust-all wildcards in routine upgrade PRs. |
| Protect PGP keys/public keyrings | Key rotation requires owner/fingerprint/provenance proof. |
| Commit Wrapper files synchronously | Gradle upgrades require reviewing scripts, JAR, distribution URL/SHA. |
| Evidence-backed versions | Lock graph matches declared catalogs/BOMs and release notes. |
| Clean CI and test coverage | Never skip `check` or target release tests just to merge. |
| Retain rollback artifacts | Keep known-good digests across the support window. |
| Release approval | Rollback approvers are independent from whoever merely generated XML when policy dictates. |
| Post-rollback postmortem | Document root cause, timeline, preventative checks, and cleanup. |

### 10.4. `STRICT` Lock Mode and Release Baselines

In production builds with fully initialized lock state, `LockMode.STRICT` catches **new configurations missing lockfiles**. When adding a new task/configuration, `STRICT` can fail even though the old dependency graph did not change: that calls for an approved supplemental bootstrap, **not disabling locking in CI**.

## 11. Diagnostics: Which Layer Failed?

### 11.1. Lock Mismatch

**Symptom:** Gradle resolution fails because locked version differs from declared version, a locked module is missing, or a new module is unlocked.

**Investigation:**

```bash
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
```

Check declared version, version catalog, BOM/platform, transitive constraints, dependency substitutions, lockfile scope, and expected selected version. For intentional upgrades, update **only the intended modules** and review; if unexpected versions appear, never overwrite lockfiles blindly.

### 11.2. Missing Verification Entry

**Symptom:** XML lacks a hash/signature for a new dependency or plugin.

**Investigation:** identify `group:name:version`, `.jar`/`.pom`/`.module` file, repository origin, and version/lock graph. Bootstrap on a controlled change branch, compare publisher hashes/signatures, review the diff, and commit.

**Never** switch release jobs to `off`. If an artifact resolves only when a test task runs, `help` alone is insufficient to validate verification coverage.

### 11.3. Incorrect Checksum Despite Unchanged Version

**Symptom:** expected digest differs from actual bytes for the same coordinate.

Check:

1. Was an immutable artifact republished? Was the repository compromised?
2. Did a proxy mirror serve different bytes than the release origin?
3. Is there a corrupted cached artifact or differing POM metadata variant?
4. Was the expected hash in XML altered recently?
5. Do keyring/signature checks disagree?
6. Is there a security advisory/incident affecting the publisher or repo?

**Stop and investigate first.** If compromise is suspected, treat as a supply-chain incident and never copy the actual hash into XML. **Roll back** only to a baseline whose artifact bytes are verified safe, never relying on version numbers alone.

### 11.4. Signature/Key Rotation

Publishers rotating signing keys can trigger trusted-key fingerprint mismatches in XML. Verify the fingerprint via an independent publisher channel, scope the key to the group/module where appropriate, review imported public keys/keyrings, and fall back to SHA-256. Never add indefinite `ignored-key` entries or broad `trusted-artifacts` wildcards.

### 11.5. Gradle Wrapper/Plugin/JDK Changes

A PR bumping both Gradle Wrapper and dependencies can fail due to:

- Gradle/JDK compatibility matrix mismatches.
- Plugins calling removed Gradle APIs, internal APIs, or mismatched embedded Kotlin/Groovy versions.
- Out-of-sync Wrapper scripts/JAR or ZIP checksum mismatch.
- Changed buildscript classpath / `includeBuild` dependency graphs.
- CI `gradle.properties`/Daemon JVM criteria/JDK toolchains drifting from baseline.

Never edit verification XML to “fix” a `NoSuchMethodError` from a plugin. Classify the root cause layer before rolling back.

## 12. Typical Rollback Scenarios

### 12.1. Scenario A: Library Upgrade Causes Test Regression

**State:** PR upgrades `3.16.0 → 3.17.0`; lockfile and XML are valid, yet an integration test fails.

**Handling:** if `3.16.0` remains security-approved, revert the cohesive change set including version declaration, lockfile, and related XML edits. Re-run strict verification + tests on a clean runner. If already deployed to production, redeploy the known-good release artifact by digest and monitor. You do not necessarily have to scrub `3.17.0` metadata if other modules still consume it, yet every retained trust entry must be controlled.

### 12.2. Scenario B: Immutable Artifact Checksum Suddenly Changes

**State:** `commons-lang3:3.16.0` remains locked, yet actual SHA mismatches.

**Handling:** freeze releases, quarantine the artifact, verify publisher/checksums/PGP via independent sources, inspect repository/proxy logs, and check cache provenance. **Never** edit the XML hash or disable verification. A previously verified local cached artifact may serve as evidence or a temporary trusted input per policy, yet never treat arbitrary caches as automatic trust anchors. Roll back or forward-fix only using verified safe artifacts/versions.

### 12.3. Scenario C: JUnit BOM Bump Causes Transitive Churn

**State:** edited only the BOM requested version, yet `gradle.lockfile` changed across many JUnit modules and platform artifacts.

**Handling:** such diffs are normal; review resolved versions across configurations and vendor release notes. If unapproved, revert the BOM declaration **alongside** its lock/verification metadata updates—never just delete one line from the lockfile.

### 12.4. Scenario D: Incompatible Plugin/Wrapper Major Upgrade

**State:** bumped Gradle Wrapper and plugin versions; build fails during project configuration.

**Handling:** inspect logs with `--warning-mode=all` on baseline and upgrade, check plugin compatibility matrices and Daemon JVM. If rollback is right, revert Wrapper JAR/scripts/properties/distribution SHA, plugin requests/settings/catalogs, build logic, and any lock/verification metadata tied to changed versions; re-validate the Wrapper before running. Never pin one release's Gradle ZIP SHA to a different release URL.

### 12.5. Scenario E: Private Repository Outage

**State:** builds fail reaching an internal Maven mirror while locks and XML are unchanged.

**Handling:** this is not necessarily a dependency-upgrade regression. Use `--offline` if all artifacts/metadata are cached and policy allows, or switch to an approved mirror with equivalent provenance. **Never overwrite expected checksums with bytes from an arbitrary mirror** or turn off strict verification.

### 12.6. Scenario F: Old Version Carries a Severe CVE

**State:** new version causes a functional regression, yet the old baseline is hit by a critical advisory.

**Handling:** automatic rollback to a vulnerable release is **not the default answer**. Assess exploitability and mitigations, ship a newly patched version, apply a temporary feature flag or roll back the feature (not the dependency), or issue an approved hotfix. Security + release owners must decide with documented risk assessments and audit trails.

### 12.7. Scenario G: XML Manually Edited Too Broadly

**State:** a PR adds a `trusted-artifacts` regex covering an entire organization or disables `verify-metadata`.

**Handling:** fail the review/security gate, narrow the exception scope or remove it; if already merged, push a security fix/revert commit for the trust policy while **preserving valid approved hashes/keys** needed for production. Re-run strict verification and inspect diffs.

### 12.8. Scenario H: Deployed Release Artifact Diverges from Source Rollback

**State:** Git reverted the upgrade and old CI builds pass, yet production containers still run the new image.

**Handling:** release/deploy pipelines must select the exact previous approved artifact digest or build/release, verify runtime configs/DB/schemas, and monitor health. Reverting Git and matching `gradle.lockfile` does not swap running Docker images or JARs by itself.

## 13. Long-Term Lifecycle Management of Verification Metadata

### 13.1. When to Retain Old Entries

Reasons to keep hashes/signatures of older versions include:

- A subproject, test, or configuration still uses that version.
- A rollback support window is active and the old artifact remains authorized.
- An included build runs standalone or inside a composite with a differing graph.
- A historical release pipeline requiring reproducibility/audits has its own retention policy.

Still, do not let XML turn into an unbounded “allowlist of every artifact ever seen.” If an old version was compromised, even though a hash identifies specific bytes, security policy may forbid **continuing to use that artifact** regardless of checksum match.

### 13.2. Cleanup After the Rollback Window

1. Inventory actual resolved graphs across **all supported builds/variants**, not just `help`.
2. Identify stale entries past rollback/maintenance support.
3. Identify signing keys still needed by active versions; avoid deleting keys serving still-trusted artifacts.
4. Review removals in a dedicated PR, never buried inside a feature PR.
5. Run strict verification across the CI matrix to catch missing metadata/keys.
6. Retain historical release tags/commits and artifact digests per retention policy.
7. Never “clean XML” by deleting the file and blindly re-bootstrapping from the live repository.

### 13.3. Limitations of Dry-Run Verification Files

`verification-metadata.dryrun.xml` previews expected metadata yet misses execution-time resolutions. Never use it as the **sole source** to prune all old entries: a plugin or codegen task running on another CI branch may still rely on an artifact absent from the preview.

### 13.4. Documenting Change Rationale

Every PR touching trust policy should document:

- Reason for change (security patch, bug fix, plugin migration).
- Allowed repositories / publisher provenance.
- Direct/transitive module diff.
- New SHA/PGP entries, rotated signing keys, and explanations.
- Affected configurations/projects/included builds.
- Rollback deadline / prior artifact digest.
- CI tests and reviewer/security approvals.
- Cleanup plan for old entries and temporary mitigations.

**The `origin="Verified"` annotation is not a reviewer's signature.** Review evidence belongs in protected Git history, PR sign-offs, or provenance systems.

## 14. Checklists Before Merge, Deployment, and Rollback

### 14.1. Before Merging an Upgrade PR

- [ ] Recorded source commit and baseline artifact digest.
- [ ] Verified Gradle Wrapper/JDK/plugin compatibility; verified Wrapper JAR + ZIP checksum if changed.
- [ ] Direct dependency declarations/catalogs/BOMs match approved versions.
- [ ] Lockfiles updated and reviewed across **all affected projects/configurations**; no transitive surprises.
- [ ] `verification-metadata.xml` holds hashes/signatures for required artifacts/metadata.
- [ ] All new `origin="Generated by Gradle"` entries reviewed for publisher/repository provenance before marking verified.
- [ ] Added signing keys, ignored keys, and `trusted-artifacts` exceptions carry rationale and approval.
- [ ] Neither `verify-metadata`, strict verification, nor locking were accidentally disabled.
- [ ] Build/test/integration/functional checks passed on a clean checkout and target JDK/CI.
- [ ] Rollback path and deployment compatibility confirmed.
- [ ] Security advisory/license/SBOM checks completed per policy.
- [ ] Both the new release artifact and prior approved artifact retained across the retention window.

### 14.2. Before Executing a Rollback

- [ ] Confirmed trigger, severity, owner, and approver.
- [ ] Verified old baseline is **genuinely safe** without known vulnerabilities/compromises.
- [ ] Determined whether the upgrade is one commit or multiple commits / a merge commit.
- [ ] Reverted a coherent file set without force-pushing or resetting shared history.
- [ ] Ensured no unrelated worktree edits were wiped.
- [ ] Verified XML/lockfile diffs match expected state or reviewed retention differences.
- [ ] Kept strict CI verification and locks active.
- [ ] Re-ran unit/integration/smoke tests.
- [ ] Verified prior release artifact digest, DB compatibility, and feature flags.
- [ ] Prepared monitoring, rollout controls, and incident communications.
- [ ] Scheduled a postmortem and root-cause fix plan.

## 15. Practice Exercises and Review Questions

**Exercise 1 — Fundamental difference.** Can `gradle.lockfile` detect an artifact republished under the exact same `group:name:version`? **No**; it pins versions, whereas XML verification checks artifact bytes/signatures where supported.

**Exercise 2 — Upgrade without updating locks.** `build.gradle` changes `3.16.0 → 3.17.0` while the lockfile stays old. What happens? The resolver remains constrained by the locked version or fails resolution; update lock state deliberately.

**Exercise 3 — Missing checksum.** New version is locked, yet strict verification lacks its JAR/POM hash. Should you pass `--dependency-verification off`? **No**; bootstrap/review publisher provenance and commit metadata.

**Exercise 4 — Hash changed under same coordinates.** Should you copy the actual SHA into XML? **No**; investigate artifact integrity and repository origin first.

**Exercise 5 — Full vs selective update.** When bumping only Commons Lang, which flag is more appropriate? **`--update-locks org.apache.commons:commons-lang3`**, while still reviewing the transitive graph.

**Exercise 6 — Scope.** A monorepo root contains `:app` and `:lib`. Does running root `dependencies --write-locks` lock both subprojects? **No**.

**Exercise 7 — Strict lock mode.** Why can `LockMode.STRICT` fail even when declarations are valid? A configuration marked for locking lacks persisted lock state.

**Exercise 8 — Old XML entries.** After upgrading `3.16.0 → 3.17.0`, XML still lists `3.16.0` hashes. Does that mean the update broke? **No**; Gradle's incremental metadata generation preserves existing entries.

**Exercise 9 — Cleanup.** Should all old version hashes be deleted as soon as the new version deploys? **Not by default**; check supported configurations, rollback windows, and retention policies.

**Exercise 10 — PGP.** A new signing key appears in generated XML. Can you trust it automatically just because Gradle verified the signature? **No**; verify its fingerprint and publisher identity.

**Exercise 11 — `origin`.** Does changing `origin="Generated by Gradle"` to `origin="Verified"` perform cryptographic validation? **No**.

**Exercise 12 — XML dry-run.** Which dependencies can `--write-verification-metadata sha256 help --dry-run` miss? Dependencies resolved only during **task execution**.

**Exercise 13 — Rollback scope.** If an upgrade changed the Wrapper, plugin versions, build scripts, locks, and XML, is `git restore gradle.lockfile` enough? **No**; revert the full coherent changeset.

**Exercise 14 — Git history.** Why use `git revert` on a branch instead of `git reset --hard` / force-pushing `main`? Revert records an auditable commit without rewriting shared history.

**Exercise 15 — Released artifact.** Git is reverted; does the production app automatically roll back? **No**; perform a deployment rollback or forward fix targeting the actual artifact digest.

**Exercise 16 — Vulnerable baseline.** New release regresses, while the old release has a severe CVE. Is automatic rollback right? **No**; security/release owners must evaluate a forward fix or mitigations.

**Exercise 17 — Private mirror.** When an internal Maven proxy has an outage, edit XML checksums immediately? **No**; check mirror/network/provenance, or use controlled cache/`--offline` if all artifacts are present.

**Exercise 18 — CI auto-writing generated hashes.** Why is this dangerous? CI could automatically trust malicious bytes it just downloaded and turn the build green.

**Exercise 19 — Post-revert output.** `./gradlew -q run` prints identical stdout before and after. Does that prove the version graph matched baseline? **No**; verify `dependencyInsight`, lockfiles/XML/commit, and CI.

**Exercise 20 — Incident response.** Checksum mismatches yet the plugin/JAR runs if strict mode is disabled. Disable it? **No**; freeze, triage, restore the trust chain, and build/release only from verified artifacts.

### Quick Self-Check

1. What does `--write-locks` update? **Resolved versions of resolved configurations**.
2. What does `--update-locks` do? **Selective lock updates for specified modules**.
3. What does `--write-verification-metadata sha256` write? **Expected SHA metadata from currently resolved artifacts**.
4. Does a generated SHA prove the publisher is trustworthy? **No**.
5. Does incremental XML generation auto-delete old entries? **No**.
6. What file does `--dry-run` create during verification bootstrap? **`verification-metadata.dryrun.xml`**.
7. Which verification mode fits releases? **`strict`**.
8. Does a lockfile contain SHA-256 hashes? **No**.
9. Does verification XML pin version ranges? **No**.
10. Does the core Wrapper checksum verify the downloaded Gradle ZIP? **Yes**.
11. Does the Wrapper ZIP checksum automatically verify the Wrapper JAR? **No**.
12. Does project `lockAllConfigurations` automatically lock plugin requests? **Not automatically**.
13. Do multi-project builds usually store lockfiles per project? **Yes**.
14. Do included builds have their own verification context when run standalone? **Yes**.
15. Does a valid PGP signature guarantee an artifact has no CVEs? **No**.
16. Does `git revert` rewrite shared history? **No**, it creates an inverse commit.
17. Does `git revert` automatically roll back a published container? **No**.
18. Should you roll back to a compromised old version? **Not by default**.
19. Should CI auto-trust new hashes on a checksum mismatch? **No**.
20. Most important rule? **Manage declared versions, locked graphs, trust metadata, and release states as one reviewed change set**.

## 16. Official References

- **Gradle — Dependency Locking:** `lockAllConfigurations`, `LockMode.STRICT`, `--write-locks`, `--update-locks`, per-project lockfiles, and changing module limits: https://docs.gradle.org/current/userguide/dependency_locking.html
- **Gradle — Dependency Verification:** verification metadata, SHA-256/PGP, strict mode, incremental generation, dry-run, `origin="Generated by Gradle"`, scope, and keyrings: https://docs.gradle.org/current/userguide/dependency_verification.html
- **Gradle — Wrapper:** distribution SHA-256, Wrapper JAR validation, upgrade/downgrade, and checked-in scripts: https://docs.gradle.org/current/userguide/gradle_wrapper.html
- **Gradle — Best Practices for Security:** Wrapper integrity, approved repositories, dependency verification/locking, and CI policy: https://docs.gradle.org/current/userguide/best_practices_security.html
- **Gradle — Securing the Build Tool:** source/CI/build-logic trust boundaries and included builds: https://docs.gradle.org/current/userguide/securing_build_tool.html
- **Gradle — Dependency Caching:** stale/changing modules, offline/refresh, and repository provenance: https://docs.gradle.org/current/userguide/dependency_caching.html
- **Gradle — Version Catalogs:** requested aliases vs resolved graphs: https://docs.gradle.org/current/userguide/version_catalogs.html
- **Gradle — Viewing Dependencies:** `dependencies` and `dependencyInsight` for reviewing versions: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
- **Gradle — Command Line Interface:** flags for locking, verification, logging/stacktrace/dry-run: https://docs.gradle.org/current/userguide/command_line_interface.html
- **Gradle — Java Testing:** Java toolchains, JUnit Platform, and `Test` tasks: https://docs.gradle.org/current/userguide/java_testing.html
- **Git — Reverting Commits:** `git revert` and audit history: https://git-scm.com/docs/git-revert
- **Git — Restoring Working Tree Files:** `git restore`, warnings about losing uncommitted changes: https://git-scm.com/docs/git-restore

**Conclusion:** A safe rollback in Gradle is never just downgrading `implementation '...:version'`. You must identify a **known-good commit and artifact**, consistently restore **declarations/catalogs, resolved lockfiles, verification metadata/PGP keys, Wrapper/plugins/build logic, and CI JDKs** across the change set, re-verify under **strict verification + locking**, and then manage deployment cleanly. Never accept new checksums from a repository that just reported a mismatch, never take `lenient`/`off` shortcuts, and never revert to a compromised old version. Every upgrade and rollback requires review, evidence, approval, release monitoring, and a post-support-window cleanup plan.
