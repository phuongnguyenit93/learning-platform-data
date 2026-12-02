# Verifying signatures against the exact final files to be uploaded

A digital signature is valid only for **the exact bytes that were signed**. When publishing a JVM library to Maven Central, verifying a signature on a JAR inside the build directory is insufficient if the pipeline later repackages it, swaps the POM, edits metadata, generates sources/Javadoc JARs, or copies artifacts into another directory before upload. Signatures must be verified on the exact final set of files to be sent to the repository, and downloaded files must be re-checked after publication completes.

This lesson belongs to the **Signing and Integrity** section of the JVM library distribution workflow. The focus is preserving the link between artifacts, detached signatures, verified public keys, and the actual uploaded content. After this lesson, you will be able to:

- Distinguish verifying signatures on build outputs from verifying signatures on the final artifact set.
- Prepare an immutable staging directory containing the POM, main JAR, and attached artifacts.
- Sign and verify each file with the right public key/fingerprint.
- Use checksums to cross-check bytes across the release machine, staging, and repository.
- Re-verify artifacts and signatures after downloading from staging or Maven Central.
- Troubleshoot errors caused by signing the wrong file, modifying contents after signing, missing signatures, or using the wrong key.

## 1. Signatures are bound to a file's exact bytes

With a detached OpenPGP signature, the publisher generates a separate signature file, typically ending in `.asc`. The signature is computed from the exact contents of the artifact:

```text
date-utils-1.2.0.jar
date-utils-1.2.0.jar.asc
```

When verifying, GnuPG needs **both files**: the signature and the original artifact. If the artifact contents change by even a single byte, the old signature can no longer verify against the new file.

```text
Final artifact (bytes A)
          |
          v
    Sign with private key
          |
          +------> .asc file
                       |
                       v
           Verify(.asc, artifact bytes A)
                       |
                 valid signature

Modified artifact (bytes B)
          |
          v
Verify(.asc, artifact bytes B)
          |
         fails
```

This leads to an important rule: **after signing, never modify or regenerate an artifact while keeping the old signature**. If the POM, JAR, metadata, or packaging contents must change, regenerate signatures for the exact new files.

A detached signature does not embed itself into the JAR and does not replace checksums. It is cryptographic evidence binding specific contents to the corresponding private key.

## 2. Identifying the exact final artifact set

A JVM library release may contain:

```text
date-utils-1.2.0.pom
date-utils-1.2.0.jar
date-utils-1.2.0-sources.jar
date-utils-1.2.0-javadoc.jar
date-utils-1.2.0.module
```

Depending on tooling and configuration, a `.module` file may be published with Gradle Module Metadata. Not every project has every file on the list; use the **actual artifact list of the publication** as your baseline.

| File | Role | Check before signing |
|---|---|---|
`.pom` | Maven and dependency metadata | Exact GAV, dependencies, scopes, license, SCM, contact, and parent/BOM reference |
Main JAR | Runtime bytecode and resources | Exact version, classes, resources, and release contents |
`-sources.jar` | Source code | Sources match main JAR, free of secrets or unintended files |
`-javadoc.jar` | HTML API documentation | Generated cleanly, valid links and encoding |
`.module` if published | Gradle variant metadata | Dependencies, variants, and constraints match publication |

Some plugins generate or alter POM/metadata during publishing. Therefore, do not assume the `pom.xml` in the main source directory is the final POM uploaded. Identify the actual output the publisher will send.

### Creating a staging directory

After building and generating all attached artifacts, gather them into a separate staging directory. For example:

```text
release-staging/
├── date-utils-1.2.0.pom
├── date-utils-1.2.0.jar
├── date-utils-1.2.0-sources.jar
├── date-utils-1.2.0-javadoc.jar
└── date-utils-1.2.0.module
```

This is an illustrative list; omit files that do not belong to the actual publication. Confirm each file has the right name, size, and belongs to the same GAV. If the publisher generates additional metadata or artifacts, add them to the inventory and apply the corresponding signing requirements of your release workflow.

**Staging must represent the exact set of files to upload.** If the pipeline generates the final POM after signing, or uploads from a different directory than the one verified, the verification workflow no longer holds.

## 3. Checking the public key before verifying

Before checking signatures, ensure GnuPG is using the right maintainer/release public key.

Import the public key received through a trusted channel:

```sh
gpg --import release-public.asc
```

Display the fingerprint:

```sh
gpg --show-keys --with-fingerprint release-public.asc
gpg --list-keys --with-fingerprint
```

Compare the **full fingerprint** against information published by the project or organization via an independent, trusted channel. Do not rely solely on the user ID name, email, short key ID, or the mere presence of the public key on a key server.

