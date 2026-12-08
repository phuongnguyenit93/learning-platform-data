# Handling Verification Failures Without Disabling Global Checks in Gradle

## Lesson Objectives

Gradle **dependency verification** detects libraries, plugins, or metadata altered compared to the checksums/signatures accepted by the build. A verification error is not merely a "missing configuration preventing the build from running": it could be a legitimate new dependency, a mirror glitch, a corrupted cache, a publisher altering bytes under the same version, or a supply-chain incident. **Never fix one artifact's failure by disabling verification for the entire build.**

After this lesson, you will be able to:

1. Distinguish **checksum missing**, **checksum mismatch**, **PGP untrusted key**, **key unavailable**, **invalid signature**, and non-verification network/repository errors.
2. Read Gradle reports to pinpoint the exact **`group:name:version`**, filename, configuration, repository, expected/actual checksums, and key fingerprint.
3. Understand `gradle/verification-metadata.xml`, its build-wide scope, `verify-metadata`, `verify-signatures`, and `strict`/`lenient`/`off`.
4. Generate metadata using `--write-verification-metadata sha256` and `sha256,pgp`, review diffs, verify against independent sources, and never blindly trust newly generated hashes.
5. Add the exact hash for an artifact; use `also-trust` only when both byte variants are genuinely proven valid.
6. Trust the right PGP key within an appropriate scope, distinguish public keys in the **keyring** from **`trusted-key`**, and use `--refresh-keys` and `--export-keys`.
7. Handle rare cases needing **`ignored-key` + verified SHA-256** without removing protection from other artifacts.
8. Practice a checksum failure on a **local Maven repository** with a runnable Java 17 program; restore `strict` without switching to `off`.
9. Operate CI with an investigation checklist, evidence logging, XML review, and exception removal when no longer needed.

Examples use Gradle **Groovy DSL**, Java **17+**, and the Gradle Wrapper. This Markdown guide is self-contained; the `demo:` GAVs are created locally by the learner, not external Internet dependencies.

## 1. Checksums, signatures, and artifact provenance

A Maven module typically contains:

~~~text
org/example/engine/1.0/
├── engine-1.0.pom
├── engine-1.0.jar
├── engine-1.0.module         (if published by the publisher)
├── engine-1.0.jar.asc       (if signed by the publisher)
└── engine-1.0.pom.asc       (if the POM is signed)
~~~

**POM/Gradle Module Metadata** can declare transitive dependencies. Therefore metadata must also be verified: an altered POM can pull foreign code into the graph even if the main JAR stays untouched. Gradle verification also applies to plugin artifacts and files downloaded via dependency management.

### 1.1. What problem do checksums solve?

**SHA-256** hashes the bytes of a file. When the build declares a file's SHA-256 and Gradle computes a different value, **the current file differs from the approved baseline**.

That alone does not reveal the cause. It could be:

- Corrupted download cache.
- A mirror returning a POM with different whitespace or timestamps.
- A publisher republishing a JAR under the same coordinates/version.
- A rogue repository positioned earlier shadowing the official module.
- Intentional file tampering or a supply-chain attack.

Checksums **do not automatically authenticate the publisher**. If you compute the hash of a malicious file and save it as the expected baseline, Gradle will happily verify that malicious file on future runs. Thus, **independent sources and a review step when adding hashes** are core.

### 1.2. How PGP signatures differ from SHA-256

PGP uses a **file signature** and a public key. It checks whether bytes match a signature created by the corresponding private key. However:

- A valid signature does not prove the key holder is authorized to publish that module.
- Names/emails in a public key can be freely chosen by whoever generated the key.
- A key on a key server is not automatically the publisher's official key.
- A key in a local keyring merely supplies public-key material; it does not mean the key is **trusted** for every module.

Proper PGP therefore needs three steps: **cryptographic signature check**, **full fingerprint identity verification**, and **a trust policy scoped by artifact/publisher**.

### 1.3. Verification scope

Gradle verifies artifacts fetched through the dependency resolution engine, including JARs/ZIPs, POMs, Ivy descriptors, Gradle Module Metadata, plugin artifacts, and transitives. Gradle documentation notes exceptions for **changing dependencies**, especially `SNAPSHOT`s, and artifacts produced inside the current build itself. Do not claim verification replaces all build-output checks or runtime security controls.

## 2. The `gradle/verification-metadata.xml` file

Gradle automatically enables verification when it detects:

~~~text
PROJECT_ROOT/gradle/verification-metadata.xml
~~~

A skeleton XML:

~~~xml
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
~~~

**This is only a skeleton, not a complete file for a project with external dependencies.** Because no checksums exist yet, a strict build will typically fail when fetching artifacts. In real work, use a Gradle-generated and reviewed file, rather than replacing an existing file with this skeleton.

- **`verify-metadata=true`** protects resolved metadata artifacts.
- **`verify-signatures=false`** means PGP signature verification is not yet enabled; configured SHA-256 hashes are still checked by Gradle.
- **`components`** records `group`/`name`/`version`, filename, and individual hashes/keys per artifact.
- **`trusted-keys`** defines accepted signing keys.
- **`trusted-artifacts`** is a mechanism exempting matched files from verification and carries risk.
- **`ignored-keys`** ignores signing keys within the configured scope; use very sparingly.

### 2.1. Scope is broader than just `:app`

A single verification metadata file applies to the root project, subprojects, **`buildSrc`**, and included-build cases per Gradle's rules. A new plugin or test-only library can fail the build even when the app's `implementation` dependencies did not change.

Because this is a build-wide protective configuration, **changes to trust entries must be reviewed as security changes**, not merely compilation fixes.

### 2.2. JAR and POM are two distinct files

For example, module **`demo:parser:2.0`** has:

~~~text
parser-2.0.jar
parser-2.0.pom
~~~

A JAR's hash cannot serve as the POM's hash. If Gradle reports missing metadata for a POM, add the POM checksum after verification; do not disable `verify-metadata` just to skip one POM.

## 3. Modes: `strict`, `lenient`, `off`

| Mode | Behavior | Is it a primary fix? |
| --- | --- | --- |
| **strict** | Fails when a dependency fails verification | **Yes**, maintain as default for CI/releases |
| **lenient** | Warns yet allows the build to continue | **No**, can execute untrusted code |
| **off** | Performs no dependency verification | **No**, removes the protective barrier |

Strict command:

~~~bash
./gradlew --dependency-verification strict build
~~~

Or in `gradle.properties`:

~~~properties
org.gradle.dependency.verification=strict
~~~

The **`lenient`** and **`off`** options do not fix a bad artifact. They only change how Gradle reacts. An altered JAR can still enter the compiler, test runner, or runtime. **Never commit `off`/`lenient` mode to CI to turn a build green.**

### 3.1. Do not do any of the following

- Delete, rename, or remove **`verification-metadata.xml`**.
- Switch the whole build to `off` because of one dependency.
- Use `verify-metadata=false` merely to bypass a POM.
- Disable `verify-signatures` build-wide because of one uninvestigated bad signature.
- Trust all artifacts in a repository or group because of one local failure.
- Add the actual hash from an error log into allowed hashes without independent-source evidence.
- Disable verification on code-running configurations like `compileClasspath`/`runtimeClasspath`.

## 4. Reading and classifying errors before fixing

| Error type | Common symptom | Priority action |
| --- | --- | --- |
| Missing checksum | **checksum is missing from verification metadata** | Verify the new artifact and add its hash |
| Checksum mismatch | **expected sha256 ... but was ...** | Investigate bytes/source; do not auto-accept |
| Untrusted signing key | **passed verification but key isn't trusted** | Check fingerprint/owner, then trust with narrow scope |
| Key download failed | **key wasn't found in any key server** | Check keyring, network, keyserver, `--refresh-keys` |
| Signature mismatch | **signature didn't match** | Serious; investigate publisher, mirror, `.asc` |
| Missing module/JAR | **Could not find module/artifact** | Fix publishing/repositories, not SHA entries |
| Network/auth error | HTTP 401/403/5xx, timeout | Fix credentials/proxy/repo |

### 4.1. Triage checklist

Record:

1. **Gradle Wrapper/JDK version**.
2. Failing task and configuration.
3. **`group:name:version`** and **artifact filename**, including POM/JAR/classifier.
4. Repository serving the artifact vs the repository the build expected.
5. Expected/actual SHA-256 or key ID/fingerprint.
6. Who recently changed dependencies, plugin versions, repos, lockfile, or XML.
7. Independent source able to verify bytes/key.
8. Metadata that might leak via logs, such as private repository URLs or tokens.

**Never share unredacted debug logs containing secrets** with public services.

### 4.2. HTML report and verbose console

Gradle normally produces an **HTML verification report** upon failure. On CI where opening HTML is awkward, set:

~~~properties
org.gradle.dependency.verification.console=verbose
~~~

This property only changes report verbosity; **it does not relax verification**. When needed, use `--info` for extra context; `--debug` produces very large output and may contain sensitive details.

