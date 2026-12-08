# Keeping Signing Keys and Credentials Outside the Repository During Maven Releases

## 1. Why Must Maven Releases Never Put Secrets in Git?

A Maven release may need to **sign artifacts** and **publish artifacts**. These two steps use different secrets:

- **Private signing key**: used to create OpenPGP/GPG signatures for JARs, POMs, and attached artifacts.
- **Passphrase**: used to unlock a protected private key.
- **Repository credentials**: such as upload tokens, username/password, or temporary credentials allowing artifact uploads to a Maven repository.
- **SCM credentials**: may be needed when creating tags/pushing commits in a release workflow; they are not repository credentials.

If a private signing key leaks, an attacker can sign fake artifacts under that key's identity. If a deploy token leaks, they can upload artifacts within that token's permissions. If both leak, the ability to forge a release trusted by users increases dramatically.

**Principle:** Git source holds shareable configuration, while secret material must be supplied by a **secret vault, keyring, HSM, `gpg-agent`, or CI protected secrets** to the right person/job at the right time. Never copy private keys, passphrases, or tokens into `pom.xml` for debugging convenience.

Learning objectives:

1. Properly identify each type of secret in builds/releases.
2. Distinguish `distributionManagement` in the POM from `<servers>` in Maven `settings.xml`.
3. Use Maven GPG Plugin 3.2.8 with `bestPractices=true`, GnuPG keyrings, and safe passphrases.
4. Understand Maven 3 password encryption limits and Maven 4 mechanisms.
5. Build a complete Java 17/JUnit 5 project **without needing any secrets**, enabling signing only in a release profile.
6. Design CI to prevent leaking private keys or passwords/tokens via logs, CLI, Docker layers, and artifact uploads.
7. Verify signatures using public keys/fingerprints from trusted channels and respond to secret exposure.

## 2. Classification: Secrets vs. Publishable Metadata

| Data | Is It Secret? | Appropriate Location |
| --- | --- | --- |
| `groupId`, `artifactId`, `version` | No | `pom.xml` |
| Maven repository `id` | No | `pom.xml` and `settings.xml` |
| Hosted repository URL | Usually no; may be internal | Approved POM/configuration |
| GPG **public key** | No | Release page/keyserver/public channel |
| GPG **fingerprint** | No | Release metadata, verification channel |
| GPG **private key** | **Yes** | Keyring/HSM/secret manager, outside Git |
| Private key passphrase | **Yes** | `gpg-agent`/pinentry or protected CI secret |
| Maven deploy token | **Yes** | Protected Maven settings/CI secret store |
| SCM push token | **Yes** | VCS credential manager or CI scoped token |
| Maven 3 encrypted password | **Still sensitive** | Protected settings + separate master key |
| SHA-256 checksum | No | Release manifest, checked against trusted source |

An `.asc` signature is normally a **public artifact** for consumers to verify integrity/signer identity, not a secret. Do not confuse a **detached signature** file with a **private key** file just because both end in `.asc`.

### 2.1. GPG Private Key vs. GPG Passphrase

The private key contains the cryptographic key used to sign. The passphrase protects unlocking the encrypted private key at rest. Keeping both factors separate helps, yet **a passphrase does not make committing a private key safe**: Git keeps history and many clones; algorithms/passphrases/configs can be weak or exposed elsewhere.

The corresponding public key may be published. Verifiers must check the **exact fingerprint** via a channel they trust. A valid signature against an arbitrary public key fetched from the same untrusted place does not prove the artifact came from the genuine publisher.

## 3. Release Flow and Trust Boundaries

~~~text
Git repository (no secrets)
  |
  |-- pom.xml: GAV, plugin versions, signing profile,
  |            non-sensitive repository ID/URL
  |-- src/main, src/test
  |
  v
Build job (pinned JDK/Maven)
  |
  +-- compile -> test -> package -> verify
  |       artifact JAR, POM, test reports
  |
  +-- Signature step (protected release job)
  |       private key: keyring/HSM/vault
  |       unlock: agent/pinentry or CI secret env
  |       -> gpg:sign -> detached signatures (*.asc)
  |
  +-- Publishing step (restricted upload permission)
          settings.xml: <server id=...>
          token: secret store
          -> Maven deploy / approved publishing plugin
          -> Maven hosted repository
  |
  v
Consumer
  +-- downloads artifact + signature
  +-- verifies bytes against trusted public key/fingerprint
~~~

**Signing and deploy permissions are two separate layers.** HTTPS/tokens protect transport and upload authorization; OpenPGP signatures let consumers verify bytes/key identity. A signed JAR **is not automatically safe from logic bugs, malware, license issues, or vulnerabilities**.

If a CI job can run untrusted code with the private key and deploy token already injected, keeping keys out of Git **does not stop malicious code in the job from stealing secrets**. Therefore protect the job's trust boundary as well.

