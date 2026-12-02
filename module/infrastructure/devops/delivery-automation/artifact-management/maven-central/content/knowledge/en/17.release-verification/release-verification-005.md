# Verifying Checksums and Signatures of Actually Downloaded Files

## 1. Why verify files after downloading?

When consuming a JVM library from Maven Central, consumers typically declare GAV coordinates in Maven or Gradle. The tool downloads the POM, JAR, and related dependencies. However, a successful file download only indicates the client received data from the repository; it does not prove that every byte of the file matches the release that the maintainer signed.

To verify the actually downloaded file, two mechanisms are needed:

- **Checksum**: compute a hash of the file on the user's machine and compare it against the accompanying checksum. This detects corrupted files or files altered relative to the published hash.
- **OpenPGP/PGP signature**: use a public key to verify the detached signature having the `.asc` extension for the file. When the signature is valid and the key's fingerprint is independently verified, consumers have stronger evidence of the file's provenance and integrity.

Both mechanisms complement each other. Checksums do not identify who created the artifact; signatures only confirm the right key signed the right content, so users must also verify that the key belongs to the maintainer or publishing organization.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this workflow is the post-publish verification step: download the right GAV from Maven Central, inspect the POM/JAR and accompanying files, verify checksums/signatures, and only then introduce the artifact into usage environments per organizational policy.

### Learning objectives

After this lesson, learners can:

1. Distinguish checksums from digital signatures and explain the limits of each mechanism.
2. Download artifacts along with corresponding checksum and signature files from Maven Central.
3. Compute hashes on the exact downloaded files and compare against published checksums.
4. Import a public key, inspect its fingerprint, and verify detached signatures using GPG.
5. Distinguish a cryptographically valid signature from a trusted signer identity.
6. Handle checksum mismatches, bad signatures, missing public keys, expired keys, or revoked keys.

## 2. Files required for verification

Example library with coordinates:

~~~text
groupId:    com.example
artifactId: telemetry-core
version:    1.5.0
~~~

Maven Repository Layout maps GAV to path:

~~~text
com/example/telemetry-core/1.5.0/
~~~

For a release library JAR, common files include:

~~~text
telemetry-core-1.5.0.pom
telemetry-core-1.5.0.pom.asc
telemetry-core-1.5.0.pom.md5
telemetry-core-1.5.0.pom.sha1
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.jar.asc
telemetry-core-1.5.0.jar.md5
telemetry-core-1.5.0.jar.sha1
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-sources.jar.asc
telemetry-core-1.5.0-sources.jar.md5
telemetry-core-1.5.0-sources.jar.sha1
telemetry-core-1.5.0-javadoc.jar
telemetry-core-1.5.0-javadoc.jar.asc
telemetry-core-1.5.0-javadoc.jar.md5
telemetry-core-1.5.0-javadoc.jar.sha1
~~~

This is an example of a component's file group. According to current Sonatype publishing requirements:

- Every deployed artifact file (such as POM, JAR, sources JAR, and Javadoc JAR) requires valid `.md5` and `.sha1` checksums.
- `.sha256` and `.sha512` are supported but not mandatory.
- Every deployed file requires a corresponding GPG/PGP `.asc` signature.
- `.asc` files do not need checksums; checksum files do not need `.asc` signatures.

Therefore, when verifying a JAR, download the exact JAR, the JAR's checksum, and the JAR's signature. Do not use the POM's checksum or signature to verify JAR contents. If verifying an entire release, repeat the process for the POM, primary JAR, sources JAR, Javadoc JAR, and other released artifacts.

## 3. What does a checksum confirm?

A checksum is a hash value computed from the bytes of a file. With the same algorithm and the same content, the output must match. Changing even a single byte in the file will almost certainly yield a different hash.

For example, `telemetry-core-1.5.0.jar.sha1` contains the SHA-1 value of `telemetry-core-1.5.0.jar`. If the release includes `telemetry-core-1.5.0.jar.sha256`, that file contains the SHA-256 value of the JAR.

