# Dependency Verification with Checksums and Signatures in Gradle

## 1. Goal: ensure downloaded artifacts are approved artifacts

When Gradle resolves a dependency such as `org.apache.commons:commons-lang3:3.14.0`, the `group:name:version` coordinates only identify **the requested module**. They do not guarantee that the downloaded JAR, POM, or plugin has the exact bytes approved by the project team, nor do they prove who actually signed the artifact.

In the software supply chain, several failure paths exist:

- A repository, mirror, proxy, or cache is compromised and returns a different JAR under **the same coordinates and version**.
- An artifact is republished with the same version yet altered bytes; local and CI builds receive different results.
- POM/Gradle Module Metadata is altered, introducing unwanted **transitive dependencies**.
- A plugin or buildscript dependency is swapped before application code even runs.
- A public key is found on a key server yet **does not belong to the intended publisher**, even though the cryptographic signature is mathematically valid.
- A new dependency contains a published vulnerability, even when the artifact came genuinely from the publisher.

Gradle **Dependency Verification** primarily addresses the first two issues of integrity and signing-source authenticity by comparing **checksums** and/or verifying **PGP signatures** against a policy committed to the repository. It does **not** automatically scan for CVEs, fix malicious libraries genuinely released by a publisher, or replace source code review.

After this lesson, you will be able to:

1. Distinguish SHA-256/SHA-512 checksums and PGP signatures, knowing what each protects.
2. Create `gradle/verification-metadata.xml` from a runnable Java 17 build.
3. Understand `--write-verification-metadata sha256`, `pgp,sha256`, bootstrapping, and reviewing trust-on-first-use.
4. Configure trusted public keys, keyrings, key servers, and checksum fallbacks.
5. Read missing metadata, checksum mismatch, and untrusted or mismatched signature errors, knowing how to respond safely.
6. Apply verification across Gradle multi-project builds, plugins, and CI, and distinguish it from dependency locking and Wrapper verification.
7. Maintain strict policies when upgrading versions, changing repositories, or adding transitives.

**Core principle:** the question is not "does the artifact have the same name/version?" but "do the artifact's bytes and signer match a trusted source independently verified?".

## 2. Comparing checksums, signatures, and vulnerability scanning

| Mechanism | Data verified | Primary guarantee | Does not guarantee |
| --- | --- | --- | --- |
| **SHA-256/SHA-512 checksum** | Expected digest of **artifact bytes** | Received file is unchanged relative to the approved hash | Who created the file; whether the publisher is trustworthy; absence of CVEs |
| **PGP signature** | `.asc` signature and matching public key | File was signed by the private key matching the public key; signature-algorithm integrity | That the public key automatically belongs to the expected publisher; absence of malware |
| **Dependency locking** | Modules/versions selected during graph resolution | Keeps selected versions stable across builds | Same version has identical bytes; right publisher |
| **Vulnerability scanning** | Module/version, advisory databases | Detects some known risks (CVE/advisory) | Bytes were not swapped; zero-day vulnerabilities do not exist |
| **Trusted repository + content filtering** | Access origin for module/GAV | Reduces dependency confusion and repository shadowing risks | That the repository itself can never be compromised |

**Checksums protect integrity but do not create authenticity on their own.** If you bootstrap by taking the hash of a file already replaced beforehand, Gradle will protect **that malicious file** on subsequent runs. Therefore, the origin of initial checksums must be scrutinized.

**A PGP signature binds an artifact to a key pair**, not automatically to an organization. If an attacker generates a key named "Official Team," signs an artifact, and uploads the key to a key server, a "valid" signature only proves that key signed it. You must **verify the fingerprint via an independent official channel** and restrict trust scope.

**Use both** whenever possible: strong SHA-256/SHA-512 checksums for integrity; trusted PGP fingerprints for provenance. When a publisher does not supply signatures, use **verified checksums** as a fallback. Signatures using weak hashes can still help verify the key, yet do not replace a strong file hash.

## 3. What Gradle actually verifies

When a build has a valid `gradle/verification-metadata.xml`, Gradle automatically enables dependency verification for artifacts resolved via its **dependency management engine**, such as:

- JARs, ZIPs, and binary artifacts downloaded from Maven/Ivy repositories.
- POMs, Ivy descriptors, and Gradle Module Metadata when `verify-metadata` is enabled.
- Transitive dependencies, not just direct `implementation(...)` lines.
- **Gradle plugins** resolved via plugin repositories, including plugins in settings.
- `buildscript` classpath and various plugin/advanced configurations.
- Dependencies of the root project, subprojects, and `buildSrc` within the build scope.

In **composite/included builds**, Gradle documentation specifies that the **current build's verification metadata** is used for resolution; an included build's own verification file may be ignored when included. When adding an included build, review the new dependencies it pulls in.

**Limitations to remember:**

