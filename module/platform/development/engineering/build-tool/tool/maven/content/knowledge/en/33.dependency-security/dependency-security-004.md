# Checksum Verification and the Difference Between Integrity and Authenticity in Maven

## 1. Opening scenario

A Java project declares a Maven dependency and downloads the JAR from a repository. Maven compares the checksum of the received file with the checksum provided by the repository, finds a match, and continues the build. Can you conclude that the dependency is safe, released by the rightful maintainer, and free from tampering?

**No.** Within the scope of the check being performed, a matching checksum only shows that **the received bytes match the expected checksum value**. If both the artifact and the checksum come from a source that can be modified, the verifier has not proved the identity or legitimacy of the publisher.

Distinguish three questions:

1. **Integrity:** Do the current bytes match the reference?
2. **Authenticity:** Did the reference/bytes actually come from an accepted source or signer?
3. **Security/quality:** Does that legitimate artifact contain CVEs, dangerous code, logic bugs, or license/policy violations?

A SHA-256 hash can assist with the first question, but it cannot answer the second or third on its own. A digital signature paired with a verified public key provides stronger evidence of the signer's origin, yet even a valid signature **does not prove the code is free of security flaws**.

This lesson sits in the **Dependency Security — Maven Build Tool** series, focusing on **Maven artifact checksums, expected checksums, Resolver policies, trusted checksums, and digital signatures**. Examples use **Maven 3.9.x, Java 17+, and JUnit 5** with a runnable project so learners can test flipping a single byte themselves.

### Learning objectives

After this lesson, you will:
- Understand that checksums/hashes operate on raw bytes, not filenames.
- Distinguish integrity, authenticity, provenance, and security scanning.
- Read `.sha1`/`.md5`/`.sha256` paths alongside artifacts and understand SHA-256 on demo data.
- Understand `checksumPolicy` modes (`fail`, `warn`, `ignore`) and Maven CLI flags `-C` and `-c`.
- Distinguish remote checksums in a repository from trusted checksums obtained via an independent channel.
- Understand why **SHA-1/MD5** still appear in Maven repositories yet are insufficient cryptographic proof against an active adversary.
- Know the `.asc` mechanism, GPG signatures, and public key fingerprint verification.
- Write a Java 17 program to verify SHA-256 with unit tests and an exit code on mismatch.
- Diagnose checksum mismatches, corrupted caches, wrong mirrors, SNAPSHOTs, or overwritten artifacts.
- Structure a CI quality gate combining checksums, source identity, and vulnerability analysis.

## 2. Checksums, hashes, and integrity verification

### 2.1. Checksum mechanism

A hash function takes bytes and produces a digest:

```text
artifact.jar bytes ------ hash algorithm ------> calculated digest
                                                    |
                                                    v
                                        compare with expected digest
                                                    |
                                             MATCH / MISMATCH
```

For SHA-256, the digest is **256 bits** long, usually displayed as **64 hex characters**. If two files have identical bytes, their SHA-256 digests are equal. If a single byte changes, the digest changes drastically (the avalanche effect).

**Be careful:**
- Identical filenames do not imply identical bytes.
- Checksums carry no information about **who created the file**, **who approved the file**, or **which repo served the file**.
- Hashing does not test Java code, run unit tests, or scan for CVEs.
- If the expected digest comes from an untrusted source, a MATCH result does not prove source safety.

### 2.2. Expected checksum and calculated checksum

Maven Artifact Resolver uses two values:
- **Calculated checksum:** computed by Maven from downloaded bytes or reopened file bytes when post-processing is enabled.
- **Expected checksum:** retrieved by Maven from the repository, HTTP headers, sidecar checksum files, or a separately provided expected checksum source.

Comparing the two catches transit/tampering errors **as long as the expected checksum remains a trusted anchor under the chosen threat model**. If an attacker can modify that anchor too, matching alone is insufficient.

### 2.3. Table distinguishing integrity and authenticity

| Method | What it verifies | What it cannot verify on its own |
| --- | --- | --- |
| SHA-256(file) vs. previously self-computed digest | Bytes match a digest | Whether the digest was independently approved |
| `.sha1` file downloaded from the same repository | Bytes match the repository's checksum | Whether the repository/publisher is trustworthy |
| Expected digest provided by security team via an independent channel | Bytes match the approved build | Signer identity if the manifest lacks identity info |
| `gpg --verify` with a verified public key | Holder of the matching private key signed those contents | Code has no CVEs or maintainer was not compromised |
| HTTPS/TLS | Connection to an authenticated host protected in transit | Whether the artifact on the server is the maintainer's legitimate build |
| SCA/SBOM/license scan | Risk/legal attributes analyzed by the tool | Whether newly downloaded bytes match reviewed code without pinning/hashes |

Thus **integrity, authenticity, and security** are three complementary layers, not three names for the same feature.

### 2.4. Illustration of an actor replacing both artifact and checksum

Normal state:

```text
my-lib-1.2.0.jar      : original bytes
my-lib-1.2.0.jar.sha1 : SHA-1(original bytes)
```

If an actor with write access to the repository replaces both the JAR and checksum at once:

```text
my-lib-1.2.0.jar      : modified bytes
my-lib-1.2.0.jar.sha1 : SHA-1(modified bytes)
```

When Maven computes the checksum from the modified bytes and compares it against the replaced sidecar, **the two values still match**. The actor does not need to break SHA-1 with a collision attack; they only need write access to **the reference digest**. This scenario explains why a stronger checksum algorithm alone does not fix the lack of a trust root.

## 3. SHA-1, MD5, SHA-256, and SHA-512 in the Maven ecosystem

### 3.1. Why do Maven repositories still have `.sha1` and `.md5`?

In a repository following the Maven layout, we commonly see:

```text
org/example/my-lib/1.2.0/
    my-lib-1.2.0.pom
    my-lib-1.2.0.jar
    my-lib-1.2.0.jar.sha1
    my-lib-1.2.0.jar.md5
    my-lib-1.2.0.pom.sha1
    my-lib-1.2.0.pom.md5
```

This is an **illustration**; not every repository provides all of these files. A repository manager can send checksums via HTTP response headers so Resolver does not need separate `.sha1` file requests.

Maven Resolver documents traditional checksums as a **transport integrity** layer: detecting data corruption during transit/storage rather than serving as publisher authentication. That is why SHA-1/MD5 remain present in legacy ecosystem tooling.

### 3.2. Algorithm characteristics

| Algorithm | Digest size | Recommendation for this problem |
| --- | ---: | --- |
| MD5 | 128 bit | Legacy transport/error detection only; not tamper-resistant proof |
| SHA-1 | 160 bit | Legacy Maven checksum; not considered sufficiently collision-resistant for many security use cases |
| SHA-256 | 256 bit | Suitable as a trusted content digest when the reference is protected |
| SHA-512 | 512 bit | Also suitable as a trusted content digest when the reference is protected |

MD5/SHA-1 have well-known collision-resistance weaknesses. Even so, **the inherent untrustworthiness of a co-hosted checksum is not solely algorithmic weakness**: even SHA-256 can be validly updated by an actor to match forged bytes if both sources are controlled.

### 3.3. Central repository and publisher policy

Under current Sonatype Central guidelines, deployed files include `.md5` and `.sha1` checksums as publishing requirements, while `.sha256`/`.sha512` are supported. Some publishing tools generate multiple checksum algorithms by default.

**Do not infer from the presence of `.sha256` that a release has been authenticated.** Sonatype also requires metadata/signatures in its publishing workflow. Independently of checksums, Maven Central enforces **release immutability**: once public, an artifact cannot be replaced with new bytes under the same version.

## 4. Where does Maven Resolver obtain expected checksums?

### 4.1. Remote External

The repository places the checksum right next to the artifact, for example:

```text
https://repo.maven.apache.org/maven2/.../library-1.2.0.jar
https://repo.maven.apache.org/maven2/.../library-1.2.0.jar.sha1
```

Resolver can GET the separate checksum file. This is the **remote external** mode.

### 4.2. Remote Included

A repository manager can send checksums in HTTP headers of the artifact response itself, such as `x-checksum-sha1` or `x-checksum-md5`. This is the **remote included** mode. No separate HTTP request to a `.sha1` file is needed.

**Both Remote External and Remote Included rely on the same remote source.** They do not solve the scenario where the repository itself has been compromised.

### 4.3. Provided

Maven Resolver supports **provided checksums** via API/extensions, allowing a caller or trusted checksum provider to supply expected digests independently. Newer Resolver versions include `TrustedChecksumsSource` and post-processing to re-verify artifacts, even without a transport request.

This mechanism **depends on the Resolver version and actual configuration**. Do not assume a Maven 3.9 project automatically enables trusted checksums merely because a `sha256sum.txt` file exists in the repository.

### 4.4. Metadata also plays a role

Maven Resolver downloads not only JARs but also POMs, `maven-metadata.xml`, plugin metadata, snapshot metadata, and related files. A checksum error on a **POM or metadata** file can cause dependency resolution to fail before the Java compiler is ever invoked.

When debugging, record:
- GAV, extension/classifier;
- The URL/repository ID actually used;
- The specific file (JAR, POM, or metadata);
- Checksum algorithm;
- Maven and Resolver versions;
- Applied policy.

Do not immediately open a JAR and assume it is corrupted if the log is complaining about `maven-metadata.xml`.

## 5. `checksumPolicy`: `fail`, `warn`, `ignore`

### 5.1. Three response levels

`checksumPolicy` defines repository behavior when a checksum is missing or mismatches:

| Value | Expected behavior |
| --- | --- |
| `fail` | Blocks resolution/build when checksum validation fails |
| `warn` | Emits a warning; the build can proceed |
| `ignore` | Skips checksum presence/verification per configuration |

The Maven Resolver `RepositoryPolicy` API specifies that `fail` requires a valid expected checksum, `warn` logs a warning on mismatch/absence, and `ignore` skips checking. According to Maven Settings APIs, Maven 3 typically defaults to `warn`, whereas Maven 4 typically defaults to `fail`; **check your exact version/settings/CLI** because organizations may override defaults.