When downloading a file, the user computes the hash from **the exact file saved locally** and compares it against the value in the checksum sidecar.

### Checksums do not prove provenance

Suppose a server or mirror is compromised and an attacker replaces both the JAR and the `.sha1` file. The two files can still match checksums with each other. Therefore:

- Checksums are useful for detecting transmission errors, corrupted files, or differences from sidecars.
- Checksums downloaded from the same repository do not by themselves authenticate the author or maintainer.
- Only PGP signatures verified with a public key having a trusted fingerprint tie content to an identified signing key.

MD5 and SHA-1 are no longer suitable as anti-tampering mechanisms against deliberate adversaries due to collision weaknesses. Sonatype still requires `.md5` and `.sha1` sidecars for published files; if a release includes `.sha256` or `.sha512`, verify the stronger algorithms as well. Use PGP signatures to verify provenance; do not treat weak checksums as proof of signer authenticity.

## 4. Downloading the right artifacts and verification files

First, verify the GAV coordinates and filenames. For the example above, the Maven Central repository URL is:

~~~text
https://repo.maven.apache.org/maven2/com/example/telemetry-core/1.5.0/
~~~

### Downloading the JAR, checksums, and signature with curl

On Linux/macOS or environments with `curl`:

~~~bash
BASE="https://repo.maven.apache.org/maven2/com/example/telemetry-core/1.5.0"
FILE="telemetry-core-1.5.0.jar"

curl --fail --location --remote-name "$BASE/$FILE"
curl --fail --location --remote-name "$BASE/$FILE.sha1"
curl --fail --location --remote-name "$BASE/$FILE.md5"
curl --fail --location --remote-name "$BASE/$FILE.asc"
~~~

If the repository provides SHA-256, also download:

~~~bash
curl --fail --location --remote-name "$BASE/$FILE.sha256"
~~~

The `--fail` and `--location` options ensure the command reports HTTP errors and follows redirects. Check the exit code of every command; do not proceed with verification if the downloaded file is actually an HTML error page or an empty file.

### Downloading the POM and supplementary artifacts

If verifying metadata and classifiers, download each file along with its corresponding sidecars:

~~~bash
for FILE in \
  telemetry-core-1.5.0.pom \
  telemetry-core-1.5.0-sources.jar \
  telemetry-core-1.5.0-javadoc.jar
do
  curl --fail --location --remote-name "$BASE/$FILE"
  curl --fail --location --remote-name "$BASE/$FILE.sha1"
  curl --fail --location --remote-name "$BASE/$FILE.asc"
done
~~~

The snippet assumes the files listed above exist in the same version directory. If a classifier was not released, do not create dummy files to substitute; inspect the publication contents and requirements applicable to that component.

**Key point:** verify the files just downloaded from the repository. Do not take files in the producer machine's `target/` or `build/` directory as substitutes for downloaded files; the two sets can differ if building, signing, uploading, or distribution encountered an issue.

## 5. Comparing checksums on Linux and macOS

Maven Central checksum files normally contain a hex hash string. To avoid depending on whether the sidecar appends a filename at the end, extract the first token and compare.

### Checking SHA-1

~~~bash
FILE="telemetry-core-1.5.0.jar"
EXPECTED="$(awk '{print tolower($1)}' "$FILE.sha1")"
ACTUAL="$(sha1sum "$FILE" | awk '{print tolower($1)}')"

if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "SHA-1 checksum mismatch"
  exit 1
fi

echo "SHA-1 checksum matches"
~~~

On macOS, if `sha1sum` is unavailable, replace the `ACTUAL` assignment line above with the following command and run the comparison:

~~~bash
ACTUAL="$(shasum -a 1 "$FILE" | awk '{print tolower($1)}')"
~~~

### Checking SHA-256 if the sidecar exists

