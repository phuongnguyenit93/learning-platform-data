# Distinguishing Publishing Tokens from Private Keys Used to Sign Artifacts

## 1. Two Mechanisms Protecting Two Different Steps

When publishing a JVM library to Maven Central through the Central Publisher Portal, the publisher must authenticate with the Portal to be allowed to submit a deployment. At the same time, artifact files must have OpenPGP/PGP signatures so recipients can verify the signature and signing source. These two requirements often appear in the same pipeline, yet they use two different types of secrets:

- **Publishing token (user token):** credential issued by Central Portal to authenticate the account when uploading bundles or calling publishing APIs.
- **PGP/GPG private key (private signing key):** the secret part of an OpenPGP key pair, used to generate digital signatures for the POM, JAR, and published files.

The token answers the question **“who is allowed to submit a publish request to the Portal?”**. The private key answers the question **“who signed the contents of these files?”**. One type cannot replace the other.

This is core knowledge in the Publishing Tokens section of the Maven Central workflow. Learners must clearly understand the purpose, lifecycle, storage location, and usage of each credential to design secure CI/CD, avoiding leaking publishing privileges or breaking signature verifiability.

## 2. Quick Comparison

| Criterion | Central Portal Publishing Token | PGP/GPG Private Key |
| --- | --- | --- |
| Purpose | Authenticates upload/publish requests with Central Publisher Portal | Cryptographically signs artifact contents |
| Issuance | Generated in a Central Portal account on the User Tokens page | Generated from an OpenPGP key pair using GnuPG or compatible tools |
| Components | Portal issues credentials consisting of token username and token password | Key pair consisting of private key and public key; private key may be protected by a passphrase |
| Used by | Maven publishing plugin, Portal Publisher API, or compatible publishing tools | GnuPG and build plugins generating `.asc` signature files |
| Result | Request is authenticated so Portal processes deployment per account permissions | Detached `.asc` signature file corresponding to the signed file |
| Who needs to know | Portal receives credentials; publisher/CI keeps them secret | Publisher keeps private key; consumers receive public key to verify |
| Lifecycle | Has display name and expiration; replacement token can be generated if lost or rotating | Has validity period, fingerprint, renewal or revocation capabilities per key policy |
| If compromised | Others can use credentials to send requests within publisher permission scope | Others can forge signatures bearing that key's identity |
| Cannot do instead | Does not sign artifacts and does not prove files have not been modified | Does not grant Portal login rights and does not upload artifacts |

Beyond the two types above, there are easily confused values:

- **Private key passphrase:** password unlocking the private key when signing is needed; it is not a publishing token.
- **Public key:** the shared part used to verify signatures; not used to create signatures.
- **Namespace Verification Key:** value proving namespace control during registration; not a publishing token or signing key.
- **Central Portal account password:** account login credential; when publishing via Central Portal, you must use a user token per current guidelines, not the login password as a substitute.

## 3. Publishing Token: Authenticating with Central Publisher Portal

### 3.1. Where Are Tokens Created?

With Central Publisher Portal, users must use a **user token** to publish artifacts to the Central Repository. Current process:

1. Sign in at https://central.sonatype.com.
2. Open the User Tokens page at https://central.sonatype.com/usertoken.
3. Select **Generate User Token**.
4. Enter an appropriate display name and expiration.
5. Create the token and immediately save the credentials shown in the result window.

The Portal does not allow viewing credentials again after closing the token creation window. Therefore, save them to your organization's password manager or secret manager right at creation. If lost, generate a replacement token in the Portal UI and update CI/CD configuration; do not try to recover them from build logs or committed files.

A token is tied to the account and that account's publisher permissions. Creating a token does not automatically grant rights to unverified namespaces, add users to an organization, or replace the namespace registration step.

### 3.2. How Does Maven Use the Token?

When using central-publishing-maven-plugin, plugin configuration has publishingServerId pointing to a server id in Maven settings.xml. Example plugin section:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
  </configuration>
</plugin>
```

In settings.xml, server id must match publishingServerId:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

The two values PORTAL_TOKEN_USERNAME and PORTAL_TOKEN_PASSWORD are illustrative placeholders, not real credentials. In CI environments, generate settings.xml from a secret manager or use the runner's secret injection mechanism; never commit files containing tokens to Git.

When configured properly, mvn deploy triggers the plugin to create the bundle and send it to the Portal for validation. Depending on autoPublish and publishing settings, the deployment may require a manual publish action after validation passes. **A valid token and a successful build command do not mean the artifact has been published publicly.**

### 3.3. Portal Publisher API Using Tokens

If writing a custom client calling the Portal Publisher API, Sonatype documentation describes the user token as consisting of token username and token password. The API accepts an Authorization: Bearer ... header, where the part after Bearer is the Base64 value of the string token-username:token-password.

Illustrative example with dummy credentials:

```text
token username: example_username
token password: example_password