## 5. Missing checksum for a new dependency

Abbreviated log example:

~~~text
Dependency verification failed for configuration ':compileClasspath':
On artifact parser-3.0.jar (org.example:parser:3.0):
checksum is missing from verification metadata.
~~~

This typically reflects a dependency update or a new transitive dependency — **not automatic proof of an attack**, yet also not automatically safe.

### 5.1. Proper remediation workflow

1. Inspect the graph and identify which dependency/plugin pulls the module in.
2. Confirm coordinates, version, repository, and official publisher.
3. Obtain the SHA-256 through an independent trusted channel or a signature with a verified fingerprint.
4. Add the checksum for the exact **component and artifact file** into XML.
5. If many new artifacts exist, bootstrap **candidate entries** and review them.
6. Run `strict` for the tasks/configurations actually requiring the artifact.
7. Commit the minimal diff with review evidence.

### 5.2. Bootstrapping does not mean the artifact is trusted

Gradle commands:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

~~~bash
./gradlew --write-verification-metadata sha256 build
~~~

Gradle can resolve multiple configurations and write hashes. However, a custom task that only resolves dependencies at execution time can leave **`help` with insufficient coverage**; in that case use the appropriate task.

**Bootstrapping reads whatever bytes are currently in the repository.** If the source was altered before bootstrapping, Gradle can record hashes of malicious bytes. Therefore **reviewing changes and proving provenance** is mandatory.

### 5.3. Previewing without overwriting the main file

~~~bash
./gradlew --write-verification-metadata sha256 help --dry-run
~~~

Gradle can generate **`verification-metadata.dryrun.xml`** for review. Because dry-run does not execute tasks, it can miss artifacts resolved only during task execution. Do not use a preview as proof every dependency has been checked.

### 5.4. Reviewing XML after bootstrapping

- Run `git diff -- gradle/verification-metadata.xml`.
- Inspect artifact filenames, versions, and newly added transitive modules.
- Cross-check generated SHAs against publisher/trusted sources.
- Entries with `origin="Generated by Gradle"` are not proof a reviewer checked them.
- Once verified, you can set `origin="Verified"` and `reason` describing the check; these are informational metadata, and Gradle does not treat them as cryptographic validation.
- Review all **`trusted-keys`/`ignored-keys`** automatically added by PGP bootstrapping.
- Do not accept a sweeping diff when only adding one dependency without explaining all remaining changes.

### 5.5. Example XML entry

~~~xml
<component group="antlr" name="antlr" version="2.7.7">
    <artifact name="antlr-2.7.7.jar">
        <sha256
            value="88fbda4b912596b9f56e8e12e580cc954bacfb51776ecfddd3e18fc1cf56dc4c"
            origin="Verified"
            reason="Artifact bytes reviewed against a trusted distribution"/>
    </artifact>
</component>
~~~

This illustrates the structure based on Gradle documentation; **never apply this hash to another artifact**. This is a fragment added inside the `<components>` section of a real XML file, not a full file.

## 6. Checksum mismatch: investigate first, fix second

Message format:

~~~text
expected a 'sha256' checksum of '...'
but was '...'
~~~

Gradle is reporting bytes do not match the approved value. Causes can include a corrupted cache, a mirror returning a different file, publisher republishing, source shadowing, or compromise.

### 6.1. 10-step runbook

1. Do not publish/deploy the suspect artifact.
2. Record GAV, filename, expected/actual, repo, and timestamp.
3. Compare repo order, mirrors, local Maven, credentials, and content filters.
4. Check for any official release/republication.
5. Independently compute the SHA-256 of the actual file if permitted.
6. Obtain the official checksum/signature from a trusted publisher source.
7. If local cache corruption is suspected, test with a **separate Gradle User Home** rather than wiping the whole cache and losing forensic evidence.
8. If a mirror serves wrong bytes, fix the mirror or routing.
9. Only once the new artifact is approved, update **the exact checksum of the exact file**, with a documented reason.
10. Re-run `strict` and tests in a controlled environment.

### 6.2. Commands to compute SHA-256

Linux:

~~~bash
sha256sum path/to/library.jar
~~~

macOS:

~~~bash
shasum -a 256 path/to/library.jar
~~~

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\path\to\library.jar
~~~

Hashing helps compare bytes, yet **does not replace source verification**: even a malicious file has a valid hash.

### 6.3. `--refresh-dependencies` does not fix trust errors

~~~bash
./gradlew --dependency-verification strict --refresh-dependencies build
~~~