## 4. Anti-Patterns to Avoid

Do not put secrets in the POM:

~~~xml
<!-- ANTI-PATTERN: never use real values -->
<properties>
    <gpg.passphrase>UNSAFE_REAL_PASSPHRASE</gpg.passphrase>
    <repo.password>UNSAFE_REAL_DEPLOY_TOKEN</repo.password>
</properties>
~~~

Do not pass passphrases on the command line:

~~~bash
# ANTI-PATTERN: never run with a real secret
mvn -Dgpg.passphrase=UNSAFE_SECRET deploy
~~~

Do not commit files like:

~~~text
private-signing-key.asc
secret-key.gpg
secring.gpg
settings.xml containing deploy tokens
sensitive settings-security.xml or settings-security4.xml
.env containing passwords/tokens
.mvn/maven.config containing -Dpassword or -Dtoken
src/main/resources/secrets.properties
Dockerfile with ENV TOKEN=real-value or COPY private-key
~~~

Common leak paths:
- Git history, pull request diffs, forks, Git caches.
- Shell history/process command lines.
- Maven `-X` logs and test reports.
- Debug dumps from custom Maven plugins.
- CI environment dumps, logs, caches, and artifact uploads.
- Docker image layers and build caches.
- Resource filtering accidentally packaging an environment secret into a JAR.
- Runners shared between trusted and untrusted jobs.

**`.gitignore` only prevents untracked files from being added casually.** It does not erase a secret already present in commit history or CI artifacts.

## 5. `pom.xml` Holds the Target Repository, Never Passwords

For Maven Deploy Plugin running through the lifecycle, POM config typically has:

~~~xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <url>https://repo.example.invalid/repository/releases/</url>
    </repository>
    <snapshotRepository>
        <id>internal-snapshots</id>
        <url>https://repo.example.invalid/repository/snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

**This is an illustrative POM snippet**. `repo.example.invalid` is a non-existent endpoint; no real publishing occurs. In real use, replace it with an administrator-approved URL and an authorized repository.

Three concepts:

- `<repositories>`: where Maven downloads project dependencies.
- `<pluginRepositories>`: where Maven downloads build plugins.
- `<distributionManagement>`: where project artifacts are published on `mvn deploy`.

A **Server ID** like `internal-releases` is not a token. It links the repository to an auth entry in Maven settings. Never place `https://username:token@host/...` inside a Git URL, as URLs can be printed in logs, exceptions, or metadata.

## 6. Per-User or CI Maven `settings.xml`

Maven has two standard settings locations:

~~~text
${maven.home}/conf/settings.xml
${user.home}/.m2/settings.xml
~~~

The user settings file does not belong in the source repository. A CI job can generate an **ephemeral** `settings.xml` in a protected location and invoke Maven with `-s`.

Example template with **environment placeholders**, containing no literal secrets:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">

    <servers>
        <server>
            <id>internal-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
        <server>
            <id>internal-snapshots</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

Maven resolves `${env.NAME}` environment references in settings via interpolation; CI must inject actual values into an appropriately authorized build process. Without the env var or sufficient token scope, Maven will not synthesize credentials.

**Note:** the template references the same token for both IDs to illustrate structure; production should separate **tokens for snapshots vs. releases**, scopes, and expiration if the repository supports it.

A valid deployment might invoke:

~~~bash
mvn -B -s /path/to/protected-settings.xml clean deploy
~~~

This command only illustrates syntax. It cannot publish without valid source/POM, a real repository URL, valid credentials, and required approvals.

### 6.1. Protecting File Permissions

On Linux/macOS:

~~~bash
chmod 700 "$HOME/.m2"
chmod 600 "$HOME/.m2/settings.xml"
~~~

On Windows, use filesystem ACLs so only the authorized account can read; **do not treat `chmod` as directly applicable to NTFS**. Self-hosted CI runners must enforce lifecycle, isolation, and post-job secret cleanup policies.

Never upload the entire `.m2` directory as a CI artifact. Maven caches used to speed up dependency downloads must not contain settings files holding tokens or protected secrets.

## 7. Maven 3: "Encrypted Passwords" Are Not a Secret Vault

Maven 3 supports password encryption via `settings-security.xml` and the commands:

~~~bash
mvn --encrypt-master-password
mvn --encrypt-password
~~~

With interactive support, **do not put plaintext passwords on the command line**; let Maven prompt directly. Encrypted values go into protected files in user home per Maven 3 docs.

Illustrative shape representation, **not real values**:

~~~xml
<settingsSecurity>
    <master>{LOCAL_ENCRYPTED_MASTER_VALUE}</master>
</settingsSecurity>
~~~

