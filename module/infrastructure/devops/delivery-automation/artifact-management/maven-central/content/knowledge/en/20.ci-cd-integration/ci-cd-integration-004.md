# Supply tokens and signing keys via CI secret mechanisms

A pipeline publishing to Maven Central requires at least two independent types of secrets: a **Central Portal user token** to authenticate publishing permissions and an **OpenPGP private key with passphrase** to sign artifacts. They serve two different purposes, have different lifecycles, and must be supplied to the release job in a controlled manner.

Do not place tokens, private keys, or passphrases in the POM, build scripts, committed configuration files, or command-line arguments. Store them in your CI platform's secret manager or an external secret vault, grant them only to the protected release job, and clean up the signing environment after the job finishes.

## 1. Distinguishing publish tokens and signing keys

| Data | Purpose | Is it secret? | Where used |
| --- | --- | --- | --- |
| Central Portal token username | Authenticates publisher with Central | Yes | Maven settings or Publisher API |
| Central Portal token password | Remaining part of the user token | Yes | Maven settings or Publisher API |
| OpenPGP private key | Generates detached .asc signatures for artifacts | Yes | Maven GPG Plugin or Gradle Signing Plugin |
| Private key passphrase | Unlocks the private key for signing | Yes | Maven GPG Plugin or Gradle Signing Plugin |
| Key ID/fingerprint | Selects and identifies the signing key | No; it is public information | Key verification and signer configuration |
| Public key | Allows consumers to verify signatures | No; must be distributed publicly | Keyserver, project docs, or release page |

The Portal token does not sign artifacts. The private key does not grant permission to upload to Central. A pipeline succeeds in publishing only when both authentication and signing steps complete.

You must also distinguish two ways of authenticating to Portal:

- **Maven Central Publishing Plugin** reads the user token's username and password from two username/password fields in Maven settings.
- **Portal Publisher API** accepts a Bearer header containing the Base64 string of username:password.

Do not store a Base64 string and use it as the password in Maven settings. With the Maven plugin, supply the two separate token components properly.

## 2. Creating and managing a Central Portal user token

Log in to Central Publisher Portal, open the User Tokens page, and select **Generate User Token**. Give the token a recognizable name (e.g., `ci-release-production`) and an expiration period aligned with operational policy. After generating, immediately save the username/password into your CI secret manager.

Portal displays credentials only upon creation; after closing the dialog, you cannot reopen it to retrieve the old value. If a token is lost, generate a replacement token and update the pipeline. [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/).

Lifecycle rules:

- Create tokens dedicated to the release workflow; do not use the Portal account login password.
- Name tokens by repository/project/environment for easy identification during audits.
- Choose an expiration date and appropriate rotation schedule; check expiration before each long release cycle.
- Grant the token only to the publish job; regular build/test jobs do not need the token.
- When a token expires, is exposed, or the owner's permissions change, create a new token, update secrets, and verify with a controlled test publish.
- Revoke or retire the old token after the transition is complete.

If the pipeline calls the API directly, Base64 is merely a way to pack the credential pair into the header. It does not encrypt the secret and does not make the token safer if logged.

## 3. Preparing the OpenPGP key for CI

Generate the signing key and publish the public key according to your project's key management process. The private key needs a strong passphrase; keep the master key in separately controlled storage and consider using a signing subkey dedicated to CI. A subkey can be revoked or replaced more independently if a runner or credential is compromised.

Export the private key in ASCII-armored format for storage in the secret manager:

```bash
gpg --armor --export-secret-keys YOUR_SIGNING_KEY_FINGERPRINT
```

The command output is secret data. Transfer it directly into the secret manager via the UI or a secure ingestion path; do not paste it into tickets, chats, logs, template files, or commits. Do not include the private key in pipeline artifacts.

Values to manage:

- `MAVEN_GPG_PRIVATE_KEY`: ASCII-armored private key (or a GitLab File variable pointing to the key file).
- `MAVEN_GPG_PASSPHRASE`: key passphrase.
- `MAVEN_GPG_KEY_FINGERPRINT`: expected fingerprint; this is public information used to verify the loaded key.
- `CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD`: Portal credential pair.

After loading the key onto the runner, verify the fingerprint and key ID before signing. Consumers will verify signatures using the public key; therefore, the public fingerprint should be published through an independent, trusted channel.

## 4. Storing secrets in the CI platform

Prefer a secret manager or external secrets integration if your organization already has one. If using the CI's built-in secret store, store sensitive credentials only in protected Secrets/Variables areas; never declare actual values in workflow files.

### GitHub Actions

Secrets can be stored at the repository, organization, or environment level. For publishing credentials, create a dedicated environment, e.g., `maven-central`, and place the token and signing key in Environment secrets. An environment can restrict allowed deployment branches/tags and require reviewer approval before the job runs; environment secrets are supplied only after protection rules pass.

Path to create a repository-level secret: **Settings → Secrets and variables → Actions → New repository secret**. For an environment: **Settings → Environments → maven-central → Environment secrets**. [GitHub — Using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets) and [GitHub — Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments).

Notes:

- Secrets are not provided to workflows running from forked repositories on standard pull request events (except `GITHUB_TOKEN` with restricted permissions).
- Do not run untrusted pull request code in a job that has access to the Portal token or private key.
- Do not use a pull request build/test job to simultaneously publish releases.
- Restrict release triggers to protected tags; use environment approvals to keep a final review step before the job receives secrets.

GitHub Actions supports OIDC for workflows to obtain short-lived credentials from certain cloud providers or secret managers. That mechanism can reduce storing long-lived credentials in GitHub, but Central Publisher Portal still requires a user token per Sonatype's published authentication method. OIDC can help fetch the token from a secret vault; it does not replace the token accepted by Portal.

### GitLab CI/CD

Open **Settings → CI/CD → Variables** and create variables for each credential. For multi-line private keys, prefer a **File** variable so the runner receives a path to a temporary file rather than placing the entire key content on the command line. Set variables to apply only on protected branches/tags and restrict the environment scope where appropriate.

Enable **Masked and hidden** if the value format meets GitLab's requirements; for multi-line keys, use a File variable and protect access rather than assuming masking handles every format. GitLab warns that masking only reduces accidental log exposure; malicious pipeline code can still read and exfiltrate secrets. Prefer external secrets when possible. [GitLab — CI/CD variables](https://docs.gitlab.com/ci/variables/) and [GitLab — Pipeline security](https://docs.gitlab.com/ci/pipeline_security/).

Do not put secrets in the variables section of `.gitlab-ci.yml`. Pipeline files should only contain variable names, job conditions, and references; actual values reside in Settings/secret manager.

## 5. Supplying the Portal token to Maven via settings.xml

Maven Central Publishing Plugin uses `publishingServerId` to find the matching server ID in Maven settings. You can configure Maven to read credentials from environment variables instead of writing secret values directly:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USERNAME}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
```

Maven supports `${env.VARIABLE}` interpolation in `settings.xml`. This file should be created in the runner's home directory or a temporary directory, not committed to the repository. [Apache Maven — Settings Reference](https://maven.apache.org/settings.html).

In the POM, `central-publishing-maven-plugin` must use the same server ID:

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

`settings.xml` and the POM only contain variable names/server IDs; the actual tokens are injected into the environment by CI when the job runs. Sonatype's plugin requires the Portal user token in settings and automatically uses the corresponding credentials when uploading the bundle. [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/).

## 6. Signing artifacts with Maven GPG Plugin

Maven GPG Plugin signs the main artifact, POM, and attached artifacts. In CI, you can use the GnuPG signer with the private key imported into a temporary runner keyring. Example configuration:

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
    <passphraseEnvName>MAVEN_GPG_PASSPHRASE</passphraseEnvName>
    <gpgArguments>
      <arg>--pinentry-mode</arg>
      <arg>loopback</arg>
    </gpgArguments>
  </configuration>
</plugin>
```