1. Gradle **does not apply dependency verification to changing dependencies**, particularly `SNAPSHOT` versions noted in documentation, or artifacts produced locally by the build (such as a newly compiled JAR).
2. Local files via `files("libs/local.jar")` are not artifacts fetched through external dependency resolution under the same checksum metadata model; controlling local vendor JARs requires a separate checksum/provenance process or publishing them as proper modules.
3. This mechanism **does not verify the Gradle distribution downloaded by the Wrapper before Gradle runs**. Use `distributionSha256Sum` in `gradle/wrapper/gradle-wrapper.properties` and verify `gradle-wrapper.jar` separately.
4. It does not automatically verify binaries downloaded by `curl`, `wget`, `ProcessBuilder`, or a custom plugin task operating outside Gradle dependency management. Those paths require separate policies.
5. It does not detect security vulnerabilities inside an artifact's **legitimate contents**; add SCA/SBOM checks and tests.
6. Bootstrapping only configurations resolved at that moment can **miss dependencies resolved only inside task actions or infrequently executed paths**; test all relevant tasks/workflows.

## 4. The `gradle/verification-metadata.xml` policy file

Gradle looks for the file at the **build root**:

```text
my-gradle-project/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle/
│   ├── verification-metadata.xml
│   ├── verification-keyring.keys   (if using PGP and ASCII keyring)
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
└── gradlew.bat
```

When `verification-metadata.xml` exists, Gradle automatically enables verification; **no special plugin is needed** in `plugins { }`. A minimal XML file per the Gradle schema:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<verification-metadata
    xmlns="https://schema.gradle.org/dependency-verification"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="https://schema.gradle.org/dependency-verification https://schema.gradle.org/dependency-verification/dependency-verification-1.4.xsd">
    <configuration>
        <verify-metadata>true</verify-metadata>
        <verify-signatures>false</verify-signatures>
    </configuration>
    <components/>
</verification-metadata>
```

**This is a valid skeleton for understanding structure, not a ready-to-use policy:** `<components/>` has no checksums yet, so a build with external dependencies will fail in strict mode. Rather than typing fake digest values, run bootstrapping so Gradle populates `<components>` with `group`, `name`, `version`, artifact names, and checksums from resolved files.

### 4.1. Structure of entries after bootstrapping

Suppose Gradle generates metadata for artifact `example-lib-1.0.jar`; the structure means:

```text
verification-metadata
  configuration
    verify-metadata
    verify-signatures
    trusted-keys/key-servers/keyring-format (when PGP needed)
  components
    component group="..." name="..." version="..."
      artifact name="...jar"
        sha256 value="digest generated by Gradle"
        pgp value="approved fingerprint" (when present)
      artifact name="...pom"
        sha256 ...
```

This diagram **is a description, not XML to copy**. In real XML, `sha256.value` must be the exact 64-character hex SHA-256 of **the artifact's own bytes**, not a hash of the filename, Java class, or GAV coordinates. A module can have multiple artifacts and metadata files verified separately.

**`<verify-metadata>true</verify-metadata>`** has security significance: if a POM is altered to inject a malicious dependency, verifying only the direct module's JAR is insufficient. Disabling metadata verification allows the dependency graph to be manipulated before the final JAR is selected.

## 5. Runnable demo: Java 17, Commons Lang 3, SHA-256 checksums

Create a small Gradle Kotlin DSL project with a **Gradle Wrapper** and JDK 17 or a compatible version. The Gradle Wrapper consists of `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties` generated/committed beforehand. When creating from scratch, a pre-installed Gradle is needed to run `gradle wrapper` initially.

### 5.1. Directory tree

```text
verification-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/main/java/demo/Main.java
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── gradlew
└── gradlew.bat
```

`settings.gradle.kts`:

```kotlin
rootProject.name = "verification-demo"
```

`build.gradle.kts`:

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

application {
    mainClass.set("demo.Main")
}
```

