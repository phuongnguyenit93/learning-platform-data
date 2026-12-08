# The Role of verification-metadata.xml and the Artifact Trust Workflow in Gradle

## 1. Why must artifacts be verified?

A Java build using Gradle does not just compile your team's code. It commonly downloads JARs, POMs, Gradle Module Metadata, plugins, and transitive dependencies from Maven Central, internal repositories, or mirrors. Every artifact used in a build can affect execution results, or even introduce third-party code into the build environment or application.

Suppose a project requests a library:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

The `group:name:version` information identifies **which library was requested**, yet does not prove every byte in the downloaded `commons-lang3-3.17.0.jar` file is the version your organization approved. A registry, proxy, mirror, or cache can be compromised, serve the wrong file, or serve an altered artifact while the coordinates stay the same.

Gradle **Dependency Verification** detects unexpected alterations by comparing the actually received artifact against an **approved checksum**, or checking a **PGP signature from a trusted key**. That policy is stored at:

```text
<root-build>/
├── settings.gradle
├── build.gradle
├── gradle/
│   ├── wrapper/...
│   └── verification-metadata.xml
└── src/...
```

`gradle/verification-metadata.xml` is the **ledger of verification evidence and trust decisions** for dependencies — not a collection of JARs, not a dependency list replacing `dependencies { }`, and not where repositories are declared.

After this lesson, you will:

1. Understand the role, scope, and key contents of `verification-metadata.xml`.
2. Distinguish **integrity checks via SHA-256/SHA-512** from **provenance checks via PGP signatures/public keys**.
3. Know how to enable and generate metadata with `--write-verification-metadata sha256`, analyze bootstrapping risks, and establish an artifact-approval workflow.
4. Understand `strict`, `lenient`, and `off` modes and why production CI should use `strict`.
5. Handle new artifacts, missing checksums, checksum mismatches, signature mismatches, untrusted keys, differing POM metadata, and narrowly scoped exceptions.
6. Practice with a Gradle Groovy DSL + Java 17+ project and a Java program computing SHA-256 with verifiable stdout.
7. Distinguish **dependency locking** (locking versions) from **dependency verification** (verifying files) and from CVE scanning tools.

> Example scope: Gradle Groovy DSL (`build.gradle`), a Java 17+ compatible Gradle Wrapper, and dependencies from configured repositories. The Java examples are runnable; first-time library downloads require repository access unless a valid cache already exists.

## 2. Three distinct security questions: version, content, and safety

| Mechanism | Question it answers | What it does **not** prove by itself |
| --- | --- | --- |
| Version catalog / dependency declaration | Which module and version does the project *request*? | That the received artifact bytes are genuine. |
| **Dependency locking** | Which module versions did Gradle *select* and need to preserve in the graph? | Whether a JAR at the same coordinates was swapped. |
| **Checksum verification** | Do the current JAR/POM bytes match a **trusted fingerprint**? | Who actually produced the file or whether it has security vulnerabilities. |
| **PGP signature verification** | Does the artifact have a verifiable signature from an **accepted public key**? | That the key's actual owner is trustworthy without identity verification. |
| **SCA/vulnerability scan** | Do the selected libraries have known CVEs/advisories? | That the downloaded artifact matches the approved original. |
| HTTPS, repository credentials | Are the connection and access permissions to the repository protected? | Whether the repository or mirror itself was altered/poisoned. |

For example, suppose a project locked `commons-lang3:3.17.0` in `gradle.lockfile`. If an attacker replaces the JAR at those same coordinates with different bytes, **the lockfile may not catch it** because the version is still `3.17.0`. A trusted checksum in `verification-metadata.xml` catches the byte difference.

Conversely, a JAR matching an approved checksum can still contain outdated code and CVEs. Verification **is not** a vulnerability scanner. A sound dependency security policy combines version pinning/locking, checksums or signatures, publisher checks, and CVE scanning.

## 3. Checksums, signatures, and the trust model

### 3.1. SHA-256: proving bytes are unchanged relative to an approved baseline

SHA-256 produces a 256-bit hash, represented as 64 hexadecimal characters. If artifact contents change by even one byte, the hash changes with overwhelming probability. Gradle stores the expected value in XML and compares it with the hash computed from the artifact actually received.

```text
JAR file received from repository
           |
       Compute SHA-256
           |
           v
   Actual SHA-256 --------compare-------- Expected SHA-256
                                              |
                                     verification-metadata.xml
           |
   equal?     -> accept per policy
   different? -> report verification error in strict mode
```

**Critical limitation:** a checksum produced by a potentially compromised repository **does not carry authenticity on its own**. If during bootstrapping you fetch both the JAR and the hash from a poisoned source, the XML will record the hash of the dangerous artifact. Therefore you must establish a **trusted expected baseline**, ideally cross-checked against the publisher's independent channel or verified release documentation.

Gradle supports hash types such as SHA-256/SHA-512, SHA-1, and MD5; however, **SHA-256 or SHA-512** are appropriate for integrity protection in modern workflows. Never choose MD5/SHA-1 as a new standard merely because the hashes are shorter.

### 3.2. PGP signature: verifying signatures from trusted keys

If an author publishes an artifact alongside an ASCII-armored PGP signature file `.asc`, Gradle can fetch the signature, locate the corresponding public key, and verify the signature. However, a **mathematically valid** signature only proves the artifact was signed with some private key; the team must still know **whether that key truly belongs to the intended publisher**.

Steps:

1. The artifact has an `.asc` signature supported by Gradle.
2. Gradle locates the public key from a local keyring or key server per configuration.
3. The signature is verified using that key.
4. The key must be in the **trusted keys list**, normally scoped by group/module.
5. If a checksum is also configured, Gradle compares the checksum too.
6. If the artifact lacks a signature, checking can fall back to a defined checksum.