Never use `ignore` across an entire repository as a "fix" when remote checksums fail, as doing so removes an important fault-detection layer.

### 5.2. Maven CLI `-C` and `-c`

With Maven 3.9:

```bash
mvn -B -C clean verify
```

or:

```bash
mvn -B --strict-checksums clean verify
```

`-C` requests strict checksum verification during applicable resolution; bad checksums fail the build instead of merely warning.

Lax mode:

```bash
mvn -B -c clean verify
```

is equivalent to `--lax-checksums`; use it only when debugging legacy repositories after understanding the risks, never as the default for release CI.

**Three important limitations of `-C`:**
1. It **does not automatically re-check every dependency previously cached** in the local Maven repository.
2. It **does not automatically verify GPG signatures** of each dependency.
3. If the remote repository serves both a consistently modified artifact and expected checksum, strict checksums can still PASS.

### 5.3. Configuration under `repositories` in the POM

```xml
<repositories>
    <repository>
        <id>central</id>
        <url>https://repo.maven.apache.org/maven2</url>
        <releases>
            <enabled>true</enabled>
            <checksumPolicy>fail</checksumPolicy>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </repository>
</repositories>
```

This is a **POM fragment**, not a complete POM, and does not appear in the Java lab project in section 7. It demonstrates a **fail** policy for release artifacts in the declared repository.

With a corporate Maven mirror (Nexus/Artifactory), the actual repository can be redirected via `settings.xml`. **There is no guarantee a POM fragment always governs the final remote** if mirrors/settings/profiles supply a different policy; read Maven logs, effective settings, and mirror mappings.

### 5.4. Plugin repositories differ from dependency repositories

If the organization separates plugin sources from dependencies, check `pluginRepositories`:

```xml
<pluginRepositories>
    <pluginRepository>
        <id>central-plugins</id>
        <url>https://repo.maven.apache.org/maven2</url>
        <releases>
            <enabled>true</enabled>
            <checksumPolicy>fail</checksumPolicy>
        </releases>
        <snapshots>
            <enabled>false</enabled>
        </snapshots>
    </pluginRepository>
</pluginRepositories>
```

Build plugins such as Compiler and Surefire are also artifacts downloaded by Maven. **Enforcing strict rules on dependencies while ignoring plugin sources creates a gap in the build process.**

### 5.5. `settings.xml` and CI

Maven 3 reads user settings at `~/.m2/settings.xml` and global settings in the Maven installation directory. CI can use an approved file:

```bash
mvn -s ci-settings.xml -B -C clean verify
```

`ci-settings.xml` can define mirrors/repositories/policies and Maven server IDs. Never place credentials in POMs or print raw tokens in CLI commands/logs. Check whether a `mirrorOf=*` mirror routes all requests through the internal proxy.

## 6. Integrity is not authenticity: three threat models

### 6.1. Accidental transit corruption

The repository holds the original file and original checksum. A byte is corrupted during transit/storage; the calculated digest differs from the expected digest.

```text
Expected: H(original)
Actual:   H(corrupted)
Result:   MISMATCH
```

This is the scenario checksums are designed to catch reliably.

### 6.2. Actor controls both artifact and checksum

An actor replaces the artifact and generates a new checksum:

```text
Expected: H(modified)
Actual:   H(modified)
Result:   MATCH
```

Every SHA-256 comparison may pass, yet origin remains unproven. Solutions include an independently protected **trusted checksum manifest** or **signatures** with verified keys, plus access controls and auditing.

### 6.3. Legitimate release containing a security vulnerability

A valid maintainer signs a release containing a CVE. The SHA-256 matches and the signature is valid; the artifact is still unsafe for the application. SCA, update policies, dependency allowlists/denylists, and testing are required. A hash cannot replace vulnerability scanning.

## 7. Java 17/JUnit 5 project: real SHA-256 verification

The following lab modifies files **only inside the demo directory**, without touching JARs in `~/.m2/repository` or attacking external repositories. Create a binary file containing the exact three ASCII bytes `abc` and compare it against a well-known SHA-256 test vector.

The SHA-256 of the bytes `abc` (without a newline) is:

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

### 7.1. File structure

```text
checksum-integrity-lab/
├── pom.xml
├── artifact.bin
├── trusted.sha256
└── src/
    ├── main/java/com/example/checksum/ChecksumVerifier.java
    └── test/java/com/example/checksum/ChecksumVerifierTest.java
```

`artifact.bin` and `trusted.sha256` will be created per OS. In this demo, `trusted.sha256` is only an **illustrative filename**; real trust requires a checksum reference created/distributed by an approved independent source.

### 7.2. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>checksum-integrity-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The POM pins JUnit Jupiter 5.11.4, Compiler 3.13.0, Surefire 3.5.2, and JAR Plugin 3.4.2. `maven.compiler.release=17` targets Java 17 compilation. No external database/API is needed; tests use `@TempDir`.

### 7.3. `ChecksumVerifier.java`

Path: `src/main/java/com/example/checksum/ChecksumVerifier.java`.