~~~bash
EXPECTED="$(awk '{print tolower($1)}' "$FILE.sha256")"
ACTUAL="$(sha256sum "$FILE" | awk '{print tolower($1)}')"

if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "SHA-256 checksum mismatch"
  exit 1
fi

echo "SHA-256 checksum matches"
~~~

If the system lacks `sha256sum`, macOS can use `shasum -a 256`. Do not use SHA-256 when the sidecar is not published; in that case, check SHA-1 per current requirements and proceed with PGP signature verification.

### Checking MD5

Sonatype requires `.md5` alongside `.sha1`. You can cross-check it as well:

~~~bash
EXPECTED="$(awk '{print tolower($1)}' "$FILE.md5")"
ACTUAL="$(md5sum "$FILE" | awk '{print tolower($1)}')"

if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "MD5 checksum mismatch"
  exit 1
fi
~~~

On macOS, the corresponding command is typically `md5 -q "$FILE"`. MD5 primarily serves compatibility and detecting accidental corruption; never use it as anti-tampering proof.

## 6. Comparing checksums on Windows PowerShell

PowerShell provides `Get-FileHash`, supporting MD5, SHA1, SHA256, and SHA512.

~~~powershell
$file = "telemetry-core-1.5.0.jar"

$expected = (
    (Get-Content -Raw -LiteralPath "$file.sha1").Trim() -split "\s+"
)[0].ToLowerInvariant()

$actual = (
    Get-FileHash -Algorithm SHA1 -LiteralPath $file
).Hash.ToLowerInvariant()

if ([string]::IsNullOrWhiteSpace($expected) -or $expected -ne $actual) {
    throw "SHA-1 checksum mismatch"
}

Write-Output "SHA-1 checksum matches"
~~~

If a SHA-256 sidecar exists, change the filename and algorithm:

~~~powershell
$expected = (
    (Get-Content -Raw -LiteralPath "$file.sha256").Trim() -split "\s+"
)[0].ToLowerInvariant()

$actual = (
    Get-FileHash -Algorithm SHA256 -LiteralPath $file
).Hash.ToLowerInvariant()

if ([string]::IsNullOrWhiteSpace($expected) -or $expected -ne $actual) {
    throw "SHA-256 checksum mismatch"
}
~~~

The snippet extracts the first token of the sidecar to support both hash-only contents and contents that include a filename. If the sidecar file is empty, truncated, or not a hex string of the expected length, treat the check as failed and re-inspect the downloaded file.

## 7. How do detached PGP .asc signatures work?

An `.asc` signature is a detached signature. It does not contain the JAR's contents; it contains a signature generated from the file's contents and the signer's private key.

Example:

~~~text
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.jar.asc
~~~

To verify:

1. Obtain the public key corresponding to the signing key.
2. Verify the public key's fingerprint via an independent trusted source.
3. Use GPG to verify the `.asc` signature against the exact JAR file.
4. Read the output and confirm the signer fingerprint matches the trusted fingerprint.

Simply downloading a public key from a keyserver and seeing a valid signature is not enough. Keyservers distribute keys; they do not automatically prove a key belongs to the right organization or maintainer.

### Why is a public key needed?

The signer uses a private key to generate the signature. Consumers use the corresponding public key to check the signature. If the file's contents change after signing, verification must fail.

Private keys and passphrases are never downloaded with artifacts, are not needed for consumer verification, and must never be requested from maintainers.

## 8. Obtaining the public key and verifying the fingerprint

Sonatype instructs publishers to distribute their public key to keyservers so users can verify signatures. Keyservers listed by Sonatype documentation include:

- `keyserver.ubuntu.com`
- `keys.openpgp.org`
- `pgp.mit.edu`

Example fetching a public key by key ID:

~~~bash
gpg --keyserver hkps://keys.openpgp.org --recv-keys <KEY_ID>
~~~

Or if the project provides a public key file through an official channel:

~~~bash
gpg --import project-release-public-key.asc
~~~

After importing, inspect the fingerprint:

~~~bash
gpg --fingerprint <KEY_ID>
~~~

Compare the full fingerprint against information published through an independent trusted channel, for example:

- The project's official security or release page.
- Onboarding/release engineering documentation managed by the organization.
- A signed release announcement or another pre-established verification channel.
- A fingerprint stored in an internal trust store from a prior verification workflow.

Do not compare only the last 8 characters of the key ID. Short key IDs can be ambiguous; the full fingerprint is the identifier to compare.

### What does an independent source mean?

If the artifact, `.asc`, and public key are downloaded from the same untrusted server, all three could be replaced simultaneously. A fingerprint obtained from an independent channel confirms the downloaded public key is indeed the key the project previously published.

A keyserver is not an identity certification authority. Finding a UID with a name/email matching the maintainer is not sufficient to conclude the key belongs to that person; compare the fingerprint against a trusted source.

## 9. Verifying detached signatures with GPG

Once the public key is in the keyring and its fingerprint is verified, run:

~~~bash
gpg --verify telemetry-core-1.5.0.jar.asc telemetry-core-1.5.0.jar
~~~

Argument order matters:

1. The detached `.asc` signature file.
2. The actual downloaded data file.

Specify both files explicitly. Do not rely on GPG guessing the data filename when passing only `.asc`; GnuPG documentation recommends explicitly naming the signed data when verifying detached signatures.

A successful output typically has a message similar to:

~~~text
gpg: Signature made ...
gpg:                using RSA key ...
gpg: Good signature from "Telemetry Release Team <release@example.com>"
~~~

This is an illustrative example. Algorithm, UID, and formatting depend on the actual key.

### Checking the signer in CI environments

You can instruct GPG to emit status records:

~~~bash
gpg --status-fd 1 --verify \
  telemetry-core-1.5.0.jar.asc \
  telemetry-core-1.5.0.jar
~~~

CI should verify:

- GPG exit code is `0`.
- `VALIDSIG` status is present.
- The signer fingerprint in status matches the configured trusted fingerprint.
- No error signature status, revoked key, or policy violation occurs.

Matching only the string `Good signature` in logs is insufficient for a secure pipeline. You must verify the specific fingerprint; never accept an arbitrary key just because it produces a valid signature.

## 10. Interpreting GPG messages accurately

| Message/result | Meaning | How to handle |
| --- | --- | --- |
| `Good signature` | Cryptographic signature matches the file and public key used | Proceed to check fingerprint and key status |
| `BAD signature` | File does not match signature or signature is invalid | Stop using; re-download file and signature from official source, check fingerprint |
| `No public key` | Keyring lacks the required public key | Fetch public key from appropriate source, verify fingerprint, and retry |
| `Good signature` yet `[unknown]` trust | Signature is valid, but GPG lacks trust info to certify the UID identity | Cross-check fingerprint independently; do not confuse unknown trust with `BAD signature` |
| `Key expired` | Key is expired according to current metadata | Check signing timestamp, key status, and project's key renewal/rotation notice |
| `Key revoked` | Key has been revoked | Stop and inspect official revocation/key-rotation notice; never bypass |
| `.asc` file not found | Missing signature or wrong download path | Check artifact/version and publication requirements; do not claim PGP verified |

A signature may be mathematically valid while its UID displays `[unknown]`. This means GPG has not certified the identity trust level; the user still needs to verify the fingerprint via an independent channel.

If a key is expired or revoked, do not automatically accept it merely because the `.asc` file exists. Inspect the signing timestamp, revocation reason, replacement key, and official maintainer guidance.

## 11. Verifying all files of a release

Do not inspect only the primary JAR if the release also includes a POM, sources, and Javadoc. The POM governs the dependency graph; an altered POM can cause consumers to pull wrong dependencies even if the primary JAR is intact.