Do not assume every library has a signature or every `.asc` file uses a valid signer. Reviewers must cross-check the key's **full fingerprint** against an out-of-band trusted source, such as the publisher's official documentation.

### 3.3. Why combine both?

An artifact might not be signed; checksums are a valuable control. PGP signatures help identify the signing key, yet internal signature hash algorithms can be older. Per Gradle documentation, to control both **integrity and authenticity**, use both signatures and checksums when supported by the publisher. When an artifact is unsigned, a vetted checksum is a far better fallback than skipping verification altogether.

## 4. Where does verification-metadata.xml live and when is it activated?

Path in a typical build:

```text
my-project/
└── gradle/
    └── verification-metadata.xml
```

When Gradle finds **`gradle/verification-metadata.xml` in the root build**, it enables dependency verification per the file's policy. A structurally valid XML configuration that **does not yet contain checksums for dependencies in use** will normally cause a build with external dependencies to fail in strict mode, because Gradle lacks trust basis for them.

An XML skeleton example that is **structurally valid yet insufficient to run a project with external dependencies**:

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

**Do not use the blank skeleton above to overwrite an existing file.** This is an example for reading the syntax: it approves no artifacts yet. Establishing a proper baseline uses Gradle generation, followed by **review** before committing.

### 4.1. Key blocks

| XML element | Meaning |
| --- | --- |
| `<verification-metadata>` | Root, namespace, and schema for the dependency verification format. |
| `<configuration>` | Options for verifying metadata, signatures, trusted keys, trusted artifacts, key servers, etc. |
| `<verify-metadata>true</verify-metadata>` | Also verifies POM/Ivy/Gradle Module Metadata when downloaded via dependency management. |
| `<verify-signatures>true</verify-signatures>` | Enables PGP signature checking where applicable, with key-trust policies and checksum fallbacks. |
| `<components>` | List of components with verification records. |
| `<component group="..." name="..." version="...">` | Identifies an external module by group, name, and version. |
| `<artifact name="...">` | A specific file belonging to the component: JAR, POM, module metadata, sources, etc. |
| `<sha256 value="..."/>` | Approved SHA-256 checksum value for that **exact file**. |
| `<pgp value="..."/>` | Public key fingerprint trusted for a specific artifact. |
| `<trusted-keys>` | Keys trusted with optional group/name/version scoping. |
| `<trusted-artifacts>` | Exceptions allowing matched artifacts to **skip verification**; requires strict control. |
| `<ignored-keys>` | Keys ignored; if no other trusted key exists, a checksum fallback is needed. |

In the official documentation, a component example containing a checksum looks like this (a **structural excerpt**, not the full metadata file of the lab):

```xml
<component group="com.google.guava" name="failureaccess" version="1.0.3">
    <artifact name="failureaccess-1.0.3.jar">
        <sha256
            value="cbfc3906b19b8f55dd7cfd6dfe0aa4532e834250d7f080bd8d211a3e246b59cb"
            origin="Verified"
            reason="Checksum confirmed by reviewer"/>
    </artifact>
</component>
```

The SHA-256 value of `failureaccess-1.0.3.jar` here is taken from the Gradle documentation example; **do not** use it as the hash for `commons-lang3` or another file. The `origin`/`reason` attributes only record audit notes; writing `origin="Verified"` manually **does not turn an unverified hash into a trusted one**, and Gradle does not treat those descriptive fields as cryptographic proof.

### 4.2. Why verify POMs/metadata as well?

POM and Gradle Module Metadata define transitive dependencies, variants, and attributes; altering metadata can make the build download additional modules without touching the direct JAR. With `<verify-metadata>true</verify-metadata>`, Gradle can require checksums for `.pom`, `.module`, and downloaded metadata alongside `.jar`.

One component at the same version can have multiple entries:

```text
components
└── group:name:version
    ├── name-version.jar         -> approved SHA-256
    ├── name-version.pom         -> approved SHA-256
    ├── name-version.module      -> approved SHA-256 if present/used
    └── name-version-sources.jar -> if downloaded and needing verification
```

That is why a generated XML file can be longer than the direct dependency list. **Do not** delete POM or transitive entries merely to keep XML "tidy" if they are still used. Setting `verify-metadata=false` reduces record counts yet **reduces protection**, because tampered metadata can alter the entire graph.

### 4.3. Application scope

One root-build verification file applies to the root project, subprojects, `buildSrc`, and plugin dependencies downloaded via the dependency management engine. For included builds, Gradle applies the current build's verification policy to relevant dependencies; it does not automatically use a separate verification file inside each included build as if "every included build checks itself."

Gradle verifies dependencies and plugins downloaded via its dependency management system — **it is not a scanner of every file on disk**. JARs produced by tasks in the current build, changing/SNAPSHOT dependencies within Gradle's documented limits, and files a custom script downloads via HTTP outside Gradle's mechanism are not covered like external immutable artifacts. Separate measures are needed for those surfaces.

## 5. Artifact trust workflow: from proposal to approved baseline

A sound workflow does not start by clicking "Accept" on every hash Gradle just generated. Separate **technical record initialization** from **security trust decisions**.

```text
1. Propose adding/upgrading a dependency
          |
          v
2. Check group:name:version, publishing source, license, CVEs
          |
          v
3. Resolve graph from permitted repositories
          |
          v
4. Bootstrap checksum / PGP metadata
          |
          v
5. Cross-check hash or full key fingerprint against independent source
          |
          v
6. Review verification-metadata.xml diff + dependency lock
          |
          v
7. Commit / code review / CI strict
          |
          v
8. Operate, monitor, update under control
```

### 5.1. Step A: identify the exact artifact