A separate `settings.xml` can hold the encrypted server password. **Both files remain sensitive.** Maven 3 documentation warns that this protection is only *obfuscation-grade*; it does not stop an attacker who has read access to the values needed for decryption.

Do not:
- Commit an encrypted `settings.xml` thinking "it is now safe."
- Commit both settings and `settings-security.xml` together.
- Leave user home directory permissions open.
- Share one uncontrolled master key across many release environments.

Prefer protected CI secret stores or credential managers supporting rotation/scoping. Local encryption is a risk-reduction layer, not a replacement for other controls.

## 8. Maven 4: New Password Protection Mechanisms

Maven 4 introduces **`mvnenc`** and new dispatchers/master-key sources. Per documentation, the Master mechanism uses stronger cryptography than Maven 3; new security configuration lives in `settings-security4.xml`. Instructional commands include:

~~~bash
mvnenc init
mvnenc diag
mvnenc encrypt
~~~

Maven 4 capabilities include master key sources from protected files, environment variables, `gpg-agent`/pinentry, or secret-manager integrations depending on environment. **Do not copy Maven 3 `settings-security.xml` and procedures verbatim into Maven 4 assuming identical semantics.**

Even with stronger encryption, if a malicious build step or compromised runner can decrypt and contact the repository, tokens can still be stolen. **Security depends on both code execution trust and secret storage**, not just string encoding.

Always check `mvn -version` and the docs for your team's Maven major version.

## 9. GPG Private Key, Public Key, and Passphrase

- **Private key** creates signatures; must reside in a protected keyring, HSM, or secret vault.
- **Public key** verifies signatures; may be distributed to consumers.
- **Fingerprint** identifies a public key and must be verified through a trusted channel.
- **Passphrase** protects private key usage; can be handled by `gpg-agent` and `pinentry`.
- **Revocation/rotation** must be planned before a key is lost or compromised.

Check GnuPG and key metadata on a workstation:

~~~bash
gpg --version
gpg --list-secret-keys --keyid-format LONG
gpg --list-keys --fingerprint
~~~

These commands do not export the private signing key. If no key exists yet, an authorized operator can set one up interactively:

~~~bash
gpg --full-generate-key
~~~

Choose algorithm, expiration, identity, and passphrase per policy. **Never script passphrases into source files**. For real releases, key generation, backup, rotation/revocation, and access require an owner and audit trail.

To distribute the **public key**, you can run:

~~~bash
gpg --armor --export YOUR_VERIFIED_PUBLIC_FINGERPRINT
~~~

Replace the placeholder with a verified fingerprint. **Never change `--export` to `--export-secret-keys` and commit the output to Git.**

## 10. Maven GPG Plugin 3.2.8 and `bestPractices`

Maven GPG Plugin signs the project artifact, POM, and attached artifacts. Main goals include `gpg:sign`; the plugin also has goals for signing pre-existing artifacts. Since 3.2.0, the plugin supports:

~~~xml
<bestPractices>true</bestPractices>
~~~

When enabled, several unsafe secret-passing practices fail the plugin instead of only emitting warnings. Maven GPG Plugin 3.2.8 is the documented stable release in this section.

### 10.1. Two Appropriate Ways to Supply Passphrases

**Developer workstation:** use `gpg-agent` and `pinentry` so the signer unlocks interactively; the passphrase never appears in POM or CLI.

**CI batch:** passphrase from a protected secret manager via an environment variable. The plugin's default supported variable name is:

~~~text
MAVEN_GPG_PASSPHRASE
~~~

Never write real values into YAML or logs. Environment variables are not infinitely safe: any process running inside the same trust boundary may be able to read them. Release jobs must run only reviewed code and never supply secrets to untrusted PR jobs.

The GPG signer has `gpg.keyname` to select a key via `--local-user`. **Do not confuse** the BC signer's fingerprint environment parameter with the default GnuPG signer's key-selection option; check plugin docs for whichever signer you use.

## 11. Java 17 Lab: Regular Build Without Secrets

The demo uses a project with three JUnit 5 tests. GPG Plugin sits inside a **dedicated profile**, so `mvn clean verify` works without signing keys or repository tokens.

### 11.1. Structure

~~~text
release-secret-demo/
├── pom.xml
└── src/
    ├── main/java/com/example/release/ReleaseLabel.java
    └── test/java/com/example/release/ReleaseLabelTest.java
~~~

### 11.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.release</groupId>
    <artifactId>release-secret-demo</artifactId>
    <version>1.0.0</version>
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

    <profiles>
        <profile>
            <id>sign-release</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.apache.maven.plugins</groupId>
                        <artifactId>maven-gpg-plugin</artifactId>
                        <version>3.2.8</version>
                        <configuration>
                            <bestPractices>true</bestPractices>
                        </configuration>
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
        </profile>
    </profiles>
</project>
~~~

