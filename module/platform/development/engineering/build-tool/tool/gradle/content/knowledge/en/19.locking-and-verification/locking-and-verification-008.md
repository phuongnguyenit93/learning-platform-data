# Distinguishing Version Locking, Artifact Verification, and Wrapper Checksums in Gradle

## 1. Purpose and real-world scenario

A Java project using Gradle may build cleanly today yet fail next week even when source code has not changed. There are at least three very different causes:

1. **The dependency graph changed**: a dependency using a dynamic version like `3.+` resolved to a newer version, or a transitive dependency changed after a BOM/plugin update.
2. **An artifact was altered**: at the same `group:name:version` coordinates, the returned JAR/POM no longer matches the bytes trusted by the team.
3. **The Gradle distribution changed**: `gradlew` downloaded a `gradle-...-bin.zip` that does not match the official SHA-256, or `gradle-wrapper.jar` itself was replaced.

Three failure modes call for **three control layers**:

- **Dependency locking** -> fixes *selected module versions* in a resolvable configuration.
- **Dependency verification** -> checks *checksums/signatures of artifacts and metadata* downloaded by Gradle's dependency engine.
- **Wrapper distribution checksum** -> checks the *Gradle distribution ZIP file* downloaded by the Wrapper per `distributionSha256Sum`.

These three mechanisms **complement rather than replace each other**. A project with `gradle.lockfile` does not automatically verify JAR byte integrity. Having `verification-metadata.xml` does not automatically pin dependency versions. Having `distributionSha256Sum` does not automatically check application libraries or `gradle-wrapper.jar` itself.

After this lesson, you will be able to:

1. Explain accurately the target, timing, config files, and limits of all three mechanisms.
2. Set up version locking for a Java 17 Gradle project and generate `gradle.lockfile` for the right configurations.
3. Use `--write-locks`, `--update-locks`, and `dependencyInsight` in dependency update workflows.
4. Create, review, and commit `gradle/verification-metadata.xml` with SHA-256 and optional PGP signatures.
5. Distinguish **checksum integrity** from **signature authenticity**, avoiding blind trust in bootstrap output.
6. Set the right checksum for the Gradle Wrapper distribution via `distributionSha256Sum`.
7. Explain why the checksum of `gradle-wrapper.jar` and the checksum of the distribution ZIP **differ**.
8. Design CI controls, handle checksum mismatches and lock drift, and follow safe upgrade workflows.
9. Identify what none of the three layers solve on their own: compatibility, vulnerabilities, initial root of trust, dynamic/changing content, and outputs produced by the project itself.

This lesson sits in the **Locking and Verification** section of Gradle Build Tool, preferring Kotlin DSL and Java 17 examples. Illustrative version names and hashes do not claim to be the latest choices for a live production system.

## 2. Mental model: three layers protecting three targets

~~~text
Git repository
├── settings.gradle.kts / build.gradle.kts
│     └── dependency declarations, repositories, configurations
│
├── app/gradle.lockfile
│     └── Lock: resolved component VERSIONS in app configurations
│
├── gradle/verification-metadata.xml
│     └── Verify: JAR, POM, .module, plugin artifacts fetched via Gradle
│
└── gradle/wrapper/
      ├── gradle-wrapper.properties
      │     ├── distributionUrl=.../gradle-X.Y-bin.zip
      │     └── distributionSha256Sum=<SHA-256 of this ZIP>
      └── gradle-wrapper.jar
            └── Bootstrap executable; requires separate verification
~~~

When running:

~~~bash
./gradlew :app:run
~~~

the general sequence is:

~~~text
[1] OS launches gradlew / gradlew.bat
      |
      v
[2] gradle-wrapper.jar starts
      |
      +--> if Gradle ZIP download is needed:
      |       distributionSha256Sum verifies the downloaded ZIP
      |
      v
[3] Gradle distribution starts
      |
      +--> resolve configuration:
      |       dependency locking checks selected versions
      |       dependency verification checks artifacts/metadata
      |
      v
[4] compile, test, package, run tasks
      |
      +--> Program correctness still requires tests/scans/runtime checks
~~~

**This exact sequence explains why dependency verification cannot replace the Wrapper checksum:** the Wrapper downloads and launches Gradle **before** most build logic and dependency management run.

### 2.1. Comparison table

| Question | Dependency locking | Dependency verification | Wrapper checksum |
| --- | --- | --- | --- |
| What does it lock/check? | Resolved module versions | Artifact/metadata bytes or signatures | Gradle distribution ZIP |
| Primary file | `gradle.lockfile` per project | `gradle/verification-metadata.xml` at build root | `gradle/wrapper/gradle-wrapper.properties` |
| Mechanism | Lock state applied during graph resolution | SHA-256/SHA-512 and/or PGP | SHA-256 for the ZIP |
| Configuration | `dependencyLocking { ... }` | Generate/review metadata file | `distributionSha256Sum=...` |
| Target | Dependencies of configurations with locking enabled | Dependencies/plugins Gradle fetches via dependency engine | ZIP downloaded by the Wrapper |
| Pins versions? | Yes | No | Pins bytes of the configured distribution |
| Detects altered JAR at same version? | No | Yes, if covered by verification metadata | No |
| Detects altered Gradle ZIP? | No | No | Yes when Wrapper downloads and verifies |
| Detects altered Gradle Wrapper JAR? | No | No | **No; must verify JAR separately** |
| Proves library safety/compatibility? | No | No | No |

Read the table by this rule: **the same word "verify/checksum" does not imply the same scope**.

## 3. What is dependency version locking?

