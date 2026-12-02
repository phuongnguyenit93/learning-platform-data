# Creating detached .asc signatures for files requiring signing

## 1. What are detached signatures used for?

When publishing a JVM library, a team does not merely supply a JAR for users to download. Consumers also need a way to verify that the received file matches the exact content signed by the publisher, was not altered after signing, and is bound to a specific public key.

A **detached signature** is a signature stored in a separate file rather than embedded directly into the artifact's contents. With OpenPGP/GPG, ASCII-armored signatures typically carry the `.asc` extension.

Example of a release:

~~~text
slugify-core-1.2.0.pom
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

Each file above has a corresponding signature:

~~~text
slugify-core-1.2.0.pom.asc
slugify-core-1.2.0.jar.asc
slugify-core-1.2.0-sources.jar.asc
slugify-core-1.2.0-javadoc.jar.asc
~~~

Signature filenames are formed by keeping the artifact name intact and appending `.asc`. For example, `slugify-core-1.2.0.jar.asc` is the signature of `slugify-core-1.2.0.jar`.

Sonatype requires files deployed to Maven Central to have corresponding GPG/PGP signatures. `.asc` signatures do not need separate checksums; checksum files also do not need `.asc` signature files. See [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/).

**A signature does not encrypt the artifact.** Users can still read the JAR/POM normally; `.asc` contains only signature data for verifying content and the signing key.

~~~mermaid
flowchart LR
    A["Final artifact<br/>JAR / POM / sources / Javadoc"] --> B["GPG uses private key"]
    K["OpenPGP private key<br/>and passphrase"] --> B
    B --> C["Detached signature<br/>artifact.ext.asc"]
    A --> D["Publish alongside artifact"]
    C --> D
    D --> E["Consumer downloads artifact + .asc"]
    P["Verified public key"] --> F["GPG verify"]
    E --> F
    F --> G["Signature matches"]
~~~

## 2. Distinguishing private key, public key, checksum, and signature

| Component | Purpose | Can it be published? |
| --- | --- | --- |
| Private/secret key | Create signatures | **No**; must be protected |
| Passphrase | Unlock private key when signing | **No**; store in secret store or use agent |
| Public key | Allow others to verify signatures | Yes; can be distributed via keyservers and project channels |
| Fingerprint | Full identifier of a public key | Yes; should be announced via trusted channels |
| Checksum (SHA-256/SHA-512, etc.) | Detect bytes differing from checksum value | Yes; usually distributed next to the artifact |
| Detached signature `.asc` | Verify data matches signature created by corresponding private key | Yes; must accompany the signed artifact |

Checksums and signatures do not carry the same meaning:

- A **checksum** only shows whether data matches a published hash value. If an attacker replaces both the artifact and the checksum on the same channel, the checksum cannot by itself detect source tampering.
- A **digital signature** binds data to a signing key. Users can check the signature using the corresponding public key.
- **Key owner identity** must be verified separately. A valid signature against a public key does not yet prove that public key actually belongs to the publisher users expect.

A trustworthy workflow involves all three steps: download the artifact and signature, obtain the public key from a trusted source, then verify the fingerprint before verifying the signature.

## 3. Files that need signing

According to Sonatype's publishing requirements, deployed content files require individual signatures. For a typical Java library:

| Published file | Corresponding signature file |
| --- | --- |
| `slugify-core-1.2.0.pom` | `slugify-core-1.2.0.pom.asc` |
| `slugify-core-1.2.0.jar` | `slugify-core-1.2.0.jar.asc` |
| `slugify-core-1.2.0-sources.jar` | `slugify-core-1.2.0-sources.jar.asc` |
| `slugify-core-1.2.0-javadoc.jar` | `slugify-core-1.2.0-javadoc.jar.asc` |
| `slugify-core-1.2.0.module` (if published) | `slugify-core-1.2.0.module.asc` |
| Other attached artifacts | Same filename plus `.asc` |

Notes:

- The POM must be signed, not only the main JAR.
- Sources/Javadoc JARs must be signed if included in the bundle.
- Gradle Module Metadata or other attached artifacts must also be signed if deployed.
- `.asc` files do not need to be signed again into `.asc.asc`.
- Checksum files such as `.sha256` or `.sha512` do not need `.asc` signature files per Sonatype's requirements.
- An artifact without a main JAR, such as a BOM with `pom` packaging, still needs a signature for the published POM.

