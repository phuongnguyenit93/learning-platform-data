# Comparing checksum algorithms and sidecar file rules per Central requirements

When publishing a JVM library to Maven Central, each artifact needs accompanying files so consumers can verify downloaded data. Two key mechanisms are **checksums** and **OpenPGP (GPG/PGP) digital signatures**. Both relate to integrity, yet answer two different questions:

- Checksum: do the current file contents produce the exact published digest?
- Digital signature: do the file contents match a signature created by the private key corresponding to a given public key?

Central currently requires **.md5** and **.sha1** checksum sidecars, as well as **.asc** signatures for published files. **.sha256** and **.sha512** are supported though not mandatory. Because MD5 and SHA-1 are no longer suitable for collision resistance in security scenarios, release workflows should also generate SHA-256 or SHA-512 so users have stronger digests while still meeting the compatibility sidecars required by Central.

This lesson focuses on choosing the right algorithms, determining which files need sidecars, generating and verifying checksums/signatures, and checking the bundle before upload.

## 1. What do checksums and digital signatures protect?

A checksum is a fixed-length hash value computed from a file's bytes. When downloading an artifact, users recompute the digest and compare it against the published value. If the two values differ, the downloaded file does not match the data used to generate the checksum.

An OpenPGP digital signature uses the publisher's private key to sign data. Consumers use the corresponding public key to verify the signature. If the signature is valid and the public key has been authenticated as belonging to the publisher, users gain stronger evidence of release origin and that the data was not altered since signing.

| Criterion | Checksum (MD5/SHA-1/SHA-256/SHA-512) | OpenPGP signature (.asc) |
| --- | --- | --- |
| Input | File bytes | File bytes and signing private key |
| Output | Hex-encoded digest | Detached signature file |
| Verified by | Recomputing digest and comparing | Using public key to verify signature |
| Detects download errors/corruption | Yes | Yes |
| Proves data signed by publisher key | No | Yes, if key identity is properly authenticated |
| Involves secrets? | No; digest is public | Private key and passphrase must be protected |
| Accompanying file | e.g., library.jar.sha256 | e.g., library.jar.asc |

**Checksums do not replace signatures.** If an attacker can replace both the JAR and the checksum file stored next to it, they can generate a new digest for the counterfeit JAR. Checksums only help detect discrepancies relative to a reference value the user trusts.

**Signatures also do not verify real-world identity on their own.** The gpg --verify command can confirm the signature matches the public key at hand, yet users still need to check that key's fingerprint via a trusted channel (such as the project page or independent release documentation). Fetching a key from a keyserver only distributes the key; it does not prove the key belongs to the right publisher.

HTTPS protects transit to the repository, checksums support byte comparison, and OpenPGP signatures verify signing origin at the artifact level. Combining these layers improves release verification.

## 2. Comparing the four checksum algorithms

Checksum sidecars contain a hex-encoded digest string. Each algorithm produces a fixed-length digest:

| Algorithm | Digest length | Hex string length | Central requirement | Usage assessment |
| --- | ---: | ---: | --- | --- |
| **MD5** | 128 bits | 32 chars | Required (.md5) | Do not use as a tamper-resistant security mechanism; keep for Central requirement compatibility |
| **SHA-1** | 160 bits | 40 chars | Required (.sha1) | Collision attacks exist; do not use for security authentication goals |
| **SHA-256** | 256 bits | 64 chars | Supported, not required (.sha256) | Strong choice, suitable for modern integrity verification |
| **SHA-512** | 512 bits | 128 chars | Supported, not required (.sha512) | Strong choice; longer digest than SHA-256 |

Central states its current rules as follows:

- Each deployed file requires sidecar checksums containing valid hex values.
- **.md5** and **.sha1** are required.
- **.sha256** and **.sha512** are supported, though not required.
- **.asc** files do not need checksums; checksum files do not need **.asc** signatures.

