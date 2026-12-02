# Signature Exercise: Signing and Verifying a Test Package in a Local Environment

This hands-on exercise creates a small Java library, packages it into a JAR alongside a POM, sources JAR, and Javadoc JAR, and then uses GnuPG to generate detached OpenPGP signatures for each file. At the end, a keyring containing only the public key verifies the signatures and detects a modified copy of the JAR.

The entire lab runs on a local machine. The generated key is only for practice; do not upload test artifacts or this key to Maven Central. The goal is to understand which files are signed, what data an .asc file binds to, how to verify independently, and why checksums do not replace signatures.

## 1. Expected Outcomes

After completion, the lab directory contains the files:

```text
signature-lab/
├── signature-lab-1.0.0.pom
├── signature-lab-1.0.0.jar
├── signature-lab-1.0.0.jar.asc
├── signature-lab-1.0.0-sources.jar
├── signature-lab-1.0.0-sources.jar.asc
├── signature-lab-1.0.0-javadoc.jar
├── signature-lab-1.0.0-javadoc.jar.asc
├── training-public-key.asc
├── gpg-home/
└── verify-home/
```

You will be able to perform the following tasks:

- Generate an OpenPGP key pair dedicated to the exercise.
- Determine the full fingerprint of the key.
- Create a test JAR, sources JAR, Javadoc JAR, and POM.
- Sign each file with an ASCII-armored detached .asc signature.
- Export the public key and verify with an independent keyring.
- Modify a copy of the JAR to demonstrate that signature verification fails.
- Distinguish OpenPGP signatures, checksums, and key owner identity.

## 2. Environment Setup

Install JDK and GnuPG (GPG). Open PowerShell in a dedicated working directory, then check:

```powershell
java -version
javac -version
jar --version
javadoc --version
gpg --version
```

The javac, jar, and javadoc commands must be in PATH. If gpg is not recognized, install GnuPG and open a new terminal.

Create the lab directory:

```powershell
New-Item -ItemType Directory -Force .\signature-lab | Out-Null
Set-Location .\signature-lab
```

This exercise uses PowerShell on Windows. On Linux/macOS, you can replace directory creation and file writing commands with mkdir -p, cat > file, and use an equivalent dedicated GPG home path.

## 3. Creating the Sample Java Library and Maven File Set

Create the source tree and a simple Java class:

```powershell
New-Item -ItemType Directory -Force .\src\com\example | Out-Null
New-Item -ItemType Directory -Force .\classes | Out-Null

@'
package com.example;

/**
 * A small class used by the local signature exercise.
 */
public final class Hello {
    private Hello() {
    }

    /**
     * Returns a fixed message for the training artifact.
     *
     * @return the training message
     */
    public static String message() {
        return "signature lab";
    }
}
'@ | Set-Content -Encoding Ascii .\src\com\example\Hello.java
```

Compile the class, create the binary JAR, sources JAR, and Javadoc JAR:

```powershell
javac -d .\classes .\src\com\example\Hello.java
jar --create --file .\signature-lab-1.0.0.jar -C .\classes .
jar --create --file .\signature-lab-1.0.0-sources.jar -C .\src .
javadoc -quiet -d .\javadoc .\src\com\example\Hello.java
jar --create --file .\signature-lab-1.0.0-javadoc.jar -C .\javadoc .
```

Create a sample POM with simulated coordinates. The com.example.training namespace and example.invalid URL are only for the exercise and do not represent a verified namespace for publishing:

```powershell
@'
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.training</groupId>
  <artifactId>signature-lab</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>
  <name>Local Signature Lab</name>
  <description>Training artifact for detached OpenPGP signatures.</description>
  <url>https://example.invalid/signature-lab</url>
  <licenses>
    <license>
      <name>MIT License</name>
      <url>https://opensource.org/license/mit/</url>
      <distribution>repo</distribution>
    </license>
  </licenses>
  <developers>
    <developer>
      <id>training</id>
      <name>Training User</name>
    </developer>
  </developers>
  <scm>
    <connection>scm:git:https://example.invalid/signature-lab.git</connection>
    <developerConnection>scm:git:https://example.invalid/signature-lab.git</developerConnection>
    <url>https://example.invalid/signature-lab</url>
  </scm>
</project>
'@ | Set-Content -Encoding Ascii .\signature-lab-1.0.0.pom
```