Do not sign a single file and assume the whole release is signed. Cross-check the final bundle's file list against the corresponding signature list.

## 4. Generating and preparing an OpenPGP key

### 4.1. Installing GnuPG

GnuPG (GPG) is a popular OpenPGP implementation. After installing, confirm the program runs:

~~~bash
gpg --version
~~~

This command shows the GnuPG version and the keyring directory in use. In CI environments, know the exact GPG home to avoid the build machine mistakenly using a default keyring or a personal key absent from the runner.

### 4.2. Creating a key pair

Generate an OpenPGP key pair dedicated to release signing:

~~~bash
gpg --full-generate-key
~~~

Follow GPG's interactive prompts to choose the key type/algorithm, suitable key size, expiration, name, and identifying email. Choose a strong passphrase to protect the secret key. Follow algorithms and configurations approved by your organization as well as Sonatype's current guidelines.

The name and email in the User ID will appear when users inspect signature information. Choose an identity consistent with the publishing role, such as the project's contact address or an organizationally recognized publisher.

List secret keys:

~~~bash
gpg --list-secret-keys --keyid-format LONG
~~~

View the key's fingerprint:

~~~bash
gpg --fingerprint YOUR_KEY_FINGERPRINT
~~~

Replace `YOUR_KEY_FINGERPRINT` with the actual fingerprint. A full fingerprint is more suitable for identity comparison than a short key ID. Never expose the private key when sharing the fingerprint.

### 4.3. Protecting and backing up the private key

The private key is the most critical asset in the signing workflow. If leaked, others can forge signatures under that key. Principles:

- Keep the private key in a keyring/secret manager protected with least-privilege access.
- Always set a strong passphrase; never leave an unprotected private key on a shared runner.
- Never commit private keys, exported secret key files, or passphrases to Git.
- Never print keys/passphrases to CI logs or pass them on command lines that may persist in shell history.
- Maintain encrypted backups and a controlled recovery plan.
- Maintain a key revocation procedure if exposure is suspected.
- Grant key usage permission only to protected release pipelines.

The public key can be shared; the private key and passphrase cannot.

### 4.4. Publishing the public key

Users need the public key to check signatures. Sonatype instructs distributing public keys through OpenPGP keyservers. For example:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --send-keys YOUR_KEY_FINGERPRINT
~~~

Keyservers listed by Sonatype include `keyserver.ubuntu.com`, `keys.openpgp.org`, and `pgp.mit.edu`. Keyserver services have their own policies and operational status; pick an endpoint supported by Sonatype at release time.

You can export the ASCII-armored public key to publish on the project page:

~~~bash
gpg --armor --export YOUR_KEY_FINGERPRINT > publisher-public-key.asc
~~~

Export only the public key. Never use `--export-secret-keys` for a public file.

Users can fetch the public key from a keyserver:

~~~bash
gpg --keyserver hkps://keyserver.ubuntu.com --recv-keys YOUR_KEY_FINGERPRINT
~~~

After importing, they still need to verify the fingerprint via an independent trusted channel such as the official release page or organizational documentation.

## 5. Creating detached signatures with GPG

### 5.1. Signing one file

Explicit syntax:

~~~bash
gpg --armor --detach-sign \
  --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0.jar.asc \
  slugify-core-1.2.0.jar
~~~

Meaning:

- `--armor`: outputs an ASCII-armored signature, storable as a `.asc` text file.
- `--detach-sign`: creates a detached signature without embedding it in the artifact.
- `--local-user`: selects a specific signing key; use a verified fingerprint when the machine holds multiple keys.
- `--output`: specifies the signature filename.
- The last argument is the data file to sign.

You can use the shorthand `gpg -ab file` per Sonatype's guide; the full command above makes the signature type and output path explicit.

If the private key has a passphrase, GPG will request unlocking via agent/pinentry or configured batch mode. Do not remove the passphrase just for CI convenience.

### 5.2. Signing a release's files

After building and finalizing all artifact modifications, sign each file to be published:

~~~bash
gpg --armor --detach-sign --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0.pom.asc \
  slugify-core-1.2.0.pom

gpg --armor --detach-sign --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0.jar.asc \
  slugify-core-1.2.0.jar

gpg --armor --detach-sign --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0-sources.jar.asc \
  slugify-core-1.2.0-sources.jar

gpg --armor --detach-sign --local-user YOUR_KEY_FINGERPRINT \
  --output slugify-core-1.2.0-javadoc.jar.asc \
  slugify-core-1.2.0-javadoc.jar
~~~

You can loop over the file list in Bash:

~~~bash
for file in \
  slugify-core-1.2.0.pom \
  slugify-core-1.2.0.jar \
  slugify-core-1.2.0-sources.jar \
  slugify-core-1.2.0-javadoc.jar
do
  gpg --armor --detach-sign \
    --local-user "$SIGNING_FINGERPRINT" \
    --output "$file.asc" "$file" || exit 1
done
~~~

`SIGNING_FINGERPRINT` is an environment variable holding the chosen key's fingerprint. If the release includes Gradle Module Metadata or other attached artifacts, add them to the list. Do not add checksum files or `.asc` files to the list of files to sign.

### 5.3. Sign after contents are finalized

Signatures are computed from file bytes. If you edit the POM, recompress a JAR, swap resources, alter the manifest, or regenerate artifacts after signing, the old signatures are no longer valid.

The order should be:

1. Check out the release tag/commit.
2. Build, test, and package all artifacts.
3. Generate the POM, Gradle metadata, sources/Javadoc, and checksums per configuration.
4. Verify names, version, GAV, and contents.
5. Sign each file requiring signing.
6. Verify all signatures using the public key.
7. Package the bundle and upload the exact signed bytes.

If any change occurs after signing, regenerate signatures for the modified files and verify the bundle again.

## 6. Verifying detached signatures

### 6.1. Checking an artifact/signature pair

After importing the right public key, verify:

~~~bash
gpg --verify slugify-core-1.2.0.jar.asc slugify-core-1.2.0.jar
~~~

For detached signatures, pass **both the signature file and the data file**. This avoids relying on GPG to guess the data filename from the signature's suffix.

If the signature is valid, GPG reports that the signature matches the data and identifies the signing key. If the data was changed by even one byte, verification fails.

Repeat for the POM and other artifacts:

~~~bash
gpg --verify slugify-core-1.2.0.pom.asc slugify-core-1.2.0.pom
gpg --verify slugify-core-1.2.0-sources.jar.asc slugify-core-1.2.0-sources.jar
gpg --verify slugify-core-1.2.0-javadoc.jar.asc slugify-core-1.2.0-javadoc.jar
~~~

### 6.2. “Good signature” does not prove identity by itself

A `Good signature` result means the signature is valid against the public key used for checking. It does not by itself prove that public key belongs to the publisher users expect.

Before trusting a key:

1. Obtain the full fingerprint from release documentation or an independent official channel.
2. Compare that fingerprint against the key imported from the keyserver.
3. Verify that the person/organization publishing the fingerprint is authoritative.
4. Only then use that key to verify `.asc` files.

A keyserver helps distribute public keys, yet does not always prove ownership of the name/email in the User ID. Users must verify the link between the fingerprint and publisher via a trusted channel.

### 6.3. Valid signature and matching checksum are two separate checks

If the repository supplies `.sha256`, you can check the checksum:

~~~bash
sha256sum -c slugify-core-1.2.0.jar.sha256
~~~

Then verify the signature:

~~~bash
gpg --verify slugify-core-1.2.0.jar.asc slugify-core-1.2.0.jar
~~~

Checksums verify bytes against a hash; GPG verifies the signature against a public key. Perform both if release policy requires it.

## 7. Automating signing with Maven

### 7.1. Maven GPG Plugin

The Apache Maven GPG Plugin signs the project artifact, POM, and attached artifacts. The `gpg:sign` goal is bound by default to the `verify` lifecycle phase; it can be configured explicitly in `pom.xml`.

Example using plugin version `3.2.8`:

~~~xml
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
      <configuration>
        <bestPractices>true</bestPractices>
        <passphraseEnvName>MAVEN_GPG_PASSPHRASE</passphraseEnvName>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

`bestPractices` is enabled so the plugin rejects certain insecure secret-handling patterns. Plugin 3.2.x recommends using the GPG agent or an environment variable for the passphrase in batch mode. By default the passphrase variable name is `MAVEN_GPG_PASSPHRASE`; the example declares it explicitly for team visibility.

The key must be available in the GPG home of the user running Maven, or supplied via a signer mechanism supported by the plugin. When multiple keys exist, configure specific key selection per plugin documentation rather than relying on keyring order.

Run the lifecycle:

~~~bash
mvn -B -ntp clean verify
~~~

The command above is useful for testing build and signing before publishing. In a release pipeline configured with the Central Publishing Plugin, a single lifecycle is typically run up to deploy:

~~~bash
mvn -B -ntp clean deploy
~~~

`deploy` executes preceding phases, including `verify` and the lifecycle-bound signing goal; thus artifacts and signatures are created in the same run before sending. Inspect the output directory to see artifact files and corresponding `.asc` files. If the pipeline splits build and publish into two jobs, pass the exact set of signed artifacts as input to the publish job; do not rebuild in a way that alters bytes and upload files that no longer match their signatures.

### 7.2. Managing passphrases and keys in CI

In CI:

- The GPG key is imported into the job's isolated GPG home or supplied via an appropriate signer mechanism.
- The passphrase is stored in a protected secret/variable and injected into the job only when signing.
- Never put the passphrase directly in the POM or pass it via a command line that can appear in history/logs.
- Never store the private key in the repository.
- Only release jobs running from protected tags/branches have permission to read signing secrets.

Maven GPG Plugin 3.2.8 has a `bestPractices` mode and parameters for reading the passphrase from an environment variable. Plugin documentation advises avoiding legacy passphrase parameters because they can leak secrets. If using the Bouncy Castle signer, the plugin supports supplying key material via environment variables in TSK format; read the exact documentation for the pinned plugin version.

## 8. Automating signing with Gradle

### 8.1. Signing Plugin signs publications

Gradle includes the core `signing` plugin supporting OpenPGP signatures. When signing a Maven publication, the plugin creates signing tasks and automatically attaches signature files to the publication so they publish alongside artifacts.

Kotlin DSL example with `maven-publish`:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
    signing
}

java {
    withSourcesJar()
    withJavadocJar()
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            groupId = "com.example.libs"
            artifactId = "slugify-core"
            version = "1.2.0"
        }
    }
}

signing {
    val signingKey = findProperty("signingKey") as String?
    val signingPassword = findProperty("signingPassword") as String?

    useInMemoryPgpKeys(signingKey, signingPassword)
    setRequired {
        gradle.taskGraph.hasTask("publish")
    }
    sign(publishing.publications["mavenJava"])
}
~~~

This example illustrates publication and signing. In a real project, you also need publishing/Central Portal repository config, POM metadata, credentials, and version from release management.

`sign(publishing.publications["mavenJava"])` requires signing every artifact belonging to the publication, including the POM and auxiliary artifacts. Signature files are automatically added to the publication. The task name is typically `signMavenJavaPublication`.

### 8.2. Supplying key/passphrase via CI secrets

Gradle supports in-memory PGP keys. You can store the ASCII-armored private key and passphrase in a secret store and map them to project properties via environment variables:

~~~text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
~~~

The build script reads these two properties with `findProperty` and calls `useInMemoryPgpKeys` as shown above. Never commit keys or passphrases to the project's `gradle.properties`. If local configuration is needed, place it in Gradle user home and restrict access permissions; CI should use protected secret variables.

If you want to use GPG agent instead of an in-memory key, the Gradle Signing Plugin supports `useGpgCmd()`. In that case GnuPG must be installed and GPG agent must unlock the key in the appropriate execution environment.

### 8.3. Checking signing tasks and publication output

Run the signing task:

~~~bash
./gradlew signMavenJavaPublication
~~~

Then inspect the publication/output directory for `.asc` files next to the POM, JAR, sources, and Javadoc. When running `publish`, Gradle automatically uploads generated publication signatures to the repository alongside artifacts.