Base64("example_username:example_password")
= ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk

Authorization: Bearer ZXhhbXBsZV91c2VybmFtZTpleGFtcGxlX3Bhc3N3b3Jk
```

Do not use the example string to call the real API. Never print tokens or Authorization headers to logs. If implementing your own API client, follow the exact authentication standard published in Portal documentation and enforce masking sensitive data in HTTP logs.

### 3.4. Portal Tokens and Legacy OSSRH Tokens

The Central Publisher Portal and the legacy OSSRH service are two different publishing services. If using the **Portal OSSRH Staging API** for compatibility with a legacy plugin, current documentation requires a **Central Portal User Token**. Legacy OSSRH tokens cannot substitute for this API and may result in 401 responses.

Do not copy credentials from a historical OSSRH configuration to the Portal and assume they are equivalent. Identify the exact endpoint and service in use, then create the right token type per that service's documentation.

## 4. PGP/GPG Private Key: Signing and Proving File Authenticity

### 4.1. Key Pair Consisting of Private Key and Public Key

OpenPGP uses a cryptographically related key pair:

- **Private key:** kept secret; the owner uses it to generate signatures.
- **Public key:** shared; recipients use it to verify corresponding signatures.
- **Passphrase:** protects the private key when stored or when tools need to unlock it for signing.

A digital signature does not encrypt the JAR and does not hide artifact contents. It allows recipients to verify that the signature was created by the private key corresponding to the public key used for verification, while also detecting whether file contents were altered after signing.

Flow diagram:

```mermaid
flowchart LR
    A["POM / JAR / Sources / Javadoc"] --> B["GPG signs with private key"]
    B --> C[".asc detached signature file"]
    D["Distributed public key"] --> E["Consumer verifies .asc"]
    C --> E
    A --> E
    E --> F["Signature valid for public key"]
```

Verification results only prove the signature is valid for the public key currently used. Consumers still need to verify the fingerprint and trustworthiness of the public key to know that key truly belongs to the intended publisher.

### 4.2. Creating and Managing Signing Keys

Publishers can use GnuPG (gpg) to generate a key pair:

```bash
gpg --version
gpg --full-generate-key
gpg --list-keys --keyid-format long
```

When creating a key, specify an identity (UID), email, algorithm, and expiration matching project policy. Use a strong passphrase to protect the private key. After creation, record the full fingerprint, expiration date, responsible person/process, and encrypted backup storage location.

Never push private keys to a public repository. If a pipeline needs automated signing, pass the private key into a controlled signing environment only through a secret manager or appropriate key management, and decrypt it only for the duration the job needs to use it.

### 4.3. Signing a File and Creating a Detached Signature

Example creating an ASCII-armored detached signature:

```bash
gpg --armor --detach-sign report-core-1.4.0.jar
```

The command creates report-core-1.4.0.jar.asc. The .asc file contains the JAR's signature, not an encrypted JAR.

Maven Central requires PGP/GPG signatures for published files. For a release with a POM, main JAR, Sources JAR, and Javadoc JAR, the corresponding file set typically includes:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc

report-core-1.4.0.jar
report-core-1.4.0.jar.asc

report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc

report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

Each file to be released must be signed per current requirements. Signing only the main JAR while omitting the POM or Sources/Javadoc JARs will cause the bundle to fail signature requirements for the remaining files.

### 4.4. Distributing the Public Key and Verifying

Users need to fetch the public key to verify signatures. Sonatype instructs distributing the public key through supported keyservers, for example:

```bash
gpg --keyserver keyserver.ubuntu.com --send-keys YOUR_PUBLIC_KEY_ID
```

Consumers can download the public key:

```bash
gpg --keyserver keyserver.ubuntu.com --recv-keys YOUR_PUBLIC_KEY_ID
```

Then verify the artifact's signature:

```bash
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
```

A valid signature notice is one part of verification. Before trusting a key, compare the **full fingerprint** with information published by the publisher through an independent trusted channel (such as the project website or controlled release documentation). Finding a public key on a keyserver does not automatically prove the key owner is the right organization.

### 4.5. Key Expiration and Rotation

A private key can expire, be lost, or be compromised. The release team must:

- Track expiration dates and check keys before every release.
- Renew or rotate keys on schedule; redistribute the public key and announce the new fingerprint.
- Store encrypted private key backups in a controlled location with a recovery procedure.
- If a private key is suspected of compromise, revoke the key following OpenPGP procedures, stop using that key, and notify consumers.
- Keep records of which key signed each release to support future investigations.

Sonatype has separate documentation regarding expired keys and signing subkeys. Some GPG setups may automatically select a signing subkey; current Central guidelines specify compatibility requirements regarding primary signing keys. Verify key usage and actual signatures with your workflow before publishing; do not delete or revoke subkeys mechanically without assessing the impact on distributed keys and organizational policy.

## 5. How the Two Credentials Work Together in a Publish Run

With Maven and Central Publisher Portal, you can picture the steps:

1. Build source code and run tests.
2. Generate POM, JAR, Sources JAR, Javadoc JAR, and required metadata.
3. Use the private signing key to create .asc for each file needing a signature.
4. Check signatures, fingerprints, checksums, and bundle contents.
5. Use the Portal publishing token to authenticate the request submitting the bundle to Central Publisher Portal.
6. The Portal validates the bundle and returns deployment status; the publisher performs manual or automatic publishing per chosen configuration.
7. After release, consumers download artifacts and the public key to verify signatures.

```mermaid
flowchart TD
    A["Build and test"] --> B["Generate POM / JAR / Sources / Javadoc"]
    B --> C["Sign files with PGP private key"]
    C --> D["Bundle + signatures + checksums"]
    D --> E["Authenticate upload with Portal user token"]
    E --> F["Central Portal validation"]
    F --> G["Publish deployment"]
    G --> H["Consumer downloads artifacts and public key"]
    H --> I["Verify signature"]