Record:

- Group, module name, version, and classifier/extension if specialized.
- Direct or transitive dependency? Appears in `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, or plugin classpath?
- Which repository actually served metadata and artifact? Is there an internal mirror, Maven Local, snapshot repository, or content filter?
- Official publisher, release page, license policy, CVE advisories, and signature/checksum expectations.
- Independent verification source: publisher site, protected release/tag, maintainer signing info, or previously approved release.

To find which modules and versions are actually selected, use:

```bash
./gradlew -q dependencies --configuration runtimeClasspath
./gradlew -q dependencyInsight --configuration runtimeClasspath \
  --dependency org.apache.commons:commons-lang3
```

These commands inspect the graph; they **do not** approve checksums. Choose the right project path and configuration; in a multi-project build with `:app`, you may need `:app:dependencyInsight` instead of the root report.

### 5.2. Step B: establish the root of trust

Ask: **why do I trust this hash/key?**

- If a hash was merely copied from XML **newly generated from a downloaded artifact**, that is only data observed at bootstrap time.
- If the hash was cross-checked against an **independent** official source and publication authenticity was checked, confidence is much higher.
- If using PGP, obtain the **full key fingerprint** from a verified publisher channel and match it against the key fetched from a key server or keyring.
- If signed with a key not confirmed to belong to the publisher, a valid signature only proves **some key** signed it, not the person or organization you intend to trust.
- If the repository/mirror and checksum page are controlled by the same party, do not call them two independent sources just because two URLs are used.

Code review rules should require clear evidence for important libraries: source checked, reviewer, timestamp, and reason for change. XML `origin` and `reason` attributes help record annotations; actual verification remains the reviewer's responsibility.

### 5.3. Step C: bootstrap, without automatically treating as approved

In a build with valid known repositories and versions, Gradle supports:

```bash
./gradlew --write-verification-metadata sha256 help
```

The command creates or updates:

```text
gradle/verification-metadata.xml
```

Gradle attempts to resolve the build's resolvable configurations and generate checksum records for discovered artifacts, including transitive dependencies and plugins. This is a **file-writing command**, not a read-only report; run it in the right project/review turn. The initial generated file must be **diff-inspected and verified** before entering VCS or passing CI.

Option with both signatures and checksums:

```bash
./gradlew --write-verification-metadata sha256,pgp help
```

With signature bootstrapping, Gradle may automatically add keys it considers trusted and generate ignored-key/checksum fallbacks. Those are **automatic bootstrap heuristics**, not human-approved trust decisions. Read and review the key list, ignore reasons, hash origins, and newly added artifacts.

**Recommendation when protecting with both checksums and signatures:** bootstrap with `sha256` first and review the baseline; then add `pgp` alongside `sha256` so checksums exist for all artifacts before adding signatures. Bootstrapping `pgp,sha256` in a single pass can cause Gradle to prefer signatures for signed artifacts and only generate fallback checksums for unsigned artifacts, leaving some artifacts without both forms of evidence.

### 5.4. Step D: use dry-run to preview generated files

When you want to preview metadata without **overwriting the main file**, Gradle documentation advises:

```bash
./gradlew --write-verification-metadata sha256 help --dry-run
```

Gradle creates a preview file named:

```text
gradle/verification-metadata.dryrun.xml
```

`--dry-run` **does not** execute task actions, so it can miss dependencies resolved only during task execution. It does not replace a full generation and test run. Read the preview, review differences, and run the real bootstrap when ready.

### 5.5. Step E: approve and commit

After bootstrapping:

1. Inspect `git diff -- gradle/verification-metadata.xml` (if the project uses Git).
2. Note new module versions, POMs, JARs, `.module`, sources/javadocs, and transitive entries.
3. Cross-check important checksums through an independent channel; verify full 40-hex PGP fingerprints if using signatures.
4. Classify `origin="Generated by Gradle"`, checksum-only reasons, ignored keys, and entries missing signatures.
5. Only after review, set `origin="Verified"` if the team genuinely verified it; do not bulk-edit it just to "clean up" diffs.
6. Ensure version catalogs, BOM/constraints, and dependency lockfiles align with approved artifacts.
7. Commit the XML alongside related dependency changes; require reviewer/approval per security policy.
8. Run CI with `strict` verification and archive failure reports if any occur.

**Keep the same bootstrap parameters** in subsequent updates where possible; switching algorithms/mode sets across runs makes diffs noisy to review. Gradle generates incrementally: it normally adds new records and retains old ones; it cannot be sure which records are no longer used, so prune stale entries intentionally.

## 6. Complete lab: Gradle Groovy DSL + Java 17+

This lab demonstrates **generating checksum metadata, running builds with strict mode, and testing unexpected modifications in a sandbox copy**, without needing to create keys or impersonate a publisher. Use a fresh practice project; **never alter real production verification XML to test failures**.

### 6.1. Project structure

```text
artifact-trust-lab/
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── wrapper/...
│   └── verification-metadata.xml   (generated later by Gradle)
├── settings.gradle
├── build.gradle
└── src/main/java/example/VerificationDemo.java
```

Assume the project is initialized with a Gradle Wrapper capable of running Java 17+, and Maven Central is accessible. At the start, `gradle/verification-metadata.xml` **does not exist yet**; you will create it with the bootstrap command.

### 6.2. settings.gradle

```groovy
rootProject.name = 'artifact-trust-lab'
```

### 6.3. build.gradle

```groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}