MD5 and SHA-1 still appear in Central's compatibility requirements, yet should not be treated as safe choices against adversaries intentionally altering artifacts. IETF RFC 6151 advises against using MD5 when collision resistance is required; NIST also recommends migrating away from SHA-1 to SHA-2/SHA-3 for security-sensitive applications. Therefore, generate SHA-256 and/or SHA-512 in addition to the two mandatory sidecars. See [RFC 6151 on MD5](https://www.rfc-editor.org/rfc/rfc6151) and [NIST hash function policy](https://csrc.nist.gov/projects/hash-functions/nist-policy-on-hash-functions).

## 3. Sidecar file rules per Central

For a project with packaging other than pom, Central requires the main JAR together with sources and Javadoc JARs. For each published payload file, create a detached .asc signature and checksums per the rules above.

Illustrative coordinate example:

```text
groupId:    com.example.tools
artifactId: invoice-client
version:    1.2.0
```

Main payload files:

- invoice-client-1.2.0.pom
- invoice-client-1.2.0.jar
- invoice-client-1.2.0-sources.jar
- invoice-client-1.2.0-javadoc.jar

For each payload above, you must have:

- filename.asc — detached OpenPGP signature.
- filename.md5 — MD5 checksum.
- filename.sha1 — SHA-1 checksum.

You may also include:

- filename.sha256 — SHA-256 checksum.
- filename.sha512 — SHA-512 checksum.

Full filename example for the main JAR:

```text
invoice-client-1.2.0.jar
invoice-client-1.2.0.jar.asc
invoice-client-1.2.0.jar.md5
invoice-client-1.2.0.jar.sha1
invoice-client-1.2.0.jar.sha256
invoice-client-1.2.0.jar.sha512
```

Important exceptions:

| File | Needs .asc? | Needs .md5 and .sha1? | Needs .sha256/.sha512? |
| --- | --- | --- | --- |
| POM | Yes | Yes | Optional |
| Main JAR | Yes | Yes | Optional |
| Sources JAR | Yes | Yes | Optional |
| Javadoc JAR | Yes | Yes | Optional |
| Additional/classifier artifact deployed | Yes | Yes | Optional |
| .asc file | Do not re-sign | No | No |
| .md5/.sha1 checksum file | No | No | No |
| .sha256/.sha512 checksum file | No | No | No |

In other words, do not create .asc for checksum files and do not create checksums for .asc files. Do not sign another .asc file as if it were an original payload. A payload's detached signature already covers that exact payload's bytes.

### Case of pom packaging

Projects publishing only a POM, such as a BOM or parent POM with packaging=pom, are exempt from the sources JAR and Javadoc JAR requirements that apply to non-pom packaging projects. However, the published POM still requires signatures and checksums per Central rules. If the project has other auxiliary artifacts, apply the corresponding rules to each such file.

### Artifacts with classifiers or multiple modules

If a publication includes -sources, -javadoc, -tests, -all, native archives, or other classifiers, check every file included in the bundle. Do not sign only the main JAR and skip the POM or attached files. Rules apply to **files actually deployed**, not only to a file ending in .jar.

## 4. Maven Repository Layout inside the bundle

The Central Publisher Portal accepts an archive bundle containing the component and metadata/checksum/signature files. The archive must extract into a Maven Repository Layout:

- groupId has dots converted to slashes (/).
- Followed by artifactId.
- Followed by version.
- Inside the version directory are the POM, artifacts, and corresponding sidecars.

Abbreviated example:

```text
com/
└── example/
    └── tools/
        └── invoice-client/
            └── 1.2.0/
                ├── invoice-client-1.2.0.pom
                ├── invoice-client-1.2.0.pom.asc
                ├── invoice-client-1.2.0.pom.md5
                ├── invoice-client-1.2.0.pom.sha1
                ├── invoice-client-1.2.0.pom.sha256
                ├── invoice-client-1.2.0.jar
                ├── invoice-client-1.2.0.jar.asc
                ├── invoice-client-1.2.0.jar.md5
                ├── invoice-client-1.2.0.jar.sha1
                ├── invoice-client-1.2.0.jar.sha256
                ├── invoice-client-1.2.0-sources.jar
                ├── invoice-client-1.2.0-sources.jar.asc
                ├── invoice-client-1.2.0-sources.jar.md5
                ├── invoice-client-1.2.0-sources.jar.sha1
                ├── invoice-client-1.2.0-javadoc.jar
                ├── invoice-client-1.2.0-javadoc.jar.asc
                ├── invoice-client-1.2.0-javadoc.jar.md5
                └── invoice-client-1.2.0-javadoc.jar.sha1
```