Before releasing, also check:

- The key or signing subkey is indeed the key approved by the project.
- The key is still valid, neither expired nor revoked under trust policy.
- The public key can be retrieved and verified by consumers.
- The person or CI job signing chose the exact fingerprint rather than picking the wrong key from a keyring with multiple keys.

A `Good signature` message only shows the signature matches the public key in use. It does not by itself prove that public key belongs to the right organization. Verifying key identity must be performed separately via fingerprint and trusted channels.

## 4. Signing the exact files in staging

Once staging contents are locked, create detached signatures for **every artifact requiring signing** per release policy. Example using GnuPG:

```sh
gpg --armor --detach-sign --local-user FULL_FINGERPRINT --output release-staging/date-utils-1.2.0.jar.asc release-staging/date-utils-1.2.0.jar
gpg --armor --detach-sign --local-user FULL_FINGERPRINT --output release-staging/date-utils-1.2.0.pom.asc release-staging/date-utils-1.2.0.pom
gpg --armor --detach-sign --local-user FULL_FINGERPRINT --output release-staging/date-utils-1.2.0-sources.jar.asc release-staging/date-utils-1.2.0-sources.jar
gpg --armor --detach-sign --local-user FULL_FINGERPRINT --output release-staging/date-utils-1.2.0-javadoc.jar.asc release-staging/date-utils-1.2.0-javadoc.jar
```

Replace `FULL_FINGERPRINT` with the actual fingerprint of the confirmed signing key. If the publication includes `.module` or additional artifacts requiring signatures under your workflow, generate signatures for each of those files as well.

Expected result:

```text
release-staging/
├── date-utils-1.2.0.pom
├── date-utils-1.2.0.pom.asc
├── date-utils-1.2.0.jar
├── date-utils-1.2.0.jar.asc
├── date-utils-1.2.0-sources.jar
├── date-utils-1.2.0-sources.jar.asc
├── date-utils-1.2.0-javadoc.jar
└── date-utils-1.2.0-javadoc.jar.asc
```

The commands above create signature files alongside artifacts. Do not sign `.asc` files again as if they were main artifacts; sign the components of the publication required by the workflow. Checksums and signatures can be generated in different steps, yet they must correspond to the exact final files.

### Automating signing with Maven

In a Maven project, `maven-gpg-plugin` can sign artifacts attached to the project. Minimal configuration example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-gpg-plugin</artifactId>
    <version>3.2.7</version>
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

Place the plugin under `build/plugins`. If sources/Javadoc JARs are attached in the `package` phase, the `verify` phase runs afterward and can sign attached artifacts. Confirm actual execution and plugin output to know which files were signed; do not rely solely on the build ending with success.

### Automating publication signing with Gradle

With Gradle `maven-publish`, the `signing` plugin can sign a Maven publication:

```kotlin
plugins {
    id("maven-publish")
    id("signing")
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

This is a basic configuration example. Supplying keys and passphrases to CI must use protected secret mechanisms; never write secrets directly into build scripts. After running the signing task, inspect publication output and actual signature files to verify the right artifact set was signed.

## 5. Verifying signatures on the exact file pairs

For detached signatures, GnuPG syntax is:

```sh
gpg --verify signature-file.asc artifact-file
```

Examples:

```sh
gpg --verify release-staging/date-utils-1.2.0.jar.asc release-staging/date-utils-1.2.0.jar
gpg --verify release-staging/date-utils-1.2.0.pom.asc release-staging/date-utils-1.2.0.pom
gpg --verify release-staging/date-utils-1.2.0-sources.jar.asc release-staging/date-utils-1.2.0-sources.jar
gpg --verify release-staging/date-utils-1.2.0-javadoc.jar.asc release-staging/date-utils-1.2.0-javadoc.jar
```

Do not run `gpg --verify file.jar.asc` alone and conclude the artifact was checked. For detached signatures, pass the exact corresponding artifact so GnuPG checks the contents.

### How to read the results

| Result | Meaning | Action |
|---|---|---|
`Good signature` | Signature matches the file contents and the public key used | Proceed to check fingerprint, key status, and identity via a trusted channel |
`BAD signature` | File contents do not match signature or wrong file pair | Halt release, locate modified file, or re-sign exact final copy |
`Can't check signature: No public key` | Keyring lacks the required public key | Fetch public key from a trusted source, import, and verify fingerprint |
Valid signature with trust warning | GnuPG lacks sufficient trust basis for the key identity | Verify fingerprint out-of-band; do not skip identity verification |
Expired/revoked key | Key status no longer satisfies policy | Check timing, policy, and use a valid key per procedure |