application {
    mainClass = 'example.VerificationDemo'
}
```

- The `application` plugin is a built-in plugin creating the `run` task and Java support.
- `mavenCentral()` is **an artifact lookup source**. It does not replace checksum verification.
- `implementation` requests Commons Lang 3.17.0 for Java source.
- `application.mainClass` specifies the class running the application.

Do not pre-fill a guessed hash into `verification-metadata.xml`; Gradle needs the checksum **of the actual artifact bytes**, after which a reviewer must establish trust in that value.

### 6.4. Runnable Java file

Create **`src/main/java/example/VerificationDemo.java`**:

```java
package example;

import org.apache.commons.lang3.StringUtils;

public final class VerificationDemo {
    private VerificationDemo() {
    }

    public static void main(String[] args) {
        String result = StringUtils.capitalize("gradle verification");
        System.out.println(result);
    }
}
```

`StringUtils.capitalize` capitalizes the first character of the string, not every word; thus the program's stdout is:

```text
Gradle verification
```

Run once before verification is enabled to verify basic build/repository setup:

```bash
./gradlew -q run --console=plain
```

If the project lacks a Gradle Wrapper or cannot reach Maven Central without a cache, the command cannot run as expected. That is a lab setup issue, not a checksum mechanism bug.

### 6.5. Creating baseline checksums and reviewing

In the project root directory:

```bash
./gradlew --write-verification-metadata sha256 help
```

After the command, inspect `gradle/verification-metadata.xml`. The generated file contains records for artifacts Gradle discovered/resolved, likely including `commons-lang3-3.17.0.jar`, `.pom`, and other metadata. Do not guess **actual hashes** or copy Commons Lang SHA-256 values from another example.

Verify:

- Is there a component `group="org.apache.commons"`, `name="commons-lang3"`, `version="3.17.0"`?
- Does artifact `commons-lang3-3.17.0.jar` have a `<sha256 value="..."/>` for that exact file?
- Are checksums present for resolved metadata artifacts?
- Were any unexpected transitive, buildscript, or plugin dependencies discovered?
- Which records have `origin="Generated by Gradle"` needing review?
- Are there any repositories/versions/coordinates not trusted by the organization?

Independently verify against published checksums or trusted release pages before considering the baseline "trusted." In production, review the XML diff in a pull request as well. A successfully generated XML file only proves **Gradle wrote metadata**, not that the library is completely safe.

### 6.6. Running strict after metadata review

```bash
./gradlew --dependency-verification strict -q run --console=plain
```

If metadata is complete, values are valid, and repositories are reachable, **the application's stdout** remains:

```text
Gradle verification
```

When Gradle finds a metadata file, the default verification mode is `strict`; explicitly passing `--dependency-verification strict` helps readers see the policy enforced in the example.

You can also test with:

```bash
./gradlew --dependency-verification strict test --console=plain
```

The lab has no test sources, so the Java plugin's `test` task may end as `NO-SOURCE` rather than running test cases. Do not treat `test` running no tests as proof every artifact was checked; also use `run` and tasks that genuinely resolve classpaths.

### 6.7. Simulating checksum mismatch **only in a lab copy**

To observe failure without modifying repository JARs:

1. Keep a copy of the reviewed XML (e.g., via Git).
2. In the **lab copy**, find the exact Commons Lang 3.17.0 component, artifact `commons-lang3-3.17.0.jar`.
3. **Strictly for testing**, replace the `sha256` value recorded in this entry with 64 `0` characters, keeping valid XML. That is an **intentionally wrong expected checksum**, not a trusted value.
4. Run:

```bash
./gradlew --dependency-verification strict run --console=plain
```

When Gradle checks that artifact, the build must **FAIL**, with details similar to:

```text
Dependency verification failed for configuration ':runtimeClasspath' ...
expected a 'sha256' checksum ... but was ...
```

This is an **illustrative excerpt**: the error may surface earlier on `compileClasspath`, so **do not** try matching exact configuration names or stderr formatting. The core point: `strict` rejects a file whose hash does not match the expected value.

5. **Restore the original trusted XML** from VCS or your pre-experiment backup. Re-run `./gradlew --dependency-verification strict -q run` and confirm the application prints `Gradle verification`.

**Never resolve a real mismatch** by immediately regenerating the new hash and committing it. A mismatch is a signal to investigate data/repositories/publishing sources; the lab only simulates it to observe Gradle's reaction.

### 6.8. Windows PowerShell commands

Use the corresponding commands:

```powershell
.\gradlew.bat -q run --console=plain
.\gradlew.bat --write-verification-metadata sha256 help
.\gradlew.bat --dependency-verification strict -q run --console=plain
```

These commands require no special line-continuation syntax; there are no `$n` variables or PowerShell escapes in source strings. If inspecting hashes with `Get-FileHash`, point it at an **actually downloaded file** and compare manually against the approved hash.

## 7. Standalone Java 17+ SHA-256 example to understand byte checking

Create **`Sha256Example.java`** independent of the Gradle project:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public class Sha256Example {
    public static void main(String[] args) throws Exception {
        byte[] content = "abc".getBytes(StandardCharsets.UTF_8);
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(content);
        System.out.println(HexFormat.of().formatHex(digest));
    }
}
```

Compile/run with JDK 17+:

```bash
javac Sha256Example.java
java Sha256Example
```

**Exact stdout** for the ASCII string `abc`:

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

This is the standard SHA-256 test vector for `"abc"`, not a Commons Lang checksum. When checking a **real JAR file**, you must hash all bytes of the file, not the JAR name, URL, version, or POM description. On Linux/macOS you can use `sha256sum` with the real file path; on Windows PowerShell use `Get-FileHash`. Even when two tools yield the same digest, the result is only trustworthy when the **expected hash** comes from a verified source.

The Java snippet here is for conceptual understanding; do not replace Gradle's dependency verification with a custom Java task hashing every file when Gradle already provides the standard mechanism.

## 8. PGP checks: trusted keys, ignored keys, and keyrings