This is an abbreviated example: an actual bundle may add SHA-256/SHA-512 for every payload, as well as other metadata files generated by the publication. Do not put all files into an arbitrary root folder expecting the Portal to infer the GAV automatically. Inspect the archive after extraction to confirm exact paths.

## 5. Generating and verifying checksums

Checksums must be computed over the **final files to be published**. If the JAR/POM changes after computing digests, old sidecars no longer match. Likewise, signatures created before a file is modified are no longer valid.

### Linux/macOS and CI shell

The following commands write only the hex digest into each sidecar:

```bash
FILE="invoice-client-1.2.0.jar"

md5sum "$FILE" | awk '{print $1}' > "$FILE.md5"
sha1sum "$FILE" | awk '{print $1}' > "$FILE.sha1"
sha256sum "$FILE" | awk '{print $1}' > "$FILE.sha256"
sha512sum "$FILE" | awk '{print $1}' > "$FILE.sha512"
```

Repeat for the POM, sources JAR, Javadoc JAR, and every other deployed artifact. Ensure sidecar contents are hex digests without extra filenames if tools/validators expect raw hex values.

To verify SHA-256:

```bash
FILE="invoice-client-1.2.0.jar"
EXPECTED="$(tr -d '[:space:]' < "$FILE.sha256")"
ACTUAL="$(sha256sum "$FILE" | awk '{print $1}')"

if [ "$EXPECTED" = "$ACTUAL" ]; then
  echo "SHA-256 OK"
else
  echo "SHA-256 MISMATCH"
  exit 1
fi
```

If there is a mismatch, do not proceed with upload. Regenerate artifacts and sidecars from the same finalized release output, then identify which step modified the file after checksum generation.

### Windows PowerShell

You can use Get-FileHash and write only the hex string into sidecars:

```powershell
$file = ".\invoice-client-1.2.0.jar"

foreach ($algorithm in @("MD5", "SHA1", "SHA256", "SHA512")) {
    $extension = $algorithm.ToLowerInvariant()
    $digest = (Get-FileHash -Algorithm $algorithm -LiteralPath $file).Hash.ToLowerInvariant()
    [System.IO.File]::WriteAllText("$file.$extension", $digest)
}
```

To verify:

```powershell
$file = ".\invoice-client-1.2.0.jar"
$expected = (Get-Content -Raw -LiteralPath "$file.sha256").Trim().ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()

if ($expected -ne $actual) {
    throw "SHA-256 mismatch: $file"
}

"SHA-256 OK: $file"
```

The examples above create all four sidecars for illustration. If release policy only requires stronger SHA-256 alongside the two mandatory formats, you can create only .sha256 or .sha512 per internal policy.

## 6. Generating and verifying GPG/PGP signatures

A .asc signature is a detached signature in ASCII-armored format. It is distributed next to the original file and can be verified independently.

Example signing a JAR:

```bash
gpg --armor --detach-sign \
  --output invoice-client-1.2.0.jar.asc \
  invoice-client-1.2.0.jar
```

Or the shorthand per GnuPG/Sonatype documentation:

```bash
gpg -ab invoice-client-1.2.0.jar
```

The command creates the .asc file beside the original file. Repeat for the POM, main JAR, sources, Javadoc, and any other deployed payloads. If using a Maven/Gradle plugin to sign publications, inspect the output file list instead of assuming the plugin signed every custom artifact.

### Verifying signatures

Consumers need the original file, the .asc file, and the corresponding public key:

```bash
gpg --verify \
  invoice-client-1.2.0.jar.asc \
  invoice-client-1.2.0.jar
```

A Good signature message indicates the signature matches the file and public key in use. It **does not by itself prove** the person named in the UID is the real publisher. Check the full fingerprint of the public key against an independent trusted source, such as the project's official release documentation.

