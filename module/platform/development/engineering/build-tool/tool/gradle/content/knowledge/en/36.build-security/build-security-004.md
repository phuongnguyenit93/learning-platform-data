# Combining Wrapper Checksums, Dependency Verification, and Locking in Gradle

## 1. Goal: Right Version, Right Data, Right Tool

A Java Gradle build can be altered from three independent directions:

1. **The build tool is changed**: the Gradle Wrapper downloads a different distribution ZIP than the release you intended to use; or `gradle-wrapper.jar` is modified directly inside the repository.
2. **Artifact bytes are swapped**: a Maven repository, proxy, or cache returns a different JAR/POM under the exact same `group:name:version`.
3. **The version graph shifts**: dynamic versions, version ranges, platforms/BOMs, constraints, or transitive dependencies cause the same source code to resolve different versions over time.

Three complementary controls:

- **Gradle Wrapper checksum** pins a specific Gradle release, using `distributionSha256Sum` to verify the **downloaded Gradle distribution ZIP**. You must **separately verify the Wrapper JAR** because this JAR runs before Gradle.
- **Dependency verification** compares SHA-256 checksums or PGP signatures of external dependency artifacts/metadata against reviewed values in `gradle/verification-metadata.xml`.
- **Dependency locking** records actually resolved versions in `gradle.lockfile` and forces subsequent resolutions to honor that lock state.

If a JAR keeps the same version while its bytes are replaced, **locking will not detect it**. If a dynamic selector picks a new version with a valid JAR checksum, **verification does not replace locking**. If `gradle-wrapper.jar` itself is malicious, controls running *after* it cannot sufficiently protect you.

This lesson belongs to **Build Tool Gradle → Build Security**. You will learn how to implement all three layers from scratch on a Java 17+ project using Gradle Groovy DSL, review trust metadata, commit files, upgrade safely, and diagnose supply-chain errors.

### 1.1. Map of Protection Layers

| Control | Primary File/State | What Is Verified | When | Limitations |
| --- | --- | --- | --- | --- |
| Wrapper ZIP checksum | `gradle/wrapper/gradle-wrapper.properties` | Gradle distribution `gradle-9.9.0-bin.zip` | When the distribution is not yet downloaded and the Wrapper fetches it | Does not automatically rehash cached distributions every run; does not verify the Wrapper JAR |
| Wrapper JAR validation | Hash/signature from official Gradle release and CI check | `gradle/wrapper/gradle-wrapper.jar` | **Before** running an untrusted Wrapper; when the JAR changes | Does not evaluate build scripts/plugins |
| Dependency verification | `gradle/verification-metadata.xml` | JARs, POMs, module metadata, plugin artifacts resolved via Gradle engine | When resolved artifacts are used/checked | Does not pin version graph; does not replace CVE scanning |
| Dependency locking | Per-project `gradle.lockfile` | Resolved versions of modules and transitive graph | When resolving configurations with locking enabled | Does not hash artifact bytes; does not automatically lock every plugin DSL request |

**Security rule:** a checksum is only valuable if the **expected checksum comes from an authenticated source and has been reviewed**. Generating a hash from an already-compromised artifact and accepting it creates a "valid" malicious baseline.

## 2. Threat Model: Why All Three Are Needed

### 2.1. Attack on the Gradle Distribution

In `gradle/wrapper/gradle-wrapper.properties`:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
```

This URL pins a release, but if traffic or a mirror is tampered with, the received ZIP may not have the right bytes. `distributionSha256Sum` makes the Wrapper reject a downloaded ZIP whose SHA-256 differs from the pinned value.

**Note:** `distributionSha256Sum` only checks the distribution ZIP **when downloading is needed**. If the machine already has a cached distribution marked valid by the Wrapper, it does not promise to rehash every installed file on each invocation. Protecting Gradle User Home and CI caches remains important.

### 2.2. Attack on the Wrapper JAR

`gradle-wrapper.jar` is executable Java code running **before** the Gradle ZIP version. If an attacker replaces the JAR, the malicious JAR can search for credentials, execute unintended code, or even bypass the ZIP check. Therefore, you must validate the JAR **independently** of the distribution checksum.

### 2.3. Artifact Swapped While Version Remains Unchanged

Suppose the team locked `org.apache.commons:commons-lang3:3.17.0`. If a repository or cache returns a different JAR under the exact same coordinates, the lockfile still sees version `3.17.0` and **does not detect altered contents**. Verification metadata storing approved SHA/PGP allows comparing bytes.

### 2.4. Dynamic Version Changes Despite a Valid JAR

Example (only to explain version selectors, not a real module):

```groovy
dependencies {
    implementation 'com.example:sample-api:2.+'
}
```

Today this resolves `2.4`; tomorrow `2.5`. Both JARs may be signed or have valid checksums. The lockfile decides which version has been approved for each configuration. Do not conflate **"right bytes for version X"** with **"whether X may be upgraded to Y."**

### 2.5. Coverage Limits

These three mechanisms do not eliminate all risks on their own:

- A publisher can release an authentic JAR that still contains a CVE.
- A cryptographically valid PGP signature does not guarantee the signing key was not compromised.
- A malicious PR can edit both dependency coordinates and expected hashes in the XML if code review is weak.
- Trusted build scripts, init scripts, `buildSrc`, included builds, and plugins can run arbitrary code at configuration time.
- Source code review, CI isolation, dependency vulnerability scanning, repository allowlists, secrets protection, and SBOMs remain necessary depending on risk level.

## 3. Implementation Order: Protect Before Running

```text
New checkout / pull request
       |
       +-- Review gradlew + gradlew.bat
       +-- Review gradle-wrapper.properties: distributionUrl, pinned SHA
       +-- Verify gradle-wrapper.jar using official independent checksum/signature
       +-- Inspect settings/build scripts, buildSrc/included build logic
       |
       v