Since Maven GPG Plugin 3.2.0, `passphraseEnvName` allows reading the passphrase from an environment variable in batch/non-interactive environments. Its default value is also `MAVEN_GPG_PASSPHRASE`. `bestPractices=true` enables checks to prevent insecure secret handling. Do not pass the passphrase via `-Dgpg.passphrase=...` because the argument can appear in shell history or process lists; configuring the passphrase in Maven settings is also marked deprecated by the plugin. [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html).

### Loading the key into a temporary GnuPG home

If CI does not use a dedicated action to import the key, you can create an isolated GPG home for the job. Bash example on a Linux runner:

```bash
set -eu
set +x

export GNUPGHOME="$(mktemp -d)"
chmod 700 "$GNUPGHOME"

# Secret contains the ASCII-armored private key.
printf '%s' "$MAVEN_GPG_PRIVATE_KEY" | gpg --batch --import

# Display only fingerprint/key ID for verification, do not export private key.
gpg --batch --with-colons --fingerprint
```

Compare the loaded fingerprint with the published fingerprint or expected value managed by the project. Set up cleanup via `trap` to delete the temporary GPG home when the job finishes:

```bash
cleanup() {
  gpgconf --homedir "$GNUPGHOME" --kill gpg-agent >/dev/null 2>&1 || true
  rm -rf "$GNUPGHOME"
}
trap cleanup EXIT
```

In an actual pipeline, place `trap` immediately after creating `GNUPGHOME`, before importing the key. Do not cache the GPG home directory, do not upload it as an artifact, and do not share keyrings across long-lived runners.

## 7. GitHub Actions example for Maven publishing

The following example uses the `maven-central` environment, runs only on release tags, and lets `setup-java` create Maven settings along with a temporary GPG home. Create these Environment secrets: `CENTRAL_TOKEN_USERNAME`, `CENTRAL_TOKEN_PASSWORD`, `MAVEN_GPG_PRIVATE_KEY`, `MAVEN_GPG_PASSPHRASE`.

```yaml
name: Publish to Maven Central

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    environment: maven-central

    steps:
      - uses: actions/checkout@v7

      - name: Set up Java, Maven credentials and signing key
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: "21"
          server-id: central
          server-username-env-var: CENTRAL_TOKEN_USERNAME
          server-password-env-var: CENTRAL_TOKEN_PASSWORD
          gpg-private-key: ${{ secrets.MAVEN_GPG_PRIVATE_KEY }}
          gpg-passphrase-env-var: MAVEN_GPG_PASSPHRASE

      - name: Publish
        run: mvn --batch-mode --no-transfer-progress deploy
        env:
          CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
          MAVEN_GPG_PASSPHRASE: ${{ secrets.MAVEN_GPG_PASSPHRASE }}
```

`setup-java` uses `server-id` to create the corresponding entry in `settings.xml`, loads the private key into a temporary GPG home, and configures the environment variable name containing the passphrase. The action creates a dedicated keyring with restricted permissions and cleans it up when the job ends. With Maven GPG Plugin, use version 3.2.0 or newer to read the passphrase via `passphraseEnvName`. In this example, `setup-java` is a helper tool for configuring Java/Maven/GPG; actual publishing is still performed by `mvn deploy` and the Central Publishing Maven Plugin in the POM.

In production environments, pin GitHub Actions to verified commit SHAs rather than relying only on version tags, and configure required reviewers and tag restrictions allowed to use the `maven-central` environment. [actions/setup-java — Advanced usage](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md).

## 8. Supplying signing keys to Gradle using in-memory PGP keys

The Gradle Signing Plugin supports passing ASCII-armored keys and passphrases via project properties. Environment variables prefixed with `ORG_GRADLE_PROJECT_` can be used so Gradle receives them as project properties:

```kotlin
plugins {
    signing
    id("maven-publish")
}

signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

In the CI job, supply these two variables from the secret manager:

```yaml
env:
  ORG_GRADLE_PROJECT_signingKey: ${{ secrets.MAVEN_GPG_PRIVATE_KEY }}
  ORG_GRADLE_PROJECT_signingPassword: ${{ secrets.MAVEN_GPG_PASSPHRASE }}
```

Gradle Signing Plugin generates signatures for the publication and automatically attaches signature artifacts to the publication. If using a subkey, you can also pass `ORG_GRADLE_PROJECT_signingKeyId` and call the `useInMemoryPgpKeys(signingKeyId, signingKey, signingPassword)` overload. This is a useful way to put only a signing subkey into CI while keeping the master key in separate storage. [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html).

Note: `maven-publish` only describes and publishes a Maven publication to a configured repository. Sending a bundle to Central Publisher Portal requires a compatible uploader/API/plugin chosen by the project. The Portal token must be supplied separately to the uploader; do not assume `maven-publish` by default authenticates and publishes directly to Portal.

## 9. GitLab CI/CD with a File variable for the signing key

In GitLab, create variables under Settings → CI/CD → Variables:

| Variable name | Type | Protection |
| --- | --- | --- |
| `CENTRAL_TOKEN_USERNAME` | Variable | Masked/hidden if format permits; Protected |
| `CENTRAL_TOKEN_PASSWORD` | Variable | Masked/hidden; Protected |
| `MAVEN_GPG_PRIVATE_KEY_FILE` | File | Protected; restrict environment scope |
| `MAVEN_GPG_PASSPHRASE` | Variable | Masked/hidden; Protected |
| `MAVEN_GPG_KEY_FINGERPRINT` | Variable | Public metadata; can be a regular variable |

Example release job on a Linux runner:

```yaml
publish:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_TAG'
  environment:
    name: maven-central
  script:
    - |
      set -eu
      set +x

      export GNUPGHOME="$(mktemp -d)"
      SETTINGS_FILE="$CI_PROJECT_DIR/.maven-settings-ci.xml"

      cleanup() {
        gpgconf --homedir "$GNUPGHOME" --kill gpg-agent >/dev/null 2>&1 || true
        rm -rf "$GNUPGHOME" "$SETTINGS_FILE"
      }
      trap cleanup EXIT

      chmod 700 "$GNUPGHOME"
      gpg --batch --import "$MAVEN_GPG_PRIVATE_KEY_FILE"

      cat > "$SETTINGS_FILE" <<'XML'
      <settings>
        <servers>
          <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
          </server>
        </servers>
      </settings>
      XML

      mvn --batch-mode --no-transfer-progress \
        --settings "$SETTINGS_FILE" deploy