This `pom.xml` **has no** `distributionManagement` because the demo does not authorize publishing to a real endpoint. GPG Plugin runs only when the `sign-release` profile is active. All versions are pinned to avoid invisible plugin defaults.

The unsigned build commands can run wherever Maven/JDK/repository artifacts are available:

~~~bash
mvn -version
java -version
mvn -B clean verify
~~~

When enabling the profile:

~~~bash
mvn -Psign-release clean verify
~~~

Maven requires a valid GnuPG signing key. Without a key, if pinentry/agent cannot open, or if CI has not provided the passphrase, **a signing failure is the expected right behavior**; never pass `-Dgpg.skip=true` to fake a passing signed build.

### 11.3. `ReleaseLabel.java`

Create `src/main/java/com/example/release/ReleaseLabel.java`:

~~~java
package com.example.release;

public final class ReleaseLabel {

    private ReleaseLabel() {
    }

    public static String label(String artifactId, int major, int minor) {
        if (artifactId == null || artifactId.isBlank()) {
            throw new IllegalArgumentException(
                    "artifactId must not be blank");
        }

        if (major < 0 || minor < 0) {
            throw new IllegalArgumentException(
                    "version numbers must be non-negative");
        }

        return artifactId + ":" + major + "." + minor;
    }

    public static void main(String[] args) {
        System.out.println(label("release-secret-demo", 1, 0));
    }
}
~~~

### 11.4. `ReleaseLabelTest.java`

Create `src/test/java/com/example/release/ReleaseLabelTest.java`:

~~~java
package com.example.release;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ReleaseLabelTest {

    @Test
    void formatsVersion() {
        assertEquals("release-secret-demo:1.0",
                ReleaseLabel.label("release-secret-demo", 1, 0));
    }

    @Test
    void rejectsBlankArtifactId() {
        assertThrows(IllegalArgumentException.class,
                () -> ReleaseLabel.label("  ", 1, 0));
    }

    @Test
    void rejectsNegativeVersion() {
        assertThrows(IllegalArgumentException.class,
                () -> ReleaseLabel.label("demo", -1, 0));
    }
}
~~~

There are **3 test methods**. No private keys, tokens, or network access appear in the Java source. The practice code demonstrates a key property: **the application can be built and tested independently of signing and publishing**.

### 11.5. Build, Run, and Expected Stdout

~~~bash
mvn -B clean verify
java -cp target/classes com.example.release.ReleaseLabel
jar tf target/release-secret-demo-1.0.0.jar
~~~

**Exact stdout from Java main**:

~~~text
release-secret-demo:1.0
~~~

Maven runs JUnit with 3 tests and creates `target/release-secret-demo-1.0.0.jar` if error-free. `jar tf` lists the compiled class `com/example/release/ReleaseLabel.class`; order and full logs depend on JDK/plugins. Do not run `java -jar` directly since the demo does not add a `Main-Class` manifest entry.

## 12. Signing on a Workstation with `gpg-agent`

With a valid private key stored in a protected keyring, inspect metadata:

~~~bash
gpg --list-secret-keys --keyid-format LONG
~~~

Then you can run Maven interactively:

~~~bash
mvn -Psign-release clean verify
~~~

`gpg-agent`/pinentry can prompt the signer for the passphrase via a secure UI. In batch/non-interactive mode, pinentry does not always display; per GPG Plugin docs, the agent may need to be **primed** from an interactive session or CI must inject the passphrase via a protected environment.

Do not:
- Use `-Dgpg.passphrase=ACTUAL_SECRET`.
- Put `<passphrase>` with a literal secret in the POM.
- Write passphrases into an uncontrolled `settings.xml`.
- Print private keys or passphrases during `-X` debugging.

### 12.1. How Are `.asc` Signatures Generated?

GPG Plugin `gpg:sign` signs the project artifact, POM, and attached artifacts. The plugin's default `ascDirectory` parameter is `${project.build.directory}/gpg`, so you may see:

~~~text
target/release-secret-demo-1.0.0.jar
target/gpg/release-secret-demo-1.0.0.jar.asc
target/gpg/release-secret-demo-1.0.0.pom.asc
~~~

Filenames/paths can vary by plugin config; verify actual files after running. If the project also builds sources/Javadoc JARs before the signing phase, the plugin can sign them as attached artifacts. **GPG Plugin does not generate Javadoc/sources JARs by itself**; configure separate artifact plugins.

### 12.2. Verifying Signatures with a Verified Public Key

With the exact signature file and a trusted public key:

~~~bash
gpg --verify target/gpg/release-secret-demo-1.0.0.jar.asc target/release-secret-demo-1.0.0.jar
~~~

A message like `Good signature` is only a cryptographic check result. You must verify the key's **fingerprint** matches the publisher's identity. If the key was downloaded from the same untrusted source as the JAR, an attacker could replace both the artifact and the public key.