Run a trusted Wrapper
       |
       +-- Download Gradle distribution ZIP if absent
       +-- Compare ZIP SHA-256 to distributionSha256Sum
       |
       v
Gradle resolves plugin and project dependencies
       |
       +-- Dependency verification compares artifact/metadata hashes or signatures
       +-- Dependency locking enforces resolved versions
       |
       v
Compile, test, package, release according to CI policy
```

**Do not run `./gradlew` on an untrusted checkout just to "generate a checksum for it."** For external repositories, inspect the Wrapper before letting an IDE auto-import/sync, since IDE sync can also execute Gradle build logic.

## 4. Wrapper Files and Pinning the Distribution SHA-256

### 4.1. Files to Commit

```text
project/
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

- `gradlew` and `gradlew.bat` invoke the Wrapper JAR.
- `gradle-wrapper.jar` bootstraps the distribution.
- `gradle-wrapper.properties` holds the URL, base directories, and SHA-256 if configured.
- The distribution ZIP is cached in Gradle User Home (`~/.gradle/wrapper/dists` in common configurations), not in the application JAR.
- Developers and CI should use the **verified Wrapper** rather than an arbitrary global Gradle installation of unknown version/provenance.

A properties file after running the `wrapper` task contains properties like:

```properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

This is **not yet the final configuration** because it has no SHA. You must add `distributionSha256Sum` with the exact **64 hex characters** obtained from the trusted publisher. This lesson uses Gradle **9.9.0-bin.zip**; `all.zip` is a different file with a different checksum.

### 4.2. Official SHA Sources

Gradle publishes hashes at:

- https://gradle.org/release-checksums/
- https://services.gradle.org/distributions/gradle-9.9.0-bin.zip.sha256

The returned checksum is typically a single-line SHA-256. In high-threat-model environments, cross-check the hash against **independently verified release checksums**, release signatures, and trusted source control. Fetching an artifact and its hash from the same compromised source does not establish trust on its own.

### 4.3. Generating the Wrapper from Trusted Gradle on Linux/macOS

Below is a **real** command that fetches the checksum, validates its format, and passes it to `gradle wrapper`. It requires a `gradle` installation already trusted by the team, rather than using the JAR from an unverified checkout.

```bash
sha=$(curl -fsSL \
  https://services.gradle.org/distributions/gradle-9.9.0-bin.zip.sha256 |
  tr -d '\r\n')
printf '%s\n' "$sha" | grep -Eq '^[0-9a-fA-F]{64}$' || exit 1

# Cross-check the checksum with official release checksums before using.
gradle wrapper \
  --gradle-version 9.9.0 \
  --distribution-type bin \
  --gradle-distribution-sha256-sum "$sha"
```

After the command, verify the actual file:

```bash
grep -E '^(distributionUrl|distributionSha256Sum)=' \
  gradle/wrapper/gradle-wrapper.properties
```

**There are no fabricated checksums in this lesson**: the real value is fetched and written by the command. Never copy a "similar-looking" hash or take the SHA of a different ZIP.

If the pre-installed Gradle is an older version, the Gradle Wrapper docs explain that you may need to run the `wrapper` task a second time to synchronize the Wrapper JAR/scripts when upgrading. The safest approach is to use a **trusted Gradle 9.9.0 installation** and validate the JAR afterward.

### 4.4. Windows PowerShell

```powershell
$sha = (Invoke-RestMethod -Uri 'https://services.gradle.org/distributions/gradle-9.9.0-bin.zip.sha256').Trim()
if ($sha -notmatch '^[0-9a-fA-F]{64}$') {
    throw 'Checksum response is not a SHA-256 hex value'
}

# Cross-check the SHA-256 with official release checksums.
gradle wrapper --gradle-version 9.9.0 --distribution-type bin --gradle-distribution-sha256-sum $sha
```

`$sha` is a PowerShell variable; the command differs from Bash `sha=$(...)`. Run it at the reviewed project root.

### 4.5. Distinguishing Download Checksum vs. JAR Checksum

The `distributionSha256Sum` of the ZIP is **not** the hash of `gradle-wrapper.jar`. The two files have different formats/paths:

| Artifact | Official Checksum |
| --- | --- |
| `gradle-9.9.0-bin.zip` | `gradle-9.9.0-bin.zip.sha256` |
| `gradle-9.9.0-wrapper.jar` | `gradle-9.9.0-wrapper.jar.sha256` |

**Both** must be checked. The Wrapper JAR does not self-verify before running.

## 5. Checking `gradle-wrapper.jar` Before Use

### 5.1. Linux/macOS

Example for the Wrapper JAR of the exact Gradle 9.9.0 release:

```bash
expected=$(curl -fsSL \
  https://services.gradle.org/distributions/gradle-9.9.0-wrapper.jar.sha256 |
  tr -d '\r\n')

if command -v sha256sum >/dev/null 2>&1; then
  actual=$(sha256sum gradle/wrapper/gradle-wrapper.jar | cut -d ' ' -f1)
else
  actual=$(shasum -a 256 gradle/wrapper/gradle-wrapper.jar | cut -d ' ' -f1)
fi

if [ "$expected" != "$actual" ]; then
  echo 'Wrapper JAR checksum mismatch' >&2
  exit 1