### 8.1. Trusted keys are not the same as merely downloading a public key

A PGP signature can be valid yet signed by a public key **not present in the trusted policy**. Gradle reports something like "signature passed, but key is not trusted." Having a key server return a key is **not enough to trust that key**.

Gradle uses **full 40-hex-character fingerprints** for `pgp` and `trusted-key`; do not enter short key IDs that are easy to collide/spoof. An illustrative excerpt from Gradle documentation looks like:

```xml
<trusted-keys>
    <trusted-key
        id="06D34ED6FF73DE368A772A781063FE98BCECB758"
        group="com.puppycrawl.tools"
        name="checkstyle"/>
</trusted-keys>
```

This snippet only illustrates **structure and scope**. Do not add this fingerprint for another artifact or treat the example as a project trust decision. Reviewers must check the fingerprint with the publisher itself and narrow trust to the exact needed module/group.

### 8.2. Ignored keys are exceptions needing explanation

Some artifacts carry signatures from keys Gradle cannot locate or does not trust. `verification-metadata.xml` can contain `<ignored-keys>` with specific reasons. When ignoring a key, Gradle does not use that key for verification; **if no other trusted signature remains, a checksum fallback is required**.

Avoid turning `ignored-keys` into a "skip every problematic signature list." If a key is not found, check the publisher's website, valid key servers, and exporting keys into a local keyring. If a signature **mismatches**, that is far more serious than an untrusted key and requires investigating the artifact.

### 8.3. Key servers and local keyrings

Gradle can fetch public keys from key servers and store a keyring for verification. Two supported formats are:

- `gradle/verification-keyring.gpg`: binary keyring.
- `gradle/verification-keyring.keys`: ASCII-armored, easy to review in diffs.

You can use:

```bash
./gradlew --write-verification-metadata pgp,sha256 --export-keys
```

or only export keys if metadata is already managed:

```bash
./gradlew --export-keys
```

Per Gradle documentation, if `keyring-format` is unconfigured, export can create **both formats**; commit **one chosen format** rather than blindly adding both. If choosing armored, configure:

```xml
<configuration>
    <verify-metadata>true</verify-metadata>
    <verify-signatures>true</verify-signatures>
    <keyring-format>armored</keyring-format>
</configuration>
```

This is only a **fragment inside the verification-metadata root**, not a complete XML file. Keyrings store **public keys**, not private signing keys. Committing a reviewed public keyring helps CI reduce key-server dependencies and supports auditing; however, having a keyring does not automatically list trusted fingerprints — `verification-metadata.xml` is still required.

### 8.4. When should a signature NOT be trusted?

- Signature is valid, yet the key fingerprint has not been verified through maintainer channels.
- Key was auto-bootstrapped without human review.
- Key uses algorithms/trust chains not meeting security policy.
- Artifact came from an unfamiliar repository or shows signs of repository shadowing.
- Publisher announced the key was revoked/compromised.
- JAR signature does not match downloaded bytes.

Do not try to "fix" it by setting all verification modes to `off` or trusting an entire group too broadly. If not immediately resolvable, halt promotion and escalate to security/supply-chain owners.

## 9. Three dependency verification modes

Gradle allows:

| Mode | How it works | When to consider |
| --- | --- | --- |
| **`strict`** (default when verification is enabled) | Fails and blocks the build early when an artifact fails verification policy. | **CI/release builds**, safety gate before merge/deploy. |
| **`lenient`** | Displays verification failures while still allowing the build to continue. | Short-term diagnostics or inspection in an isolated environment; **never for approving releases**. |
| **`off`** | Skips dependency verification. | Should not be used as a CI/release solution; removes the protective layer. |

CLI syntax:

```bash
./gradlew --dependency-verification strict build
./gradlew --dependency-verification lenient build
./gradlew --dependency-verification off build
```

These three lines are **three options for comparison**, **not** a sequence of commands to run back-to-back in a pipeline. In labs/CI, use `strict`. `lenient`/`off` are shown so you recognize the flags; enabling those two modes is a controlled security-reduction decision.

Configurable via Gradle property:

```properties
org.gradle.dependency.verification=strict
org.gradle.dependency.verification.console=verbose
```

`console=verbose` is helpful on CI because Gradle prints additional verification failure details instead of requiring you to open the HTML report on a developer machine. This property does not alter checksum/trust decisions.

**Do not confuse** `--dependency-verification strict` with `strictly '1.2.3'` in rich version constraints or `LockMode.STRICT` in dependency locking. All three share the word "strict," yet apply to **three different mechanisms**.

## 10. Reading verification errors and safe remediation workflows

A build can fail **due to missing metadata**, **wrong bytes**, **untrusted signatures**, or **genuinely invalid signatures**. These cases require different responses.

### 10.1. Checksum missing from XML

Errors typically look similar to:

```text
Dependency verification failed for configuration ':compileClasspath'
On artifact some-library-1.0.jar: checksum is missing from verification metadata.
```

Cause: new module/artifact, new version, new POM metadata, new plugin, or a transitive dependency not yet added to XML. This is **not automatically proof of tampering**, yet it is also **not yet approved**.

Workflow:

1. Check the exact module, version, and artifact filename reported by Gradle.
2. Inspect the dependency path, source repository, and reason it appeared.
3. Find the publisher's checksum/signature via a trusted channel.
4. Bootstrap additional metadata in a controlled working copy.
5. Review the diff and verify before committing.
6. Re-run `strict` and tests.

Do not add `<trust group=".*" regex="true"/>` just to get past the error.

### 10.2. Expected checksum differs from actual checksum

Abbreviated message example:

```text
On artifact some-library-1.0.jar:
expected a 'sha256' checksum of '...'
but was '...'
```