This flag requests revalidating metadata/artifacts per cache policy. It **does not automatically update the expected hash**, does not necessarily redownload all files, and does not turn a mismatched file into a valid one.

### 6.4. `also-trust` for two verified variants

When a POM from two repositories has different bytes yet both are verified as legitimate publications, Gradle supports multiple hashes:

~~~xml
<component group="org.apache" name="apache" version="13">
    <artifact name="apache-13.pom">
        <sha256 value="2fafa38abefe1b40283016f506ba9e844bfcf18713497284264166a5dbf4b95e">
            <also-trust value="ff513db0361fd41237bef4784968bc15aae478d4ec0a9496f811072ccaf3841d"/>
        </sha256>
    </artifact>
</component>
~~~

This is a syntax example from Gradle, not an instruction to accept unknown hashes. **Do not automatically add every actual hash to `also-trust`.** For a JAR whose binary changed under the same GAV, prioritize checking the publisher/mirror and a new release version.

## 7. PGP signature valid, yet key is untrusted

Sample message:

~~~text
Artifact was signed with key ... and passed verification,
but the key isn't in your trusted keys list.
~~~

Distinguish:

- **Signature valid**: PGP cryptographic math passes.
- **Key trusted**: the project has verified this key's authority to sign the artifact.
- **Publisher official**: the key fingerprint was confirmed via official website/release docs or an independent trusted source.

**Key name/email is not enough.**

### 7.1. Key verification workflow

1. Obtain the **full 40-hex-character fingerprint** for PGP/`trusted-key`, never short IDs.
2. Cross-check against the maintainer website, `KEYS`, or official release source.
3. Check whether there was a legitimate key rotation.
4. Pick the smallest appropriate trust scope by `group`/`name`/`version`/`file`.
5. Record source and `reason` in the review.
6. Run `strict` on the artifact and build.

### 7.2. Entry for a single artifact

~~~xml
<component group="com.github.javaparser" name="javaparser-core" version="3.6.11">
    <artifact name="javaparser-core-3.6.11.jar">
        <pgp value="8756c4f765c9ac3cb6b85d62379ce192d401ab61"
             reason="Fingerprint independently verified"/>
    </artifact>
</component>
~~~

The key above is a Gradle documentation example; **do not blindly trust that key for real project artifacts**.

### 7.3. Scoping `trusted-keys` per module

Inside the `<configuration>` section of the XML:

~~~xml
<trusted-keys>
    <trusted-key
        id="8756c4f765c9ac3cb6b85d62379ce192d401ab61"
        group="com.github.javaparser"
        name="javaparser-core"
        reason="Publisher key ownership reviewed"/>
</trusted-keys>
~~~

Relevant attributes can include **`group`, `name`, `version`, `file`, `regex`, `origin`, `reason`**. Restrict trust to the right publisher/artifact; do not place a fingerprint globally just because one new module carries a signature.

## 8. PGP key cannot be found

Errors typically say **`key wasn't found in any key server`**. Causes can include keyserver downtime, firewall/proxy, the key not being published by the publisher, missing key in the local keyring, or Gradle caching the missing lookup.

### 8.1. Retrying after resolving network/keyserver issues

Gradle can cache missing-key results for around **24 hours**. Retry command:

~~~bash
./gradlew --refresh-keys --dependency-verification strict build
~~~

**`--refresh-keys` does not automatically trust keys**: it only forces refreshing public-key lookups. Once downloaded, the fingerprint must still be verified with the publisher.

### 8.2. Using a reviewed public keyring

Gradle can read:

~~~text
gradle/verification-keyring.keys
gradle/verification-keyring.gpg
~~~

Public keys can be exported:

~~~bash
./gradlew --export-keys
~~~

A keyring helps network-restricted CI and reduces keyserver calls. However, **having a key in the keyring does not mean it is trusted**, because `verification-metadata.xml` decides which keys are authorized to sign which artifacts. Review the keyring alongside XML when committing.

## 9. Signature mismatch: not merely a missing key

**`Signature didn't match`** means the signature and bytes do not correspond. An `.asc` file on a mirror could be corrupt, a POM rewritten, an artifact swapped, or the publisher had an issue. Stop using the artifact for releases and inspect both the original artifact and signature.

### 9.1. Narrow exception when a publisher bug is confirmed

When **you have independently proven the bytes are genuine yet the published signature is broken**, Gradle allows an `ignored-key` for **that exact artifact** paired with a trusted checksum:

~~~xml
<component group="com.github.javaparser" name="javaparser-core" version="3.6.11">
    <artifact name="javaparser-core-3.6.11.pom">
        <ignored-keys>
            <ignored-key
                id="379ce192d401ab61"
                reason="Publisher signature mismatch independently investigated"/>
        </ignored-keys>
        <sha256 value="a2023504cfd611332177f96358b6f6db26e43d96e8ef4cff59b0f5a2bee3c1e1"/>
    </artifact>
</component>
~~~

This is a schema example from Gradle documentation, not an approval of a real exception for JavaParser. **If you ignore a key without supplying a checksum**, Gradle can continue failing because the artifact lacks a trusted verification mechanism.

### 9.2. Do not ignore an entire group over one POM

One POM with a bad signature does not mean every JAR in the same group is broken. Broad exceptions hide unintended changes. Prefer fixing the publisher/mirror, or an exact single-artifact `ignored-key` + hash with owner, reason, review, and removal criteria.

## 10. `trusted-artifacts` and narrowly scoped verification disabling

**`trusted-artifacts`** makes Gradle **skip verification** for matched files. It can target `group`/`name`/`version`/`file`:

~~~xml
<trusted-artifacts>
    <trust group="demo" name="docs-only" version="1.0"
           file="docs-only-1.0-javadoc.jar"
           reason="Explicitly reviewed exception for a documentation artifact"/>
</trusted-artifacts>
~~~

Even when trusting only Javadoc, that artifact goes unverified; if hashable, **checksums are still better**. Do not write:

~~~xml
<trusted-artifacts>
    <trust group="demo"/>
</trusted-artifacts>
~~~

just to fix one JAR in a group. That exception extends far beyond the scope of the error.

Gradle also has the API:

~~~groovy
configurations.named('versionDiscovery') {
    resolutionStrategy.disableDependencyVerification()
}
~~~

**This is only an API example** for an existing configuration used to discover previously unknown versions. It lowers protection and Gradle emits a warning. Never use it on production compile/runtime/test classpaths or treat it as a fix for checksum mismatches. For this lesson, **do not use scoped disabling**: the proper fix is accurate checksum/PGP metadata.

## 11. Runnable Java 17 lab: from missing checksum to strict PASS

The lab creates a completely local Maven module **`demo:verified-greeting:1.0`** using Java 17, then applies Gradle verification metadata. We trigger errors intentionally by editing **the lab's XML**, not altering real artifacts. Never do this on production builds.

### 11.1. Directory tree

~~~text
verification-lab/
├── settings.gradle
├── build.gradle
├── FixtureGenerator.java
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/main/java/demo/App.java
├── lab-repo/
│   └── demo/verified-greeting/1.0/
│       ├── verified-greeting-1.0.pom
│       └── verified-greeting-1.0.jar
└── gradle/verification-metadata.xml
~~~

The **Wrapper** must be Gradle-generated or taken from a trusted project; do not hand-craft Wrapper JARs. JDK 17+ and a compatible Gradle version are required; preparing the distribution/toolchain may need network access, whereas fixture dependencies need no Maven Central access.

### 11.2. settings.gradle

~~~groovy
rootProject.name = 'verification-lab'
~~~

### 11.3. FixtureGenerator.java

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public final class FixtureGenerator {
    public static void main(String[] args) throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Requires JDK 17+");
        }

        Path source = Path.of(
                "fixture-build", "src", "demo", "Greeting.java"
        );
        Path classes = Path.of("fixture-build", "classes");
        Files.createDirectories(source.getParent());
        Files.createDirectories(classes);

        String body = """
                package demo;
                public final class Greeting {
                    public static String message() {
                        return "Verified local module";
                    }
                }
                """;
        Files.writeString(source, body, StandardCharsets.UTF_8);

        int exit = compiler.run(
                null, null, null,
                "--release", "17",
                "-d", classes.toString(),
                source.toString()
        );
        if (exit != 0) {
            throw new IOException("javac failed: " + exit);
        }

        Path module = Path.of(
                "lab-repo", "demo", "verified-greeting", "1.0"
        );
        Files.createDirectories(module);

        String pom = """
                <project xmlns="http://maven.apache.org/POM/4.0.0">
                  <modelVersion>4.0.0</modelVersion>
                  <groupId>demo</groupId>
                  <artifactId>verified-greeting</artifactId>
                  <version>1.0</version>
                  <packaging>jar</packaging>
                </project>
                """;
        Files.writeString(
                module.resolve("verified-greeting-1.0.pom"),
                pom,
                StandardCharsets.UTF_8
        );

        try (JarOutputStream jar = new JarOutputStream(
                Files.newOutputStream(
                        module.resolve("verified-greeting-1.0.jar")
                ))) {
            jar.putNextEntry(new JarEntry("demo/Greeting.class"));
            Files.copy(classes.resolve("demo/Greeting.class"), jar);
            jar.closeEntry();
        }

        System.out.println("Generated local Maven module.");
    }
}
~~~