fi
echo 'Wrapper JAR checksum OK'
```

When `expected` and `actual` match, the command prints:

```text
Wrapper JAR checksum OK
```

This is a **conditional** output, not proof you already ran validation on a real repository. If the JAR is from a different version, compare against the official checksum of that corresponding version before changing anything.

### 5.2. PowerShell

```powershell
$expected = (Invoke-RestMethod -Uri 'https://services.gradle.org/distributions/gradle-9.9.0-wrapper.jar.sha256').Trim().ToLowerInvariant()
$actual = (Get-FileHash .\gradle\wrapper\gradle-wrapper.jar -Algorithm SHA256).Hash.ToLowerInvariant()

if ($expected -ne $actual) {
    throw 'Wrapper JAR checksum mismatch'
}
Write-Output 'Wrapper JAR checksum OK'
```

If the JAR hash does not match, **do not change `expected` to `actual`**. Check for version mismatches, JAR release signatures, binary provenance, and trusted sources.

### 5.3. CI Validation and PGP Signatures

Gradle publishes Wrapper JAR signatures and SHA checksums. You can verify the detached PGP signature against a release signing key whose fingerprint you have verified. Never trust a public key merely because you downloaded it from a key server with a name resembling the publisher.

In GitHub Actions, **`gradle/actions/setup-gradle` v4+** performs Wrapper JAR validation per the Gradle docs. Even so, reviewers must inspect `gradlew`, `gradlew.bat`, `gradle-wrapper.properties`, and build scripts: CI JAR validation does not review any other code.

### 5.4. First-Download Condition

The Gradle Wrapper only checks the ZIP SHA when the distribution is not yet downloaded/cached according to the Wrapper mechanism. Once a distribution has been verified and extracted, it is reused in subsequent invocations; therefore:

- Do not think `distributionSha256Sum` means "rehash every distribution file on every build."
- Protect Gradle User Home and remote/shared CI caches.
- Do not modify/delete all machine caches just to prove a command ran; when testing bootstrap in CI, use a fresh/isolated Gradle User Home with an appropriate policy.
- If the Wrapper reports a distribution checksum mismatch, investigate the mirror/network/URL and expected hash via a trusted channel; do not disable the check.

## 6. Dependency Verification — Protecting Artifacts and Metadata

### 6.1. Scope

Gradle dependency verification checks artifacts from the dependency engine, including JARs, ZIPs, POMs, Gradle Module Metadata, Ivy descriptors, plugin artifacts (including plugins in the plugin DSL, per resolution scope), and some advanced resolution APIs.

An external module can have multiple artifacts/metadata. A modified Maven POM can introduce new transitive dependencies into the graph even if the main JAR has not changed; metadata verification therefore has real value.

**Limitation per Gradle docs:** locally generated artifacts and changing dependencies like SNAPSHOTs are not protected the same way as immutable artifacts. Do not claim dependency verification checks every file Gradle touches.

### 6.2. Where Does `verification-metadata.xml` Live?

```text
project/
├── settings.gradle
├── build.gradle
└── gradle/
    ├── verification-metadata.xml
    └── wrapper/
        ├── gradle-wrapper.properties
        └── gradle-wrapper.jar
```

Once `gradle/verification-metadata.xml` exists, Gradle enables verification automatically. The default mode per docs is **strict**: if an artifact lacks expected metadata or has a wrong checksum/signature, the build can fail.

In a multi-project Gradle build, verification metadata at the root applies to subprojects and `buildSrc`. When the main build uses `includeBuild`, the docs state that the current/main build's verification metadata governs the composite invocation; an included build's own verification metadata may be ignored when included, though used when running that build **standalone**.

### 6.3. How SHA-256 and PGP Differ

| Method | Proves | Does Not Prove |
| --- | --- | --- |
| SHA-256 | Artifact bytes match an approved digest. | That the initial baseline SHA came from a good source or trusted publisher. |
| PGP signature | File has a signature matching a trusted public key. | That the key was not compromised; that the signer could not publish vulnerable code. |
| Both | Integrity and provenance can be cross-checked in layers. | That the artifact is completely safe or CVE-free. |

Prefer SHA-256/SHA-512 over MD5/SHA-1. With PGP, review the key fingerprint/publisher identity; never auto-trust simply because a signature is cryptographically valid.

### 6.4. Bootstrapping Checksum Metadata

After verifying the Wrapper, run:

```bash
./gradlew help --write-verification-metadata sha256 \
  --console=plain
```

Windows:

```powershell
.\gradlew.bat help --write-verification-metadata sha256 --console=plain
```

Gradle creates/updates `gradle/verification-metadata.xml`. Generation can resolve artifacts of root/subprojects/plugins/`buildSrc`/included builds via Gradle's mechanism; which artifacts actually appear depends on the build/plugins/configuration and invocation. Inspect the resulting file rather than assuming every dependency in every task execution is covered if special configurations were not resolved.

To include signature metadata:

```bash
./gradlew help --write-verification-metadata sha256,pgp \
  --console=plain
```

Gradle can record trusted/ignored signing keys during bootstrap. If signatures are unavailable, checksum fallback may be used. **Never automatically trust a signing key just because Gradle found it on a public key server.**

### 6.5. Trust-on-First-Use — The Most Dangerous Mistake

`--write-verification-metadata` records the state of artifact bytes at **bootstrap time**. If a repository is already compromised, the tool can record the checksum **of the tampered artifact**. Hence generation **is not a security certification**.

Post-generation review process:

1. List newly added direct/transitive artifacts and plugin artifacts/metadata.
2. Check repositories against the allowlist and trusted mirrors.
3. Verify hashes of critical releases against independently verified publisher checksums/signatures.
4. When using PGP, verify the signing key fingerprint; do not trust keys by displayed email alone.
5. Review `git diff -- gradle/verification-metadata.xml`, including changes to trusted keys, ignored keys, trust regexes, and metadata policy.
6. Do not add broad `trusted-artifacts` wildcards to silence failures en masse.
7. Commit only after the reviewer understands provenance; CI only **enforces**, it does not auto-approve new baselines.

### 6.6. Verification Modes

| Mode | Behavior | Recommendation |
| --- | --- | --- |
| `strict` (default) | Verification failure stops the build as early as possible. | Default for CI/release. |
| `lenient` | Logs errors but allows the build to continue. | Controlled short-term diagnostics only. |
| `off` | Skips verification. | Never use to "fix" a supply-chain incident. |

Strict check command:

```bash
./gradlew build --dependency-verification strict \
  --console=plain