This is a **serious** situation because the file does not match approved contents. Do not assume it is merely a bad cache. Investigate:

- Were the right group/name/version/classifier and repository downloaded?
- Did a mirror alter bytes or did a publisher republish an artifact at the same version?
- Was the cached artifact corrupted/altered, or is there an intercepting proxy?
- Was the expected hash approved for the right file, or is there a typo in XML or confusion between POM and JAR?
- Did the publisher announce a key change, withdrawn release, or supply-chain incident?

If a corrupted local cache is confirmed via an independent source, remove only the corrupted cache file so Gradle redownloads it — **do not blindly wipe the entire cache** and do not edit the expected hash to match the new bytes. When two valid byte variants were genuinely published by the publisher (especially POMs differing across repositories), Gradle supports `also-trust` for multiple checksums. **Only add `also-trust` after verifying both values.**

### 10.3. Valid signature, untrusted key

Status like:

```text
Artifact was signed with key ... and passed verification,
but the key isn't in your trusted keys list.
```

The fix is not adding a short key ID to every component. Check the full fingerprint, publisher identity, release channel, group/module scope, and finally add an appropriately scoped trusted key. While unverified, keep the build blocked in `strict`.

### 10.4. Signature mismatch

A message like `signature didn't match` signals that the artifact and signature do not correspond. Investigate the repository, mirror, bytes, public key, and publisher announcements; do not mark the key ignored and blindly accept the artifact. If a publisher actually issued a broken signature or replacement, require independent evidence and clear approval.

### 10.5. Artifact flagged untrusted due to overly broad or wrong-scope policy

A `<trusted-key>` applying to one module does not mean it is trustworthy for every other module. Check group/name scope and filenames. A `<trusted-artifacts>` rule can skip verification across an entire group; inspect such rules before treating a passing build as security proof.

Read the HTML verification report Gradle generates on failure, or enable:

```properties
org.gradle.dependency.verification.console=verbose
```

In CI, preserve necessary reports and logs while being careful with internal repository URLs, identifiers, and secrets.

## 11. Trusted artifacts: an exception, not a safety certification

Gradle lets you define:

```xml
<configuration>
    <trusted-artifacts>
        <trust group="com.mycompany" name="internal-fixture" version="1.0"
               reason="Approved internal exception"/>
    </trusted-artifacts>
</configuration>
```

This is only an **illustrative fragment**, not a recommendation to apply this exception. Artifacts matching the rule are **trusted immediately and skip verification**, receiving neither checksum nor signature checks. A rule like `group="com.mycompany"` can be very broad; if an internal artifact/mirror is compromised, the exception silences alarms.

Choose this priority order:

1. **Best:** publish stable artifacts with checksums/signatures and verify them via XML just like external dependencies.
2. **If publisher does not sign:** use approved checksums instead of skipping verification altogether.
3. **If a technical exception is justified:** restrict to exact group/name/version/file, record `reason`, owner, re-evaluation deadline, and impact.
4. **Never use:** wildcard trust for an entire repository or all artifacts just for a green build.

Similarly, skipping verification on `-sources.jar` or `-javadoc.jar` to speed up IDE imports is a protection-reducing decision, because documentation/sources can also be altered. Gradle supports trust rules by file pattern, yet they should not be enabled by habit.

## 12. How do dependency verification and dependency locking work together?

Both files are typically managed in the same PR when upgrading a dependency:

```text
gradle.lockfile                  -> final resolved versions
gradle/verification-metadata.xml -> checksums/signatures of trusted files
```

For example:

- `gradle.lockfile` holds `org.apache.commons:commons-lang3:3.17.0` in locked configurations.
- `verification-metadata.xml` holds checksums for the JAR/POM/metadata related to version 3.17.0.
- If the build requests 3.18.0 and updates lock state, the XML still needs **verification evidence for the new version's artifacts**.
- If the 3.17.0 artifact has its bytes altered while the lock still records 3.17.0, checksum verification catches it.

Both `--write-locks` and `--write-verification-metadata` **are file-writing operations**, yet they write **different data**. Do not run them as "inspect info" steps and commit blindly regardless of diff. Distinguish:

```bash
# Illustrating both mechanisms only; each command writes its own state:
./gradlew dependencies --write-locks
./gradlew --write-verification-metadata sha256 help
```

The first command is meaningful once dependency locking is enabled on the appropriate configurations. The second creates/updates verification metadata. For production upgrades, update dependencies and handle lock/verification in **one reviewed change** so the graph and evidence align.

Do not use dependency locking to "trust an artifact," and do not use checksums to "lock versions" of a transitive graph. If the application needs CVE clearance, use SCA/advisory scanning and update dependency policy in parallel.

## 13. Maintaining verification metadata across upgrades

### 13.1. Adding a new module

If a build adds:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

to a project with strict verification enabled where the XML does not yet know that module, resolution can fail due to a missing checksum. Obtain new metadata via the bootstrap + audit workflow. Do not permanently switch CI to lenient.

### 13.2. Upgrading a version

When changing `3.17.0` to a newly vetted version:

1. Review changelogs, licenses, CVEs, and source repository.
2. Confirm requested/selected versions via `dependencyInsight`.
3. Bootstrap records for new artifacts.
4. Verify checksums/signatures **for each exact version and file**.
5. Review the XML diff; do not arbitrarily delete module entries still appearing in other configurations.
6. If dependency locking is enabled, intentionally update lock state.
7. Run strict CI and relevant unit/integration/smoke tests.

Gradle does not automatically know whether an old entry is still needed by an infrequently run task, so it does not auto-delete all stale records. Prune XML based on the actual graph and CI schedule, not merely a single `runtimeClasspath` report.

### 13.3. Multiple repositories or mirrors with differing POMs