Do not sign only `configurations.runtimeElements` if the goal is to sign the entire publication. A publication also includes the POM, sources/Javadoc, and metadata; declare `sign(publications["mavenJava"])` to sign the proper release target.

## 9. Differences to note regarding OpenPGP subkeys

OpenPGP allows a primary key to have subkeys dedicated to signing or encryption. Subkeys can be revoked independently, reducing frequent usage of the primary secret key.

Current documentation contains two guides that should be read together:

- Sonatype's GPG page warns that Maven/Nexus may only be able to verify signatures using the primary key and advises using the primary key when signing artifacts for Central.
- Current Gradle Signing Plugin documentation states that the plugin supports OpenPGP subkeys; a subkey ID can be specified when signing a publication.

This is a difference between a build tool's ability to generate signatures and acceptance/verification within the release/consumption chain. **Do not assume that because a subkey was signed successfully by Gradle, every verifier will accept it.**

If an organization uses subkeys:

1. Check current Sonatype guidance and consumer verifier requirements.
2. Verify signatures with the published public key in an independent environment.
3. Test upload and validation with a release candidate before broad release.
4. Record the fingerprint/key ID and signature verification evidence.
5. Do not delete or revoke a subkey just to try fixing an error; that affects the keyring and already-published signatures. If changing signing methods is necessary, plan a key transition and re-verify.

Without a specific requirement for subkeys, choose a compatible key configuration proven with the organization's Central workflow and keep key material consistent throughout a release.

## 10. Integrating signing into CI/CD

A release pipeline should place the signing step **after all files to publish are finished** and before upload.

~~~mermaid
flowchart TD
    A["Check out release tag"] --> B["Build / test"]
    B --> C["Create JAR, POM, sources, Javadoc, metadata"]
    C --> D["Check GAV and file list"]
    D --> E["Generate required checksums"]
    E --> F["Sign each content file with GPG"]
    F --> G["Verify all .asc with public key"]
    G --> H{"All files and signatures present?"}
    H -->|No| I["Stop pipeline / fix bundle"]
    I --> C
    H -->|Yes| J["Upload Central Portal"]
    J --> K["Validate / publish"]
    K --> L["Re-download and verify public release"]
~~~

Conditions to enforce in the pipeline:

- Release jobs run only from protected tags and reviewed commits.
- Signing secrets are injected only into release jobs, never into pull requests from forks.
- All signed files originate from the same tested build output.
- Do not edit or repack artifacts after signing.
- The pipeline verifies the count and matching names of `.asc` files.
- An independent signature verification step runs before upload.
- Record fingerprint, tag, commit, signing logs, and deployment ID in release evidence.
- If signing fails or a signature is missing, the pipeline halts before upload.

Do not treat a passing signing task alone as sufficient. The pipeline must confirm signatures actually exist next to every file and verify against the expected public key.

## 11. Key lifecycle: expiration, revocation, and rotation

### 11.1. Tracking expiration dates

OpenPGP keys can expire. Track them with:

~~~bash
gpg --list-keys --keyid-format LONG
gpg --list-secret-keys --keyid-format LONG
~~~

If the key is still valid and the organization wishes to keep using it, you can extend its expiration with GPG tooling and then redistribute the updated public key. Ensure CI, developer workstations, and users receive the updated public key.

Do not wait until a release job fails to check key expiration. Set reminders ahead of expiration and assign a maintainer responsible for renewal.

### 11.2. Revoking when a private key is exposed

If private key exposure is suspected:

1. Stop pipelines using that key.
2. Use the revocation certificate or appropriate GPG procedure to revoke the key.
3. Announce the revocation details and fingerprint through project channels.
4. Generate a new key, publish the new public key/fingerprint, and verify with users.
5. Update the secret store and Maven/Gradle/CI signing configurations.
6. Release a new version if artifacts need replacement; never modify bytes of an already-published release.
7. Keep records of discovery time, affected key, and which releases were signed with that key.

Signatures created before revocation must be evaluated based on timestamp, key status, and verification policy. Do not blindly conclude all historical signatures are valid or all are invalid without examining context.