```

Fragment during temporary investigation (should not be used as a release gate):

```bash
./gradlew build --dependency-verification lenient \
  --console=plain
```

To show more detailed verification errors, you can add to `gradle.properties`:

```properties
org.gradle.dependency.verification.console=verbose
```

An HTML verification report may be generated on failure, with the path printed by Gradle. Do not print secrets or private artifact contents into public CI logs when sharing reports.

### 6.7. Exceptions and Pitfalls to Avoid

- Disabling metadata verification weakens defense against modified POM/module metadata.
- Marking an entire artifact group as fully trusted can bypass checksums for the whole group.
- `--dependency-verification off`, ignored keys, or broad trusted rules create false security.
- Do not assume `--refresh-dependencies` resolves checksum mismatches; that flag rechecks remote metadata/artifacts, **it does not prove the remote is trusted**.
- Dependency verification does not replace vulnerability/license scanning or source review.
- A dependency with a fixed version whose artifact is corrupt will fail if the expected hash differs; that is a **feature**, not a "broken cache requiring disabling verification."

## 7. Dependency Locking — Fixing the Resolved Version Graph

### 7.1. Why Declaring Versions Is Not Enough

Gradle resolves a configuration from direct dependencies, BOM/platform constraints, transitive dependencies, dependency substitutions, and conflict resolution. A version catalog only centralizes **declared coordinates**; it does not persist the actual resolved versions of every transitive artifact.

Locking records **selected versions** per resolvable configuration so a subsequent build under the same lock state cannot silently pick a new graph.

### 7.2. Enabling Locking in Groovy DSL

In `build.gradle`:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

This applies to **the project being configured**. Unresolvable dependency buckets like `implementation` have no standalone lock state; `compileClasspath`, `runtimeClasspath`, and `testRuntimeClasspath` are examples of resolvable configurations.

In a multi-project build, apply locking to each project needing protection via a convention plugin or explicit configuration. Do not assume root `lockAllConfigurations()` automatically propagates into all included builds.

### 7.3. Generating `gradle.lockfile`

```bash
./gradlew dependencies --write-locks --console=plain
```

This command writes lock state for configurations that have locking enabled and were resolved. In a single-project build, the file is typically:

```text
project/
└── gradle.lockfile
```

In a multi-project build, each project has its own lockfile such as `app/gradle.lockfile` and `core/gradle.lockfile`. Running `./gradlew dependencies` at the root **does not automatically run** `:app:dependencies` and `:core:dependencies`; you must resolve each project/configuration in scope.

A line in a generated lockfile has the **form**:

```text
org.apache.commons:commons-lang3:3.17.0=compileClasspath,runtimeClasspath,testCompileClasspath,testRuntimeClasspath
```

This is an example of **one structural line**, not a guarantee that the entire real file has that exact order/set of configurations. Gradle writes other transitive/JUnit entries per the actual graph. The lockfile **does not record the JAR's SHA-256**.

### 7.4. STRICT Locking After Bootstrapping

You can replace the block in Section 7.2 with:

```groovy
dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
```

`STRICT` requires a locked configuration to have lock state; if state has not been initialized yet, failing is expected. Enable this on CI only after the relevant lockfiles have been generated and reviewed.

- The default lock mode enforces existing lockfiles.
- `STRICT` also fails when a configuration marked as locked lacks state.
- `LENIENT` is more flexible when testing versions, not an appropriate release gate.

**Do not paste both locking blocks with two different policies**; the snippet above is an **alternative variant**.

### 7.5. Buildscript/Plugin Versions Are Not Fully Locked Automatically

`lockAllConfigurations()` in a project does not automatically lock the legacy `buildscript classpath`. When still using `buildscript { dependencies { classpath ... } }`, you can add:

```groovy
buildscript {
    configurations.classpath {
        resolutionStrategy.activateDependencyLocking()
    }
}
```

The corresponding lock state may live in `buildscript-gradle.lockfile`. Gradle `plugins { id 'plugin.id' version '...' }` has its own plugin resolution/version policy; a project lockfile **does not replace** pinning plugin IDs/versions or verifying plugin artifacts.

### 7.6. Selective vs. Full Lockfile Updates

Update resolved configurations:

```bash
./gradlew dependencies --write-locks --console=plain
```

Selectively update a single module:

```bash
./gradlew dependencies \
  --update-locks org.apache.commons:commons-lang3 \
  --console=plain
```

`--update-locks` keeps other lock states as inputs and allows the named modules to update. However, transitive graphs/constraints can cause multiple lines to change; always review the diff.

**Do not hand-edit a lockfile to hide a build failure.** Gradle docs recommend committing lockfiles to version control and updating them via resolution commands.

### 7.7. SNAPSHOTs and Changing Modules

Lockfiles fix **version coordinates**, not bytes. A `1.0-SNAPSHOT` module can be republished at the same coordinate, causing the build to pull a different binary even though `gradle.lockfile` did not change. Gradle docs advise against using dependency locking with changing modules as a reproducibility guarantee. Prefer immutable releases for published builds.

## 8. Java 17+ Lab with All Three Protection Layers

### 8.1. Desired Outcome

Create a Java application using Apache Commons Lang 3.17.0 and 2 JUnit Jupiter tests. Once initialized, the project contains:

```text
trusted-build-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle.lockfile
├── gradle/
│   ├── wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── verification-metadata.xml
└── src/
    ├── main/java/demo/App.java
    └── test/java/demo/AppTest.java