Standalone Java file, compilable with JDK 17+:

~~~bash
javac FixtureGenerator.java
java FixtureGenerator
~~~

Stdout on success:

~~~text
Generated local Maven module.
~~~

The generator compiles `demo.Greeting` and creates a JAR/POM in Maven layout. **Do not re-run the generator after saving hashes** without reason, as ZIP/JAR timestamps can alter bytes even with identical source.

### 11.4. build.gradle

~~~groovy
plugins {
    id 'application'
}

repositories {
    maven {
        name = 'localLab'
        url = uri('lab-repo')
    }
}

dependencies {
    implementation 'demo:verified-greeting:1.0'
}

application {
    mainClass = 'demo.App'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

### 11.5. src/main/java/demo/App.java

~~~java
package demo;

public final class App {
    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
~~~

Before verification metadata exists:

~~~bash
./gradlew run
~~~

PowerShell:

~~~powershell
.\gradlew.bat run
~~~

Stdout printed by `App`:

~~~text
Verified local module
~~~

A build succeeding without XML **is not proof it verified the artifact**.

### 11.6. Generating metadata, reviewing, and running strict

Run:

~~~bash
./gradlew --write-verification-metadata sha256 run
~~~

Find in the generated **`gradle/verification-metadata.xml`**:

- `component group=demo name=verified-greeting version=1.0`.
- Artifacts `verified-greeting-1.0.pom` and `verified-greeting-1.0.jar`.
- The SHA-256 of each file, without confusing one hash for both files.
- Any other entries actually needed by the build, with no foreign sources.

With a self-created lab, we know the artifact's producer is the program we just ran. With Internet dependencies, you must additionally review the publisher/independent hashes.

Re-run strict:

~~~bash
./gradlew --dependency-verification strict clean run
~~~

Windows:

~~~powershell
.\gradlew.bat --dependency-verification strict clean run
~~~

Expected stdout:

~~~text
Verified local module
~~~

### 11.7. Intentionally creating failure A: missing checksum

Back up or commit the valid XML. Find component `demo:verified-greeting:1.0` and **delete only the artifact entry for `verified-greeting-1.0.jar`**, leaving the POM and other entries intact.

Run:

~~~bash
./gradlew --dependency-verification strict clean run
~~~

Gradle must fail verification because the JAR lacks checksum/trust metadata. Exact log wording varies by version, yet clearly identifies the missing artifact.

**Fix:** restore the JAR entry from the reviewed XML, and re-run strict. Never turn off `verify-metadata` or switch to `off`.

### 11.8. Intentionally creating failure B: wrong SHA-256

With valid XML, change **one hex character** in the SHA-256 of `verified-greeting-1.0.jar` to another hex character, keeping 64 hex digits. For example, if the first character is `a` change it to `b`, or if `b` change to `a`. Do not modify the JAR/POM.

Run strict:

~~~bash
./gradlew --dependency-verification strict clean run
~~~

Gradle must detect **`expected != actual`** and fail. **Restore the SHA from the valid XML before the intentional edit**, and re-run strict; `App` stdout is:

~~~text
Verified local module
~~~

In production, never update `expected` solely based on `actual`; an independent source is required. This lab demonstrates checksum matching in action, not the real-world "hash approval" workflow.

### 11.9. Summary of lab results

| State | Result |
| --- | --- |
| No `verification-metadata.xml` | Build can run; verification not yet enabled |
| XML with reviewed SHAs | Strict passes; App runs |
| Deleted JAR artifact entry | Strict fails for missing metadata |
| Altered one SHA nibble | Strict fails for mismatch |
| Restored reviewed XML | Strict passes; App runs again |

**No need to use `lenient` or `off` in any step.**

## 12. PGP bootstrapping, keyrings, and review

For artifacts signed by publishers, metadata can be generated:

~~~bash
./gradlew --write-verification-metadata sha256,pgp build
~~~

Gradle may generate `trusted-keys` or `ignored-keys` optimistically when bootstrapping. **Do not auto-commit those entries.** Inspect every key fingerprint, scope, and fallback hash; cross-check the publisher's website/`KEYS`.

A safer workflow for critical dependencies:

1. Bootstrap SHA-256 and independently verify hashes.
2. Bootstrap PGP and inspect keys and signatures.
3. Restrict trust by publisher group/module/file.
4. Export public keys and commit a reviewed keyring if CI needs it.
5. Enforce strict verification in CI and never blindly trust auto-generated keys.

### 12.1. A public keyring is not a trust policy

- **`verification-keyring.keys/.gpg`** stores public keys so Gradle can verify signatures.
- **`trusted-keys`** in XML determines which keys are trusted for artifacts.
- **`.asc`** binds the signature to bytes.
- Official websites or independent sources verify fingerprint ownership.

All of these are necessary in a rigorous PGP workflow.

## 13. Repositories/mirrors can produce different hashes

A repository mirror might return a POM with different bytes than Maven Central. Or **`mavenLocal()`** might contain a locally published JAR differing from CI. Do not automatically treat the actual hash as valid when repository order changes.

Investigation steps:

1. Inspect effective repository list, URLs, order, and filters.
2. Check whether `mavenLocal()` or `flatDir` contains a same-GAV binary.
3. Check whether a mirror rewrites POMs or serves stale artifacts.
4. Verify checksums/signatures from the official publisher.
5. For internal groups, use **`exclusiveContent`** so they resolve only from private repos.
6. Fix the publisher/mirror/routing and re-run strict, rather than widening trust.

Example routing an internal group in `settings.gradle`:

~~~groovy
dependencyResolutionManagement {
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    url = uri('https://repo.company.example.invalid/releases')
                }
            }
            filter {
                includeGroup('com.company.internal')
            }
        }
        mavenCentral()
    }
}
~~~