Verification results must be recorded **per file**. If the POM and main JAR verify cleanly yet the Javadoc JAR lacks a signature, you cannot conclude the entire publication satisfies signing requirements.

## 6. Cross-checking checksums and inventory

Signatures check the link between content and signing key. Checksums help compare file bytes across different locations. The two controls complement each other.

Create a SHA-256 manifest for the artifacts:

```sh
sha256sum release-staging/date-utils-1.2.0.pom
sha256sum release-staging/date-utils-1.2.0.jar
sha256sum release-staging/date-utils-1.2.0-sources.jar
sha256sum release-staging/date-utils-1.2.0-javadoc.jar
```

On Windows PowerShell:

```powershell
Get-FileHash .\release-staging\date-utils-1.2.0.pom -Algorithm SHA256
Get-FileHash .\release-staging\date-utils-1.2.0.jar -Algorithm SHA256
```

Save the results in a release verification manifest per internal policy. When comparing downloaded copies, the remote file's hash must equal the hash of **the exact signed staging file**.

An unauthenticated checksum could be replaced along with the artifact. Hence matching hashes prove two copies have identical bytes; valid signatures and trusted fingerprints add evidence about the signing key.

### Sample inventory table

| Artifact | Present in publication? | Corresponding signature | Verify | Recorded SHA-256 |
|---|---|---|---|---|
POM | Yes | `.pom.asc` | PASS/FAIL | Hash value of POM |
Main JAR | Yes | `.jar.asc` | PASS/FAIL | Hash value of JAR |
Sources JAR | Per publication | `-sources.jar.asc` | PASS/FAIL | Hash value of sources |
Javadoc JAR | Per publication | `-javadoc.jar.asc` | PASS/FAIL | Hash value of Javadoc |
Gradle metadata | If published and requires signing | `.module.asc` | PASS/FAIL | Hash value of metadata |

Do not mark a file PASS merely because a signature file exists. Run verify on the exact file pair and record the actual result.

## 7. Ensuring the publisher uploads the exact verified files

Once the entire staging set is verified, freeze that artifact set. From this moment until upload:

- Do not rebuild, repackage, or edit artifact contents.
- Do not regenerate POMs or metadata after signing.
- Do not mistakenly copy artifacts from an old build directory.
- Do not change version, classifier, or filenames while retaining old signatures.
- Do not run formatters, flattening, or transformations on the POM after signing.
- The publisher must consume the exact checked files and their corresponding signatures.

If the upload workflow creates an intermediate bundle or ZIP, confirm that component files inside the bundle are identical to staging files. If a publishing step must modify metadata, place that step **before signing**, then sign and re-verify the final output set.

### If a file needs editing after signing

1. Halt upload or cancel the unpublished publication.
2. Fix the artifact source and regenerate the exact version/file set per workflow.
3. Regenerate signatures for all modified files; if unsure which files changed, re-sign and re-verify the entire release set.
4. Regenerate the checksum manifest.
5. Verify again on the new staging directory.
6. Upload only the newly verified file set.

Never copy an old signature onto a new artifact. Old signatures are invalid for new content even if filenames stay unchanged.

## 8. Re-downloading from staging or Maven Central to verify

Local staging verification ensures the prepared upload set is valid. To prove the repository is serving those exact contents, **re-download artifacts and signatures from the exact publication URL** after uploading or after the release has synced.

For example, the Maven Central path for coordinates:

```text
com.example.platform:date-utils:1.2.0
```

maps to the directory:

```text
com/example/platform/date-utils/1.2.0/
```

Exact domain names and URLs depend on the repository endpoint in use. Once artifacts are downloadable, fetch both the JAR and signature:

```sh
curl -fL -o date-utils-1.2.0.jar "https://repo.maven.apache.org/maven2/com/example/platform/date-utils/1.2.0/date-utils-1.2.0.jar"
curl -fL -o date-utils-1.2.0.jar.asc "https://repo.maven.apache.org/maven2/com/example/platform/date-utils/1.2.0/date-utils-1.2.0.jar.asc"
```

Then verify:

```sh
gpg --verify date-utils-1.2.0.jar.asc date-utils-1.2.0.jar
sha256sum date-utils-1.2.0.jar
```

Compare the hash with the staging manifest. Repeat for the POM, sources JAR, Javadoc JAR, and other artifacts in the publication. With a provider's staging repository, use the actual staging URL first; after releasing and syncing to Maven Central, check the Central URL again.

**Note on sync delay:** immediately after upload, artifacts may not yet be available on every endpoint/cache. If a URL does not return the file yet, inspect publication status and wait for sync to complete per repository workflow; do not misinterpret an unsynced 404 as a signature error.