```

Requires a Java 17+ compiler, a Gradle 9.9.0 Wrapper created and JAR validated as in Sections 4–5, and Internet/trusted Maven Central during the initial bootstrap step. The steps **do not require fabricating or manually typing any SHA-256**.

### 8.2. settings.gradle

```groovy
rootProject.name = 'trusted-build-lab'
```

### 8.3. Complete build.gradle

```groovy
plugins {
    id 'application'
}

group = 'demo'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'

    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application {
    mainClass = 'demo.App'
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

- `application` uses a Gradle core plugin, providing `run` and `JavaCompile`/`Test` tasks.
- `commons-lang3` is an external dependency, demonstrating dependency verification on a real artifact.
- `junit-bom` aligns JUnit versions without replacing the lock state of resolved configurations.
- `junit-jupiter` contains the API/engine; `junit-platform-launcher` lets the Gradle `Test` task run JUnit Platform.
- `options.release=17` targets Java 17; it does not install a JDK automatically.
- `lockAllConfigurations()` enables locking on resolvable configurations of **this single project**.

### 8.4. src/main/java/demo/App.java

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message(String name) {
        return StringUtils.capitalize("secure")
                + ", " + name + "!";
    }

    public static void main(String[] args) {
        String recipient =
                args.length == 0 ? "Gradle" : args[0];
        System.out.println(message(recipient));
    }
}
```

`StringUtils.capitalize("secure")` returns `Secure`, so `App.message("Team")` returns `Secure, Team!`. The app source does not read the XML/lockfile directly: Gradle's resolver uses them before compiling/testing/running.

### 8.5. src/test/java/demo/AppTest.java

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void defaultGreeting() {
        assertEquals("Secure, Gradle!",
                App.message("Gradle"));
    }

    @Test
    void customGreeting() {
        assertEquals("Secure, Team!",
                App.message("Team"));
    }
}
```

**Two JUnit tests.** The `test` branch also resolves JUnit artifacts/metadata, ensuring verification/lockfiles cover the test dependency graph as well.

### 8.6. Step-by-Step Bootstrap Process

**Step 1 — Wrapper trust.** Use a trusted Gradle installation to generate the 9.9.0 Wrapper with official checksums using the command in Section 4.3/4.4. Verify `distributionSha256Sum` was written and validate `gradle-wrapper.jar` per Section 5. **Only afterward** use the Wrapper for the next steps.

**Step 2 — Generate lock state.**

Linux/macOS:

```bash
./gradlew dependencies --write-locks --console=plain
```

Windows:

```powershell
.\gradlew.bat dependencies --write-locks --console=plain
```

After this step, `gradle.lockfile` is generated for resolved configurations. Review the contents; do not assume every task-specific configuration is covered if the command did not resolve them.

**Step 3 — Generate verification metadata.**

Linux/macOS:

```bash
./gradlew help --write-verification-metadata sha256 \
  --console=plain
```

Windows:

```powershell
.\gradlew.bat help --write-verification-metadata sha256 --console=plain
```

Gradle creates `gradle/verification-metadata.xml`. **This is bootstrapping, not the result of a security audit.** Review checksum entries/metadata/repository provenance before committing. If policy requires signature verification, consider `sha256,pgp` with PGP key fingerprint review per Section 6.

**Step 4 — Review and commit.**

```bash
git status --short
git diff -- gradle.lockfile
git diff -- gradle/verification-metadata.xml
git diff -- gradle/wrapper/gradle-wrapper.properties
```

New **untracked** files do not show fully in default `git diff`; use `git status` and open new files or use `git add -N` when comparing diffs. Commit the Wrapper scripts/JAR/properties, verification metadata, lockfile, and build files once approved.

**Step 5 — Run build/tests under protection.**

```bash
./gradlew clean test run --dependency-verification strict \
  --console=plain
./gradlew -q run --args="Team"
```

Windows:

```powershell
.\gradlew.bat clean test run --dependency-verification strict --console=plain
.\gradlew.bat -q run --args="Team"
```

Stdout of **Java main** on the first run with no args:

```text
Secure, Gradle!
```

Stdout of Java main on the invocation with `--args="Team"`:

```text
Secure, Team!
```

These are two **separate invocations**; Gradle also prints task logs/test outcomes. Based on the code, the two tests are expected to PASS when dependencies and environment are valid; only claim a successful run after observing actual Gradle output.

### 8.7. Checking the Resolved Version

```bash
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
```

`dependencyInsight` explains version selection; it does not prove the JAR bytes are trustworthy. Inspect the lockfile and `verification-metadata.xml` to check the corresponding **version** and **expected hash**.

### 8.8. Enabling STRICT Locking Once Bootstrapped

Replace the `dependencyLocking` block with:

```groovy
dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
```

Do this only after the configurations that need resolving have lock state; `STRICT` will fail if any configuration marked locked lacks state. Do not add this block **alongside** the old block as two competing policies.

## 9. Updating Dependencies Without Weakening Security Gates

Suppose the team approves upgrading Commons Lang to another release actually hosted on the trusted repository.