The `.invalid` URL is strictly illustrative, not to be used directly. Exclusive content reduces shadowing, yet **does not replace checksum/PGP verification**.

## 14. Locking, verification, and caching

| Mechanism | Purpose |
| --- | --- |
| Version catalog | Request dependencies/versions via aliases |
| Dependency constraints/platform | Constrain version selection in the graph |
| Dependency locking | Preserve recorded selected versions |
| Dependency verification | Verify artifact bytes/signatures |
| Repository policy | Specify permitted origins |
| Dependency cache | Store downloaded artifacts/metadata |
| Build cache | Store task outputs |

A lockfile recording **`demo:engine:2.0`** does not prove the `engine` 2.0 JAR has approved bytes. If a mirror serves a different file at the same GAV, **locking may still accept the version**, whereas verification detects a hash mismatch. When debugging, **never edit the lockfile to fix a SHA-256 mismatch**.

## 15. CI runbook: step-by-step without disabling global verification

### 15.1. Triage

- Stop publishing/deploying unverified artifacts.
- Record GAV, filename, task/configuration, repository, expected/actual, fingerprint.
- Retrieve the HTML report or verbose console output.
- Inspect recent dependency/lock/verification XML diffs.
- Classify the exact error: missing, mismatch, key, signature, or network.

### 15.2. Independent verification

- Check official publisher/maintainer, release notes, signed releases/`KEYS`.
- Compare independent-channel SHA-256 against the downloaded file.
- Inspect repository order/mirror/proxy/`mavenLocal` and caches.
- Never rely solely on PGP key name/email or a single actual hash.
- If compromise is suspected, notify incident response.

### 15.3. Minimal change

- Missing metadata: add verified SHA for the exact file.
- Untrusted key: verify full fingerprint, then trust with narrow scope.
- Key unavailable: keyserver/keyring/`--refresh-keys`.
- Wrong signature: fix publisher or use a reviewed artifact+SHA exception.
- Two confirmed valid POMs: `also-trust` the exact hashes/file.
- Wrong repo: fix filter/routing first; do not exempt all artifacts from verification.

### 15.4. Strict QA and review

~~~bash
./gradlew --dependency-verification strict clean test
./gradlew --dependency-verification strict build
~~~

Also run custom tasks with special dependency resolution. Then review:

~~~bash
git diff -- gradle/verification-metadata.xml
~~~

Review the keyring if present. PRs should record independent evidence, reason, owner, reviewer, criteria for removing any exception, and strict CI confirmation.