Gradle selects dependencies per configuration (`compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, ...) across direct/transitive requests, BOMs/platforms, rich versions, variants, and rules. With a dynamic version like:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.+")
}
~~~

`3.+` can resolve to different 3.x versions over time as repositories receive newer releases. Transitive dependencies can also change after updating a direct module or BOM.

**Dependency locking** saves resolved modules/versions as *lock state*. On subsequent runs, Gradle applies locked versions and verifies the current graph matches state.

Key points to remember:

- Locks are per **configuration within each project**, not a single shared JAR list for an entire monorepo.
- Lock state contains **module version coordinates**, not JAR file checksums.
- Locking does not activate automatically merely because a file named `gradle.lockfile` exists in a project; locking must be configured via Gradle's supported APIs.
- For configurations with locking enabled, Gradle applies locked versions as **strict constraints** during resolution and checks for extra/missing modules against lock state per lock mode.
- Locking does not run tests, nor guarantee binary compatibility or unaltered artifacts.
- Gradle recommends **not relying on locking for changing dependencies** like `-SNAPSHOT`s whose contents can change at the same coordinates.

### 3.1. "Locking versions" is not "locking everything"

Maven coordinates like:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

specify only group, artifact, and version. If a repository or mirror returns different bytes from the approved bytes for those coordinates, the lockfile can still **match completely**. Checking JAR and POM contents requires dependency verification.

Conversely, verification metadata can validate a `3.15.0` artifact, yet does not know whether your team intended to upgrade from `3.14.0` to `3.15.0`. Controlling version changes requires a lockfile or an equivalent version policy.

## 4. Runnable Java 17 example: locking dependency versions

Create a simple multi-project Gradle build to clearly illustrate where lockfiles live.

### 4.1. Structure

~~~text
lock-verify-demo/
├── settings.gradle.kts
├── app/
│   ├── build.gradle.kts
│   └── src/main/java/demo/App.java
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
└── gradlew.bat
~~~

The example assumes a suitable Gradle Wrapper and JDK 17 (or a configured toolchain provisioner). When creating from scratch, generate the wrapper per project procedure before running commands.

**settings.gradle.kts**

~~~kotlin
rootProject.name = "lock-verify-demo"
include(":app")
~~~

**app/build.gradle.kts**

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    // Fixed version in the example so results are easy to explain.
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

application {
    mainClass.set("demo.App")
}

// Apply locking to configurations of project :app.
// Only configurations actually resolved will have lock state.
dependencyLocking {
    lockAllConfigurations()
}
~~~

**app/src/main/java/demo/App.java**

~~~java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        String result = StringUtils.capitalize("gradle") + " ready";
        System.out.println(result);
    }
}
~~~

This is valid Java 17. Calling `StringUtils.capitalize("gradle")` demonstrates that Commons Lang is present on the runtime/compile classpath.

### 4.2. Trial run

Linux/macOS:

~~~bash
./gradlew :app:run --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :app:run --console=plain
~~~

**Exact stdout printed by `App.main`** (alongside Gradle logs):

~~~text
Gradle ready
~~~

The `:app:run` task may build/compile before running Java. Do not treat `BUILD SUCCESSFUL` log line counts as primary proof, since they depend on Gradle version and cache state.

### 4.3. Creating initial lock state

A concise command to resolve `:app`'s runtime configuration and write locks:

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --write-locks \
  --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:dependencies --configuration runtimeClasspath --write-locks --console=plain
~~~

With the configuration resolved and locking enabled, Gradle creates/updates:

~~~text
app/gradle.lockfile
~~~

Contents may include lines like:

~~~text
# Illustrative example only; do not copy verbatim in place of the Gradle-generated file.
org.apache.commons:commons-lang3:3.14.0=runtimeClasspath
~~~

Different configuration names/ordering/entries can appear if you run additional configurations or across Gradle versions. **Do not rewrite the lockfile by hand** to match the example; let Gradle generate the real file.

### 4.4. Why is the lockfile inside `app` instead of root?

Because in the example `dependencyLocking` is declared in **`app/build.gradle.kts`**, and `runtimeClasspath` belongs to project `:app`. The new lock state is stored in **`app/gradle.lockfile`**. The root project can have its own lockfile if locking is configured there and root configurations are resolved.

In a multi-project build, running:

~~~bash
./gradlew dependencies --write-locks
~~~

at root **does not guarantee** locking all configurations of all subprojects. The `dependencies` task normally runs on the targeted project; explicitly specify `:app:dependencies` or resolve the exact configurations of each subproject needing locking.

### 4.5. Putting the lockfile into Git

`gradle.lockfile` should be committed alongside `build.gradle.kts`, because it represents **team-approved version decisions**. During pull request reviews, lockfile diffs expose added/removed/upgraded transitive modules.

Lockfiles are not secrets. However, they can expose internal artifact names; for public repositories follow your organization's disclosure policies.

## 5. Enabling locking in the right scope

### 5.1. Enabling for all project configurations

In `build.gradle.kts` of the project to lock:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

This applies to **project configurations**, yet **does not automatically enable locking for the buildscript classpath**. Non-resolvable configurations produce no useful lock state even when marked.

### 5.2. Enabling for a single configuration

If you only care about the app's runtime:

~~~kotlin
configurations {
    runtimeClasspath {
        resolutionStrategy.activateDependencyLocking()
    }
}
~~~

This is an alternative to `lockAllConfigurations`; there is no need to use both simultaneously. Use per-configuration locking when a build has specialized or constantly shifting configurations unsuitable for locking.

### 5.3. Locking the buildscript classpath (separate mechanism)

If a project uses legacy `buildscript { dependencies { classpath(...) } }`, Gradle allows:

~~~kotlin
buildscript {
    configurations.classpath {
        resolutionStrategy.activateDependencyLocking()
    }
}
~~~

Buildscript locks can live in `buildscript-gradle.lockfile`, distinct from regular project dependency files. Do not confuse this mechanism with placing the application's `gradle.lockfile`.

**Note:** Plugins resolved in `plugins {}` have separate resolution rules. Dependency verification has broad scope over plugins, whereas locking in one project does not automatically pin every plugin version in the build. Clearly locate where plugin versions and buildscript classpaths are declared.

### 5.4. Lock modes

Gradle has lock modes such as `DEFAULT`, `STRICT`, and `LENIENT`.

- `DEFAULT`: when lock state exists, checks the resolved graph against locks; can allow configurations without lock state to proceed under default rules.
- `STRICT`: in addition to checking existing lock state, fails if a configuration needing locking **lacks lock state**.
- `LENIENT`: less strict regarding added/removed dependencies, primarily keeping dynamic versions stable and similar behavior.

A code snippet for a project adopting a strict policy:

~~~kotlin
import org.gradle.api.artifacts.dsl.LockMode

dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
~~~

**Place `import` at the top of the Kotlin DSL file**, not in the middle of the script. This is an optional configuration after creating full lock state; enabling strict immediately before any lockfile exists can fail resolving tasks. Never switch to `LENIENT` just to "make CI green" without understanding which dependency changed.

## 6. Controlled dependency and lockfile updates

Suppose one day you need to upgrade Commons Lang per team evaluation. Editing `implementation("...:3.14.0")` to a higher version **is not enough** while the old lockfile still locks the graph.

Workflow:

1. Identify the target version via release notes/compatibility/security review.
2. Edit the dependency or BOM/platform appropriately.
3. Run the lock-state update operation.
4. Review the entire lockfile diff, including transitive modules.
5. Run unit/integration/smoke tests on the new graph.
6. Commit source declarations and the lockfile together.

Updating all resolved configurations in one command:

~~~bash
./gradlew :app:dependencies --write-locks --console=plain
~~~

**Important:** `--write-locks` only records state for configurations **actually resolved** in that execution. Do not infer that one command locked `test`/`annotationProcessor`/`implementation` of every subproject if they were never resolved.

### 6.1. Selective module update

Gradle offers `--update-locks`, for example:

~~~bash
./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --update-locks org.apache.commons:commons-lang3 \
  --console=plain
~~~

It allows the specified module to change during resolution of that configuration; remaining lock entries still participate as inputs. You can update a comma-separated list, such as `org.apache.commons:commons-lang3,org.slf4j:slf4j-api`.

Transitive dependencies **can still change** if resolution rules require it; "updating one module" does not promise a single-line diff. **Review the real diff** before merging.

### 6.2. Lock mismatch errors

Situations:

- Adding a dependency without updating the lockfile.
- Removing a module while the lockfile still holds an entry from the old graph.
- Changing a declared version so constraints are no longer compatible with the locked version.
- Running a new configuration in strict mode before lock state exists.

The fix is not deleting the lockfile and blindly recommitting. Analyze `dependencies` and `dependencyInsight`, verify the version change is intentional, then update and review lock state.

### 6.3. Dynamic/changing dependencies

A lockfile pins the **module version** from a dynamic selector like `3.+`. However, changing dependencies—typically `-SNAPSHOT`—can change bytes at **the same module version**. Gradle warns when using locking with changing dependencies; locking **is not a tool guaranteeing content does not change silently**.

When high reproducibility is required, prefer immutable release versions, controlled repositories, and appropriate artifact verification.

## 7. What does dependency verification check?

Gradle **dependency verification** uses metadata to compare downloaded files against trusted values:

- **Checksum**: verifies file contents have the exact bytes of the approved value.
- **Signature**: verifies the artifact's digital signature against a trusted public key; supports evaluating provenance (who signed the artifact), provided the right key is trusted.

Main file at root:

~~~text
gradle/verification-metadata.xml
~~~

When this file is present and properly configured, Gradle performs verification inside the dependency management engine for artifacts resolved within supported scope.

Examples of verifiable targets:

- Dependency JARs/ZIPs from Maven/Ivy repositories.
- POMs, Ivy descriptors, Gradle Module Metadata (`.module`) when metadata verification is configured.
- Artifacts of Gradle plugins resolved through the dependency engine.
- Certain artifacts from advanced dependency resolution APIs.

**Do not rely on this mechanism alone to check:**

- The Gradle ZIP distribution downloaded by the Wrapper.
- `gradle/wrapper/gradle-wrapper.jar` itself.
- JAR files produced by custom tasks within the build itself.
- Changing dependencies (`SNAPSHOT` variants) per Gradle's documented verification limits.

When asking "Is artifact X verified?", determine **whether it goes through the dependency engine or another download mechanism**.

### 7.1. Checksums are integrity, not authenticity by themselves

SHA-256 creates a 256-bit digest of file bytes. If a JAR changes by a single byte, its checksum will differ from the digest saved from a trusted copy.

However, if you initially download a JAR from a compromised repository and **immediately trust** that JAR's SHA-256, you are merely recording the checksum of a potentially swapped artifact. Checksums alone do not tell who the legitimate publisher is.

Therefore you need a **trusted expected checksum source**, dependency review, and repository/CI protection. For signatures, verify the approved **public-key fingerprint** rather than trusting any key just downloaded.

### 7.2. Signatures support provenance, yet still need a trust model

Gradle can read PGP `.asc` signatures when published by a repository, fetch public keys, and compare against trusted key IDs in metadata/keyrings. A signature is only helpful when the signing key is **verified to belong to the right author**.

For high security, **SHA-256 + PGP** can be combined when sufficient data exists. Not every artifact has a valid `.asc`; for unsigned files, checksum configuration still provides an integrity check.

## 8. Generating verification metadata with Gradle

For the `lock-verify-demo` project from section 4, once the Wrapper and repositories are valid, you can bootstrap verification metadata.

### 8.1. Generating SHA-256

From the project root:

~~~bash
./gradlew --write-verification-metadata sha256
~~~

PowerShell:

~~~powershell
.\gradlew.bat --write-verification-metadata sha256
~~~

Gradle will attempt to resolve eligible configurations and generate/update:

~~~text
gradle/verification-metadata.xml
~~~

This command is **bootstrapping**. Generated data must be reviewed: Gradle only hashes the bytes the environment receives, **without proving those bytes are safe**.

### 8.2. Generating checksums and signatures (when publisher provides PGP)

~~~bash
./gradlew --write-verification-metadata sha256,pgp
~~~

This mechanism can create checksums and PGP signature/key entries. Do not assume every artifact is signed; where signatures are absent or cannot verify, read reports and verify trusted sources.

A cautious strategy:

1. Bootstrap checksums for reviewed dependencies.
2. Verify checksums against independent trusted sources when available.
3. Add signature verification if artifacts supply signatures.
4. Verify signing key fingerprints against trusted publisher info.
5. Commit metadata and an appropriate keyring with source changes.

Per Gradle documentation, you can bootstrap SHA-256 **first**, then extend to PGP to ensure checksums exist even for signed artifacts rather than relying solely on signatures.

### 8.3. Illustrative XML structure

An **illustrative** entry (not runnable directly because the checksum is a placeholder):

~~~xml
<components>
  <component
      group="org.apache.commons"
      name="commons-lang3"
      version="3.14.0">
    <artifact name="commons-lang3-3.14.0.jar">
      <sha256 value="REPLACE_WITH_TRUSTED_64_HEX_SHA256"/>
    </artifact>
  </component>
</components>
~~~

In a real Gradle file, the structure also has a `<verification-metadata>` root and Gradle-generated namespace/schema, typically with a `<configuration>` block and multiple artifact/metadata entries. **Do not copy this snippet as a "complete" `verification-metadata.xml`**. The placeholder value is not a valid checksum; let Gradle generate the file and review every change.

One 64-hex-character checksum applies to **one specific file**. The SHA-256 of `.jar` is not the SHA-256 of `.pom`, `.module`, a sources JAR, or a Javadoc JAR. Each artifact has its own bytes and needs its own verification entry if downloaded.

### 8.4. Scope of metadata in multi-project builds

One file at the **build root** governs dependencies of the root, subprojects, `buildSrc`, and included-build scopes per Gradle's rules. Unlike `gradle.lockfile`, you do not create a new file per subproject.

This explains monorepo control layouts:

~~~text
app/gradle.lockfile              (lock for :app)
service/gradle.lockfile          (lock for :service)
gradle/verification-metadata.xml (shared verification)
~~~

If using included builds, read Gradle's override/precedence rules to ensure the metadata policy applies as expected. Do not copy verification files into individual modules arbitrarily.

## 9. Updating verification metadata safely

One day you upgrade Commons Lang or add JUnit, and a new artifact appears that is not yet allowlisted in XML.

Recommended workflow:

1. Select the new dependency via a change request and inspect origin/release notes.
2. Update dependency declarations or BOM/platform.
3. Update required lockfiles.
4. Run `--write-verification-metadata sha256` to obtain new checksums **in a trusted environment**.
5. Review the `gradle/verification-metadata.xml` diff and inspect new artifact checksums.
6. Compare against independent trusted sources when available; inspect Maven repo origin, project maintainer, signatures, and key fingerprints.
7. Approve metadata only after confirmation.
8. Run builds with verification enabled on clean CI.
9. Commit dependency declarations, lockfiles, and verification metadata **in the same reviewed change**.

### 9.1. Do not "accept all checksums" when verification fails

If logs report an artifact's SHA-256 differs from expected:

- The repository/mirror may have altered bytes.
- Gradle may have picked a **different artifact classifier or metadata**, not the file you assumed.
- The publisher may have republished a non-immutable version, warranting investigation.
- A mirror/proxy/cache may be serving stale or wrong content.
- Or **the earlier bootstrap baseline itself was wrong**.

Never update XML by copying the checksum from the current file just to turn CI green. Doing so defeats verification unless the artifact's legitimacy has been proven.

### 9.2. Avoid MD5/SHA-1 for modern assurances

Gradle may still support legacy algorithms for compatibility, yet SHA-256 or SHA-512 are appropriate choices for modern **cryptographic integrity**. MD5 and SHA-1 have known collision weaknesses; do not use them as primary security controls.

### 9.3. Generating a metadata preview

Gradle can generate a preview using dry-run:

~~~bash
./gradlew --write-verification-metadata sha256 help --dry-run
~~~

Depending on Gradle version, output is written to:

~~~text
gradle/verification-metadata.dryrun.xml
~~~

That is a preview for review, **not the active metadata file replacing** `verification-metadata.xml`. Note that dry-run does not execute task actions and therefore can **miss dependencies resolved only when actions run**.

### 9.4. Updating metadata does not automatically prune old entries

Metadata generation is normally incremental and can retain checksums of versions no longer in use. During periodic upgrades, review and prune stale entries per policy; do not delete entries still used by other modules or jobs.

## 10. Dependency verification: signatures, trusted keys, keyrings

When using PGP, `verification-metadata.xml` can hold trusted key fingerprints; a keyring in `gradle/` can be committed if policy permits.

Concepts:

- **`.asc` signature**: signature file published alongside the artifact by the publisher.
- **Public key**: used to check signatures; public keys can be downloaded from key servers.
- **Trusted fingerprint**: signing key identity independently verified by the organization.
- **Keyring**: public key collection usable offline/reducing key-server reliance.
- **Ignored key**: configuration ignoring an untrusted/unavailable key; if ignored, a trusted checksum is still required on the artifact to protect integrity.

An organization can use the Gradle CLI to create/export keys:

~~~bash
./gradlew --write-verification-metadata pgp,sha256 --export-keys
~~~

Creating a keyring on your very first practice project is unnecessary; this step fits projects managing and reviewing PGP trust. **A public key is not a private signing key**: never commit private keys/secrets into the repository.

### 10.1. "Signed" is not enough

An artifact with a valid PGP signature created by a public key **not verified to belong to the publisher** still lacks proven authenticity. Likewise, a checksum matching a self-generated value from a poisoned first download does not prove the file is good.

A practical trust model combines:

- Trusted HTTPS repositories.
- Reviewed artifact checksums.
- Fingerprints verified via publisher announcements/independent channels.
- Dependency locking so versions do not drift.
- Dependabot/Renovate/review policies.
- Security scans and integration tests.

## 11. Limitations of dependency verification

This mechanism is highly valuable, yet does not promise to protect every file a task might download.

### 11.1. Important exceptions

- **Changing modules** like Maven `SNAPSHOT`s are not verified like standard immutable release artifacts per Gradle's documented limitations.
- **Artifacts generated internally by build tasks** (JARs compiled by the build itself) are not external dependencies fetched by the engine from a repository, so verification metadata does not govern them.
- **Wrapper distribution ZIP** is downloaded before Gradle's dependency engine runs.
- **Gradle Wrapper JAR** is a separate bootstrap binary that must be verified on its own.
- **Custom code using HTTP clients/`curl`** to fetch files outside dependency resolution APIs is not automatically protected by Gradle dependency verification.
- **Unresolved dependency versions** have no artifacts yet to verify.
- **Correct artifact bytes** do not prove the application behaves properly or is free of CVEs.

### 11.2. Dependency verification differs from caching

The Gradle cache retains downloaded artifacts/metadata to save bandwidth and support offline work. Verification checks artifacts against trusted metadata, yet **cache mechanics do not turn an untrusted checksum into a trusted checksum**.

When investigating a checksum mismatch, identify the failing file/entry, source repository, initial trust record, and resolving configuration. Do not wipe all caches or disable verification just to restart without understanding the cause.

### 11.3. Dependency verification differs from dependency locking

Example:

~~~text
lockfile:
  commons-lang3 3.14.0

verification-metadata:
  commons-lang3-3.14.0.jar -> SHA-256 A

Compromised repository:
  commons-lang3-3.14.0.jar -> SHA-256 B
~~~

The lockfile still matches name/version because `3.14.0` did not change. **Verification must catch that A differs from B** if the artifact is controlled by expected checksum A. This scenario shows how the two mechanisms complement each other.

## 12. Gradle Wrapper and distribution checksums

The Gradle Wrapper consists of:

~~~text
gradlew                         (shell script)
gradlew.bat                     (Windows batch script)
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

When using the Wrapper, these files are normally committed so contributors run the same **Gradle distribution version**. Inside properties:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip
~~~

This is an example of a specific distribution URL; an actual project's version may differ. `distributionUrl` selects the source and version, **yet a URL alone is not a checksum**.

To make the Wrapper verify the downloaded ZIP, add:

~~~properties
distributionSha256Sum=REPLACE_WITH_OFFICIAL_64_HEX_SHA256
~~~

**The line above is placeholder syntax only, not a real checksum.** Copying it verbatim into a project will prevent verification from working properly. Obtain the **official SHA-256 value of the exact ZIP file** from a trusted source and replace the placeholder with the verified 64-character hex string.

### 12.1. Example `gradle-wrapper.properties` structure

~~~properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip
distributionSha256Sum=REPLACE_WITH_OFFICIAL_64_HEX_SHA256
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
~~~

This is a **structural template**, not ready-to-use because it lacks a real SHA-256. Choosing `-bin.zip` vs `-all.zip` determines which file's checksum is required. The checksum of `gradle-8.14.3-bin.zip` **cannot be used** for `gradle-8.14.3-all.zip`, even for the same Gradle version.

### 12.2. Where to obtain the checksum?

Prefer official Gradle sources:

- Gradle distribution page with the corresponding `.sha256` file.
- Official distribution checksum list on `gradle.org`.
- Internal policies with trusted mirrors requiring SHA checks against approved official digests.

Do not take the expected SHA-256 **solely from the same untrusted source serving the ZIP** without an independent verification channel. If an attacker compromises a server and replaces both the ZIP and the checksum line, self-comparison catches nothing.

### 12.3. Setting Wrapper checksum via task

The Gradle Wrapper task supports specifying the checksum when configuring the distribution. Example **command template requiring replacement of the placeholder with the official value**:

~~~bash
./gradlew wrapper \
  --gradle-version 8.14.3 \
  --distribution-type bin \
  --gradle-distribution-sha256-sum OFFICIAL_64_HEX_SHA256
~~~

One-line PowerShell version:

~~~powershell
.\gradlew.bat wrapper --gradle-version 8.14.3 --distribution-type bin --gradle-distribution-sha256-sum OFFICIAL_64_HEX_SHA256
~~~

Run only after replacing `OFFICIAL_64_HEX_SHA256` with the genuine checksum and confirming the exact Gradle version/distribution. The `wrapper` task may need to be run again to update JAR/scripts completely when changing Gradle versions, per Gradle documentation and project policy.

**Never guess a checksum** or reuse a checksum from another version.

## 13. An important limitation: Wrapper ZIP is only checked when download is needed

Per official Gradle documentation, `distributionSha256Sum` is verified **when the Wrapper downloads a distribution not yet present in the cache**. If the distribution already exists in the cache and is reused, this is **not a SHA-256 scan on every `./gradlew` invocation**.

Implications:

- Testing a fresh download from a trusted source matters greatly.
- If CI uses pre-baked images/caches, do not assume every build re-hashes the ZIP via the Wrapper.
- Cache policy and write permissions on the Gradle distributions folder are part of the protection model.
- When investigating suspected tampering of an existing distribution, run cache/ZIP inspection procedures or spin up a clean environment per policy, **rather than merely pointing to a passing Wrapper invocation**.

### 13.1. Which file does `distributionSha256Sum` check?

It targets the distribution ZIP specified by `distributionUrl`. It **does not check**:

- `gradle-wrapper.jar`.
- `gradlew` or `gradlew.bat`.
- The JDK used to run Gradle.
- Application JAR/POM dependencies.
- Plugin artifacts fetched by the Gradle dependency engine.
- The CI Docker image.

Those targets require independent controls.

### 13.2. Switching from `-bin` to `-all`

An update example:

~~~text
Before: gradle-8.14.3-bin.zip
After:  gradle-8.14.3-all.zip
~~~

Even though version `8.14.3` is unchanged, **the ZIP contents differ**. Look up the separate checksum of `all.zip`. If you leave the checksum from `bin.zip`, a fresh download reports a mismatch. Do not delete the checksum just to "let it download"; update `distributionUrl` and `distributionSha256Sum` as a **matching pair**.

## 14. Wrapper JAR checksum is another verification layer

The file:

~~~text
gradle/wrapper/gradle-wrapper.jar
~~~

is a Java binary executed very early to download/launch Gradle. If an attacker replaces it, later-stage checks may run too late.

**Mandatory distinction:**

~~~text
distributionSha256Sum
  -> SHA-256 of gradle-X.Y-bin.zip / gradle-X.Y-all.zip

Wrapper JAR integrity
  -> checksum/signature of gradle/wrapper/gradle-wrapper.jar
~~~

They are **two different files**, with different SHA-256 values and different official reference lists.

Gradle publishes checksums of the Wrapper JAR for eligible releases. You can inspect it manually with OS hashing tools and **compare against the official checksum for that exact version**.

### 14.1. Computing the Wrapper JAR hash on Linux/macOS

~~~bash
sha256sum gradle/wrapper/gradle-wrapper.jar
~~~

Some macOS environments use:

~~~bash
shasum -a 256 gradle/wrapper/gradle-wrapper.jar
~~~

The output is the **computed checksum**, which does not prove validity until compared against a trusted checksum list.

### 14.2. On Windows PowerShell

~~~powershell
Get-FileHash .\gradle\wrapper\gradle-wrapper.jar -Algorithm SHA256
~~~

Compare the output against the official checksum of the **Wrapper JAR**, not the distribution ZIP SHA-256.

### 14.3. CI verification of the Wrapper JAR

Gradle documents integrating Wrapper JAR validation actions in CI. For example, **Gradle Setup action v4** supports verifying the Wrapper JAR as part of a workflow. Organizations may require pinning action versions by commit SHA to reduce supply-chain risks.

More importantly: never assume `distributionSha256Sum` automatically verifies `gradle-wrapper.jar`. That misconception overlooks a binary that executes before the build script.

## 15. Three attack/drift scenarios and detection mechanisms

### Scenario A: Dynamic version updates unexpectedly

Yesterday resolved:

~~~text
commons-lang3:3.+ -> 3.14.0
~~~

Today the repository has a newer 3.x version, so the graph could pick a different version. With valid lock state, Gradle must hold the **locked selected version** for the locked configuration.

- **Dependency locking:** mitigates the risk.
- **Dependency verification:** does not decide which 3.x is *allowed to upgrade*; it only checks artifacts within scope.
- **Wrapper checksum:** unrelated.

### Scenario B: Same version, yet different artifact bytes

The repository returns a JAR with the same `3.14.0`, yet a checksum differing from the reviewed value.

- **Lock:** can still match because the version did not change.
- **Verification:** reports a checksum mismatch and rejects the artifact.
- **Wrapper checksum:** unrelated.

### Scenario C: Wrapper downloads a Gradle ZIP with wrong bytes

A CDN/proxy/mirror serves a `gradle-X.Y-bin.zip` not matching the official SHA.

- **Lock:** does not run at this stage.
- **Dependency verification:** does not run at this stage.
- **Wrapper `distributionSha256Sum`:** catches the mismatch during download if the right expected checksum is configured.

### Scenario D: `gradle-wrapper.jar` itself is replaced

If an attacker swaps the bootstrap binary:

- None of the three mechanisms above **automatically proves the Wrapper JAR is official**.
- Separate validation for the Wrapper JAR and PR/CI protections are required.
- Even if `gradle-wrapper.properties` contains the right SHA, an altered Wrapper JAR cannot be trusted.

### Scenario E: Valid JAR containing a vulnerability

If the JAR has the right coordinates, right checksum, right signature, and right distribution, the application **can still contain CVEs or logic bugs**.

- Locking/verification are consistency/integrity controls.
- Vulnerability scanning, release policies, SCA, SBOMs, update cadence, and tests remain necessary.
- "Valid checksum" is not a "safe library" badge.

## 16. Java 17 example: nature of SHA-256 independent of Gradle

To understand checksums, use a complete Java 17 program computing the SHA-256 of the UTF-8 string `"abc"`. This is **not a Gradle Wrapper verifier**, merely an illustration of byte-hashing principles.

**Sha256Demo.java**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class Sha256Demo {
    private Sha256Demo() {
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {
        byte[] data = "abc".getBytes(StandardCharsets.UTF_8);
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] hash = digest.digest(data);
        System.out.println(HexFormat.of().formatHex(hash));
    }
}
~~~

Run with JDK 17+:

~~~bash
javac Sha256Demo.java
java Sha256Demo
~~~

**Exact stdout:**

~~~text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
~~~

If even one input byte changes (even a newline), the digest changes. That is why a ZIP or JAR checksum cannot be treated as a checksum of "version name" or "similar content"; checksums are computed **over the exact specific bytes**.

### 16.1. String checksum differs from file checksum

The program above hashes `"abc"` (3 bytes), not a file named `abc.txt` if the file has a trailing newline. For example:

~~~bash
printf 'abc' > abc.txt
sha256sum abc.txt
~~~

In a Unix environment with `sha256sum`, the hash of the file without a newline matches the Java output above. Using `echo abc > abc.txt` normally appends a newline, yielding a different hash.

### 16.2. Which API should verify the distribution ZIP?

In real projects, you do not need to write custom Java for Wrapper verification. The Wrapper provides `distributionSha256Sum`, and `Get-FileHash`/`sha256sum` handle manual workflow checks. Only write custom verifiers when special requirements exist and expected-value provenance is thoroughly handled.

## 17. Combining all three layers in CI/CD

A reliable pipeline can be ordered as follows:

1. Check out source from an authorized commit.
2. Validate **Wrapper scripts/JAR** (per organizationally approved tooling).
3. Run the Wrapper with official `distributionUrl` and checksum.
4. Download/start Gradle in a controlled JDK environment.
5. Resolve project dependencies against committed lock state.
6. Verify artifacts/plugins against committed verification metadata.
7. Run compile, unit/integration tests, and security scans.
8. Ensure dependency lockfiles/verification metadata **were not auto-modified** in build-only jobs.
9. For dependency-upgrade PRs, review `build.gradle.kts`, lockfiles, verification XML, and test results together.
10. Supply internal secrets only to trusted jobs; never run unreviewed code on runners holding sensitive credentials.

### 17.1. Files that should be committed

| File | Should commit? | Reason |
| --- | --- | --- |
| `gradlew`, `gradlew.bat` | Yes | Wrapper bootstrap documentation/scripts for the project |
| `gradle/wrapper/gradle-wrapper.jar` | Yes, after verification | Bootstrap binary |
| `gradle/wrapper/gradle-wrapper.properties` | Yes | Pins Gradle distribution version/URL/SHA |
| `app/gradle.lockfile` | Yes | Resolved dependency versions for `:app` |
| `gradle/verification-metadata.xml` | Yes | Expected artifact checksums/signatures |
| Gradle verification public keyring | Yes, if used and reviewed | Offline/public-key verification |
| Passwords/tokens in root `gradle.properties` | No | Secrets must not be committed |
| `$GRADLE_USER_HOME/caches` | No | Local caches, not source-of-truth |

### 17.2. Example CI build-check script

A shell job on Linux:

~~~bash
set -e

# Wrapper JAR validation step must use separate
# organizationally approved tooling/policy before running gradlew.

./gradlew :app:dependencies \
  --configuration runtimeClasspath \
  --console=plain

./gradlew :app:run --console=plain
~~~

This job **does not pass `--write-locks` or `--write-verification-metadata`**, because those flags are policy-updating operations, not routine read-only validation. If CI always regenerates and accepts every new hash/lock, review of version drift and artifact integrity is undermined.

### 17.3. Dependency-update PR

When upgrading a dependency in CI:

~~~text
PR changes
├── app/build.gradle.kts                : version/BOM updated
├── app/gradle.lockfile                 : selected versions updated
└── gradle/verification-metadata.xml    : hashes/signatures reviewed
~~~

If also upgrading the Gradle Wrapper:

~~~text
gradle/wrapper/gradle-wrapper.properties
  -> matching distributionUrl / distributionSha256Sum
gradle/wrapper/gradle-wrapper.jar
  -> separate checksum validation
gradlew / gradlew.bat
  -> updated if needed via the Wrapper task
~~~

Not every PR must touch all files. Update only what **actually changed**, with traceable review.

## 18. Safe Gradle Wrapper upgrade workflow

1. Identify a target Gradle version compatible with the project's JDK, plugins, and Android/Java tooling.
2. Read release notes and the upgrade guide.
3. Obtain the checksum of the **exact `-bin` or `-all` distribution ZIP** from official sources.
4. Upgrade the wrapper via the appropriate task/command with the checksum configured.
5. Verify `gradle-wrapper.properties` recorded the right version, URL, and SHA.
6. Verify `gradle-wrapper.jar` separately against official checksums or CI validation.
7. Use a clean workspace/environment to test downloading the new distribution; remember cache reuse does not re-verify the ZIP every time.
8. Run `./gradlew --version`, `./gradlew help`, and appropriate builds/tests.
9. Review any plugins/Gradle APIs with changed behavior.
10. Commit Wrapper files together per policy.

**Never apply the SHA of `-all.zip` to `-bin.zip`. Never "fix" a mismatch by deleting `distributionSha256Sum`.**

### 18.1. When the Wrapper version does not change

If running the `wrapper` task without changing the version, Gradle has rules preserving `distributionSha256Sum` in properties. When the version changes, supply the matching checksum per the task mechanism and Wrapper version in use.

Never manually edit `distributionUrl` while forgetting to update `distributionSha256Sum`. That is a common cause of checksum mismatches on fresh downloads.

## 19. Differences among checksums, signatures, TLS, and repository policies

All three Gradle layers sit inside a broader chain of trust:

- **TLS/HTTPS**: protects transport and authenticates the server during communication; does not pin versions.
- **Checksums**: ensure artifact bytes match an expected digest; do not prove the expected digest came from a good source.
- **PGP signatures**: help verify publisher key/provenance if trust is configured properly.
- **Version locking**: pins selected module versions; does not verify bytes.
- **Wrapper distribution checksum**: verifies the Gradle ZIP upon download; does not check the JDK or Wrapper JAR.
- **Dependency verification**: hashes/signatures of external dependencies/plugins in scope.
- **Dependency verification metadata**: must be reviewed, never blindly trusting newly generated checksums.
- **SCA/vulnerability scanning**: cross-references libraries/versions against known security risks; does not replace integrity checks.
- **Unit/integration tests**: catch compatibility/behavioral bugs; do not prove an artifact wasn't tampered with.

A dependency with a **valid signature** can still be accidentally released with a vulnerability by a legitimate publisher. An artifact with no known vulnerabilities can still be incompatible with your environment.

## 20. Troubleshooting: symptoms and resolutions

| Symptom | Layer to inspect | Common cause | Resolution |
| --- | --- | --- | --- |
| `Could not resolve ...` error after version edit | Locking or resolution | Declared version conflicts with lock, module removed | Check `dependencyInsight`, review/update locks |
| Build reports lock state mismatch | Locking | Added/removed/upgraded module not updated | Regenerate/review lock state after intentional change |
| CI fails while local passes | All three and environment | Local cache, uncommitted local lockfile, different JDK/repos | Compare committed files/configs; run clean CI |
| Artifact checksum mismatch | Dependency verification | JAR/POM bytes differ from expected; mirror altered | Inspect origin and expected digest; do not accept blindly |
| Artifact absent from verification XML | Verification | New dependency/plugin version or task resolves extra module | Bootstrap with review, add trusted checksum |
| PGP signature fails verification | Verification | Untrusted/unfetchable key or bad signature | Verify publisher fingerprint and keyring |
| `verification-metadata.xml` too large | Verification | Stale entries, POM/module metadata/sources/javadocs | Audit/organize policy; do not disable checks for convenience |
| Gradle distribution checksum mismatch | Wrapper ZIP | URL and SHA mismatch bin/all/version, mirror serving wrong bytes | Look up official SHA for exact bin/all/version |
| `./gradlew` still runs despite suspected cached ZIP tampering | Wrapper ZIP | Cache reuse skips re-verifying download | Audit cache per policy / spin up clean runner |
| Wrapper JAR replaced while `distributionSha256Sum` is valid | Wrapper JAR | Confused verification targets | Validate JAR separately before running |
| `--write-locks` generates no lockfile for tests | Locking | Only `runtimeClasspath` was resolved | Resolve test configuration with locking enabled |
| `gradle.lockfile` sits inside subproject | Locking | Lock state is per project | This can be right; do not force to root |
| Build passes yet throws `NoSuchMethodError` | Compatibility | API/runtime versions or classloader mismatch | Inspect `runtimeClasspath`, tests, package contents |
| Verification metadata passes yet CVE remains | Supply chain | Integrity checks do not detect known vulnerabilities | SCA scan, update policy, and remediation |
| Wrapper download via proxy fails TLS | Network/Wrapper | CA, proxy, interception, DNS | Fix truststore/network; never drop checksum |
| Same-version artifact recently republished | Verification | Mutable repository | Investigate, use immutable releases, never trust blindly |
| PGP key unfetchable on CI | Verification | Key server blocked | Commit reviewed public keyring per policy |

### 20.1. Investigating without weakening security

On checksum mismatch:

1. Never edit metadata/hashes in the same step merely to turn CI green.
2. Record module, filename, expected digest, observed digest, and repository origin without leaking secrets.
3. Cross-check publisher release pages, SHAs from trusted sources, and previously approved artifacts.
4. Check mirror/proxy/credentials and server responses.
5. If genuinely upgrading intentionally, open a separate PR or commit review alongside the lockfile.
6. Re-run CI after the policy is updated and approved.

On lock mismatch:

1. Read `gradle.lockfile` for the failing configuration.
2. Run `dependencies` and `dependencyInsight` to locate the request.
3. Find any BOM/platform/constraint/force that changed.
4. Only update locks once the dependency change is valid and tested.

On Wrapper checksum mismatch:

1. Check whether `distributionUrl` points to `-bin` or `-all`.
2. Obtain the official SHA of the exact ZIP file.
3. Verify the properties value was not accidentally copied from another version.
4. Never disable checks; never run a ZIP from an untrusted mirror.
5. Use a properly managed clean cache/runner to reproduce.

## 21. Common misconceptions to avoid

### 21.1. "We have `gradle.lockfile`, so JARs cannot be swapped"

False. A lock only records `group:name:version`; the same version can still return different bytes from a repo/mirror. Artifact verification is required.

### 21.2. "We have `verification-metadata.xml`, so Gradle always uses the same version"

False. Verification metadata does not select versions; a newer version can still be resolved if policy permits, though an unverified new artifact will fail the build. Use lockfiles/version constraints to control versions.

### 21.3. "We have `distributionSha256Sum`, so all dependencies and Wrapper JAR are verified"

False. It only targets the Gradle distribution ZIP downloaded by the Wrapper, and per Gradle docs only runs when the distribution has not yet been downloaded. Wrapper JAR needs separate validation; dependencies need separate verification.

### 21.4. "Bootstrapping verification once is trustworthy enough"

False. Bootstrapping records whatever artifact bytes it received **at that moment**. If the source was already compromised, the XML records the hash of the malicious JAR. Review sources and expected checksums.

### 21.5. "Using SNAPSHOTs with a lockfile is completely reproducible"

False. Snapshot/changing artifacts can alter bytes at the same coordinates. Locks only preserve version identity, not turning a mutable artifact into an immutable one.

### 21.6. "Running `dependencies --write-locks` at root automatically locks every module"

Not always true. In multi-project builds, `dependencies` runs on the targeted project and only configurations actually resolved receive lock state. Use qualified tasks/configurations properly.

### 21.7. "Disabling verification is the right fix when CI fails"

No. Disabling verification can ignore signs of artifact tampering. Investigate the root cause and only change metadata with trusted review.

### 21.8. "Comparing the downloaded ZIP checksum against a checksum sent by the same mirror is enough"

Not guaranteed when a source/mirror is compromised, as both values can be altered. Choose official or independent expected-checksum sources with a clear trust anchor.

### 21.9. "Reproducible builds only require lock, metadata, and wrapper checksum files"

Insufficient. Outputs are also affected by JDK/compiler, environment, timestamps, toolchains, native tools, timezone/locale, randomness/clock, network APIs, and task implementations. Deterministic build logic and tests are needed.

## 22. Practice exercises and answers

**Question 1.** A project has `implementation("org.apache.commons:commons-lang3:3.+")`. Two months later Gradle selects a different version, though the JAR at the original coordinates was not altered. Which mechanism prevents version drift?

**Answer:** Dependency locking on resolved configurations; generate and commit `gradle.lockfile`. Dependency verification does not select versions.

**Question 2.** The lockfile still records `commons-lang3:3.14.0`, yet the JAR has a different SHA-256 than expected. Will the lockfile catch it?

**Answer:** No. Dependency verification with checksums/signatures is suited to catching altered bytes.

**Question 3.** The Wrapper downloads `gradle-8.14.3-bin.zip` over HTTPS, yet the ZIP does not match the official SHA. Which config file needs inspection?

**Answer:** `gradle/wrapper/gradle-wrapper.properties`, especially `distributionUrl` and `distributionSha256Sum`, comparing the expected SHA against the official distribution ZIP.

**Question 4.** On the same Gradle 8.14.3, switching from `-bin.zip` to `-all.zip`. Can the same SHA be reused?

**Answer:** No. The two ZIPs have different bytes; look up the separate checksum for `-all.zip`.

**Question 5.** With `distributionSha256Sum` configured, do you still need to verify `gradle-wrapper.jar`?

**Answer:** Yes. The Wrapper JAR is a separate bootstrap binary not checked by that property.

**Question 6.** Locking is configured only in `:app`; root runs `./gradlew dependencies --write-locks`. Will `app/gradle.lockfile` definitely be generated?

**Answer:** No. You must resolve `:app`'s configuration, such as `./gradlew :app:dependencies --configuration runtimeClasspath --write-locks`.

**Question 7.** When Gradle generates verification XML for the first time, can you accept all SHAs because Gradle computed them?

**Answer:** No. Hashes only describe received bytes; review the baseline and verify provenance against trusted sources.

**Question 8.** Metadata has SHA-256 and PGP signatures. Does trusting the publisher's key still require verification?

**Answer:** Yes. A signature made with an unverified key does not prove the genuine publisher. Compare the fingerprint against trusted channels.

**Question 9.** When a new Gradle plugin is added to the build, might verification metadata need updating?

**Answer:** Yes. Plugin artifacts resolved through the Gradle dependency engine can fall under dependency verification scope.

**Question 10.** What value does `Sha256Demo.java` produce when hashing `"abc"`?

**Answer:** `ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad`.

**Question 11.** Does `gradle.lockfile` store secrets or binary JARs?

**Answer:** Normally no; it records module coordinates, versions, and configurations. Never use it to store credentials.

**Question 12.** All three layers pass yet runtime throws `NoSuchMethodError`. Did the mechanisms malfunction?

**Answer:** Not necessarily. The three layers protect version consistency, artifact integrity, and the distribution ZIP. They do not automatically verify ABI/runtime compatibility; dependency graph investigation and tests are required.

**Question 13.** Why should `--write-verification-metadata` not run as an auto-accepting job on every CI build?

**Answer:** It could record checksums of unevaluated artifacts, turning unverified changes into a "trusted" baseline. New metadata requires review before committing.

**Question 14.** If the Gradle Wrapper distribution is already cached, will `distributionSha256Sum` re-hash the ZIP on every `./gradlew` run?

**Answer:** No. Gradle Wrapper docs state verification occurs when the distribution **is not yet downloaded** and requires a fresh download. Manage/inspect caches separately if suspicious.

## 23. Checklist for real Gradle projects

1. Define the **Gradle Wrapper version, JDK, and environments** supported by the project.
2. Commit Wrapper scripts/JAR/properties from trusted sources; verify the Wrapper JAR separately.
3. Obtain the official checksum of the exact `-bin` or `-all` Gradle ZIP; set `distributionSha256Sum`.
4. Enable dependency locking for critical configurations and resolve sufficient scope before committing lockfiles.
5. Review lockfiles in PRs; never hand-edit or auto-accept version drift.
6. Prefer immutable releases; restrict dynamic versions or changing SNAPSHOTs in release builds.
7. Bootstrap verification metadata in a trusted environment, using SHA-256/PGP as appropriate.
8. Review checksums/signatures/keys against independent sources and commit verification metadata.
9. When adding/upgrading dependencies, update declarations + lockfiles + verification XML in the same review.
10. In routine CI, run builds/tests **without auto-regenerating and accepting** locks/metadata.
11. Avoid widening exceptions/disabling verification just for a green build.
12. For reused archives/caches, understand which automated checks actually executed.
13. Supplement with dependency scanning, tests, and reproducible build policies.
14. Consult docs matching **your Gradle Wrapper version**, as API details/options can change.

**Three lines to remember:**

~~~text
gradle.lockfile
  -> Which module versions were selected?

gradle/verification-metadata.xml
  -> Do received dependency/plugin files match trusted checksums/signatures?

gradle/wrapper/gradle-wrapper.properties / distributionSha256Sum
  -> Does the Gradle distribution ZIP downloaded by the Wrapper match the official SHA-256?
~~~

And one extra line: **`gradle-wrapper.jar` must be verified separately**; never use the distribution ZIP checksum to assume the bootstrap JAR is safe.

## 24. Official documentation

1. Gradle — Locking Dependency Versions: https://docs.gradle.org/current/userguide/dependency_locking.html
2. Gradle — Verifying Dependencies: https://docs.gradle.org/current/userguide/dependency_verification.html
3. Gradle — Gradle Wrapper: https://docs.gradle.org/current/userguide/gradle_wrapper.html
4. Gradle — Dependency Constraints and Conflicts: https://docs.gradle.org/current/userguide/dependency_constraints_conflicts.html
5. Gradle — Viewing and Debugging Dependencies: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
6. Gradle — Dependency Verification / Security overview: https://docs.gradle.org/current/userguide/securing_dependencies.html
7. Gradle — Declaring Repositories: https://docs.gradle.org/current/userguide/declaring_repositories_basics.html
8. Gradle — Dependency Verification and Security Best Practices: https://docs.gradle.org/current/userguide/best_practices_security.html
9. Gradle official releases/downloads and published checksums: https://gradle.org/releases/
10. Gradle distributions/checksums: https://services.gradle.org/distributions/

The `current` URLs listed reflect current Gradle documentation. A repository may still run an older Gradle 8.x or 9.x release, so check the **project's Gradle Wrapper** before applying specific flags, metadata formats, or policies. Templates containing the `REPLACE_WITH_OFFICIAL_64_HEX_SHA256` placeholder must not be used verbatim in projects; replace them with verified values.