```java
package com.example.checksum;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ChecksumVerifier {

    private ChecksumVerifier() {
    }

    public static String sha256(Path file)
            throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[8192];
            int n;

            while ((n = input.read(buffer)) != -1) {
                if (n > 0) {
                    digest.update(buffer, 0, n);
                }
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

    public static String expectedDigest(Path checksumFile)
            throws IOException {
        String expected = Files.readString(
                checksumFile, StandardCharsets.UTF_8).strip();

        if (!expected.matches("[0-9a-fA-F]{64}")) {
            throw new IllegalArgumentException(
                    "Expected SHA-256 must be 64 hex characters");
        }

        return expected;
    }

    public static boolean matches(Path file, Path checksumFile)
            throws IOException, NoSuchAlgorithmException {
        return sha256(file).equalsIgnoreCase(
                expectedDigest(checksumFile));
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                    "Usage: ChecksumVerifier <artifact-file> <checksum-file>");
            System.exit(64);
        }

        String calculated = sha256(Path.of(args[0]));
        String expected = expectedDigest(Path.of(args[1]));

        System.out.println("SHA-256: " + calculated);

        if (calculated.equalsIgnoreCase(expected)) {
            System.out.println("Integrity: MATCH");
        } else {
            System.out.println("Integrity: MISMATCH");
            System.exit(2);
        }
    }
}
```

**Runnability and mechanics:**
- `MessageDigest.getInstance("SHA-256")` computes the checksum via the Java Cryptography Architecture.
- `Files.newInputStream` reads **raw bytes** without decoding binary as text.
- `HexFormat` (Java 17) returns a lowercase hex digest.
- `Files.readString(..., UTF_8).strip()` tolerates a trailing newline in the checksum file.
- Regex `[0-9a-fA-F]{64}` rejects malformed manifests.
- `equalsIgnoreCase` accepts uppercase or lowercase hex.
- On mismatch, the Java process returns **exit code 2** so CI detects failure.
- The program **downloads no remote artifacts** and does not hook into Maven Resolver: it is an application-layer example of file verification.

### 7.4. `ChecksumVerifierTest.java`

Path: `src/test/java/com/example/checksum/ChecksumVerifierTest.java`.

```java
package com.example.checksum;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class ChecksumVerifierTest {

    private static final String ABC_SHA256 =
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";

    @Test
    void acceptsExpectedChecksum(@TempDir Path dir) throws Exception {
        Path binary = dir.resolve("artifact.bin");
        Path checksum = dir.resolve("trusted.sha256");

        Files.writeString(binary, "abc", StandardCharsets.UTF_8);
        Files.writeString(checksum, ABC_SHA256, StandardCharsets.UTF_8);

        assertEquals(ABC_SHA256, ChecksumVerifier.sha256(binary));
        assertTrue(ChecksumVerifier.matches(binary, checksum));
    }

    @Test
    void detectsModifiedBytes(@TempDir Path dir) throws Exception {
        Path binary = dir.resolve("artifact.bin");
        Path checksum = dir.resolve("trusted.sha256");

        Files.writeString(binary, "abd", StandardCharsets.UTF_8);
        Files.writeString(checksum, ABC_SHA256, StandardCharsets.UTF_8);

        assertFalse(ChecksumVerifier.matches(binary, checksum));
    }

    @Test
    void refusesMalformedDigest(@TempDir Path dir) throws Exception {
        Path binary = dir.resolve("artifact.bin");
        Path checksum = dir.resolve("trusted.sha256");

        Files.writeString(binary, "abc", StandardCharsets.UTF_8);
        Files.writeString(checksum, "invalid-checksum",
                StandardCharsets.UTF_8);

        assertThrows(IllegalArgumentException.class,
                () -> ChecksumVerifier.matches(binary, checksum));
    }
}
```

The three JUnit Jupiter tests use a separate temporary directory managed by JUnit. Test 1 verifies the SHA-256 of `abc`, test 2 proves a one-byte change causes a mismatch, and test 3 verifies malformed manifests are rejected. No network is required to execute the test logic, though Maven may need to download JUnit/plugins on the first run.

### 7.5. Linux/macOS: creating a fixture without a newline

Run inside the `checksum-integrity-lab` root:

```bash
printf 'abc' > artifact.bin
printf '%s\n' 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad' > trusted.sha256

mvn -B -ntp clean verify
java -cp target/classes com.example.checksum.ChecksumVerifier artifact.bin trusted.sha256
```

**Very important:** `printf 'abc'` writes exactly 3 ASCII bytes **without adding a newline**. `echo abc` normally appends a newline character, producing a different SHA-256.

Expected Maven test output summary:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is a **summary**; actual Maven prints additional log lines depending on version.

**Exact stdout of the Java verifier for bytes `abc`:**

```text
SHA-256: ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
Integrity: MATCH
```

### 7.6. Windows PowerShell

```powershell
[System.IO.File]::WriteAllBytes(
    "artifact.bin",
    [System.Text.Encoding]::ASCII.GetBytes("abc")
)

$expected = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"

[System.IO.File]::WriteAllText(
    "trusted.sha256",
    $expected + [Environment]::NewLine,
    [System.Text.Encoding]::ASCII
)

mvn -B -ntp clean verify
java -cp target/classes com.example.checksum.ChecksumVerifier artifact.bin trusted.sha256
```