`src/main/java/demo/Main.java`:

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {}

    public static void main(String[] args) {
        System.out.println(StringUtils.reverse("Gradle"));
    }
}
```

The example needs no external Gradle plugins: `application` is a core plugin and applies the Java plugin automatically. The machine needs a JDK supported by the Wrapper and Maven Central access on the first run (or cached artifacts).

### 5.2. Bootstrapping checksums

Linux/macOS:

```bash
./gradlew --version
./gradlew --write-verification-metadata sha256 run
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat --write-verification-metadata sha256 run
```

Gradle resolves project dependencies, runs the app, and **creates or updates**:

```text
gradle/verification-metadata.xml
```

Note that bootstrapping is a **policy write operation**, not proof that artifacts are safe. It records checksums of the bytes found in repositories/caches at that time. **Do not commit before reviewing.**

The `Main` application prints:

```text
eldarG
```

This is **stdout from the Java program**, not the full Gradle stdout during the bootstrap command (which also includes task messages, downloads, or warnings).

### 5.3. Checking after verification metadata exists

Linux/macOS:

```bash
./gradlew -q clean run
```

Windows PowerShell:

```powershell
.\gradlew.bat -q clean run
```

If actual artifacts match approved checksums, the program still prints:

```text
eldarG
```

Any new artifact without verification metadata will need review; otherwise, in strict mode Gradle reports **missing checksum** and halts rather than blindly trusting the new dependency.

### 5.4. Inspecting generated metadata

Open `gradle/verification-metadata.xml`. Check:

- Entries exist for the modules/artifacts the build actually resolves; not only the main JAR if POM/`.module` metadata are resolved.
- Digests use the `sha256` algorithm with valid component/artifact structure.
- Transitive dependencies/plugins are covered when resolved.
- Gradle-generated `origin` attributes (typically prefixed with `Generated by Gradle`) **do not mean reviewed**.
- If the metadata XML is large, examine why the build pulls many dependencies; do not arbitrarily delete entries before understanding why they exist.

You can inspect the Java application's graph:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

These are **graph and version analysis commands**; they do not check signatures by themselves. Verification runs when artifacts are resolved through Gradle's engine; the same GAV can pull different metadata files/variants depending on Gradle and repository setup.

### 5.5. Safely simulating a checksum mismatch

Perform this only in a **sandbox/copy of the demo**, never altering production verification metadata:

1. Save a backup copy of `verification-metadata.xml`.
2. Locate the `sha256` entry for `commons-lang3-3.14.0.jar`.
3. Change **one hex character** of the expected digest to another hex character, keeping length 64.
4. Run `./gradlew --dependency-verification strict clean run`.
5. Expect Gradle to **stop with a dependency verification failure** showing expected vs actual checksums; the program does not reach printing output.
6. Restore the metadata copy from before the experiment, rather than re-bootstrapping to "accept" the wrong value.

**No need to modify a real JAR** or taint the Gradle cache. In certain versions/configurations, `clean` may still run separately before the resolving task; what matters is confirming that **the artifact cannot be used successfully when the checksum is wrong**, not exact lifecycle log ordering.

**This tests enforcement, not trust origin:** if someone edits both the JAR and the digest to the new JAR's hash and commits it, Gradle still sees them match. Therefore `verification-metadata.xml` must undergo code review/branch protection like a security policy file.

## 6. Bootstrapping combined SHA-256 and PGP

When publishers publish ASCII-armored `.asc` signature files alongside artifacts, Gradle can verify PGP signatures.

Generating metadata for both checksums and signatures:

```bash
./gradlew --write-verification-metadata pgp,sha256 run
```

Or a sequence **prioritizing integrity for every artifact**:

```bash
# Pass 1: generate checksums for artifacts actually resolved
./gradlew --write-verification-metadata sha256 run

# Pass 2: supplement with signature/key info
./gradlew --write-verification-metadata pgp,sha256 run
```

Why two passes? Per Gradle documentation, when bootstrapping PGP + SHA in one shot, Gradle can prioritize signatures and **only auto-generate fallback checksums for artifacts lacking signatures or having ignored keys**. If you want **both strong checksums and PGP** for signed artifacts, bootstrap checksums first, then supplement signatures; inspect the final XML, not just the CLI flags.

**When bootstrapping PGP, Gradle may:**

- Look up `.asc` artifact signatures on the remote repository.
- Download public keys from key servers if needed.
- Add trusted keys/ignored keys based on automatic outcomes.
- Create fallback checksums for artifacts lacking available signatures.
- Record key trust at the group level to shorten the policy.

These automatic entries are **suggestions requiring review**, not proof of trustworthy keys. In particular, when a key is unavailable on servers, an auto-generated `ignored-key` must be investigated rather than used as a default way to ignore failures.

**Limitation:** Gradle currently supports verifying signatures of artifacts published as ASCII-armored `.asc` files on **remote repositories**. Not every module signs artifacts; enabling PGP does not turn an unsigned artifact into a signed one. When `.asc` is absent, policy must rely on **trusted checksums** as a fallback.

## 7. Signature validity does not equal verified signer identity

Basic flow:

```text
Publisher with private key ── signs artifact bytes ──> .asc file
             |
             v
Public key/fingerprint is published
             |
   User verifies via independent trusted source
             |
             v
Gradle has artifact + .asc + public key + verification policy
             |
             v
Checks cryptographic signature + trust policy + checksum if present
             |
         PASS or FAIL