1. Create a PR/branch documenting the reason for the upgrade and the new version.
2. Update the dependency declaration or version catalog (if the project uses a catalog).
3. Resolve/update lock state via `--write-locks` or `--update-locks org.apache.commons:commons-lang3`.
4. Generate updated verification metadata via `--write-verification-metadata sha256`; cross-check checksums/PGP/repository publisher.
5. Review **direct and transitive changes**. Updating one direct module can change many transitive versions.
6. Run strict verification/locking and tests/build. Check CVEs/licenses per policy.
7. Commit the dependency declaration, lockfiles, and verification metadata **after review**; never auto-merge tool-generated changes.

If the old lock state rejects the new version, use a deliberate targeted update. If the old verification rejects the new artifact, bootstrap the added hashes and **review**. Never "fix" it by permanently setting `--dependency-verification off` or deleting `gradle.lockfile`.

### 9.1. `--write-locks` and `--write-verification-metadata` Are Not the Same

| Command | What Does It Change? |
| --- | --- |
| `--write-locks` | Rewrites resolved module versions for configurations with locking enabled. |
| `--update-locks group:module` | Selectively updates allowed modules in lock state. |
| `--write-verification-metadata sha256` | Adds/updates expected artifact/metadata hashes. |
| `--write-verification-metadata sha256,pgp` | Bootstraps hashes/signatures; may add trusted/ignored key metadata needing review. |
| `--refresh-dependencies` | Rechecks remote dependency resolution/metadata; **not a trust audit**. |

**Important:** `--refresh-dependencies` does not force re-downloading all JAR bytes if remote metadata/checksums indicate the artifact is unchanged. If an artifact at the same immutable version unexpectedly has new bytes, investigate the repository/supply chain rather than immediately accepting a new hash.

### 9.2. PGP Key Rotation

When a publisher rotates signing keys, verify the fingerprint via an official publisher source rather than relying solely on an email/user ID on a key server. Gradle supports keyrings/`--export-keys` to avoid key server lookups during verification, though a public keyring does not by itself prove the key owner is trusted. Trusted/ignored key entries in the XML must have documented justification and review.

## 10. Upgrading the Gradle Wrapper Safely

When the team decides to upgrade from Gradle 9.9.0 to another version:

1. Read the release notes, JDK/Gradle/plugin compatibility, and migration guide.
2. Obtain the SHA-256 for the exact **version + distribution type** from official Gradle release checksums.
3. Generate/upgrade the Wrapper using **trusted Gradle**, not an unverified JAR from an untrusted checkout.
4. Ensure `distributionUrl` pins the right ZIP and `distributionSha256Sum` matches.
5. Verify `gradle-wrapper.jar` against checksums/signatures for the corresponding version; review scripts.
6. Run `./gradlew --version` only after initial validation.
7. Run build/tests with strict verification and lock state. If the Gradle version changes resolution behavior, review files needing updates.
8. Commit the Wrapper files in a PR with a reviewer who understands the security impact.

If the `wrapper` task reports a checksum mismatch after changing distributions, check whether the ZIP and JAR versions were updated in sync. Do not grab an unverified JAR hash and add it to an allowlist for convenience.

**Note:** the Wrapper's `distributionSha256Sum` is not the same value as the SHA of a downloaded Maven JAR; do not copy between the two systems.

## 11. Version Catalogs, BOMs, Locking, and Verification

| Tool | What Does It Manage? | Fixes Resolved Graph? | Verifies Artifact Bytes? |
| --- | --- | --- | --- |
| `libs.versions.toml` Version Catalog | Aliases and requested versions. | No. | No. |
| BOM/platform | Version constraints/alignment. | Does not store lock graph. | No. |
| Dependency constraints | Version selection rules. | Does not persist resolved versions. | No. |
| Dependency locking | Resolved versions of locked configurations. | Yes, within lock state scope. | No. |
| Dependency verification | Approved SHA-256/PGP for artifacts/metadata. | No. | Yes, for supported artifacts. |
| Wrapper checksum | Expected Gradle distribution ZIP SHA-256. | Unrelated to module versions. | Verifies Gradle ZIP when downloaded. |

For example, a catalog may declare Commons Lang 3.17.0, while a platform/constraint influences the actual resolver choice. The lockfile stores the **actually selected** version, whereas verification metadata checks the bytes of the corresponding artifact.

### 11.1. Plugin Resolution and Included Builds

Plugin IDs in `plugins { id '...' version '...' }` require their own version policy; project `lockAllConfigurations()` does not replace pinning plugin versions.

Dependency verification can verify plugin artifacts/metadata downloaded via Gradle dependency management; however, local plugin builds, init scripts, or reviewed source code can still execute build logic. When using included builds in a composite build, review the verification configuration context (the main/current build governs per Gradle docs), while **lock state** is stored per project/configuration rather than centralized in a single global file.

## 12. Common Errors