`WriteAllBytes` ensures neither a BOM nor a newline is added to the binary file. Avoid default `Set-Content` for creating binary demo data if you have not verified PowerShell's encoding/version behavior. The Java verifier output matches Linux/macOS.

### 7.7. Verifying with OS hash tools

Linux (GNU):

```bash
sha256sum artifact.bin
```

For exact `abc`, stdout:

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  artifact.bin
```

macOS:

```bash
shasum -a 256 artifact.bin
```

Windows:

```powershell
Get-FileHash -Algorithm SHA256 -Path artifact.bin
```

PowerShell displays the digest in the `Hash` column, usually in uppercase; table layout varies by version.

**Do not confuse formats:** the demo's `trusted.sha256` file contains only **64 hex digits**. GNU `sha256sum -c` requires **hash + filename**, such as `<64-hex>  artifact.bin`. Therefore, do not run `sha256sum -c trusted.sha256` and conclude SHA-256 failed just because the filename is absent.

## 8. Mismatch experiment and checksum limitations

### 8.1. Changing exactly one byte

After the baseline PASSES, change the artifact from `abc` to `abd`.

Linux/macOS:

```bash
printf 'abd' > artifact.bin
java -cp target/classes com.example.checksum.ChecksumVerifier artifact.bin trusted.sha256
echo $?
```

Windows PowerShell:

```powershell
[System.IO.File]::WriteAllBytes(
    "artifact.bin",
    [System.Text.Encoding]::ASCII.GetBytes("abd")
)

java -cp target/classes com.example.checksum.ChecksumVerifier artifact.bin trusted.sha256
$LASTEXITCODE
```

Expected:
- The printed digest **differs** from `abc`'s SHA-256.
- Status line is **`Integrity: MISMATCH`**.
- Exit code is **2**.

Do not write a fake digest for `abd`; let the program compute the real digest. This is an **experiment on the demo file**, not modifying any real dependency.

Restore:

```bash
printf 'abc' > artifact.bin
```

If the manifest still holds the original SHA-256, the program returns `Integrity: MATCH`.

### 8.2. When an actor has permission to modify both artifact and expected checksum

Suppose an actor modifies `artifact.bin` and then replaces `trusted.sha256` with **the new digest of the modified artifact**. The verifier will report `Integrity: MATCH`.

That is **correct per the code's logic**, because the code's purpose is merely to compare two values. The flaw lies in the **trust model**: the file called "trusted" was not protected from that actor. In a real project, expected digests must come through an independent channel such as:
- A reviewed, signed SHA-256 manifest stored in a source repository with separate access controls;
- Build provenance/attestation from an authorized CI pipeline with signature verification;
- An organization's trusted checksum registry / approved artifact manifest;
- Public-key signatures using a maintainer key whose fingerprint was verified via another channel.

**Switching from SHA-1 to SHA-256 does not automatically grant authenticity.** Even with a strong algorithm, the expected hash origin must still be trustworthy.

## 9. Digital signatures and publisher verification

### 9.1. What is a digital signature?

Overview workflow:

```text
Publisher private key
        |
        v
Sign artifact / digest
        |
        v
Detached signature (.asc)
        |
        v
Consumer verifies with public key
        |
        v