Inspect the created file set:

```powershell
Get-ChildItem -File | Select-Object Name, Length
jar --list --file .\signature-lab-1.0.0.jar
jar --list --file .\signature-lab-1.0.0-sources.jar
jar --list --file .\signature-lab-1.0.0-javadoc.jar
```

If any JAR or POM is missing, stop here and fix the packaging step before signing. A signature only confirms the exact bytes of the signed file; it cannot fix an incorrectly packaged artifact.

## 4. Generating a Dedicated OpenPGP Key for the Lab

Do not use a production key or personal key currently used to sign real releases. Create a separate GnuPG home so the exercise does not alter your default keyring:

```powershell
$gpgHome = (New-Item -ItemType Directory -Force .\gpg-home).FullName
gpg --homedir "$gpgHome" --quick-generate-key "Maven Central Training <training@example.invalid>" rsa3072 sign 1y
```

GPG will open a dialog or prompt for a passphrase. Set a dedicated passphrase for the test key and remember it throughout the lab. Do not pass the passphrase via command-line arguments.

List the secret key and fingerprint:

```powershell
gpg --homedir "$gpgHome" --list-secret-keys --keyid-format LONG
gpg --homedir "$gpgHome" --fingerprint "Maven Central Training"
```

Record the full fingerprint (usually a 40-character hex string) and assign it to a variable:

```powershell
$fingerprint = 'PASTE_FULL_FINGERPRINT_HERE'
```

Replace the placeholder text with the fingerprint you obtained. Use the full fingerprint to select the signing key, avoiding mistakes when the keyring contains multiple keys with the same name or email. Short Key IDs are only useful for display; do not rely on them as proof of identity.

## 5. Signing Each File with a Detached Signature

A detached signature is saved as a separate file with the .asc extension. It does not contain a replacement copy of the JAR; when verifying, GPG needs both the signature file and the original data file.

List of files to sign in the exercise:

```powershell
$artifactFiles = @(
    '.\signature-lab-1.0.0.pom',
    '.\signature-lab-1.0.0.jar',
    '.\signature-lab-1.0.0-sources.jar',
    '.\signature-lab-1.0.0-javadoc.jar'
)
```

Create an ASCII-armored signature for each file:

```powershell
foreach ($file in $artifactFiles) {
    $signature = "${file}.asc"
    gpg --homedir "$gpgHome" --armor --detach-sign --local-user $fingerprint --output $signature $file
    if ($LASTEXITCODE -ne 0) {
        throw "Signing failed: $file"
    }
}
```

GPG prompts for the passphrase to unlock the private key. After signing, the directory should contain corresponding file pairs:

| Data File | Signature File |
| --- | --- |
| signature-lab-1.0.0.pom | signature-lab-1.0.0.pom.asc |
| signature-lab-1.0.0.jar | signature-lab-1.0.0.jar.asc |
| signature-lab-1.0.0-sources.jar | signature-lab-1.0.0-sources.jar.asc |
| signature-lab-1.0.0-javadoc.jar | signature-lab-1.0.0-javadoc.jar.asc |

Verify the files appeared:

```powershell
Get-ChildItem -File | Where-Object { $_.Name -match '\.(pom|jar)(\.asc)?$' } | Sort-Object Name | Select-Object Name, Length
```

Do not edit the JAR/POM after signing. If the file's bytes change, the old .asc signature is no longer valid; you must generate a new signature after finishing edits.

## 6. Verifying Signatures in the Signer's Keyring

Verify the JAR and its corresponding signature:

```powershell
gpg --homedir "$gpgHome" --verify .\signature-lab-1.0.0.jar.asc .\signature-lab-1.0.0.jar
```

Repeat for the POM, sources JAR, and Javadoc JAR:

```powershell
foreach ($file in $artifactFiles) {
    $signature = "${file}.asc"
    if (-not (Test-Path -LiteralPath $signature)) {
        throw "Missing signature: $signature"
    }
    gpg --homedir "$gpgHome" --verify $signature $file
    if ($LASTEXITCODE -ne 0) {
        throw "Signature verification failed: $file"
    }
}
```

The expected result includes a Good signature line for each file. The verify command must explicitly receive both the signature path and the data path; do not rely on GPG guessing filenames.

## 7. Verifying with the Public Key on an Independent Keyring

Artifact consumers only need the public key to verify; they must never receive the private key or passphrase.

Export the public key from the signer's keyring:

```powershell
gpg --homedir "$gpgHome" --armor --export $fingerprint --output .\training-public-key.asc
```

Create a new keyring solely for the verifier and import the public key:

```powershell
$verifyHome = (New-Item -ItemType Directory -Force .\verify-home).FullName
gpg --homedir "$verifyHome" --import .\training-public-key.asc
gpg --homedir "$verifyHome" --fingerprint
```

Compare the imported fingerprint with the fingerprint recorded at key generation. Then verify the file with the new keyring:

```powershell
gpg --homedir "$verifyHome" --verify .\signature-lab-1.0.0.jar.asc .\signature-lab-1.0.0.jar
```

A Good signature result indicates the signature is valid for the exact bytes of the JAR and the imported public key. GPG may display a warning that the key is not certified or trust is unknown. This does not mean the signature is invalid; it means the new keyring has no basis to assert that the UID/email belongs to a particular person or organization.

To verify identity, compare the full fingerprint through an independent trusted channel, such as the project's official website or release documentation. Do not trust a key merely because its UID displays the expected name/email.

In this lab, do not upload the test public key to a keyserver because the UID uses an example.invalid address. For real release keys, the public key must be distributed for consumers to look up; Sonatype currently lists keyserver.ubuntu.com, keys.openpgp.org, and pgp.mit.edu. Publish the fingerprint through the project's official channel so consumers can verify it before trusting the key.

## 8. Modifying a File to Observe Signature Failure

Do not alter the original JAR. Create a copy and append data to the copy:

```powershell
Copy-Item .\signature-lab-1.0.0.jar .\signature-lab-1.0.0-tampered.jar
Add-Content -Encoding Ascii -Path .\signature-lab-1.0.0-tampered.jar -Value 'tampered'
```

Use the original JAR's signature to verify the modified file:

```powershell
gpg --homedir "$verifyHome" --verify .\signature-lab-1.0.0.jar.asc .\signature-lab-1.0.0-tampered.jar
if ($LASTEXITCODE -eq 0) {
    throw 'Unexpected result: tampered file passed verification.'
}
else {
    'PASS: GPG rejected the modified file.'
}
```

The expected result is BAD signature or a verification failure message. This is a passing test result: changing even a single byte causes the old signature to no longer match.

If the original file also fails verification, check whether you are using the matching .asc and data pair. A signature for sources.jar cannot verify the binary JAR file, even if they belong to the same version.

## 9. Comparing Checksums with OpenPGP Signatures

Compute SHA-256 for the JARs:

```powershell
Get-FileHash .\signature-lab-1.0.0.jar -Algorithm SHA256
Get-FileHash .\signature-lab-1.0.0-tampered.jar -Algorithm SHA256
```

The two hashes must differ because the file contents changed. However, checksums and signatures answer two different questions:

| Mechanism | Question Answered | What It Does Not Prove |
| --- | --- | --- |
| SHA-256 checksum | Does the current file have the same content as the reference digest? | Does not prove who created the file if the digest comes from the same untrusted source |
| OpenPGP detached signature | Does the file match a signature created by the private key corresponding to this public key? | Does not automatically verify the key owner's identity if the fingerprint has not been independently verified |