| Symptom | Common Cause | Troubleshooting Step |
| --- | --- | --- |
| Wrapper ZIP SHA mismatch | Wrong `bin/all`, wrong version, mirror returning different bytes, or tampering. | Check official checksums/URL; never accept an unverified actual hash. |
| Wrapper JAR checksum mismatch | JAR still on an old version, modified, or generated from untrusted Gradle. | Check provenance/version, regenerate from trusted Gradle, validate against official JAR checksum. |
| `distributionSha256Sum` present yet cached distribution altered | Wrapper does not rehash on every invocation. | Harden Gradle User Home/CI caches; isolate/harden runners. |
| `verification-metadata.xml` not generated | Write-verification command not used or build failed before generation. | Check logs/Gradle invocation; run on a trusted Wrapper. |
| Verification reports missing metadata | New dependency/plugin artifacts absent from approved XML. | Review coordinates/repository and bootstrap new entries in a controlled manner. |
| Verification reports incorrect checksum | Bytes changed or wrong baseline. | Stop; inspect provenance/mirror/cache/incident; do not disable verification. |
| PGP key untrusted/absent | Signer key not yet trusted or signature unavailable. | Verify publisher fingerprint; use checksum fallback where appropriate. |
| Strict CI fails while local lenient PASSES | Local mode was relaxed. | Align on strict policy; fix root cause instead of downgrading CI. |
| Lockfile not created | Locking not enabled or configuration not resolved with `write-locks`. | Enable in the right scope; run appropriate resolution task. |
| STRICT locking reports missing state | Configuration not bootstrapped yet. | Initialize lockfiles for relevant configurations. |
| Version conflict against lock state | Direct version/BOM/constraint/transitive graph changed. | `dependencyInsight` + approved `update-locks`; review diff. |
| Lockfile does not cover `:app` | Only root enabled/resolved. | Apply project-level policy; run `:app:dependencies` accordingly. |
| Lockfile does not block SNAPSHOT republish | Coordinate unchanged while binary can change. | Immutable releases/verification/trusted repositories. |
| Buildscript plugin not locked | Project `lockAll` does not cover legacy `buildscript` classpath. | Activate classpath locking separately; review buildscript lockfile. |
| Plugin marker version differs from expected | Plugin management/version policy differs from project dependencies. | Pin plugin requests and review plugin artifacts. |
| CI `--offline` missing dependency | Artifacts not yet in cache; offline does not download. | Warm trusted cache/artifact repo; do not remove verification. |
| Verification passes yet CVEs still exist | Integrity differs from vulnerability. | Run vulnerability scanning and dependency upgrade policy. |
| XML has overly broad `trusted-artifacts` wildcard | Exception skips verification across many artifacts. | Narrow the exception and review owner/reason. |

### 12.1. Diagnosing by Layer

**Wrapper failure:** check distribution URL, SHA, trusted JAR, and Gradle User Home first. **Dependency verification failure:** inspect artifact/metadata/version/repository/hash/signature and the XML entry. **Locking failure:** inspect the resolver's selected version, constraints, and lock state. **Java compiler/test failure:** check JDK/source/dependency graph; never modify checksums arbitrarily.

When multiple errors occur, handle them **in trust-chain order**: Wrapper → Gradle/plugin resolution → external dependency verification → version locking → task compilation/tests.

## 13. CI and Code Review: Protecting Trusted Inputs

### 13.1. Pre-Execution Gate on Pull Requests

Before running build logic from an untrusted PR:

1. Check out the repository in a **least-privilege** job without production signing/deploy credentials.
2. Validate the Wrapper JAR via an independent trusted tool/action; inspect `gradlew`/`gradlew.bat` and pinned distribution URL/SHA.
3. Review settings/build scripts, `buildSrc`, included builds, init scripts, and plugin repositories.
4. Only after validation, run `./gradlew`. IDE imports and CI plugins can also execute Gradle code.

### 13.2. Build Execution Gate

1. Run the pinned Wrapper/JVM version.
2. Enforce `strict` dependency verification with committed XML.
3. Resolve locked configurations; use `STRICT` lock mode once the organization is fully bootstrapped.
4. Run `test`/`build` and real quality tasks.
5. Run vulnerability scanning/secret scanning/SBOM per policy.
6. Fail release if unexpected unreviewed lockfile/XML/JAR changes exist.
7. Never let CI auto-generate verification metadata and auto-merge PRs.

### 13.3. Review Matrix

| Changed File | Questions Reviewers Must Answer |
| --- | --- |
| `gradle-wrapper.properties` | Are URL/pinned ZIP/version/official SHA accurate? |
| `gradle-wrapper.jar` | Does the binary checksum/signature belong to a real release? |
| `gradlew`, `gradlew.bat` | Is there any unfamiliar executable code? |
| `build.gradle`/version catalog | Are new dependency/plugin versions approved? |
| `gradle.lockfile` | How did direct/transitive resolved versions change? |
| `gradle/verification-metadata.xml` | Do new hashes/keys have publisher provenance? Are exceptions too broad? |
| `settings.gradle`/plugin repos | Are repositories, included build code, and settings plugins trusted? |

**Never** treat a PR that "only updates checksums/XML" as harmless. An attacker can update both artifact coordinates and trust metadata if review does not check.

### 13.4. Caches and Credentials Are Not Automatically Protected

The controls above do not prevent an untrusted Gradle plugin from accessing environment/file permissions granted by the runner. Protect Gradle User Home, remote build caches, CI toolchains, and network egress. Do not commit credentials to `gradle.properties`; use CI secrets, credential providers, and least privilege. For untrusted PRs/forks, use isolated runners with no secrets.

## 14. Practical Exercises

**Exercise 1 — ZIP vs. JAR.** Does `distributionSha256Sum` verify the Gradle ZIP or the Wrapper JAR? **ZIP**. You must verify the JAR separately before running untrusted code.

**Exercise 2 — Official Checksum Source.** Why not take the SHA from a ZIP suspected of compromise and commit it? Because that validates the malicious bytes themselves.

**Exercise 3 — bin vs. all.** Why does the SHA of `gradle-9.9.0-all.zip` not work for `gradle-9.9.0-bin.zip`? Because their bytes differ.

**Exercise 4 — Cached Distribution.** Does the Wrapper rehash the entire installed ZIP on every build? No, under first-download verification, so Gradle User Home must be protected.

**Exercise 5 — Bootstrap XML.** Does running `--write-verification-metadata sha256` prove the publisher is trusted? No; source review is required.

**Exercise 6 — Same Version, Different Bytes.** Does the lockfile detect it? No; dependency verification checks hashes/signatures.