VALID signature AND key identity trusted?
```

A valid signature proves that whoever holds the corresponding private key signed the verified bytes. To conclude that signer is the **legitimate publisher**, the consumer must verify the public key identity/trust chain/fingerprint, key rotation, and revocation. Downloading a public key from the same compromised website and assuming it belongs to the maintainer leaves the trust gap open.

### 9.2. Maven GPG Plugin for publishers

Maven GPG Plugin provides the `gpg:sign` goal to sign the POM, JAR, and attached artifacts. Publisher fragment:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.8</version>
    <executions>
        <execution>
            <id>sign-artifacts</id>
            <phase>verify</phase>
            <goals>
                <goal>sign</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

**This does not belong in the runnable POM in section 7**, as it requires a private key and configured GnuPG/signer. Never place private keys or passphrases in POMs or logs. The `gpg:sign` goal **creates** signatures during packaging/publishing; it **does not make Maven consumers automatically verify every dependency**. Enabling `-C` does not trigger signature verification either.

### 9.3. Verifying an existing GPG signature

When you have a real artifact and detached signature:

```text
library-1.2.0.jar
library-1.2.0.jar.asc
```

and the public key has been imported after independently verifying its fingerprint:

```bash
gpg --verify library-1.2.0.jar.asc library-1.2.0.jar
```

This is an illustrative command and is **not runnable without actual files/keys**. A "Good signature" result only proves the signature matches the key used; verify:
1. Does the fingerprint match the approved identity/release?
2. Is the key expired, revoked, or compromised?
3. Do the artifact version and publisher namespace match approval?
4. Are the signature and trusted key truly independent of a controlled repository?
5. Even with the right signer, does SCA/scanning flag any vulnerabilities?

Do not describe `gpg --verify` as an automatic Maven Resolver mechanism unless you have configured such a verification step in your pipeline.

### 9.4. What does TLS help with?

HTTPS/TLS protects the connection to an endpoint with a verified certificate, preventing many types of tampering by network attackers. However, a compromised server, leaked publisher credentials, or misconfigured mirror can still serve a malicious artifact **over completely valid TLS**.

Therefore use **TLS + repository access control + strict integrity + independent trusted checksums/signatures + vulnerability scanning**, rather than relying on a single control.

## 10. Trusted Checksums in Maven Resolver

Recent Maven Artifact Resolver versions support `TrustedChecksumsSource`, allowing expected digests to be supplied from a source separate from transport.

### 10.1. Why does it matter?

Normally:
- Both the artifact and checksum header/sidecar come from the remote repository.
- Matching hashes do not stop an actor who alters both.
- Local caches can hold artifacts from older runs or artifacts altered by another actor.

The trusted checksum mechanism feeds **expected checksums from an approved channel** into verification, optionally via a post-processor that checks resolved artifacts even when no new HTTP request occurs.

### 10.2. Two storage formats for trusted checksums

Per Resolver documentation:
- **Summary file source:** lines formatted compatibly with GNU coreutils `sha256sum`, containing the digest and relative path in the local repository. Each summary file corresponds to one algorithm.
- **Sparse directory source:** a directory structure mirroring the Maven local repository layout, optionally using origin-aware keys to distinguish source repositories.

These APIs and configuration properties **vary by Resolver/Maven version**; do not assume they are enabled out of the box in Maven 3.9. Consult the docs for your exact runtime, deploy, and test with a dedicated sample build.

### 10.3. Trusted checksum vs. remote checksum

| Characteristic | Remote checksum | Trusted checksum |
| --- | --- | --- |
| Where expected value comes from | Remote repo / HTTP header / sidecar | Approved independent source |
| Detects transfer corruption | Yes | Yes |
| Detects repo altering both artifact and sidecar | Insufficient | Possible if trusted manifest is immutable to the attacker |
| Verifies publisher identity | No | Not automatically without signature/identity chain |
| Can detect tampered local cache | Not guaranteed | Possible if post-processing is configured |
| Requires update workflow | Managed by repo | Managed by security/release pipeline |

Never automatically update a trusted manifest using checksums just downloaded in the same CI verify job. Doing so defeats verification when the download source has been tampered with.

### 10.4. When upgrading a dependency

For example, upgrading `lib:1.2.3` to `lib:1.2.4`:
1. Review the version change and upgrade rationale.
2. Fetch the artifact in an appropriately privileged approval pipeline.
3. Verify publisher identity/signatures and security/license policies.
4. Record the digest in a separately reviewed/signed trusted manifest.
5. Commit or publish the manifest through a trusted channel.
6. CI consumes the manifest; mismatches must fail and trigger investigation.
7. Retain history mapping GAV → hash → provenance → approver.

A trusted digest verifies **bytes match the approved build**, though without identity/signing metadata it does not by itself answer **who published it**.

## 11. Local repository and the limits of `-C`

### 11.1. Where is Maven's cache?

Maven normally stores artifacts/plugins in `~/.m2/repository`. It can contain:
- JARs/POMs downloaded from repositories/mirrors.
- Plugin artifacts and plugin dependencies.
- SNAPSHOTs and metadata.
- Artifacts installed locally via `mvn install`.
- Artifacts cached before checksum policy was raised to `fail`.

Thus `mvn -C clean verify` PASSING on a dev machine **does not prove Maven re-hashed the entire `.m2` directory**. Without a new network request, transport checksum mechanisms may not trigger on cache-hit artifacts.

### 11.2. Using an isolated local repository to investigate

To reproduce a clean dependency download, use a separate temporary repository:

```bash
mvn -B -C -Dmaven.repo.local=./.m2-isolated clean verify
```

This command isolates the demo cache from the standard `~/.m2/repository`. It can re-download JUnit/plugins when network/repositories permit. This tests checksum behavior **at download time**, though it still does not prove publisher identity on its own.

Do not wipe all of `~/.m2` and "hope the error goes away". Deleting the cache often destroys evidence, increases network load, and can break offline builds. For a corrupted cache, handle only the specific artifact after recording logs, GAV, origin, and root cause.

### 11.3. SNAPSHOTs and `-U`

`mvn -U` requests updating applicable snapshots/metadata; however, it:
- does not authenticate the publisher;
- does not guarantee a mutable SNAPSHOT still holds the previous bytes;
- does not fix a repository serving wrong checksums;
- does not replace version pinning and BOM/`dependencyManagement`;
- does not guarantee all-dependency cache checks.

Release artifacts should have immutable versions, whereas SNAPSHOTs typically follow different update policies. When a release GAV is overwritten in a private repository, caches across CI jobs can become inconsistent even while checksums match what each job downloaded.

## 12. Organizing CI for dependency security

### 12.1. A multi-layered pipeline

```text
Approved Git commit + dependency version policy
             |
             v
Maven Wrapper/JDK/CI image + approved mirrors
             |
             v
mvn -B -ntp -C clean verify
             |
             v
Trusted checksum / GPG signature verification
             |
             v
SCA + license + SBOM + provenance review
             |
             v