The same module/version sometimes has different POM bytes across two repositories due to whitespace, timestamps, or publishing policies. Do not assume both are valid merely because coordinates match. Compare metadata, transitive dependencies, and publishing origins; once you have verified both copies are publisher-accepted, Gradle allows recording an additional checksum via `also-trust`:

```xml
<artifact name="apache-13.pom">
    <sha256 value="2fafa38abefe1b40283016f506ba9e844bfcf18713497284264166a5dbf4b95e">
        <also-trust value="ff513db0361fd41237bef4784968bc15aae478d4ec0a9496f811072ccaf3841d"/>
    </sha256>
</artifact>
```

This excerpt takes the data format from Gradle documentation for a specific POM artifact; **do not** copy it into an arbitrary component. With `also-trust`, Gradle accepts any of the approved hashes, so adding a new value is a security decision, not merely a syntax fix.

### 13.4. Auxiliary files fetched by IDEs, Gradle plugins, and included builds

A single `./gradlew help` does not necessarily trigger every artifact download path in custom tasks or IDEs. A plugin may fetch runtime dependencies lazily; an IDE may download `sources` or `javadocs`; a build may have included builds. Build a checklist of representative commands (compile, test, codegen, packaging, plugin tasks, tooling) so metadata covers the surface actually used.

If sources/Javadocs download later without verification records, strict mode can report missing metadata. Do not rush to open wildcard trusts; update records through an appropriate vetting workflow.

## 14. Security pitfalls and limitations to understand

| Pitfall | Why it is dangerous or inaccurate | Right approach |
| --- | --- | --- |
| "Once XML is generated, the artifact is trusted." | Bootstrapping records whatever artifact is currently present, even if the source was compromised. | Review checksums/key fingerprints via independent sources before approving. |
| "SHA-256 proves who the author is." | Hashes only prove bytes match an expected value. | Cross-check publisher, PGP signing/trusted key, or independent channels. |
| "PGP signature passed, so the key must belong to the author." | The key could belong to someone else or not yet be trusted. | Verify the full fingerprint with the maintainer and narrow scope. |
| "A lockfile is enough to stop JAR tampering." | Locks mainly pin versions, not JAR byte hashes. | Use `verification-metadata.xml` alongside it. |
| "Verification eliminates CVEs." | An untampered artifact can still contain vulnerabilities. | Combine SCA/CVE scanning and upgrades. |
| Using `--dependency-verification off` to make CI green | Completely removes the integrity/provenance check layer. | Keep strict, investigate failures, and update reviewed metadata. |
| Leaving `lenient` on for releases | Unapproved artifacts can still be used. | Use lenient for isolated investigation, never as a release gate. |
| Copying actual hash into expected immediately on mismatch | Might approve a malicious artifact. | Halt, compare independent sources, and investigate mirrors/caches. |
| Using wildcard `trusted-artifacts` | Gradle skips verification across a broad scope. | Minimize exceptions, pin scope, track owner and reason. |
| Setting `verify-metadata=false` to shorten XML | POM/`.module` metadata can be altered to pull dangerous transitives. | Maintain metadata verification whenever security policy requires it. |
| Trusting short key IDs or default key servers | Keys may belong to wrong parties and short IDs are easily confused. | Cross-check full 40-hex fingerprints from the publisher. |
| Trusting every `origin="Verified"` | `origin` is merely an annotation, not cryptographic proof. | Record real documentation/approvals in code review. |
| Deleting XML and regenerating on errors | Loses the previously approved baseline and falls back to trust-on-first-use. | Investigate per artifact, review diffs, and restore when wrong. |
| Ignoring transitive dependencies | One direct JAR can pull in many other artifacts. | Bootstrap and audit against the real graph. |
| Running only `help --dry-run` and declaring the whole build covered | Does not resolve dependencies only fetched during task execution. | Run representative tasks and strict CI. |
| Assuming XML verifies every file downloaded by shell/`curl`/custom tasks | Downloads outside Gradle's dependency management are not automatically covered. | Manage external sources with separate checksum/signature checks. |
| Treating a Maven Central checksum and a hash from the same CDN as two independent sources | Both may share the same trust boundary controlled by one attacker. | Cross-check against the publisher or an independent channel. |
| Deleting stale entries without checking `buildSrc`/variants | Modules may still be used by plugins or rare tasks. | Audit the full build scope and CI matrix. |
| Disabling TLS validation to fetch keys or artifacts | Opens the door to man-in-the-middle attacks. | Use proper HTTPS and CA/trust stores. |

## 15. Decision-based troubleshooting guide

```text
Build failed on dependency verification?
|
+-- Missing checksum / missing verification metadata?
|      |
|      +-- New artifact or new version?
|      |      -> Verify source, bootstrap new entry, review diff.
|      |
|      +-- New POM/.module/sources/Javadoc?
|             -> Check exact filename and scope, update metadata.
|
+-- Actual SHA-256 differs from expected?
|      -> Halt automatic approval.
|      -> Inspect publisher, repository, cache, mirror, independent checksum.
|      -> Only adjust expected/also-trust with valid evidence.
|
+-- Valid signature, yet key is untrusted?
|      -> Verify full fingerprint via official channel.
|      -> Add key to the right scope if approved.
|
+-- Signature mismatch or suspected compromised key?
|      -> Reject artifact, investigate publisher/mirror.
|
+-- Unresolved module / 401 / 404 / SSL / No matching variant?
       -> Likely a resolution/repository error, not checksum verification.
       -> Read the root cause and fix coordinates, permissions, or attributes.
```

When an error is not verification-related but caused by a repository, do not "fix" it by adding hashes. When an error is a checksum/signature failure, do not "fix" it by passing `--refresh-dependencies` and hoping everything passes. `--refresh-dependencies` can make Gradle recheck caches/metadata, yet it neither changes expected checksums nor proves a new artifact is safe.