**Exercise 7 — New Dynamic Version.** If a selector changes the resolved version, which layer holds the graph? Dependency locking.

**Exercise 8 — POM Metadata.** A POM's transitive graph is altered even though the main JAR is unchanged. Why is metadata verification useful? Because POMs are also resolution inputs that can be tampered with.

**Exercise 9 — PGP Key.** The signature is valid, yet the key is untrusted. Should it be auto-trusted? No; verify the publisher's fingerprint.

**Exercise 10 — STRICT Mode.** Why does `LockMode.STRICT` fail when a configuration lacks lock state? Because policy requires lock state before resolution.

**Exercise 11 — Version Catalog.** Does `libs.versions.toml` replace `gradle.lockfile`? No; aliases/declared versions differ from the resolved graph.

**Exercise 12 — BOM.** Does JUnit BOM 5.11.4 pin all transitive versions across every module? No; locking remains useful.

**Exercise 13 — Updating Dependencies.** After upgrading Commons Lang, which at least three files should be reviewed? `build.gradle`/catalog, `gradle.lockfile`, `gradle/verification-metadata.xml`.

**Exercise 14 — Included Build.** Why must the root composite's verification metadata be reviewed when including a new plugin build? Because an included build can bring new dependency/plugin artifacts into the invocation.

**Exercise 15 — Multi-Project.** Does locking only the root protect `:app`? Not automatically; project-level policy/lock state is needed.

**Exercise 16 — Buildscript Classpath.** Does project `lockAllConfigurations()` lock legacy buildscript plugin deps? Not yet.

**Exercise 17 — SNAPSHOT.** Why does a lockfile not guarantee immutable binaries? A SNAPSHOT at the same coordinate can be republished.

**Exercise 18 — Version Conflict.** Which tool helps explain the selected module version? `dependencyInsight`, followed by reviewing locks/constraints.

**Exercise 19 — CI.** Why not auto-merge generated `verification-metadata.xml` from a PR? Because the new baseline could be a poisoned artifact's hash.

**Exercise 20 — Security.** All three layers pass, yet a JAR still has a CVE. Is that possible? Yes; integrity/version locking differs from vulnerability scanning.

### Self-Check

1. **Wrapper ZIP checksum property?** `distributionSha256Sum`.
2. **Does the Wrapper JAR self-verify automatically?** No.
3. **Gradle checksum release page?** `https://gradle.org/release-checksums/`.
4. **Verification metadata file?** `gradle/verification-metadata.xml`.
5. **Bootstrap checksum flag?** `--write-verification-metadata sha256`.
6. **Bootstrap PGP flag?** `--write-verification-metadata sha256,pgp`.
7. **Default verification mode?** Strict.
8. **Is lenient a safe release gate?** No.
9. **Locking activation?** `dependencyLocking { lockAllConfigurations() }`.
10. **Write lock state?** `--write-locks`.
11. **Selective update?** `--update-locks group:module`.
12. **Project lockfile?** `gradle.lockfile`.
13. **Buildscript lockfile?** `buildscript-gradle.lockfile` when classpath locking is enabled.
14. **What does STRICT add?** Fails if a locked configuration lacks state.
15. **Does a version catalog lock the transitive graph?** No.
16. **Does SHA-256 confirm an artifact has no CVEs?** No.
17. **Does a version lock detect a republished JAR?** No.
18. **Should generated files be committed?** Yes, after provenance review.
19. **Should CI untrusted PRs receive signing keys?** No.
20. **Do the three layers replace code review?** No.

## 15. Official References

- **Gradle Wrapper:** distribution SHA-256, wrapper tasks, JAR validation, and first-download behavior: https://docs.gradle.org/current/userguide/gradle_wrapper.html
- **Securing the Build Tool:** trust boundaries of the Wrapper, init scripts, untrusted checkouts, and Gradle User Home: https://docs.gradle.org/current/userguide/securing_build_tool.html
- **Official Gradle Release Checksums:** SHA of distribution ZIPs and Wrapper JAR: https://gradle.org/release-checksums/
- **Gradle Dependency Verification:** checksum/PGP, XML, bootstrap, modes, scope, and failure handling: https://docs.gradle.org/current/userguide/dependency_verification.html
- **Gradle Dependency Locking:** `--write-locks`, `--update-locks`, `lockAllConfigurations`, lock modes, per-project files: https://docs.gradle.org/current/userguide/dependency_locking.html
- **Gradle Dependency Caching:** cached metadata/artifacts, dynamic/changing module TTL: https://docs.gradle.org/current/userguide/dependency_caching.html
- **Gradle Version Catalogs:** aliases vs. selected graph: https://docs.gradle.org/current/userguide/version_catalogs.html
- **Gradle Dependency Constraints:** version conflict/resolution: https://docs.gradle.org/current/userguide/dependency_constraints.html
- **Gradle Security Best Practices:** Wrapper checksums, validation, trust/repository hygiene: https://docs.gradle.org/current/userguide/best_practices_security.html
- **Gradle Command-Line Interface:** dependency/locking/diagnostic CLI flags: https://docs.gradle.org/current/userguide/command_line_interface.html
- **Gradle Java Testing:** Java/JUnit Platform Test task: https://docs.gradle.org/current/userguide/java_testing.html

**Conclusion:** **Verify the Gradle Wrapper scripts/JAR and pin the distribution SHA-256 before running**, **verify external dependency bytes/metadata using `verification-metadata.xml`**, and **lock resolved module versions using `gradle.lockfile`**. One layer protects the tool, one layer protects artifact contents, and one layer protects the version graph. Security also depends on trusted sources, code review, immutable versions, strict CI enforcement, and never auto-accepting unreviewed generated hashes.