Artifact build/release approval
```

Running:

```bash
mvn -B -ntp -C clean verify
```

helps fail fast on Maven Resolver checksum checks while downloading dependencies/plugins. Yet supply-chain trust also requires:
- registry origin allowlists;
- repository publishing permissions and auditing;
- trusted checksums or signature verification for critical artifacts;
- inspecting the dependency tree, transitive deps, and plugin repositories;
- vulnerability scanning and patch update workflows;
- immutable release artifacts;
- CI jobs recording Maven/JDK versions, settings source, commit SHA, and manifest checksums.

### 12.2. Why isn't running `sha256sum` alone enough?

If a pipeline does:

```text
download artifact.jar
download artifact.jar.sha256 from the same untrusted host
compare
```

that is still only remote integrity, even using SHA-256. It is not trust-independent. For higher risk, the expected hash must come from a source approved prior to download, or the signature must be verified against a trusted publisher key.

### 12.3. Addressing dependency confusion

A GAV can be resolved from the wrong repository due to `settings.xml`, mirror `mirrorOf`, `pluginRepositories`, or transitive POMs. A checksum matching **an artifact from the wrong source** still does not make it the library the organization intended. Govern source origins, namespace allowlists, internal permissions, and provenance, while pinning specific versions.

### 12.4. Already-published release artifacts

Sonatype Central enforces that published components are **immutable**, disallowing edits, deletions, or redeploying different bytes under the same release version. If a security flaw or bug is discovered, publish a **new version** and notify consumers. Checksums help users detect bytes differing from the reference, while immutability and publisher verification anchor reproducibility.

## 13. Troubleshooting: when Maven reports a checksum mismatch

### 13.1. Safe steps

1. Halt deployment/release of the affected artifact.
2. Record Maven version, JDK, full GAV/classifier, repo/mirror ID, file type (JAR/POM/metadata), and timestamp.
3. Distinguish **checksum mismatch** from **checksum missing**, HTTP 401/403, TLS error, or artifact not found.
4. Check whether the active policy is `fail`, `warn`, or `ignore`, and whether `-C`/`-c` is set in CI.
5. Verify the actual URL through settings/mirrors; do not look solely at the POM.
6. For repository errors, check replication/proxy caching, upstream files, and checksum sidecars/headers.
7. Run in an isolated local repository if needed to verify a fresh download.
8. Never use skip/ignore to bypass checksums without review.
9. If an artifact's bytes differ from the published build, check publisher/audit logs and trusted manifests.
10. Re-accept only after the root cause is verified; retain evidence.

### 13.2. Troubleshooting table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Checksum validation failed` | Artifact differs from remote digest | Stop; inspect repo/mirror/artifact |
| Missing checksum in strict mode | Repo does not serve expected hash | Fix upstream/repository policy |
| Maven only WARNs on checksum | Policy is `warn`/`-c` | Assess risk; raise to strict gate |
| Maven uses wrong bytes yet checksum MATCHES | Repo replaced both file and expected digest | Use independent trusted manifest/signature |
| Local build PASSES, CI FAILS | Different cache/mirror/version/settings | Compare environments and resolved origin |
| `-C` misses modified cached file | Does not rehash entire local repo by default | Trusted checksums post-processor/audit |
| Java verifier differs from `sha256sum` | Newline/encoding differs from `abc` | Create exact 3-byte file with `printf` |
| `sha256sum -c trusted.sha256` format error | Only 64 hex chars, no filename | Use valid manifest format or Java verifier |
| `gpg --verify` reports BAD signature | Signature does not match artifact/key | Do not use artifact; investigate |
| GPG reports Good signature with untrusted key | Key fingerprint unverified | Verify identity via independent channel |
| HTTP certificate/TLS failure | Wrong proxy/CA/hostname | Fix TLS; do not disable verification |
| Plugin download fails while JAR works | `pluginRepositories` differs from `repositories` | Check plugin repositories/mirrors |
| SNAPSHOT metadata differs across CI jobs | Updated per snapshot policy | Compare timestamps/update policy; pin release if needed |
| `-U` does not fix mismatch | Upstream reference out of sync | Investigate source; do not blindly retry |
| Repo permits overwriting same GAV | Bytes change over time | Enforce immutable releases |
| Valid signature yet library has CVE | Integrity/authenticity ≠ security | SCA and patch policy |

### 13.3. Does `-X` help?

`mvn -X` enables detailed debug logging for resolution, repositories, and plugin execution. Debug logs can expose repository URLs, file paths, and sensitive details; sanitize before sharing publicly. Do not rely on raw debug logs as sole evidence without recording repository state.

## 14. Common misconceptions

**"Matching checksum means the right publisher."** False: hashes carry no identity.

**"Using SHA-256 removes the need to trust the source."** False: the expected digest could be altered alongside the artifact.

**"Maven `-C` verifies every `.m2` file and digital signatures."** False: strict checksums do not equate to a full-cache audit or GPG verification.

**"HTTPS guarantees the artifact is non-malicious."** False: TLS authenticates the connection endpoint, not the source code.

**"MD5/SHA-1 in repos are proof of cryptographic security."** False: they are legacy transport integrity checks.