## 16. Quick troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Missing checksum after dependency upgrade | New module/metadata | Review and add hash for the exact artifact |
| JAR passes, POM fails | POM needs verified metadata | Hash POM separately |
| expected differs from actual | Mirror/cache/tampering/republish | Investigate origin; do not auto-trust actual |
| Valid signature, yet key untrusted | Fingerprint not yet approved | Verify publisher, then trust with narrow scope |
| Missing keyserver key | Proxy, keyring, key cache | `--refresh-keys` / verified keyring |
| Invalid signature | Bad `.asc`/POM rewrite/compromise | Keep strict, investigate, ultra-narrow exception if warranted |
| CI fails while local passes | Different mode/cache/repository/XML | Compare configs; enable strict locally |
| Bootstrap generates odd `ignored-keys` | Key unfetchable or signature broken | Review each ignored key |
| Refresh did not fix failure | XML still rejects artifact | Fix origin/correct hash |
| Trusting whole group turned build green | Disabled verification across many artifacts | Replace with minimal hash/trust |
| HTTP 403 | Credential error | Fix auth; do not add hashes |
| Lockfile unchanged yet verification fails | Version unchanged, bytes changed | Check checksum/provenance |
| Build passes in `lenient` yet `strict` fails | Masked verification error | Restore strict; fix underlying error |

## 17. Exercises with answers

### Exercise 1 — Missing SHA

New library **`org.example:parser:3.0`** lacks SHA.

**Answer:** verify publisher/repository and true JAR/POM hashes, add reviewed entries to XML, and run `strict`. Do not switch to `off`.

### Exercise 2 — Expected SHA differs from actual

**Answer:** suspect changed bytes; do not auto-update expected. Check maintainer/mirror/cache and independent sources; approve bytes only with evidence.

### Exercise 3 — Valid signature, untrusted key

**Answer:** verify the 40-hex fingerprint with the publisher, add a trusted key scoped to the exact group/name/file, and run `strict`.

### Exercise 4 — Key unavailable

**Answer:** check proxy/keyserver and local keyring, use `--refresh-keys` when appropriate, and do not auto-trust arbitrary downloaded keys.

### Exercise 5 — Bad PGP signature, yet valid POM

**Answer:** verify POM and `.asc` via official sources. Only when a publisher signature bug is proven, use an artifact-scoped `ignored-key` with a verified SHA and `reason`.

### Exercise 6 — Two POM hashes

**Answer:** verify both are genuinely legitimate; use `also-trust` for that exact artifact if evidence warrants; do not trust the entire repository.

### Exercise 7 — Version locked yet JAR replaced

**Answer:** locks hold versions, verification checks bytes. Locking does not replace verification.

### Exercise 8 — CI wants `lenient`

**Answer:** no. `lenient` allows unverified artifacts to enter the build. Fix the root cause and keep `strict`.

### Exercise 9 — Does bootstrapping prove safety?

**Answer:** no. Bootstrapping can record the hash of an already tampered artifact. Independent review and verification are required.

### Exercise 10 — Entire group trusted

**Answer:** a broad exception leaves many artifacts unverified. Narrow scope to the exact artifact or use SHA/PGP.

## 18. Pre-merge checklist

- [ ] GAV, artifact filename, configuration, and repository are clear.
- [ ] Distinguished missing checksum from actual mismatch.
- [ ] New hashes/keys have independent verification sources.
- [ ] POM and JAR handled separately.
- [ ] Full fingerprint cross-checked with publisher.
- [ ] Keyring and `trusted-keys` not confused.
- [ ] `ignored-key` scoped strictly to artifact, paired with a trusted checksum.
- [ ] `also-trust` contains only multiple independently verified hashes.
- [ ] No overly broad `trusted-artifacts`.
- [ ] Mirror/`mavenLocal`/repository order reviewed.
- [ ] XML diff reviewed, with no leaked secrets.
- [ ] CI/releases keep `strict`, never `off`/`lenient`.
- [ ] Affected tasks/configurations executed under `strict`.
- [ ] Owner and removal plan documented for any exception once upstream fixes it.

## Official documentation

- [Gradle — Verifying Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): XML structure, SHA-256, PGP, trusted keys, modes, bootstrapping, and troubleshooting.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--dependency-verification`, `--write-verification-metadata`, `--refresh-keys`, `--export-keys`.
- [Gradle — Filtering Repository Content](https://docs.gradle.org/current/userguide/filtering_repository_content.html): content filters and `exclusiveContent`.
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories.html): repository definitions, Maven Local, mirrors.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking selected versions, does not replace byte checking.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): `--refresh-dependencies` and caching.

**Conclusion:** When Gradle reports dependency verification failed, **stay in `strict`**, identify the exact artifact and reason, cross-check checksums/keys from trusted sources, and change the XML with minimal scope. **Never fix a local error by dropping verification for the entire build.**