Signing **does not encrypt** the JAR. Any secret packaged inside the JAR remains readable even if the JAR has an `.asc` file.

## 13. Signed Build vs. Authenticated Upload

The two steps must be treated independently:

| Step | Secrets Needed | Outcome |
| --- | --- | --- |
| `mvn -B clean verify` | None | JAR/POM built and tested |
| `mvn -Psign-release clean verify` | Signing private key and unlock method | JAR/POM signatures if signing succeeds |
| `mvn -Psign-release clean deploy` | Signing secrets **and** repository write credentials | Signs then publishes if all steps pass |
| Consumer verification | Trusted public key/fingerprint | Verifies provenance/integrity of bytes |

`mvn -Psign-release clean deploy` is a **template command for an authorized release project**. The demo POM lacks real `distributionManagement`, so do not use that command to publish on its own. An owner-provided repository URL and token are required, along with policies covering tests, signatures, and legal approval.

**Never reuse the same passphrase as a repository token.** If the repo supports it, separate read vs. write and snapshots vs. releases. An upload token does not need organization-wide admin rights.

## 14. CI: Inject Into Protected Environments, Never Into Literal YAML

An illustrative GitHub Actions template that **only signs, without publishing**:

~~~yaml
name: Signed release candidate

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  sign:
    runs-on: ubuntu-latest
    environment: protected-release

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Prepare isolated GnuPG home
        run: install -d -m 700 "$RUNNER_TEMP/gnupg"

      - name: Import private key from vault-backed secret
        env:
          GNUPGHOME: ${{ runner.temp }}/gnupg
          RELEASE_GPG_KEY_B64: ${{ secrets.RELEASE_GPG_KEY_B64 }}
        run: |
          printf '%s' "$RELEASE_GPG_KEY_B64" |
            base64 --decode |
            gpg --batch --import

      - name: Compile, test and sign
        env:
          GNUPGHOME: ${{ runner.temp }}/gnupg
          MAVEN_GPG_PASSPHRASE: ${{ secrets.RELEASE_GPG_PASSPHRASE }}
        run: mvn -B -Psign-release clean verify
~~~

**This is not yet a complete production workflow.** It assumes:
- `RELEASE_GPG_KEY_B64` is private key material stored in a protected secret store, never written literally in the repository. Base64 **is not encryption**.
- `RELEASE_GPG_PASSPHRASE` is a separate protected secret.
- `protected-release` enforces approvals and restricts who can trigger it.
- The runner has GnuPG/Maven/JDK, plugins, and repository artifacts.
- Code/commits are reviewed; untrusted PR code never runs with the release key.
- Ephemeral runners are destroyed. Self-hosted runners require strict cleanup/segregation.

Never run `set -x`, `env`, `printenv`, or print secret values for debugging. Log masking is defense-in-depth, not a substitute for access control.

### 14.1. Why Do Environment Secrets Still Carry Risk?

If CI runs a shell script from an external PR after injecting `MAVEN_GPG_PASSPHRASE`, that script can read the variable. Therefore the primary protection is **never supplying secrets to untrusted code paths**.

Separate PR builds (tests, no secrets) from protected release jobs (secrets after approval). Use least-privilege permissions, pinned actions per security policy, isolated users/runners, and auditing.

## 15. Generating Ephemeral Settings for Upload Jobs

In a release job authorized to publish, an ephemeral `settings.xml` can contain references:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>internal-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>
</settings>
~~~

This is a **settings template**, containing no real token. A CI step supplies env vars from a protected vault and invokes:

~~~bash
mvn -B -s /path/to/ephemeral-settings.xml -Psign-release clean deploy
~~~

**The command is not self-sufficient to run:** it requires a POM with approved `distributionManagement`, matching server ID, real repository endpoint, protected key, token, and release approval. Avoid putting tokens in URLs or CLI `-Dpassword`; they can leak via logs/process lists.

Never upload settings, keyrings, `$HOME/.m2`, `$HOME/.gnupg`, or `$RUNNER_TEMP` wholesale as diagnostic artifacts.

## 16. How Do POM and `settings.xml` Relate When Maven Deploys?

POM example:

~~~xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <url>https://repo.example.invalid/repository/releases/</url>
    </repository>
</distributionManagement>
~~~

`settings.xml` needs:

~~~xml
<server>
    <id>internal-releases</id>
    <username>${env.MAVEN_REPO_USER}</username>
    <password>${env.MAVEN_REPO_TOKEN}</password>
</server>
~~~

The `id` must match. The URL specifies the destination; the server entry specifies authentication. Token permissions must match the endpoint, repository type, and action.

**`<repositories>` in the project is not for deploying.** It is for dependency resolution. **`distributionManagement` is not where credentials go**.