```

**Trusted keys must have identity verified:**

1. Obtain the **full 40-hex-character fingerprint** from an official channel: publisher's website/documentation/release notes/`KEYS` file via a trusted source, or organizationally confirmed records.
2. Compare that fingerprint against the received public key; **do not rely merely on User ID/email/signer name**, as those strings are self-asserted.
3. Define which **group/module** that key is allowed for; do not trust it across all repositories and all modules.
4. Check whether the key was rotated, revoked, or flagged as compromised; trusting a new key requires review.
5. Only after those steps add the fingerprint to `verification-metadata.xml` or keyring/public-key policy.

Gradle requires **full 40-character fingerprints** for `<pgp>` and `<trusted-key>`. Short key IDs are susceptible to collisions; do not copy 8/16-character strings from logs treating them as strong identifiers.

### 7.1. Illustrative `trusted-keys` XML

Gradle's pattern supports trusting public keys at the group/module level:

```xml
<trusted-keys>
    <trusted-key
        id="06D34ED6FF73DE368A772A781063FE98BCECB758"
        group="com.puppycrawl.tools"
        name="checkstyle"/>
</trusted-keys>
```

This is an **illustrative XML snippet placed inside `<configuration>` per Gradle documentation**, not a policy for the Commons Lang 3 demo, and **not a command to trust this fingerprint in your own project**. Only add keys after verifying the fingerprint against the real publisher/artifact.

When trusting by group, scope by `group`, `name`, and even version/artifact per policy. Avoid overly broad global keys: if a publisher's private key is stolen, trusting every artifact under a group amplifies the blast radius.

### 7.2. Wrong signature, wrong key, and missing signature are three different cases

| Situation | Meaning | How to respond |
| --- | --- | --- |
| Has `.asc`, mathematically valid signature, yet **key untrusted** | Publisher/key identity not yet verified | Verify fingerprint independently; only then add trust |
| Has `.asc`, yet signature **does not match artifact** | File or signature is wrong/corrupt/compromised | Halt; investigate repository, checksum, and publisher |
| **No `.asc`** | Publisher may not sign artifacts | Require reviewed checksums as fallback |
| Public key cannot be downloaded | Key server/network/cache/format issue | Try official source, local keyring, refresh key cache per policy |
| Multiple signatures, one fails | Cannot treat the whole artifact as "verified" | Investigate each signature; Gradle checks relevant signatures |

A signature is computed over a digest of the artifact and metadata per PGP mechanics; integrity strength depends on the signing algorithm, so adding SHA-256/SHA-512 checksums is good practice.

## 8. Key servers and keyrings: working reliably on CI

Having every fresh CI runner fetch keys from multiple key servers can be slow or hit network failures. Gradle supports a **public keyring** committed with the project:

- `gradle/verification-keyring.keys` — ASCII-armored public keys, easy to code-review.
- `gradle/verification-keyring.gpg` — binary public keyring, more compact.
- `gradle/verification-metadata.xml` — policy: which keys are trusted for which artifacts/groups.

**A public keyring contains no private signing keys.** Never commit a publisher's private key or passphrase to Git.

Select ASCII format inside `<configuration>` in the XML:

```xml
<keyring-format>armored</keyring-format>
```

This is **an element inserted inside `<configuration>`**, not a standalone XML file. Supported values are `armored` or `binary`.

Export used keys:

```bash
./gradlew --export-keys
```

Or combine when bootstrapping:

```bash
./gradlew --write-verification-metadata pgp,sha256 --export-keys run
```

Gradle may generate both binary and armored formats if `keyring-format` is unspecified; **commit only the chosen format** to avoid two out-of-sync files. With `armored`, check `gradle/verification-keyring.keys`. When a key is absent from the keyring, Gradle usually tries key servers if enabled.

### 8.1. CI that should not contact key servers

Inside `<configuration>`:

```xml
<key-servers enabled="false"/>
```

When using a complete local keyring, this makes CI verify using keys already reviewed in the repository. If a key is missing, the build **fails** rather than automatically fetching from servers. Per Gradle, during **bootstrapping** with metadata generation enabled, disabling key servers may be bypassed to download missing keys — read logs and do not assume bootstrapping is completely offline.

### 8.2. Do not use key servers as a root of trust

A key server is a **public-key distribution channel**, not an authority confirming publisher identity. An attacker can upload a new key bearing a name/email resembling an author. Policy should only trust fingerprints verified with the publisher, never trusting a key merely because a key server returned it.

If a key disappears from key servers yet an authentic public key is obtained from an official source, it can be placed into `.keys`/`.gpg`. Gradle caches "key missing" status for around 24 hours; there is an option:

```bash
./gradlew build --refresh-keys
```

This command retries key lookups; **it does not turn an untrusted key into a trusted one**.

## 9. `strict`, `lenient`, and `off` modes

Gradle has three modes:

| Mode | Behavior | Recommendation |
| --- | --- | --- |
| `strict` (default) | Verification failure fails the build as early as possible | **Default for CI and releases** |
| `lenient` | Build can continue despite verification failures; logs warnings/errors | Only for controlled diagnostics; do not use to gate releases |
| `off` | Disables verification completely | Do not use in trusted builds except approved special cases |

CLI syntax:

```bash
./gradlew --dependency-verification strict build
./gradlew --dependency-verification lenient build
./gradlew --dependency-verification off build
```

Or Gradle-supported property:

```properties
org.gradle.dependency.verification=strict
```

This is **a configuration line for `gradle.properties`**, not an application dependency. System property `-Dorg.gradle.dependency.verification=strict` can be passed when needed.

**Caution:** if CI uses `lenient` or `off` to "temporarily fix" a missing-checksum issue, builds can complete despite verification warnings, nullifying protection. Keep `strict` and add checksums/keys after review instead of bypassing.

### 9.1. Verbose console reporting

Gradle can generate an HTML verification report alongside the summary. On CI, opening HTML files is not always convenient. In `gradle.properties`:

```properties
org.gradle.dependency.verification.console=verbose
```

This setting prints clearer failure details directly to the console; it **does not** alter policy or make errors disappear.

## 10. From bootstrap to a trusted baseline

Bootstrapping is convenient because it resolves many configurations across the build, yet it follows **trust on first use (TOFU)**: recording current bytes.

An onboarding workflow should include:

1. **Pin the Gradle Wrapper** and source repositories; restrict public repos for internal groups with content filtering where appropriate.
2. Run `./gradlew --write-verification-metadata sha256 build` or tasks covering all modules to protect.
3. If PGP is desired, also run `./gradlew --write-verification-metadata pgp,sha256 build`; inspect keyrings.
4. Open `gradle/verification-metadata.xml` and review every added entry, especially sensitive modules/plugins.
5. Verify artifact/POM sources via official publishers, approved repositories, independent release checksums/signatures, or internal processes.
6. Verify trusted PGP fingerprints **via an independent channel**, reviewing group/module scope.
7. Investigate `ignored-key`, unsigned artifacts, and checksum fallbacks; do not auto-trust everything.
8. Per review procedure, update `origin` from `Generated by Gradle` to `Verified` once genuinely cross-checked; document reason/source appropriately.
9. Commit `verification-metadata.xml` and the chosen public keyring to Git with peer review/branch protections.
10. Run clean CI in **strict** mode across all organizationally permitted test/build/publish tasks.
11. Establish an update process whenever dependencies, versions, plugins, or repositories change.

**Never bootstrap against a known suspect source.** If a security alert involves the repository/credentials in use, halt to investigate and verify artifacts outside that context before accepting checksums.

### 10.1. Previewing changes

Gradle supports previewing:

```bash
./gradlew --write-verification-metadata sha256 help --dry-run
```

Per documentation, instead of overwriting `verification-metadata.xml`, Gradle creates `gradle/verification-metadata.dryrun.xml` for review. **`--dry-run` does not execute task actions**, so it misses dependencies resolved only during execution; treat this as a helpful preview, not proof that every dependency has a hash.

### 10.2. Updating does not reset the entire policy

`--write-verification-metadata` is **incremental**: existing entries are normally retained while new ones are added. After a dependency update:

- Check the Git diff for **new modules, new versions, new artifact metadata, and new trusted keys**.
- Remove obsolete old entries once confirmed unused by any workflow; Gradle cannot reliably know which entries are "obsolete."
- Independently verify new checksums/keys; do not automatically mark every `Generated by Gradle` as `Verified`.
- Keep the same checksum/signature parameters across bootstraps to avoid inconsistent policies.
- If evaluating a completely fresh policy, do it on a separate copy/branch rather than deleting production metadata before review.

A plugin pulling in many transitive dependencies is normal; a long XML file is not a reason to skip verification metadata.

## 11. When verification fails: three critical kinds of evidence

### 11.1. Missing verification entry

Example error (paraphrased, not copied verbatim from logs):

```text
Dependency verification failed:
  artifact commons-logging-1.2.jar
  no checksum/signature verification metadata