```

If the token is wrong, the Portal may reject the authentication request even if the PGP signature is completely valid. If the token is right yet signatures are missing or invalid, the bundle may still be rejected by validation. These are two independent controls.

## 6. Secure CI/CD Configuration

### 6.1. Separating Secrets by Purpose

In your CI/CD secret manager, keep separate entries, for example:

| Secret or Data | Used at Step | Where Stored |
| --- | --- | --- |
| CENTRAL_TOKEN_USERNAME | Authenticating publishing requests | CI secret store |
| CENTRAL_TOKEN_PASSWORD | Authenticating publishing requests | CI secret store |
| PGP_PRIVATE_KEY or key import data | Signing artifacts | Secret store/KMS or dedicated signing environment |
| PGP_PASSPHRASE | Unlocking private key when signing | CI secret store, granted only to signing job |
| PGP_KEY_ID / fingerprint | Selecting and checking key | May be non-secret config, yet must be controlled |

Do not combine the values above into a single shared secret. Tokens can rotate independently of PGP keys; signing keys can also be kept in a separate signing environment to reduce the number of jobs able to access them.

### 6.2. Maven settings.xml

With the Central Portal Maven plugin, settings.xml links server id to token credentials. You can generate this file on the runner from the secret store, restrict read permissions, and delete it after the job. Example structure:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>INJECTED_TOKEN_USERNAME</username>
      <password>INJECTED_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

The strings INJECTED_TOKEN_USERNAME and INJECTED_TOKEN_PASSWORD must be replaced by values injected at runtime by the secret manager; never store real tokens in POMs or committed files.

Maven GPG Plugin or an equivalent signing tool needs access to the GPG keyring/private key and passphrase in the signing job. Exact configuration depends on how the team stores keys, GnuPG agent, plugin, and runner. Inspect the generated .asc files before allowing upload.

### 6.3. Gradle and Portal Integration Status

Gradle has the Signing Plugin to sign publications, yet **signing publications and authenticating Portal uploads are two separate configurations**. Central Publisher Portal documentation currently states there is no official Portal Gradle plugin; there are community plugins such as JReleaser and other options, or the Portal OSSRH Staging API compatibility path for certain existing plugins.

Therefore, if a project uses Gradle:

1. Select a publishing plugin compatible with Central Portal and check its current support status.
2. Read that exact plugin's documentation to see how to pass the Portal user token.
3. Configure the Signing Plugin or a plugin-supported signing tool to use the PGP private key.
4. Inspect the actual publication to ensure `.asc` exists for each mandatory file.
5. Test upload/validation in a safe workflow before an official release.

Do not assume maven-publish or Gradle Signing Plugin grants permission to upload to Central Portal on its own. maven-publish describes the publication, Signing Plugin creates signatures; the Portal integration tool handles upload and authentication.

## 7. Common Incidents

| Symptom | Related Credential or Step | Investigation Direction |
| --- | --- | --- |
| Portal returns 401 Unauthorized | Publishing token | Are token username/password the right Portal type; is token unexpired; do server id/plugin point to the right settings.xml |
| Portal returns 403 Forbidden | Account/namespace permissions or publish state | Verify namespace, publisher permissions, and deployment state; a valid token does not grant namespace permissions |
| Bundle reports missing .asc | Signing | Check whether each POM/JAR/Sources/Javadoc file has a corresponding signature |
| Invalid signature | Private key, file after signing, or public key | Check exact signed file, key ID/fingerprint, and gpg --verify output |
| Consumer cannot find public key | Public key distribution | Check keyserver, key ID, and published fingerprint |
| Signature valid yet uncertain whether it is the right publisher | Public key identity verification | Compare fingerprint via an independent channel, not merely UID name or keyserver search results |
| Token lost after creation | Token management | Create a new token in Portal and update secret store; cannot reopen old modal to retrieve credentials |
| Old OSSRH token returns 401 on Portal | Wrong service/token type | Generate a Central Portal user token and configure for the right Portal API |
| GPG signs locally yet CI fails to sign | Private key/passphrase/keyring | Check key imported in job environment, passphrase, file permissions, and GPG agent |
| Gradle upload fails even though signatures were created | Portal publishing integration | Check Portal/community plugin and how tokens are passed; Signing Plugin does not upload |

## 8. Hands-On Exercises

### Exercise 1 — Classifying Credentials

For each item below, identify which step it is used for and whether it may be made public:

- Portal token username/password.
- PGP private key.
- PGP public key.
- PGP passphrase.
- Public key fingerprint.
- Namespace Verification Key.

Explain what happens if the publishing token leaks and what happens if the private signing key leaks.

### Exercise 2 — Reading Maven Configuration

Given a Maven project with central-publishing-maven-plugin having publishingServerId set to central. Do the following:

1. Identify the corresponding server id in settings.xml.
2. Explain why token username/password are placed in settings instead of the POM.
3. Point out which configuration or build step generates `.asc` signatures.
4. State why mvn deploy may upload the bundle and pass validation without meaning the artifact is publicly published yet.

### Exercise 3 — Verifying Signatures

In a test environment, create a dedicated GPG key pair, sign a sample file, and verify with the public key:

```bash
gpg --list-keys --keyid-format long
gpg --armor --detach-sign sample.jar
gpg --verify sample.jar.asc sample.jar
```

Record the key ID/fingerprint, identify which file `.asc` corresponds to, and describe how consumers can obtain the public key. Never put the private key or passphrase into submissions or repositories.

### Exercise 4 — Designing a Pipeline

Draw the CI/CD flow for a Maven Central release, indicating clearly which job needs the Portal token, which job needs the private signing key, which secrets are granted at which point, and which logs must be masked. Propose how to handle token expiration or suspected private key exposure.

## 9. Self-Assessment Questions

1. What two different things do a publishing token and a private signing key prove?
2. Why is a passphrase not a publishing token?
3. Why can a public key be published while a private key must be protected?
4. Why does Central Portal only let you view token credentials immediately after creation?
5. Why does a bundle need signatures for each required artifact file?
6. Does a Good signature alone prove the public key belongs to the right organization?
7. Why cannot a Portal token and a legacy OSSRH token be treated as the same credential?
8. Does Gradle Signing Plugin automatically grant permission to upload to Central Publisher Portal?

## 10. Official References

- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): creating user tokens, display name, expiration, and saving credentials.
- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): generating key pairs, signing files, distributing public keys, checking expiration, and signing configuration.
- [Sonatype — Publishing By Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): configuring central-publishing-maven-plugin, settings.xml, and upload/validation flow.
- [Sonatype — Publishing By Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/): Gradle integration status and community plugins.
- [Sonatype — Requirements](https://central.sonatype.org/publish/requirements/): required files and signatures in a release bundle.
- [Sonatype — Support and Credential Security](https://central.sonatype.org/pages/support/): credential protection policy; support never asks for publishing tokens or PGP private keys.
- [Sonatype — Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/): using Portal user tokens for the OSSRH Staging API compatibility path.

Publishing workflows and plugins can be updated. Before a real release, cross-check Sonatype documentation and your plugin versions; always keep publishing tokens and private signing keys in two separate secret areas.