## 16. Practice exercises

**Exercise 1 — Integrity and provenance:** Explain why a SHA-256 matching a JAR obtained from the same compromised repository does not prove a trustworthy publisher. If a PGP signature exists, what extra step must the team take before trusting the public key?

**Exercise 2 — File and scope:** In a root build containing `:app`, `:lib`, `buildSrc`, and an included build, where is the verification file placed? Why might reviewing only one direct JAR fail to cover the whole build?

**Exercise 3 — Bootstrap:** From the lab project in section 6, run `./gradlew --write-verification-metadata sha256 help`. Locate the JAR and POM entries for Commons Lang. Read `origin` and identify the steps required before accepting the baseline.

**Exercise 4 — Strict mode:** In a lab copy, intentionally change an artifact's SHA-256 to 64 zeros (`0`). Run `strict`, observe the error, and **restore the reviewed XML**. Why must the fake hash never be committed?

**Exercise 5 — Locking vs verification:** Suppose the lockfile still selects `3.17.0`, yet a mirror returns a JAR with different bytes. Which mechanism detects what? When upgrading to `3.18.0`, how must both lock state and verification metadata be managed?

**Exercise 6 — No signature:** An independently verified artifact lacks a PGP `.asc` file. Should it be skipped altogether? Describe how to use a reviewed SHA-256 fallback checksum.

**Exercise 7 — Untrusted key:** A PGP signature is valid yet the key is not in the trusted list. Should you trust the fingerprint just because a key server returned the ID? How do you verify identity and restrict trust by module?

**Exercise 8 — Large XML:** The metadata file contains many records from older versions. Why not delete them all by comparing against a single `runtimeClasspath`? Which source sets, plugins, and task executions might still need older entries?

**Exercise 9 — CI:** Design a gate: bootstrap on a review branch, compare checksums/signatures, evaluate CVEs, save diffs, run `strict` in CI, and run tests. When a publisher republishes a POM at the same version with slightly different content, what evidence does the `also-trust` approval workflow need?

**Exercise 10 — Hashing in Java:** Compile `Sha256Example.java` from section 7. Explain why the output is the hash of the bytes `abc` and cannot be copied into the Commons Lang entry in the verification XML.

### Quick answers

1. **Where does the verification file live?** `gradle/verification-metadata.xml` of the root build.
2. **Does creating the file enable verification?** Yes, Gradle detects the file to enforce policy, though an empty file is insufficient for external dependencies.
3. **What does a SHA-256 checksum prove?** That bytes match a **trusted** expected hash.
4. **What part does a PGP signature address?** A signature from a key; key identity/trust must still be checked beyond mathematical validation.
5. **Default verification mode?** `strict` when verification is enabled.
6. **Is `lenient` suitable for releases?** No; it can allow builds to continue despite verification errors.
7. **Is `--write-verification-metadata` read-only?** No; it creates/updates the file.
8. **What file does `--dry-run` with the bootstrap command create?** `gradle/verification-metadata.dryrun.xml`, which may omit resolutions occurring during task execution.
9. **Is `origin="Verified"` cryptographic proof?** No; it is descriptive annotation metadata.
10. **Why is having only `gradle.lockfile` not enough?** It locks versions, not artifact bytes.
11. **Does Gradle automatically scan CVEs via verification?** No.
12. **What does a `trusted-artifacts` rule do?** Allows matching artifacts to skip verification, requiring security review.
13. **What if an artifact has multiple hashes due to different repositories?** Investigate sources; only use `also-trust` after verifying every accepted hash.
14. **Are SNAPSHOT/changing libraries verified by Gradle like immutable dependencies?** No; per Gradle documentation there are exceptions for changing dependencies.
15. **First step on a real checksum mismatch?** Halt approval, preserve evidence, cross-check sources, and find the root cause.

## 17. Official references

- **Gradle — Verifying Dependencies / Securing Dependencies**, XML file, SHA-256, PGP, trusted keys, modes, bootstrapping, troubleshooting: https://docs.gradle.org/current/userguide/dependency_verification.html
- **Gradle — Securing Dependencies**, integrity, authenticity, and vulnerability screening: https://docs.gradle.org/current/userguide/securing_dependencies.html
- **Gradle — Locking Versions**, lock state and differences from checking artifact bytes: https://docs.gradle.org/current/userguide/dependency_locking.html
- **Gradle — Dependency Resolution Basics**, graph/module/variant/artifact: https://docs.gradle.org/current/userguide/dependency_resolution_basics.html
- **Gradle — Dependency Caching**, metadata and artifact cache: https://docs.gradle.org/current/userguide/dependency_caching.html
- **Gradle — Command-Line Interface**, `--write-verification-metadata`, `--dependency-verification`, `--export-keys`: https://docs.gradle.org/current/userguide/command_line_interface.html
- **Gradle — Viewing and Debugging Dependencies**, `dependencies` and `dependencyInsight`: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
- **Gradle — Securing Repositories**, HTTPS, mirrors, and chain of trust: https://docs.gradle.org/current/userguide/securing_repositories.html
- **Gradle — Verification Metadata XSD** (XML/schema format): https://schema.gradle.org/dependency-verification/dependency-verification-1.4.xsd

**Summary:** `verification-metadata.xml` describes **which artifacts and keys the team has approved for Gradle to check**, via per-file hashes and PGP fingerprints. Bootstrapping helps **collect data**, not automatically **prove sources are trustworthy**. The right process is identifying the publisher, gathering independent evidence, reviewing XML and lockfiles, running strict CI, treating mismatches as incidents requiring analysis, and only then accepting artifacts into the supply chain.