## 12. Common errors and troubleshooting

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| `gpg: signing failed: No secret key` | Key not imported or wrong GPG home | Check `GNUPGHOME`, `gpg --list-secret-keys` |
| `No pinentry` or CI hangs while signing | GPG agent expects interaction yet runner has no terminal | Configure agent/batch mode and passphrase secret per plugin |
| JAR created but no `.asc` | Signed only main file or signing task not attached to publication | Sign the whole publication, inspect task output |
| `jar.asc` present but `pom.asc` missing | Manual workflow omitted the POM | Cross-check the list of all deployed files |
| `BAD signature` | Artifact modified after signing or wrong data file | Rebuild/restore exact file and re-sign |
| `Good signature` yet key untrusted | Public key identity not yet verified | Compare fingerprint via an independent channel |
| Signed with wrong key | Machine holds multiple keys and chose another default | Explicitly specify fingerprint/key ID |
| Signature rejected due to subkey | Verifier/release chain does not accept that subkey | Check current Sonatype guidance, try primary key, or verify compatibility |
| Key expired | Not renewed or public key not updated | Check expiry, renew, and redistribute public key |
| Upload fails citing missing signature | A deployed file lacks its corresponding `.asc` | Compare bundle against signature manifest |
| Upload succeeds yet signature fails verification when re-downloaded | File on machine differs from signed file or artifact was transformed | Re-download exact file and verify corresponding signature |
| Secret appears in logs | Passphrase passed on command line or debug output | Rotate secret/key as needed, switch to agent or env secret, and enable best practices |

## 13. Checklist before uploading to Central Portal

### Keys and identity

- [ ] GPG/GnuPG is installed and its version is recorded.
- [ ] Key pair is created with a strong passphrase and appropriate expiration.
- [ ] Full fingerprint has been verified through a trusted channel.
- [ ] Public key is distributed according to current guidelines.
- [ ] Private key is not in Git or logs.
- [ ] Key/subkey is verified compatible with verifiers used for Central.

### Artifacts and signatures

- [ ] List of files to publish is finalized.
- [ ] POM, JAR, sources, Javadoc, and metadata to publish are generated.
- [ ] Each content file has exactly one corresponding `.asc` file.
- [ ] No `.asc.asc` files or signatures of checksums exist.
- [ ] Artifacts are not modified after signing.
- [ ] All signatures verified against the expected public key.
- [ ] Checksums generated and verified separately per Central requirements.

### Maven/Gradle and CI

- [ ] Maven GPG Plugin or Gradle Signing Plugin is pinned to an appropriate version.
- [ ] Maven `bestPractices` is enabled when supported by the plugin.
- [ ] Gradle signs the entire publication, not just a single JAR.
- [ ] Passphrase/private key is supplied via secret manager or GPG agent.
- [ ] Release pipeline halts if any signature is missing or verification fails.
- [ ] Upload uses the exact bytes that were signed and verified.

## 14. Self-assessment questions

1. Why is a `.asc` signature called a detached signature? How does it differ from a checksum?
2. For a release containing POM, JAR, sources, and Javadoc, which signature files must be generated?
3. Why must signing happen after packaging is complete, with no artifact edits afterward?
4. What does `gpg --verify signature.asc artifact.jar` check? Why must the public key fingerprint be verified separately?
5. Where do the Maven GPG Plugin and Gradle Signing Plugin automate signing in the build/publish workflow?
6. Why does Central require signatures on both the POM and attached artifacts?
7. What can happen if an expired key, wrong key, or verifier-incompatible subkey is used?
8. If a private key leaks, how must it be revoked, rotated, and communicated to consumers?

## References

- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): signature requirements for each deployed file and relation to checksums.
- Sonatype — [Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): key pair creation, file signing, public key distribution, key expiry, and subkey notes.
- GnuPG — [Operational GPG Commands](https://www.gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): detached signatures and verify syntax.
- Apache Maven — [Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): signing project artifacts, POMs, and attached artifacts.
- Apache Maven — [gpg:sign parameters](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): signer configuration, best practices, and passphrase environment variable.
- Gradle — [The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): OpenPGP signing, in-memory keys, subkeys, signing publications, and signature distribution.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): why published artifacts cannot be modified.