```

This can occur when adding a direct/transitive dependency, enabling IDE sources/Javadoc downloads, or when a plugin resolves a dependency in a task action.

**Resolution:**

1. Identify the exact new module GAV and artifact filename.
2. Trace which dependency/plugin/version brings it in (`dependencies`, `dependencyInsight`).
3. Confirm the repository and publisher are trustworthy.
4. Generate the new entry via bootstrapping or add it manually from official checksums.
5. Review the diff and re-run CI strict.

Do not immediately pick `off` or add broad `<trusted-artifacts>` to bypass the check.

### 11.2. Checksum mismatch — expected differs from actual

```text
Artifact: example-lib-1.0.jar
Expected SHA-256: (value in policy)
Actual SHA-256:   (value Gradle computed)
```

This is a **conceptual report example**, not a real artifact digest.

Possible causes: tampered artifact/cache, mirror returning different bytes, publisher republishing the same version, artifact served from a different repo, POM differing in newlines/timestamps, or a security incident.

**Safe response order:**

1. **Halt release/CI** and preserve logs, GAV, repository origin, and expected/actual checksums.
2. Compare bytes/checksums against the trusted publisher or official release checksums via an independent channel.
3. Check whether repository order, mirror, proxy, cache, or metadata redirects changed.
4. If compromise is suspected, quarantine the artifact and notify repository owners/security team.
5. Only after confirming the alternate artifact is legitimate, update policy with review.
6. Re-run strict and appropriate execution tests.

**Do not automatically run `--write-verification-metadata sha256` to immediately accept "actual"**: doing so can turn a swapped artifact into a valid baseline. `--refresh-dependencies` can recheck resolution metadata/artifacts per policy, yet **does not** prove the download source is safe and does not necessarily redownload all bytes.

### 11.3. Untrusted or mismatched PGP signature

**Untrusted signature:** the mathematical signature may be valid, yet the key is not marked trusted. Verify the full fingerprint through official publisher channels before adding a `trusted-key`/`pgp` entry.

**Signature mismatch:** the artifact and `.asc` do not match or were signed improperly; investigate first. If you verify a legitimate publisher published a broken signature on a mirror or a POM had whitespace altered, you can add an **artifact-level ignored key** paired with a **reviewed strong checksum**; do not globally ignore keys and accidentally weaken verification across many modules.

Some publishers rotate keys. Look for publisher key-rotation announcements, compare full fingerprints, and scope by group/module; never trust a new key merely because Gradle prints "signed by key X."

## 12. Ignored keys and trusted artifacts: understanding exception risks

Gradle provides configuration blocks for difficult real-world cases:

- `<ignored-keys>`: ignores a signing key within the configured scope; if no other valid signature remains, **a checksum must exist** to verify the artifact.
- `<trusted-artifacts>`: exempts matching artifacts by group/name/version/file **from verification**; convenient, yet creates an unprotected gap.
- `<verify-metadata>false</verify-metadata>`: verifies only artifacts, skipping POM/Ivy/`.module` checks — weakening dependency graph protection.
- `resolutionStrategy.disableDependencyVerification()`: disables verification for a specific configuration; Gradle warns, and it is not a checksum fix.
- `--dependency-verification lenient/off`: alters enforcement for the whole build run.

These tools exist for compatibility with specialized workflows, **not as standard fixes for mismatches**. Exceptions require: minimal scope, justification, owner, review expiration, independent origin proof, and testing.

### 12.1. Prefer checksum fallbacks over trusting entire sources

For example, a publisher does not sign Javadoc/sources. Per Gradle, these can still be verified when an IDE resolves them. A team might be tempted to wildcard-trust all `*-sources.jar` and `*-javadoc.jar`. That **skips verification for those files**, without proving they are safe. If integrity is needed, record proper checksums per artifact instead of wildcard-trusting.

Even with a well-managed internal repository, avoid defaulting to `trust group=com.company` for all artifacts; internal repos and credentials can still be compromised.

## 13. Dependency locking complements, not replaces, verification

Suppose the dependency graph has:

```text
application
  └─ lib-a:1.0
       └─ lib-b:2.0