An attacker can replace a JAR and compute a new SHA-256. If a consumer downloads both the JAR and the new checksum from the same compromised source, the checksum cannot prove origin. A digital signature created with a private key provides additional cryptographic proof; consumers still need to authenticate the public key fingerprint.

## 10. Checking Maven Central Signing Requirements

For a typical release with a POM, binary JAR, sources JAR, and Javadoc JAR, each data file needs a corresponding .asc signature file:

- artifact-version.pom and artifact-version.pom.asc
- artifact-version.jar and artifact-version.jar.asc
- artifact-version-sources.jar and artifact-version-sources.jar.asc
- artifact-version-javadoc.jar and artifact-version-javadoc.jar.asc

Central requires every deployed file to have a GPG/PGP signature. .asc files do not need checksums; checksum files do not need .asc signatures. Under current requirements, .md5 and .sha1 are required checksums; .sha256 and .sha512 are supported but not required. [Sonatype — Requirements: Sign Files with GPG/PGP](https://central.sonatype.org/publish/requirements/).

Central Publishing Maven Plugin generates checksums for files in the bundle, but does not automatically create all prerequisites such as sources/Javadoc JARs or GPG signatures. Therefore, the pipeline needs an artifact signing step before uploading the bundle. [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/).

## 11. Integrating Automated Signing with Maven

This is a reference integration for a Maven project with its own pom.xml. The manual packaging lab in previous steps is already complete using the GPG CLI; there is no need to run mvn verify in the lab directory to finish the exercise. When working on a workstation, the Maven GPG Plugin can invoke GnuPG and let gpg-agent/pinentry obtain the passphrase. Example plugin configuration:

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
  <configuration>
    <bestPractices>true</bestPractices>
    <homedir>${project.basedir}/gpg-home</homedir>
  </configuration>
</plugin>
```

The gpg:sign goal signs the project artifact, POM, and attached artifacts. By default, the goal binds to the verify phase. After configuring the key in the GnuPG home, run:

```powershell
mvn verify
```

If building interactively on a workstation, let gpg-agent handle the passphrase. The example above points to the lab's own GPG home; in a real project, keep GPG home in a personal area never committed to source control. For batch CI without interactive pinentry, Maven GPG Plugin from 3.2.0 supports the MAVEN_GPG_PASSPHRASE environment variable (or a variable name configured via passphraseEnvName). CI configurations can use useAgent=false with passphraseEnvName, then inject the variable via a secret manager:

```xml
<configuration>
  <bestPractices>true</bestPractices>
  <useAgent>false</useAgent>
  <passphraseEnvName>MAVEN_GPG_PASSPHRASE</passphraseEnvName>
</configuration>
```

Run the batch build in CI after the secret has been injected into the environment. Do not write the passphrase into the POM, settings.xml, -Dgpg.passphrase arguments, or shell history. bestPractices=true makes the plugin reject insecure ways of passing secrets. [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html) and [gpg:sign parameters](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html).

After running mvn verify, look for .asc files in the output directory configured by the plugin (default is target/gpg). Check the filenames and verify at least one artifact with the GPG CLI. Maven plugin configuration automates signing; it does not replace checking the bundle before publishing.

## 12. Integrating Publication Signing with Gradle

The Gradle Signing Plugin supports OpenPGP and can sign an entire Maven publication. Kotlin DSL example:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    signing
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

Configure the signatory with key ID, private key, and passphrase per Gradle documentation; or use useGpgCmd() to invoke local GnuPG/GPG agent. For CI, Gradle supports in-memory ASCII-armored keys via ORG_GRADLE_PROJECT_signingKey and ORG_GRADLE_PROJECT_signingPassword, so secrets can be supplied from the CI secret store instead of being saved in the repository.

Run the publication signing task:

```powershell
.\gradlew signMavenJavaPublication
```

Gradle generates signatures alongside publication artifacts and automatically attaches signature artifacts to the publication when publishing. Verify the output .asc files using the GPG CLI with an independent public key before sending the publication to a repository. [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html).

## 13. Common Errors and How to Fix Them

| Message or Symptom | Common Cause | Resolution |
| --- | --- | --- |
| gpg: signing failed: No secret key | Current keyring lacks the private key or wrong fingerprint selected | Check homedir, list-secret-keys, and fingerprint |
| Wrong passphrase or pinentry not working | Passphrase incorrect or pinentry not working | Try signing manually in an interactive terminal; check gpg-agent |
| gpg: Can't check signature: No public key | Verification keyring has not imported the public key | Import the public key file and re-run gpg --verify |
| BAD signature | File was modified after signing or wrong signature used | Compare filenames, checksums, and re-sign after finishing edits |
| Good signature but trust is unknown | Keyring has not verified the UID/fingerprint | Compare fingerprint with a trusted independent source |
| No .asc files in bundle | Sign goal not run or artifacts not attached | Check Maven verify phase, Gradle publication, and file list |
| Only the main JAR has a signature | POM, sources, or Javadoc were not signed | Sign every deployed file; check the .asc set before uploading |
| Signature mismatch after rebuild | Artifacts were rebuilt or modified after the signing step | Create the final bundle first, sign last |
| Maven batch fails to open pinentry | GPG agent does not have the passphrase cached | Prime gpg-agent on workstation or supply passphrase via env in CI |
| Multiple keys in keyring | GPG selects an unexpected default key | Select by full fingerprint or configure an explicit key name |

## 14. Extension Exercises and Completion Criteria

Complete the following tasks:

- [ ] Created the sample JAR, sources JAR, Javadoc JAR, and POM.
- [ ] Created an OpenPGP key in a dedicated gpg-home.
- [ ] Recorded the full fingerprint and selected the exact signing key.
- [ ] Obtained all four .asc files corresponding to the four data files.
- [ ] Verified all four signatures in the signer's keyring.
- [ ] Exported the public key, imported it into a new verify-home, and re-verified the JAR.
- [ ] Modified a copy of the JAR and observed a BAD signature result.
- [ ] Computed SHA-256 for the original and modified files, and explained why checksums do not authenticate identity.
- [ ] Identified which files need signatures and which do not in a Maven Central bundle.
- [ ] Explained why private keys or passphrases must never be placed in source control.

Self-check questions:

1. Why are detached signatures stored alongside data files rather than replacing data files?
2. If the POM is edited after signing, is the old .pom.asc file still valid?
3. Is Good signature sufficient to prove the key belongs to the releasing project? Why?
4. Why cannot .sha256 replace .asc?
5. If sources JAR and Javadoc JAR are deployed, do they need their own signatures?
6. When CI builds run in non-interactive mode, how should the passphrase be supplied?
7. If you only upload the JAR and the JAR's signature, does the bundle meet all of Central's signing requirements?

**Completion condition:** successfully verified signatures using a keyring containing only the public key; the modified JAR copy was rejected; the learner can explain the differences between checksums, signatures, and fingerprint authentication. No files need to be uploaded to Central to complete this lab.

## 15. Official References

- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): generating keys, signing files, verifying, and distributing public keys.
- [Sonatype — Requirements](https://central.sonatype.org/publish/requirements/): checksum files, signatures for each file, and POM requirements.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): signing project artifacts and attached artifacts in the Maven lifecycle.
- [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): bestPractices, passphraseEnvName, key selection, and GPG agent.
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): OpenPGP keys, signing Maven publications, and in-memory keys.
- [GNU Privacy Guard — Operational GPG Commands](https://www.gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): detach-sign and verify.

A signature has value when it is generated after the artifact is finalized and verified with a public key whose fingerprint is trusted. In a real release process, keep the private key in a controlled location, distribute the public key through trusted public channels, and verify the signatures of every file before submitting the bundle to the Central Publisher Portal.