### 16.1. Origin Binding in Newer Maven Versions

Newer Maven versions include mechanisms binding credentials to repository origins to reduce the risk of sending tokens to a different host just because a repository ID matches. Features like `repositoryOrigins` and `maven.repository.credentialScope` have version-dependent behavior; do not treat Maven 3.9.x as identical to Maven 3.10.0/Maven 4 in these details.

You must still **verify approved URLs/hosts**, TLS, token scopes, permissions, and code trust boundaries. A plugin reading `settings.xml` directly does not necessarily obey the same credential-binding logic as Maven Resolver.

## 17. Maven Central Does Not Necessarily Use the Traditional Deploy Flow

For internal Nexus/Artifactory/hosted Maven repositories, `mvn deploy` normally uses `distributionManagement` and server credentials.

**Central Publisher Portal** has its own workflow and Maven plugin, such as `central-publishing-maven-plugin`, with metadata, sources, Javadoc, and signature requirements per current Sonatype guidelines. Do not copy an old OSSRH URL from a blog post and assume it is the current Maven Central endpoint.

In every environment, **upload permission** does not replace **signing permission** or security/legal review.

## 18. Do Not Let Secrets Leak Into the JAR via Resource Filtering

A subtle bug: the POM contains no literal token, yet a resource template has:

~~~properties
repo.token=${env.MAVEN_REPO_TOKEN}
~~~

if Maven Resources Plugin enables filtering, the token from the build environment can be interpolated and **packaged right into the JAR**.

To prevent this:
- Never reference secrets in packaged resources.
- Filter only public metadata (project version, build revision).
- Inspect `target/classes`, JAR entries, and generated resources before releasing.
- Use runtime secret injection if the application needs credentials at runtime, never bundling them in source/JAR.
- Run secret scanning across both the source tree and build outputs per policy.

Signing a secret-laden JAR with `gpg:sign` **does not hide the secret**. It merely verifies that exact JAR was signed.

## 19. `.gitignore` Is Preventive, Not Incident Response

Example patterns for a new repository:

~~~gitignore
.env
.env.local
private-signing-key.asc
private-signing-key.gpg
settings.local.xml
release-secrets/
target/
~~~

Do not ignore **all** `.asc` files because detached `.asc` signatures are public artifacts that may need publishing. Inspect file contents/origin to distinguish signatures from exported secret material.

If a secret was already tracked by Git, adding it to ignore **does not remove commit history**. Revoke/rotate the secret first, assess copies in PRs/forks/caches/logs, and only then clean source/history per procedure with authorized personnel.

## 20. Verifying No Secrets Leak from the Build

After completing the unsigned build:

~~~bash
mvn -B clean verify
jar tf target/release-secret-demo-1.0.0.jar
~~~

Check for entries that must not appear:
- `settings.xml` containing tokens.
- Private signing key blocks/material.
- Secret `.env` files.
- Generated configs containing credentials.
- Environment dumps or logs containing tokens.

Do not scan filenames alone, as a secret can sit inside `.properties`/resources under an innocent filename. Use a secret scanner and inspect distribution artifacts. With `mvn -X`, logs can be very verbose; **never post them directly to public issues**. `mvn help:effective-settings` must also be used cautiously because output may contain sensitive server details.

### 20.1. Safer Way to Check While Debugging

~~~bash
mvn -version
gpg --version
gpg --list-secret-keys --keyid-format LONG
mvn -B clean verify
~~~

These commands separate toolchain, key metadata availability, and unsigned build failures. If signing fails, check GnuPG agent/pinentry and CI secret presence via mechanisms **that do not print values**. Never "fix a 401" by echoing the token.

## 21. Signatures Do Not Replace Pipeline Integrity

A secure release requires:
- Building from a reviewed Git revision.
- Pinned Maven/JDK/plugin versions.
- Mandatory tests/quality/security checks passing.
- Accurate source/Javadoc/POM/artifact metadata.
- Controlled signing key and trusted public fingerprint.
- Signature created **after** artifact bytes are finalized.
- Publishing **the exact bytes** that were signed.
- Least-privilege repository upload token.
- Immutable releases and audit logs.
- Consumers verifying signatures/checksums from authorized sources.

If the signing job and publishing job are separate, securely transfer **the exact signed artifacts**. Never rebuild and publish a fresh JAR without comparing bytes: build timestamps/resource generation can make the new JAR differ despite the same source commit.

## 22. Protecting Signing Keys Throughout Their Lifecycle

A signing key has a lifecycle:

1. Generate using organization-approved parameters.
2. Record fingerprint/public key via a trusted channel.
3. Store private key in a protected keyring/HSM/secret vault.
4. Grant usage rights to authorized signers/jobs.
5. Use `gpg-agent`/CI secrets to unlock just in time.
6. Audit signing operations and artifacts.
7. Monitor expiration and rotate per policy.
8. Revoke if the key is lost/compromised.
9. Notify consumers to update fingerprint/key trust when needed.