```

- **Locking** controls the resolved module/version (e.g., holding `lib-b:2.0`).
- **Verification** controls the bytes of `lib-b-2.0.jar` and accompanying metadata if configured.

The same `2.0` version can still be republished with different bytes; locking will not detect it. Conversely, verification does not block a valid update PR from changing versions per policy if the new checksum is also approved; locking forces explicit confirmation of graph versions.

Sensible deployment strategy:

1. Use explicit versions/constraints and dependency locking on configurations needing reproducibility.
2. Use strict dependency verification to ensure bytes/signing keys are reviewed.
3. Use repository content filters to protect private groups.
4. Use dependency vulnerability scanning to detect CVEs/advisories.
5. Use Wrapper checksum verification for the build tool itself.
6. Require CI code review on lockfile and `verification-metadata.xml` changes **in the same PR**.

Do not treat Gradle dependency verification as a full malware scanner or SCA database.

## 14. Wrapper and signing plugin are two separate layers

### 14.1. Wrapper distribution

`gradle/wrapper/gradle-wrapper.properties` can contain `distributionSha256Sum` to verify the **Gradle distribution ZIP** on initial Wrapper download. The value must come from **official Gradle release checksums** for the exact distribution chosen. `gradle-wrapper.jar` also requires separate provenance/checksum verification.

Do not treat `gradle/verification-metadata.xml` as sufficient to protect `gradlew`/`gradle-wrapper.jar`: they run **before** Gradle runs dependency verification.

### 14.2. Signing artifacts when you are the publisher

Gradle's `signing` plugin and `maven-publish` can be used **on the producer side** to sign artifacts you publish. Dependency verification is on **the consumer side**, checking signatures/bytes of downloaded artifacts.

**Do not confuse:**

- Publishers hold private keys for signing; private keys/passphrases must stay in secure storage.
- Consumers only need **public keys** and trust policies to verify.
- Adding the `signing` plugin to a consumer application **does not enable dependency verification**.
- Having `.asc` beside an artifact **does not** mean the consumer verified the signer's key.

## 15. CI/CD: from baseline to enforcement

A pipeline should use a **verified Gradle Wrapper** and build only in strict mode. Core example commands (Linux/macOS):

```bash
./gradlew --version
./gradlew --dependency-verification strict clean test
./gradlew --dependency-verification strict build
```

In Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat --dependency-verification strict clean test
.\gradlew.bat --dependency-verification strict build
```