```

A File variable makes `MAVEN_GPG_PRIVATE_KEY_FILE` contain the path to a temporary file created by GitLab rather than the key content itself. GPG imports that file into the job's dedicated `GNUPGHOME`. `settings.xml` only contains environment references; Maven reads the token at runtime. Ensure the passphrase variable `MAVEN_GPG_PASSPHRASE` is supplied to the job and Maven GPG Plugin has `passphraseEnvName` configured accordingly.

`rules` in the example only illustrates triggering on tags. In real projects, combine protected tags, release creation permissions, protected environments, and appropriate approvals. Do not grant these variables to pipelines from forks or untrusted merge requests.

## 10. Rotating tokens and signing keys

Tokens and signing keys have separate rotation schedules:

| Event | Portal Token | OpenPGP Key |
| --- | --- | --- |
| Approaching expiration | Create new token, update both username/password variables | Check expiration date and plan subkey/key replacement |
| Exposed | Revoke/replace token, inspect publish history | Revoke compromised subkey/key, create replacement key, and update public key |
| Owner leaves team | Transfer process to authorized person/account, replace token | Transfer key management per policy; never share personal passphrases |
| Lost secret | Create new token; Portal does not redisplay old tokens | Restore from controlled backup vault or generate new key/subkey |
| Runner compromised | Replace token if job may have exposed credentials | Revoke key/subkey if private key may have been taken |

When changing signing keys, publish the new fingerprint and public key through project channels. Retain records of when the transition occurred and which key signed which versions so consumers can verify older releases. Do not immediately remove the old public key from documentation if previously signed releases still need verification.

## 11. Protection boundaries in the pipeline

A good secret store cannot save a pipeline if code running inside the job can read secrets and send them externally. The following principles must be applied together:

- Only the publish job receives the token and private key; compile/test jobs do not need them.
- Run the publish job only from protected tags/branches and approved environments.
- Review workflow changes (e.g., `.github/workflows/*` and `.gitlab-ci.yml`) as rigorously as source code changes that hold release privileges.
- Never run code from forks/untrusted pull requests in a job that has secrets.
- Never enable `set -x`, `mvn -X`, `printenv`, `env`, or debug commands that can print environment values.
- Never pass passphrases/tokens via command-line arguments when environment variables or STDIN can be used.
- Never write secrets into POMs, Gradle build files, committed `gradle.properties`, Docker build arguments, caches, or uploaded artifacts.
- Use ephemeral runners or clean GPG home, settings, and temporary files after the job; never cache keyrings.
- Pin plugin and action versions; review action/plugin changes before upgrading.
- Limit secret lifetimes and access permissions; record who can create tokens, rotate keys, and approve releases.

Masking only reduces the chance of secrets appearing accidentally in logs. If a malicious script can read environment variables, it can still send values to an external server. Therefore, reviewing workflows and restricting which code runs alongside secrets are more important than simply turning on masking.

## 12. Common errors and troubleshooting

| Symptom | Cause | Mitigation |
| --- | --- | --- |
| Maven returns 401/403 on upload | Wrong/expired token, Portal password used by mistake, or username/password swapped | Generate new token, verify both variables and server ID `central` |
| Maven cannot find credentials | `publishingServerId` does not match server ID in settings | Synchronize IDs and inspect CI-generated settings file |
| Maven log says using user token but publish rejected | Token lacks namespace permission or credential expired | Check namespace permissions and token status on Portal |
| `gpg: no secret key` | Key not imported, GPG home differs from where imported, or wrong key ID selected | Check `GNUPGHOME`, fingerprint, and keyring within the same job |
| `gpg: signing failed: Inappropriate ioctl for device` | Runner has no interactive TTY/pinentry | Use passphrase environment with plugin 3.2.0+, configure pinentry loopback properly |
| `Bad passphrase` | Wrong passphrase secret or environment variable not passed to job | Verify `passphraseEnvName` variable name and secret scope |
| .asc signatures do not appear | GPG execution did not run or Gradle publication not bound to Signing Plugin | Check `verify` phase, `sign...Publication` task, and artifact list |
| Pull request job does not see secrets | Platform withholds secrets from fork workflows or protected-only variables | Move publishing to a protected tag/release workflow |
| Secret appears in logs | Shell tracing, debug enabled, or script printing environment | Disable tracing/debug; rotate credentials if exposed |
| Subsequent self-hosted job can use previous job's key | GPG home or temporary files were not cleaned up | Create a per-job GPG home and clean up even on failure |
| GitLab fails to accept multi-line private key | Stored as regular variable or violates masking format constraints | Use a File variable and protected scope |
| `settings.xml` gets overwritten | Java setup action creates default settings file in home directory | Use a custom `settings-path` or merge settings per action configuration |

## 13. Checklist before enabling the release job

- [ ] Central Portal user token created with clear name and expiration date.
- [ ] Token username and password stored as two separate secrets.
- [ ] Private key stored in secret manager or File variable; passphrase stored separately.
- [ ] Fingerprint/key ID matched against the project's public key.
- [ ] Maven settings reference only environment variables; contain no real credentials.
- [ ] Maven GPG Plugin uses version 3.2.0+ and `bestPractices=true`.
- [ ] Gradle uses in-memory PGP keys if the project signs with Gradle.
- [ ] Release job runs only on protected tags and approved environments.
- [ ] Pull request workflows do not receive the Portal token/private key.
- [ ] Runner cleans up GPG home and temporary files.
- [ ] Keyrings, settings containing credentials, or private keys are never cached or uploaded.
- [ ] Verification steps exist for `.asc` signatures and deployment status after publish.
- [ ] Rotation procedure exists for expiring or suspected-compromised tokens/keys.

## 14. Scenario exercises with answers

**Scenario A.** A team stores the Portal token in the POM so the Maven plugin can use it directly. What is wrong with this approach?

**Answer:** The POM lives in source control and is shared with anyone building the project. Credentials can be committed, appear in logs, or leak via repository copies. Store tokens in the CI secret store and have Maven settings reference environment variables.

**Scenario B.** A Maven Central pipeline uploads successfully but lacks `.asc` signatures. Can the Portal token generate signatures in place of the private key?

**Answer:** No. The token only authenticates publishing permissions. You must configure Maven GPG Plugin, load the private key and passphrase separately, and check signature files before uploading.

**Scenario C.** A team uses GitHub Actions and wants pull request jobs from forks to run tests. Should Environment secrets be granted to that test job?

**Answer:** No. Test jobs from forks can execute untrusted code. Separate test jobs from publish jobs; only release jobs from protected tags/environments should receive tokens and signing keys.

**Scenario D.** Maven GPG Plugin reports the passphrase cannot be found even though the secret exists in GitHub. What should be checked first?

**Answer:** Check whether the job maps the secret to the right environment variable, whether `gpg.passphraseEnvName` points to that exact variable name, and whether the Maven GPG Plugin version supports this property (3.2.0 or later).

**Scenario E.** A GitLab job needs to import a multi-line private key. Which variable type should be used?

**Answer:** Use a File variable so the runner provides a path to a temporary file. Mark it Protected, restrict the environment, and clean up the GPG home after signing.

**Scenario F.** A team rotates its Portal token while keeping the same signing key. Do consumers need to change their public key?

**Answer:** No. The Portal token and OpenPGP key are two independent mechanisms. Replacing the token only changes upload credentials; the public key still verifies signatures created by the existing private key.

## 15. Official references

- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): creating tokens, naming/expiration, and saving credentials.
- [Sonatype — Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/): `publishingServerId`, Maven settings, credentials, and Central Publishing Maven Plugin.
- [Sonatype — Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): authenticating with user tokens when calling the Publisher API.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): Maven settings and environment variable interpolation.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): GnuPG, passphrase environment, and best practices.
- [Apache Maven GPG Plugin — Parameters](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): `bestPractices`, `passphraseEnvName`, and signer configuration.
- [GitHub Actions — Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): repository/organization/environment secrets and passing them to jobs.
- [GitHub Actions — Deployment environments](https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments): required reviewers, branch restrictions, and environment secrets.
- [actions/setup-java — Advanced usage](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md): configuring Maven settings and GPG key/passphrase in CI.
- [GitLab — CI/CD variables](https://docs.gitlab.com/ci/variables/): masked, hidden, protected, and File variables.
- [GitLab — Pipeline security](https://docs.gitlab.com/ci/pipeline_security/): limiting risk when pipelines access secrets.
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): in-memory PGP keys, signing publications, and subkeys.

A secure release pipeline grants the Portal token and private signing key only to protected release jobs. The token authorizes uploads; the private key produces signature evidence. Store them separately, supply them at the right stage, verify fingerprints, keep secrets out of source/logs/caches, and always maintain a rotation process when credentials expire or show signs of exposure.