### Distributing the public key

Publishers can upload the public key to a Sonatype-supported keyserver so consumers can look it up. Central's GPG guide lists keyservers such as:

- keyserver.ubuntu.com
- keys.openpgp.org
- pgp.mit.edu

Example:

```bash
gpg --keyserver keyserver.ubuntu.com --send-keys FULL_KEY_ID
```

Consumers can retrieve the public key:

```bash
gpg --keyserver keyserver.ubuntu.com --recv-keys FULL_KEY_ID
gpg --fingerprint FULL_KEY_ID
```

Keyservers only help distribute public keys. Before trusting a key, compare the fingerprint with the value published through another channel you already trust. Never share the private key or passphrase; only the public key is distributed.

## 7. Configuring signing and checksums with Maven

### GPG Plugin

The Apache Maven GPG Plugin has the gpg:sign goal to sign the project artifact, POM, and attached artifacts. A common configuration binds this goal to the verify phase:

```xml
<build>
  <plugins>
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
  </plugins>
</build>
```

Running mvn verify builds and executes the signing step in the lifecycle. When releasing, verify that .asc files were created for the exact POM and attached artifacts. Manage the passphrase with gpg-agent or a CI secret mechanism; never put plaintext private keys/passphrases in the POM, source control, or command history.

### Central Publishing Maven Plugin

central-publishing-maven-plugin creates bundles and uploads them to the Central Portal. According to current documentation, the plugin automatically generates checksums for files in the bundle yet **does not automatically create all prerequisites for a valid bundle**: publishers must still configure sources/Javadoc, GPG signatures, and required POM metadata.

The checksums option has the following values:

| Value | Result |
| --- | --- |
| all | Generates MD5, SHA-1, SHA-256, and SHA-512 |
| required | Generates only MD5 and SHA-1 |
| none | Generates no checksums; validation can fail unless another tool generates sidecars |

The current default is all. If using the default configuration, verify the bundle includes the desired sidecars. If set to none, another step must generate complete .md5 and .sha1 files before upload.

## 8. Configuring with Gradle

Gradle provides maven-publish to create publications and signing to sign artifacts along with metadata. For a Java library, you can request generating sources and Javadoc JARs:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
    signing
}

group = "com.example.tools"
version = "1.2.0"

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            artifactId = "invoice-client"
        }
    }
}

signing {
    sign(publishing.publications["mavenJava"])
}
```

The sign(publishing.publications["mavenJava"]) call creates publication signing tasks and attaches signatures to publication artifacts/metadata. When running publish, signing tasks are wired into the publishing flow. Configure key details and passphrase per Gradle Signing Plugin documentation; never commit secrets into build scripts.

Gradle can generate checksums while publishing to a Maven repository. Current Gradle versions no longer generate checksum sidecars for .asc signature files themselves, because a signature is already an integrity artifact. If an older version or plugin generates checksums for .asc files, those files are unnecessary for Central requirements; review configuration to avoid redundant files.

publishToMavenLocal is useful for inspecting publications, yet does not prove a Central bundle has complete checksums/signatures. The local repository may lack checksum sidecars matching a Portal bundle. Inspect publication output or generate a staging/file repository if you need to verify exact sidecars.

## 9. Verifying the bundle file by file

Suppose a release has four payloads: POM, JAR, sources JAR, and Javadoc JAR. The matrix below shows the minimum required sidecars and recommended additions:

| Payload | .asc | .md5 | .sha1 | .sha256 | .sha512 |
| --- | --- | --- | --- | --- | --- |
| invoice-client-1.2.0.pom | Required | Required | Required | Recommended | Recommended |
| invoice-client-1.2.0.jar | Required | Required | Required | Recommended | Recommended |
| invoice-client-1.2.0-sources.jar | Required | Required | Required | Recommended | Recommended |
| invoice-client-1.2.0-javadoc.jar | Required | Required | Required | Recommended | Recommended |

A release workflow should verify in sequence:

1. Build the final artifacts and finalized POM.
2. Generate sources/Javadoc JARs and valid classifiers.
3. Sign each payload with GPG/PGP to produce .asc files.
4. Generate .md5 and .sha1 for each payload; add .sha256/.sha512 per policy.
5. Re-verify digests and signatures from the generated files.
6. Arrange files into the exact Maven Repository Layout.
7. Verify the bundle extracts cleanly without missing sidecars.
8. Upload the bundle to the Central Portal, handle validation, and track the deployment to completion.

Checksums can be generated before or after signatures, provided both are generated from the exact final payloads and no step edits payloads afterward. Whenever a file changes, both checksums and signatures must be regenerated.

## 10. Verifying after downloading from the repository

A sound pipeline does not stop once the bundle is built. After the release becomes available on Central, check the actual files from the download repository:

```bash
BASE="https://repo.maven.apache.org/maven2/com/example/tools/invoice-client/1.2.0"