**"Good signature always means the key belongs to the legitimate publisher."** False unless the fingerprint and key trust are verified.

**"No checksum warnings means no CVEs."** False: vulnerability scanning is a separate problem.

**"On checksum mismatch, wipe `.m2` or set `ignore`."** False: investigate upstream, cache, policy, and published data.

**"Same version means identical bytes across every repo."** Not guaranteed when private repositories allow overwrites or resolution hits the wrong source.

## 15. Self-assessment questions

**1.** An artifact and its `.sha1` are both served by one mirror, and the checksum matches. Is the maintainer authenticated? **No.**

**2.** A file changes by one byte while the expected digest stays intact. How should `fail` mode respond? **Block resolution/build.**

**3.** An attacker replaces both the JAR and the SHA-256 sidecar. Will a mismatch inevitably occur? **No.**

**4.** What is `mvn -C` for? **Enables strict checksum checking** when Maven Resolver performs the corresponding checks; it does not replace signatures.

**5.** Does `checksumPolicy=warn` always halt the build? **No**, it may proceed despite the warning.

**6.** What is the SHA-256 of the three ASCII bytes `abc`? **`ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad`**.

**7.** Why can `echo abc` fail the test vector? **Because it appends a newline**, changing the bytes.

**8.** Change the file from `abc` to `abd` while keeping the old manifest: what does the Java verifier output? **`Integrity: MISMATCH`**, exit code **2**.

**9.** Why doesn't `sha256sum -c trusted.sha256` work on the demo fixture? Because the file contains only hex without a filename in GNU manifest format.

**10.** A GPG signature is valid, yet the key's identity has not been verified—do we have publisher authenticity? **Not sufficient.**

**11.** Does `mvn -C` PASSING on a cache hit prove nobody altered the cache? **Not guaranteed.**

**12.** Why is having an expected SHA-256 from a separate trusted manifest better? Because an adversary altering the repository **cannot automatically alter the expected digest**.

**13.** Which `pluginRepository` did Maven download the Compiler Plugin from? Inspect settings/`pluginRepositories` and mirrors; **do not conclude solely from dependency repositories**.

**14.** An artifact has a legitimate signature yet contains a CVE: which step applies? **SCA/patch assessment** and separate security policy checks.

**15.** A release JAR published to Maven Central has a bug: should you overwrite the same version? **No**, publish a new version.

## 16. Checklist for applying to real projects

- [ ] Distinguish dependency integrity, authenticity, and security.
- [ ] Record exact Maven/Resolver versions in CI; never guess default checksum policies.
- [ ] Use `-C`/`checksumPolicy=fail` where policy requires strict transport integrity.
- [ ] Inspect actual repositories, `pluginRepositories`, and mirror mappings.
- [ ] Never quietly downgrade `fail` to `ignore` just to turn a build green.
- [ ] To defend against deliberate tampering, use independent trusted digests or signature verification.
- [ ] Use SHA-256/SHA-512 for trusted manifests instead of relying on SHA-1/MD5 as security proof.
- [ ] When using GPG, verify exact public key fingerprints and key lifecycles.
- [ ] Do not assume Maven GPG Plugin automatically verifies consumer dependencies.
- [ ] Protect TLS/CAs and repository publisher permissions.
- [ ] Inspect local cache trust boundaries; do not assume `mvn -C` re-scans every artifact.
- [ ] Govern dependency versions, origins, and transitive dependencies.
- [ ] Maintain SCA/SBOM/license policies separately from checksums.
- [ ] Avoid mutable SNAPSHOTs as release artifacts where inappropriate.
- [ ] Never wipe large caches or drop checksum gates before determining root cause.
- [ ] Maintain immutable release versions and audit trails.
- [ ] Review checksum manifests as policy data; never auto-update them inside a verify job.
- [ ] In CI, verify bytes, sources, tests, and release approvals—not merely BUILD SUCCESS.

**Conclusion:** Checksums in Maven protect **content integrity against an expected digest**; they are an essential tool for catching transit corruption or mismatched files. However, **publisher authenticity** requires a different trust root: signature/key identity, an independent trusted checksum manifest, provenance, and repository governance. Neither alone guarantees code is CVE-free. Use strict checksums for their intended purpose, protect expected digests, and combine supply-chain controls.

### Official documentation

- [Apache Maven — Settings Reference (checksumPolicy)](https://maven.apache.org/settings.html)
- [Maven Artifact Resolver — Expected Checksums](https://maven.apache.org/resolver/expected-checksums.html)
- [Maven Artifact Resolver — Checksums](https://maven.apache.org/resolver-archives/resolver-2.0.24/about-checksums.html)
- [Maven Artifact Resolver — RepositoryPolicy](https://maven.apache.org/resolver/apidocs/org/eclipse/aether/repository/RepositoryPolicy.html)
- [Maven 3.9 CLI Reference — strict/lax checksums](https://maven.apache.org/ref/3.9.7/maven-embedder/cli.html)
- [Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html)
- [Sonatype Central — Requirements: Checksums](https://central.sonatype.org/publish/requirements/)
- [Sonatype Central — Immutability](https://central.sonatype.org/publish/requirements/immutability/)