On self-hosted CI, GnuPG keyring/agent caches can outlive a single job. Isolate OS users, `GNUPGHOME`, directory permissions, and cleanup. A runner shared with untrusted PR jobs **must never simultaneously hold release signing keys**.

## 23. When a Secret Leaks: What Action Comes First?

**Do not** treat `git rm` as the end of the incident.

1. Identify the secret type and scope: deploy token, SCM token, private signing key, or passphrase.
2. Restrict/pause affected release workflows.
3. **Revoke/rotate** potentially exposed tokens, and re-issue least-privilege rights.
4. If a private key may be compromised, trigger **key revocation/rotation** and notify users of the new identity per policy.
5. Inspect repository audit logs, artifact checksums, and unauthorized releases.
6. Search everywhere the secret could exist: Git history, PR forks, CI artifacts/caches/logs, runner disks.
7. After invalidating credentials, remove from source/history per procedure; history rewrites **do not guarantee erasing already-downloaded copies**.
8. Audit build scripts that might have exfiltrated values.
9. Add secret scanning, branch/environment protections, and key management controls.
10. Document the incident timeline and evidence **without literal secrets**.

If only a **public key** appears in the repo, that is not a private key leak by itself; what needs checking is the accuracy/fingerprint of the advertised key.

## 24. Common Errors

| Symptom | Possible Cause | Resolution Without Exposing Secrets |
| --- | --- | --- |
| `gpg: signing failed: No secret key` | Key not imported into the right keyring/`GNUPGHOME` | `gpg --list-secret-keys`; check job provisioning |
| `No pinentry` | Headless agent or no interactive prompt | Prime agent or CI env per policy |
| GPG plugin reports best-practices violation | Using `gpg.passphrase`/deprecated secret passing | Use agent or `MAVEN_GPG_PASSPHRASE` |
| CI signing fails, workstation passes | CI lacks private key/unlock | Check protected secret/job permissions |
| `mvn verify` green yet no `.asc` | Signing profile inactive | Check `-Psign-release`; do not claim signed |
| `.asc` exists yet `BAD signature` | Artifact bytes changed or wrong signature | Compare checksums and re-sign verified artifact |
| `Good signature` yet unknown signer | Public key fingerprint not checked | Verify via trusted release channel |
| HTTP 401 on deploy | Missing/wrong/expired token | Check server ID and secret presence; do not echo |
| HTTP 403 on deploy | Insufficient repo permissions | Request appropriate scope; never grant admin by default |
| HTTP 409 on deploy | Release GAV already exists/immutable | Do not overwrite; bump version per release process |
| Env var works locally but not in CI | CI secret not injected or untrusted job | Protected environment/job configuration |
| Maven 3 encrypted password stolen | Obfuscation-grade misunderstood | Rotate and migrate to stricter secret store |
| Token leaked in Maven logs | Debug/plugin printed parameters | Restrict logs, rotate, fix pipeline |
| Token appeared inside JAR | Bad resource filtering/packaging | Recall release, rotate, and audit |
| CI job runs untrusted PR code with token | Trust boundary broken | Separate PR tests from approved releases |
| Signing key uploaded as artifact | Uploaded entire keyring/temp dir | Revoke/rotate, allowlist uploads |
| Deployed yet consumers cannot verify | Public key/manifest unpublished | Publish identity/verification instructions |

Never use `-Dgpg.skip=true` or `-DskipTests` just to turn a release pipeline green when policy mandates signatures or tests.

## 25. Self-Check Questions

**Question 1.** Can a private signing key be committed if it has a passphrase?

**Answer:** No. Key material remains sensitive and Git history creates persistent clones.

**Question 2.** Are public keys/fingerprints secret?

**Answer:** No. They must be published through trusted channels so consumers can verify the signer.

**Question 3.** Is `distributionManagement` where deploy tokens belong?

**Answer:** No. It describes the destination repository; auth belongs in settings/secret managers.

**Question 4.** What must `<server><id>` in Maven settings match?

**Answer:** The repository ID Maven uses for authenticated uploads/downloads.

**Question 5.** Is Maven 3 password encryption equivalent to a secret vault?

**Answer:** No. Maven documentation notes it is obfuscation-grade.

**Question 6.** What dedicated tool does Maven 4 have for encrypted settings?

**Answer:** `mvnenc`, with new master key source/dispatcher mechanisms.

**Question 7.** Which default environment variable does GPG Plugin 3.2.8 read for batch passphrases?

**Answer:** `MAVEN_GPG_PASSPHRASE`.

**Question 8.** Does `gpg:sign` encrypt the JAR's contents?

**Answer:** No. Signing creates a digital signature; the JAR remains readable.