`test`/`build` are valid in section 5's demo because `application` applies the Java plugin. In another build, use the actual tasks present in that project.

**Deployment recommendations:**

- Commit `gradle/verification-metadata.xml` and the public keyring if using PGP.
- Do not bootstrap or write verification metadata automatically in **production build jobs**. Dependency-upgrade PRs run in a separate reviewed workflow.
- Enforce `strict` in CI jobs; policy XML and lockfiles must not be modified automatically in main jobs.
- Protect credentials for artifact repositories and key servers; use HTTPS/proper allowlists.
- Check full fingerprints against trusted sources before adding trusted keys, never relying on displayed emails.
- To reduce network calls to key servers, use a reviewed public keyring + disable key servers.
- On failure, archive logs/HTML verification reports as audit artifacts (per policy) instead of switching to `off`.
- Run diverse tasks (unit, integration, custom packaging) to catch dependencies resolved only at execution time.
- When changing Gradle Wrapper/plugin versions, review newly relevant metadata, especially plugin build dependencies.

### 15.1. Difference between clean, cache, and integrity

`clean` deletes outputs in the project build directory; **it does not delete the entire Gradle dependency cache**. Running Gradle with an existing cache still enforces verification policy when artifacts pass through the engine, yet do not treat "CI passed" on a warm cache as proof a fresh repository works.

To test a fresh environment, use a separate test runner or `GRADLE_USER_HOME` with proper network/permissions; avoid wiping other users' caches. When needing to verify an actual artifact, compute SHA-256 outside Gradle on **the exact sourced file** and compare against official sources. Never tamper with the cache to make a build "pass."

## 16. Practical troubleshooting table

| Error/symptom | Possible cause | Safe resolution |
| --- | --- | --- |
| `Dependency verification failed: missing checksum` | New module/plugin/transitive/source/POM lacks an entry | Verify GAV, repo, publisher; add checksum after review |
| Expected SHA differs from Actual SHA | Artifact or metadata bytes differ from baseline | Halt release, investigate cache/repo/publisher; do not auto-accept |
| Artifact has valid signature, yet key is untrusted | Fingerprint not yet trusted in policy | Verify fingerprint via independent publisher channel |
| PGP signature mismatch | Bad signature/corrupt file/mirror or compromise | Quarantine; verify artifact and `.asc` from official source |
| Key server timeout or key unavailable | Network, missing-key cache, publisher did not publish key | Use verified public keyring; try `--refresh-keys` when appropriate |
| No `.asc` | Publisher does not sign files | Use reviewed SHA-256/SHA-512 as fallback |
| Bootstrapping generates many `ignored-keys` | Keys unfetchable or signatures failed | Investigate each key; do not treat ignored as trusted |
| CI passes despite verification warnings | `lenient`/`off` or configuration exemption active | Switch CI to strict; remove unnecessary bypasses |
| Very large XML | Records transitive dependencies, POMs, plugins, metadata | Review/prune old entries with justification; do not hastily disable metadata |
| Build fails right after dependency upgrade | New version/artifacts not yet trusted | Open update PR; review metadata and locking diffs |
| New Gradle plugin fails verification | Plugin resolution is inside verification scope | Verify plugin ID/publisher/marker/dependencies; update metadata |
| Sources JAR downloaded by IDE triggers error | Sources/Javadocs must also be verified | Add hashes; do not wildcard-trust by habit |
| Same GAV yet different artifacts across mirrors | Repo mirrors differ in metadata bytes/artifact timestamps | Verify both origins before using `also-trust` |
| Multiple valid checksums needed for one artifact | Publisher legitimately released alternate bytes | Only after investigation, add reviewed `also-trust`; avoid blind widening |
| SNAPSHOT module keeps changing | Changing dependencies lack the same protection as static artifacts | Restrict snapshots for releases; use fixed versions |
| Task downloads file via `curl` without verification error | Download bypasses Gradle dependency management | Add separate verification or switch to proper dependency resolution |
| Wrapper ZIP/JAR replaced yet dependency verification passes | Wrapper lies outside that protection scope | Use `distributionSha256Sum` and Wrapper JAR validation |
| Security scanner flags CVE despite checksum pass | Byte-correct artifact still contains vulnerability | Update library, run SCA, tests, and security policy |
| Key rotation causes failure | Publisher changed signing key | Verify announcement and new full fingerprint; update trust scope |
| `--write-verification-metadata` temporarily clears error | Wrote "actual" as the new baseline | Review independently, revert if unverified, do not auto-commit |

## 17. Self-check exercises