| Downloaded file | Checksums to cross-check | Signature to verify |
| --- | --- | --- |
| `telemetry-core-1.5.0.pom` | `.pom.md5`, `.pom.sha1` | `.pom.asc` |
| `telemetry-core-1.5.0.jar` | `.jar.md5`, `.jar.sha1` | `.jar.asc` |
| `telemetry-core-1.5.0-sources.jar` | `.sources.jar.md5`, `.sources.jar.sha1` | `.sources.jar.asc` |
| `telemetry-core-1.5.0-javadoc.jar` | `.javadoc.jar.md5`, `.javadoc.jar.sha1` | `.javadoc.jar.asc` |

If `.sha256`/`.sha512` exist, verify those as well. `.asc` files and checksum files do not require nested signatures/checksums per Sonatype requirements; do not look for `.asc.asc` or `.sha1.asc` if they are not released.

### Checking GAV before verifying

- `groupId` in the POM must match the repository path.
- `artifactId` and `version` must match the filename.
- `sources`/`javadoc` classifiers must match the downloaded files.
- Do not take sidecars from a similar version or another artifact.
- Inspect URLs/redirects to ensure downloaded files belong to the right repository and intended coordinates.

If GAV or filenames mismatch, stop before placing the artifact into dependency caches or internal distribution systems.

## 12. Which errors can checksums and signatures detect?

| Scenario | Checksum | PGP signature |
| --- | --- | --- |
| File corrupted during download | Usually detects | Detects |
| File differs from checksum sidecar | Detects | Detects if signature is still that of the original file |
| JAR and checksum replaced simultaneously | May miss | Detects unless attacker holds a valid private key |
| Artifact signed by another key | Does not identify signer | Detects signer key differs from expected fingerprint |
| Valid signature yet key identity unverified | Cannot handle | Signature valid; identity remains unconfirmed |
| POM has wrong dependencies yet valid signature | Does not detect logic errors | Does not detect logic errors; signature only confirms content produced by signing key |

Checksums and signatures do not replace code review, testing, or dependency evaluation. An artifact can be validly signed yet still contain bugs or unwanted dependencies. Verification proves integrity/provenance under a trusted key, not functional quality.

## 13. Handling checksum or signature mismatches

If a checksum fails:

1. Stop using the downloaded file.
2. Check whether the sidecar matches the right GAV and classifier.
3. Delete the partial or corrupted file and re-download over HTTPS from Maven Central.
4. Recompute the hash on the new file.
5. If it still fails, try another trusted mirror for diagnostics and comparison, while still requiring PGP verification.
6. Record the URL, timestamp, actual hash, and published hash for investigation.

If a signature fails:

1. Do not ignore warnings and do not force GPG to return success.
2. Confirm the right `.asc` file and data file were paired.
3. Re-download both the artifact and signature.
4. Check the key fingerprint and any key-rotation/revocation notices from the maintainer.
5. If the failure persists, do not promote the artifact to production; contact the maintainer or vendor through official channels.

If only the public key is missing:

1. Fetch the key from a keyserver or official public key file.
2. Cross-check the full fingerprint via an independent source.
3. Import the key into the appropriate keyring.
4. Re-run detached signature verification.

Never send private keys or passphrases to maintainers, Sonatype, or support staff. Consumers only need the public key.

## 14. Automating verification in CI or consumer workflows

A verification job can follow this sequence:

~~~mermaid
flowchart TD
    A["Receive GAV and repository URL"] --> B["Download artifact + .md5/.sha1 + .asc"]
    B --> C["Cross-check filename and GAV"]
    C --> D["Compute hash on downloaded file"]
    D --> E{"Checksum matches?"}
    E -->|No| F["Stop, re-download, and investigate"]
    E -->|Yes| G["Fetch public key and verify fingerprint"]
    G --> H{"Trusted fingerprint?"}
    H -->|No| I["Stop, verify signer"]
    H -->|Yes| J["GPG verify detached signature"]
    J --> K{"Signature valid?"}
    K -->|No| L["Stop, do not use artifact"]
    K -->|Yes| M["Save verification result and allow next step"]