**Question 9.** Should signing keys/tokens be provided to PRs from forks to test Maven builds?

**Answer:** No. Run unsigned builds/tests with least privilege; only approved release jobs use secrets.

**Question 10.** Does the demo's `mvn -B clean verify` require a private key?

**Answer:** No. The signing profile is inactive by default.

**Question 11.** What happens if `mvn -Psign-release clean verify` lacks a key?

**Answer:** Signing fails; the release must not be reported as successfully signed.

**Question 12.** Is GPG reporting `Good signature` enough to trust an artifact?

**Answer:** Not yet. You must verify the fingerprint/key identity from a trusted channel.

**Question 13.** Does `.gitignore` erase tokens already committed to history?

**Answer:** No. Revoking/rotating and incident response remain mandatory.

**Question 14.** Do CI environment variables completely protect secrets?

**Answer:** No. Untrusted code in the job can read env vars; the job's trust boundary is what matters.

**Question 15.** Should you print `MAVEN_GPG_PASSPHRASE` to debug the agent?

**Answer:** No. Use non-sensitive diagnostics on keyrings and tools.

**Question 16.** Does a leaked repo token prove the private signing key also leaked?

**Answer:** Not automatically; both secrets must be investigated separately.

**Question 17.** If a JAR is modified after signing, should the signature remain valid?

**Answer:** No, because the bytes no longer match.

**Question 18.** Does Maven Central Portal necessarily use traditional `mvn deploy`?

**Answer:** No. Follow the current publisher portal/plugin workflow.

**Question 19.** Does a GPG signature prevent secrets from being packaged into a JAR?

**Answer:** No. It signs the artifact even if the artifact contains data that should never be published.

**Question 20.** Why should release tokens have minimal expiry/scope?

**Answer:** Limits blast radius if leaked and makes revocation/auditing easier.

## 26. Checklist Before Signing and Releasing for Real

1. `pom.xml` has no private keys, passphrases, or deploy tokens.
2. `.mvn/maven.config`, `.mvn/jvm.config`, and CI YAML contain no literal secrets.
3. Secret scanner runs on Git and release artifacts per policy.
4. User `settings.xml` has minimal read permissions and lives outside the repo.
5. Encrypted Maven 3 passwords are not treated as strong secret storage.
6. For Maven 4, `mvnenc`/dispatchers are used properly per version.
7. Repo URL/ID verified by admins and cannot be redirected by an untrusted POM.
8. Deployment credentials exist only in protected CI settings/env.
9. Write tokens are scoped specifically to required hosted repos.
10. PR build read tokens have no release permissions.
11. Signing private key lives in a keyring/HSM/secret vault.
12. Passphrase comes from agent/pinentry or protected CI env.
13. GPG Plugin version pinned with `bestPractices=true`.
14. Signing profile activated only in approved release jobs.
15. Fail if private key/passphrase or required signatures are missing.
16. Public key/fingerprint published through a trusted channel.
17. Detached signatures verified against exact bytes slated for publication.
18. JAR/POM verified not to carry secrets via filtering/packaging.
19. Never upload keyrings, settings, temp directories, or env dumps.
20. Never run untrusted PR code in jobs holding release secrets.
21. Protected release approvals and branch/tag restrictions are enforced.
22. Ephemeral CI runners or strict self-hosted cleanup.
23. Unit/integration/quality/security checks pass before release.
24. Signatures, POM, and required sources/Javadoc published completely.
25. Never overwrite an immutable GAV with new bytes.
26. Repo TLS/ACL/audit logs enabled.
27. Record Git commit, versions, checksums, SBOM/provenance.
28. Key/token rotation and incident response playbooks in place.
29. Clean consumer test verifies artifact/signatures.
30. If publishing to Maven Central, follow the current Central Portal workflow.

## References

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html)
- [Apache Maven — Password Encryption (Maven 3)](https://maven.apache.org/guides/mini/guide-encryption.html)
- [Apache Maven — Password Encryption (Maven 4)](https://maven.apache.org/guides/mini/guide-encryption-4.html)
- [Apache Maven — Deploy Plugin Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)
- [Apache Maven GPG Plugin — Overview](https://maven.apache.org/plugins/maven-gpg-plugin/)
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html)
- [Apache Maven GPG Plugin — gpg:sign (3.2.8)](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html)
- [Apache Maven GPG Plugin — FAQ](https://maven.apache.org/plugins/maven-gpg-plugin/faq.html)
- [Apache Maven — SCM Authentication](https://maven.apache.org/scm/authentication.html)
- [Sonatype — Central Portal publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/)
- [GnuPG — Official Manual](https://www.gnupg.org/documentation/manuals/gnupg/)
- [JUnit 5 — User Guide](https://docs.junit.org/5.11.4/user-guide/)