1. **SHA-256 hash matches yet artifact origin is unknown: should you trust it?** Not enough. A hash only proves a match against a baseline; check which publisher/trusted source that baseline came from.
2. **Valid PGP signature from a key bearing the publisher's email: is the publisher verified?** No. Names/emails can be forged; verify the full fingerprint via official channels.
3. **Why cannot `--write-verification-metadata sha256` replace security review?** Because it records the checksum of whatever artifact currently sits in the repo/cache, which could already have been replaced.
4. **If `org.apache.commons:commons-lang3:3.14.0` is changed to another version without updating the lockfile, what happens?** Resolution/locking may fail or select a version per policy; checksum metadata for the new version still requires separate review.
5. **Why can an altered POM be dangerous even if the direct JAR is unchanged?** The POM can alter the dependency graph, pulling in an unwanted transitive artifact.
6. **Are Gradle plugins checked?** Yes, when resolved via Gradle dependency management/plugin resolution within verification scope.
7. **If a PGP key server fails to return a key, should you add any fingerprint from the error into `trusted-keys`?** No. Identity must be verified; a local public keyring can be used.
8. **If artifacts are signed with your company's private key, must the private key be committed to consumers?** No. Consumers only commit reviewed public keys/fingerprints; private keys stay in publisher signing infrastructure.
9. **CI uses `--dependency-verification lenient`: will a verification failure definitely fail the job?** No. Set `strict` to gate artifacts.
10. **Can `verification-metadata.xml` replace the Wrapper's `distributionSha256Sum`?** No. The Wrapper runs before dependency verification.
11. **A library has both a PGP signature and SHA-256; why check both?** Signatures verify an authenticated signing source; strong SHA-256 detects byte alterations using a modern digest algorithm.
12. **Are local artifacts compiled by project tasks checked by this dependency verification mechanism?** Not like externally downloaded dependencies; build outputs require separate testing/caching/reproducibility controls.

## 18. Real-project adoption checklist

- [ ] Gradle Wrapper is pinned and its distribution checksum / Wrapper JAR are verified separately.
- [ ] `gradle/verification-metadata.xml` exists and is committed via code review.
- [ ] `verify-metadata` is enabled, hashes use SHA-256 or SHA-512; MD5/SHA-1 are not used as primary protection.
- [ ] CI/releases run in **strict** mode, not keeping `lenient`/`off` as defaults.
- [ ] Direct/transitive dependencies, plugins, and POM/`.module` files are covered by bootstrap/CI workflows.
- [ ] Baseline checksums were independently reviewed; `Generated by Gradle` is not automatically treated as `Verified`.
- [ ] PGP trusted keys use verified full fingerprints and narrow scopes.
- [ ] When using PGP, the public keyring is stored safely without private keys.
- [ ] When artifacts lack `.asc`, verified strong checksums serve as fallback.
- [ ] `ignored-key`/`trusted-artifacts`/verification exemptions have documented justification, owner, and clear bounds.
- [ ] Repositories/credentials/content filtering are protected against dependency confusion.
- [ ] Dependency upgrades updating locking/verification metadata are reviewed in the same workflow.
- [ ] CI does not auto-accept new checksums when verification fails.
- [ ] A playbook exists for checksum or signature mismatches, preserving evidence and escalation paths.
- [ ] Tested on clean runners and full task sets; not relying solely on local caches.
- [ ] SCA/SBOM/vulnerability scanning is in place since verification does not scan CVEs.

## 19. Core takeaways

- **Checksums** verify artifact bytes match approved values; **PGP signatures** verify which key signed an artifact; **fingerprint trust** decides whom you trust.
- **`gradle/verification-metadata.xml`** is a build-wide policy enabled automatically when present.
- **`--write-verification-metadata sha256`** bootstraps hashes; **`pgp,sha256`** adds signatures. Review rather than auto-trust.
- **`strict`** actually blocks builds on verification failures; `lenient` and `off` weaken enforcement.
- **POM/`.module` files also require verification**, not just JARs.
- **Public keyrings** can be committed so CI depends less on key servers; private keys never belong in consumer repositories.
- **Dependency locking** selects versions, while **dependency verification** checks bytes/keys of received artifacts; the two complement each other.
- **Gradle Wrapper and files fetched outside the dependency engine** require separate integrity mechanisms.
- On mismatch, **investigate the source** rather than regenerating checksums to silence warnings.

## Official documentation

- [Gradle — Verifying Dependencies / Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): SHA/PGP config, bootstrapping, modes, scope, trusted keys, keyrings, and troubleshooting.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html): integrity, provenance, and supply-chain security model.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): `distributionSha256Sum` and Wrapper JAR verification.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking versions and differences from checksum verification.
- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): integrity of Gradle distributions and dependencies.
- [Gradle — Declaring Repositories Basics](https://docs.gradle.org/current/userguide/declaring_repositories_basics.html): repository origins, scope of plugin/project repositories.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): graph, transitive dependencies, and `dependencyInsight`.