### Checking the downloaded POM

The POM is a published artifact and must be checked like any other file:

```sh
curl -fL -o date-utils-1.2.0.pom "https://repo.maven.apache.org/maven2/com/example/platform/date-utils/1.2.0/date-utils-1.2.0.pom"
curl -fL -o date-utils-1.2.0.pom.asc "https://repo.maven.apache.org/maven2/com/example/platform/date-utils/1.2.0/date-utils-1.2.0.pom.asc"
gpg --verify date-utils-1.2.0.pom.asc date-utils-1.2.0.pom
```

Do not take a POM from your workspace and verify it with a signature downloaded from Central. Always use the **POM downloaded from the same publication URL** as the accompanying signature.

## 9. Common errors

| Symptom | Possible cause | How to fix |
|---|---|---|
`BAD signature` after packaging | JAR/POM was altered after signing | Regenerate signature on the final file and re-verify |
Local staging verify PASSES yet repository download FAILS | Publisher uploaded a different file, metadata was transformed, or signature mismatched | Download both artifact and `.asc` from the same URL, compare hashes with staging, and inspect bundle |
`No public key` | Keyring lacks the public key | Import key from trusted source, cross-check fingerprint, then verify |
`Good signature` yet untrusted identity | Fingerprint not verified out-of-band or key expired/revoked | Check fingerprint announcement source and key status |
POM signed yet JAR is not | Signed only part of the publication | Cross-check inventory and sign all required artifacts |
Sources/Javadoc JAR fails verification | Attached artifact created after signing step or not attached to signing task | Ensure attached before signing; verify each signature file |
Checksum differs after download | Downloaded file bytes differ from staging file or wrong version downloaded | Verify URL, GAV, classifier, and publication source |
Signature filename right yet verification fails | `.asc` file belongs to another artifact or artifact was modified | Check filename pairs, fingerprint, and contents; re-sign the right set |
Bundle upload succeeds yet inner artifacts are wrong | Bundle taken from another directory or transformed after signing | Inspect inventory inside the bundle before uploading |

## 10. Final verification checklist

Before permitting upload, confirm:

- [ ] GAV, classifiers, and final artifact list are locked.
- [ ] POM/metadata are in final state; no post-signing edits remain.
- [ ] Public key is imported and its fingerprint is confirmed via a trusted channel.
- [ ] Signing key is valid, has right capability, and belongs to an authorized person/job.
- [ ] Every artifact requiring signing has its corresponding detached signature file.
- [ ] `gpg --verify signature.asc artifact` has been run on every file pair.
- [ ] SHA-256 is recorded for every artifact in the inventory.
- [ ] Publisher uploads the exact verified directory/bundle.
- [ ] After repository sync, artifacts and signatures are re-downloaded from publication URLs.
- [ ] Downloaded signatures verify successfully and checksums match staging.

## 11. Self-check exercises

**Exercise 1.** You sign `date-utils-1.2.0.jar` successfully. Then the pipeline adds a config file into the JAR by repackaging it. Can you keep the old `date-utils-1.2.0.jar.asc` file?

**Answer:** No. Repackaging alters the JAR's bytes. You must re-sign the new JAR and verify the signature on the exact new copy.

**Exercise 2.** `gpg --verify` reports `Good signature`, yet the fingerprint in project documentation differs from the fingerprint of the key used. Can you upload?

**Answer:** No. The signature only matches the key currently used; determine which key is the trusted release key, check for key substitution or misconfigured signing, and resolve before publishing.

**Exercise 3.** Local staging verification PASSES yet verification of files downloaded from Central FAILS. What should you check first?

**Answer:** Ensure the artifact and `.asc` were downloaded from the exact same GAV/version/classifier and same repository URL; compare downloaded SHA-256 against staging. If hashes differ, the publisher may have uploaded another file or a post-signing transformation occurred.

**Exercise 4.** Only `date-utils-1.2.0.jar.asc` exists, without `date-utils-1.2.0.pom.asc`. Is the publication compliant?

**Answer:** You cannot conclude it is compliant. Cross-check release policy and publication inventory; if the POM belongs to the set of artifacts requiring signing, the final POM must be signed and verified.

## 12. Release principle

Treat the verified staging directory as the **single source of truth** for the upload step. Finish building, generating the POM, and creating attached artifacts first; sign each file with an authenticated key; verify on those exact files; record checksums; upload as-is; then re-download from the repository for final verification. This workflow proves that the signature is bound to the actual contents consumers receive, rather than merely proving another build once signed cleanly.