~~~

Results should be archived together with:

- GAV and classifier.
- Source download URL and download timestamp.
- Strongest verified hash algorithm and comparison result.
- Accepted signer fingerprint.
- GPG verify output and GnuPG version.
- CI run or change request that consumed the artifact.

Do not write private keys, passphrases, or authentication credentials to logs. If a pipeline uses many libraries, maintain a separately version-controlled list of trusted fingerprints and an approval workflow for key updates.

### Shell example verifying multiple files

The example below illustrates verifying SHA-1 sidecars and signatures for a list of files. The public key must be imported and its fingerprint verified beforehand:

~~~bash
set -eu

FILES="
telemetry-core-1.5.0.pom
telemetry-core-1.5.0.jar
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
"

for FILE in $FILES; do
  EXPECTED="$(awk '{print tolower($1)}' "$FILE.sha1")"
  ACTUAL="$(sha1sum "$FILE" | awk '{print tolower($1)}')"

  if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
    echo "Checksum mismatch: $FILE"
    exit 1
  fi

  gpg --batch --verify "$FILE.asc" "$FILE"
done

echo "Checksum and detached signature checks completed"
~~~

This is an illustrative example. In a real pipeline, add explicit signer fingerprint checks and per-error handling to produce an auditable report. Do not accept just any signature that happens to match a key in the keyring.

## 15. Self-check exercises

**Question 1.** Does a SHA-1 checksum matching a downloaded JAR prove the JAR was released by the official maintainer?

*Answer:* No. It confirms the file matches the published hash value; if both the JAR and checksum were replaced simultaneously, the comparison could still match. You must verify the signature and signer fingerprint.

**Question 2.** Why should `artifact.jar.asc` be downloaded alongside `artifact.jar`?

*Answer:* `.asc` is the detached signature of that exact artifact file; GPG uses it and the public key to verify the downloaded file.

**Question 3.** Which command explicitly verifies a detached signature?

*Answer:* `gpg --verify artifact.jar.asc artifact.jar`; the first argument is the signature, and the second is the signed data.

**Question 4.** GPG reports `Good signature` yet the UID shows `[unknown]`. Can we conclude the maintainer's identity is verified?

*Answer:* Not yet. The signature is cryptographically valid, but the public key's fingerprint must be compared against an independent trusted source.

**Question 5.** Which checksum sidecars does Sonatype require?

*Answer:* `.md5` and `.sha1` are mandatory; `.sha256` and `.sha512` are supported but not mandatory under current requirements.

**Question 6.** Is an `.asc` signature needed for a `.sha1` file?

*Answer:* No. Sonatype states `.asc` files do not need checksums and checksum files do not need `.asc` signatures.

**Question 7.** If the JAR verifies successfully yet the POM has wrong dependencies, does the signature detect that metadata error?

*Answer:* No. A signature confirms content matches the file signed by the key; it does not evaluate whether dependencies are functionally right. Inspect the POM separately.

**Question 8.** Why should you not verify only the files in the producer's build directory?

*Answer:* Because the goal is to verify the exact files consumers receive from the repository; local files do not prove the uploaded and distributed contents are identical.

## 16. Official references

- Sonatype Central — Publishing Requirements (checksums, GPG signatures, POM): https://central.sonatype.org/publish/requirements/
- Sonatype Central — Working with PGP Signatures: https://central.sonatype.org/publish/requirements/gpg/
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- GNU Privacy Guard — Operational GPG Commands (--verify): https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html
- GNU Privacy Guard — Integrity Check: https://gnupg.org/download/integrity_check.html

**Key takeaway:** Download the right artifact and sidecars of the same GAV, compute checksums on the actually downloaded files, and verify `.asc` with GPG using a public key whose fingerprint is independently trusted. Checksums detect deviations; signatures bind files to a signing key. Only when hashes match, signatures are valid, and the signer fingerprint is confirmed do consumers have strong evidence of the artifact's integrity and provenance.