curl --fail --location --output invoice-client-1.2.0.jar \
  "$BASE/invoice-client-1.2.0.jar"

curl --fail --location --output invoice-client-1.2.0.jar.sha256 \
  "$BASE/invoice-client-1.2.0.jar.sha256"

curl --fail --location --output invoice-client-1.2.0.jar.asc \
  "$BASE/invoice-client-1.2.0.jar.asc"
```

Then:

```bash
EXPECTED="$(tr -d '[:space:]' < invoice-client-1.2.0.jar.sha256)"
ACTUAL="$(sha256sum invoice-client-1.2.0.jar | awk '{print $1}')"
test "$EXPECTED" = "$ACTUAL"

gpg --verify \
  invoice-client-1.2.0.jar.asc \
  invoice-client-1.2.0.jar
```

If a Central release only has .md5 and .sha1 because the publisher did not enable SHA-256, consumers can check either one under similar rules. However, in internal testing keep SHA-256 or SHA-512 for stronger comparisons.

If downloading a sidecar returns 404, check whether the file was included in the bundle and published. Do not conclude an artifact is corrupted solely from a missing sidecar; inspect Central requirements and deployment validation to pinpoint exactly which component is missing.

## 11. Sigstore and supplemental signatures

Sonatype has integrated Sigstore signature checking into the Central Publisher Portal. According to current documentation, **failing to provide a Sigstore signature does not fail a deployment**, while an unverifiable Sigstore signature may produce a warning on the deployment page. Sonatype may evolve this policy as the ecosystem matures.

Sigstore is a supplemental signature/provenance layer and does not replace the GPG/PGP .asc requirement described in Central's publishing requirements. If a project chooses to use Sigstore, follow the official plugin and guide for Maven/Gradle, then inspect verification status on the Portal. Do not assume a Sigstore file has replaced .asc.

## 12. Common errors and troubleshooting

| Symptom | Cause | How to resolve |
| --- | --- | --- |
| Central reports missing checksum | Missing .md5 or .sha1 for a payload | Generate sidecars for POM, JAR, sources, Javadoc, and every deployed file |
| Invalid checksum | Sidecar contains extra filename, non-hex chars, wrong digest length, or was computed from another file | Write pure hex digest; recompute from final payload |
| SHA-256 mismatch after upload | File modified after checksum generation or bundle contains another build | Regenerate sidecars from the exact file in the bundle and check before upload |
| Missing .asc signature | GPG plugin did not run, publication missing attached artifact, or custom file unsigned | Check sign task, verify phase, and payload list |
| gpg --verify reports BAD signature | File changed after signing, wrong .asc used, or different original file | Re-sign the exact final file; do not reuse old signatures |
| Good signature but unsure who publisher is | Public key fingerprint not yet verified | Compare fingerprint with an independent trusted source |
| Keyserver cannot find public key | Key not published yet, slow keyserver sync, or wrong key ID | Verify fingerprint, distribute public key on supported keyservers, and provide an alternate download channel |
| GPG reports key expired/revoked | Signing key expired or was revoked | Check key status and renewal/rotation plan; release with a valid signature per policy |
| Plugin generates checksums for .asc | Plugin config/version creates unnecessary extra files | Review configuration; .asc does not need checksums per Central requirements |
| Maven Central plugin generates checksums yet .asc is missing | Portal plugin creates checksums yet does not replace GPG signing | Configure Maven GPG Plugin or corresponding signing tool |
| Sources/Javadoc JAR missing | Archive generation not configured or forgot to attach to publication | Maven Source/Javadoc plugins or Gradle withSourcesJar()/withJavadocJar() |
| Bundle extracts yet Portal rejects it | Wrong Maven repository layout or missing GAV/version directories | Check groupId/artifactId/version paths inside the archive |

## 13. Practice scenarios with answers

**Scenario A.** A release has a POM, JAR, sources, and Javadoc. The team generated complete .md5, .sha1, and .asc files for every payload. Do they need to generate .md5 for every .asc file and sign every .sha1 file?

**Answer:** No. Central explicitly states that .asc files do not need checksums and checksum sidecars do not need .asc signatures. Sign only actual payloads; do not generate signatures for checksum sidecars and do not generate checksums for signature sidecars.

**Scenario B.** A pipeline generates only .sha256 and .sha512 because the team considers them stronger than MD5/SHA-1. Does the bundle meet Central's checksum requirements yet?

**Answer:** Not yet. Central currently still requires .md5 and .sha1. You may add SHA-256/SHA-512 to strengthen verification, yet cannot drop the two mandatory sidecars when preparing bundles.

**Scenario C.** sha256sum shows the downloaded JAR matches .sha256. Can you conclude with certainty that the JAR was released by the official publisher?

**Answer:** No. A digest only proves the current bytes match the compared digest. If both JAR and sidecar were replaced, the checksum can still match. Verify the .asc signature using a public key whose publisher fingerprint has been authenticated.

**Scenario D.** Maven builds successfully and the Central Publishing Maven Plugin generated complete checksums, yet the bundle lacks invoice-client-1.2.0-sources.jar.asc. What is the likely cause?

**Answer:** The Central plugin generates checksums yet does not automatically create all prerequisites, especially sources/Javadoc and GPG signatures. You must configure the source plugin and Maven GPG Plugin to generate/attach the sources JAR and corresponding signature.

**Scenario E.** A developer signs a JAR and then runs a cleanup/obfuscation step that modifies bytecode before upload. Is the old signature still valid?

**Answer:** No. The signature was computed over the JAR's bytes at signing time. Any subsequent modification breaks signature verification; you must re-sign and regenerate checksums from the final JAR.

**Scenario F.** The Portal warns it could not verify a Sigstore signature, yet the deployment has complete valid .asc files. Can GPG be considered already replaced by Sigstore?

**Answer:** Not yet. Under current documentation, Sigstore is supplemental support and is not required for deployment success; GPG/PGP remains Central's signing requirement. Address the Sigstore warning per separate guidance while keeping .asc signatures.

## 14. Official references

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): checksum rules, GPG/PGP signatures, sources/Javadoc, and POM metadata.
- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): key generation, file signing, signature verification, and public key distribution.
- [Sonatype — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Maven Repository Layout structure of bundles.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): configuring the Central Publishing Maven Plugin and checksum options.
- [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): avoiding redundant checksum files for signatures and reviewing artifacts.
- [Gradle — Signing Publications](https://docs.gradle.org/current/userguide/publishing_signing.html): signing POMs and artifacts in publications.
- [Apache Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): signing artifacts, POMs, and attached files.
- [IETF RFC 6151](https://www.rfc-editor.org/rfc/rfc6151): security limitations of MD5.
- [NIST — Hash Functions](https://csrc.nist.gov/projects/hash-functions): recommendation to migrate from SHA-1 to SHA-2/SHA-3 for security applications.
- [Sonatype — Sigstore Signature Validation](https://central.sonatype.org/news/20250128_sigstore_signature_validation_via_portal/): status of Sigstore verification support on the Portal.

A compliant bundle needs the exact payloads, exact checksum sidecars, exact signatures, and exact Maven Repository Layout. Use MD5/SHA-1 for Central compatibility, add SHA-256/SHA-512 to improve digest verification quality, and verify .asc files with a public key carrying a trusted fingerprint. Only upload after confirming all files were produced from the same final artifact set.
