# Provisioning Credentials from CI Environment Instead of Storing Them in Git (Maven Settings)

## 1. Goal and Security Principles

A Maven project often downloads dependencies from public or internal repositories, or **deploys artifacts** to a Maven repository manager (Nexus, Artifactory, GitHub Packages, etc.). Some repositories require a username/password, access token, or other credentials.

The problem: if real passwords/tokens are stored in `pom.xml`, a committed `settings.xml`, workflow YAML files, shell scripts, or READMEs in Git, anyone with read access to the repository (and sometimes Git history, forks, build logs, or artifacts) can extract the secrets. Deleting a line in a new commit **does not guarantee** the secret vanished from history.

**Recommended design:** Git stores only **repository addresses, server IDs, build configuration, and variable names**. Actual secrets reside in a CI secret store/secret manager, are granted only to authorized jobs, are passed into Maven's environment at runtime, and never enter Git, logs, or build artifacts.

After this lesson, you will be able to:

- Separate **public repository/ID metadata** in `pom.xml` from **credentials** in `settings.xml`.
- Use `${env.MAVEN_REPO_USER}` and `${env.MAVEN_REPO_PASSWORD}` so Maven reads environment variables.
- Inject secrets from GitHub Actions or GitLab CI into protected jobs without hardcoding them in committed YAML.
- Generate a temporary settings file with **placeholders** and restricted permissions, run Maven with `-s`, and clean up the file.
- Diagnose 401/403 errors, `server.id` mismatches, empty CI variables, or wrong repository URLs without printing credentials.
- Distinguish this pattern from short-lived tokens/OIDC and least-privilege permissions in CI.

## 2. POM and Settings Have Different Responsibilities

### 2.1. POM Describes the Artifact and Target Repository

`pom.xml` is part of the source repository. During deployment, Maven Deploy Plugin uses `<distributionManagement>` to determine **where to push artifacts**. For example:

```xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>internal-snapshots</id>
        <url>https://repo.example.invalid/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

This is a **POM snippet**; to use it, place it inside `<project>` of a valid POM. `repo.example.invalid` is intentionally non-functional; in real projects, replace it with the HTTPS URL of your organization's authorized repository.

- `repository`: publish target for release artifacts, such as `1.0.0`.
- `snapshotRepository`: target for `-SNAPSHOT` versions, such as `1.1.0-SNAPSHOT`.
- `id`: **logical** identifier Maven uses to look up matching credentials.
- `url`: endpoint Maven connects to; **never embed username/password** inside the URL.

Crucially, **`id` in `distributionManagement` must exactly match `id` of the `<server>` entry in the settings file Maven uses**. They do not need to match the hostname and should not depend on how you name CI variables.

### 2.2. Settings Holds Environment-Specific Config and Auth

Maven reads settings from standard locations like `${user.home}/.m2/settings.xml` (user settings) and Maven's global configuration file. You can pass an explicit settings file with `-s`:

```bash
mvn -s /path/to/settings.xml -B -ntp deploy
```

`-s` selects an **alternative user settings file** for that invocation; Maven may still merge global settings per your Maven version's rules. This helps in CI because temporary config can live outside the Git checkout.

Minimal settings using credentials from the environment:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>internal-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
        </server>
        <server>
            <id>internal-snapshots</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

`${env.MAVEN_REPO_USER}` and `${env.MAVEN_REPO_PASSWORD}` are **placeholders**, containing no real secrets. When Maven reads the file, settings interpolation resolves them from **environment variables of the Maven process**. Variable names on Linux are case-sensitive.

Some repositories accept a **token** instead of a password: per that system's rules, `username` may be a service account name or required literal, and `password` holds the token. Do not assume every repository allows an empty `username` or uses the same authentication scheme.

**Distinction:** `settings.xml` holds plaintext **after** interpolation and in Maven's runtime memory. Keeping real secrets out of Git is only one layer of defense; you must still manage runner permissions, logs, and credential lifecycles.

## 3. Why Must `<server><id>` Match?

Suppose the POM contains:

```xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <url>https://repo.example.invalid/repository/maven-releases/</url>
    </repository>
</distributionManagement>
```

While settings contains:

```xml
<server>
    <id>nexus-release</id>
    <username>${env.MAVEN_REPO_USER}</username>
    <password>${env.MAVEN_REPO_PASSWORD}</password>
</server>
```

Maven **does not guess** that `nexus-release` aliases `internal-releases` merely because the URL points to the same server. The request may omit appropriate credentials and fail with HTTP 401/403.

The fix is updating `id` to match **the exact name**, while keeping secrets in CI:

```xml
<server>
    <id>internal-releases</id>
    <username>${env.MAVEN_REPO_USER}</username>
    <password>${env.MAVEN_REPO_PASSWORD}</password>
</server>
```

When **downloading dependencies** from a private Maven repository, `<repositories><repository><id>...` or the active mirror also needs a matching `<server>`. With a **mirror** in `settings.xml`, it is normally the ID of the mirror actually used that needs credentials, not always the original repository ID.

Identify **which scenario uses the credentials** before editing: dependency download (`repositories`/mirror), plugin download (`pluginRepositories`/mirror), or deploy (`distributionManagement`). Each scenario can map to a distinct server ID.

## 4. Providing Secrets to CI Jobs Instead of Committing Values

Data flow model:

```text
CI secret store / secret manager
        |
        | granted only to authorized jobs
        v
MAVEN_REPO_USER  +  MAVEN_REPO_PASSWORD (environment)
        |
        | read by Maven at runtime
        v
settings.xml containing only ${env.MAVEN_REPO_USER} / ${env.MAVEN_REPO_PASSWORD}
        |
        | server id matches POM
        v
Maven Resolver / Deploy Plugin
        |
        v
Private artifact repository over HTTPS
```

Each layer has a clear responsibility:

1. **Git repository:** versions code, POM, workflows, variable names, and secret-free templates.
2. **CI secret store:** stores tokens/passwords and controls who can configure/read them and which jobs receive them.
3. **Runner:** receives secrets when an authorized job runs; passes them only to the required process/step.
4. **Maven settings:** maps server IDs to credentials via environment variables.
5. **Repository manager:** validates credential permissions and accepts or rejects requests.

Never design "security" solely around CI log masking: masking has blind spots, especially when values are transformed, truncated, encoded, or echoed by plugins.

## 5. Complete Hands-On Example: Java 17 and an Authenticated Repository

This example illustrates a project `release-demo`. The **local build** runs with JDK 17+ and Maven; the **deploy** step succeeds only once you configure a real URL, a sufficiently privileged token/service account, and CI secrets.

Structure:

```text
release-demo/
├── pom.xml
├── src/main/java/demo/App.java
└── .github/workflows/publish.yml
```

### 5.1. `pom.xml` — Contains Repository ID Without Secrets

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>release-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <distributionManagement>
        <repository>
            <id>internal-releases</id>
            <url>https://repo.example.invalid/repository/maven-releases/</url>
        </repository>
    </distributionManagement>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.3</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`repo.example.invalid` must be replaced before deploying. No auth is required to run the local build of this small Java project; Maven may still need network access to download plugins.

### 5.2. `src/main/java/demo/App.java`

```java
package demo;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Build ready for CI");
    }
}
```

From the directory containing `pom.xml`, run locally:

```bash
mvn clean verify
java -cp target/release-demo-1.0.0.jar demo.App
```

The **exact stdout line from `App.main`** is:

```text
Build ready for CI
```

Note that this JAR has no `Main-Class` configured in its manifest. Therefore run it with `java -cp ... demo.App`, not assuming `java -jar`.

**`mvn clean verify` does not deploy automatically**; pushing artifacts to the repository normally occurs during the `deploy` phase via `mvn deploy`. Only authorized release jobs need credentials for that step.

### 5.3. GitHub Actions — Supplying Secrets at the Publish Step

In GitHub Actions, create two organization-managed secrets (illustrative names): `MAVEN_REPO_USER` and `MAVEN_REPO_PASSWORD`. Place them in **repository secrets** or **environment secrets** guarded by approval/branch rules. Never write real values in the workflow file.

File `.github/workflows/publish.yml`:

```yaml
name: Publish Maven artifact

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    environment: release

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Build and deploy
        shell: bash
        env:
          MAVEN_REPO_USER: ${{ secrets.MAVEN_REPO_USER }}
          MAVEN_REPO_PASSWORD: ${{ secrets.MAVEN_REPO_PASSWORD }}
        run: |
          set -euo pipefail
          : "${MAVEN_REPO_USER:?Missing MAVEN_REPO_USER secret}"
          : "${MAVEN_REPO_PASSWORD:?Missing MAVEN_REPO_PASSWORD secret}"

          umask 077
          settings_file="$(mktemp)"
          trap 'rm -f "$settings_file"' EXIT

          cat > "$settings_file" <<'XML'
          <settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
                    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                    xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
            <servers>
              <server>
                <id>internal-releases</id>
                <username>${env.MAVEN_REPO_USER}</username>
                <password>${env.MAVEN_REPO_PASSWORD}</password>
              </server>
            </servers>
          </settings>
          XML

          mvn -B -ntp -s "$settings_file" clean deploy
```

What happens?

1. The workflow runs only when triggered manually by an authorized user via `workflow_dispatch`. Add approval flows and branch/tag rules before using in production.
2. `environment: release` enforces environment protections if you configured them (such as required reviewers); adding this line **does not create approval rules automatically**.
3. `permissions: contents: read` restricts the job's `GITHUB_TOKEN` to reading repository contents; artifact-publishing credentials are **two separate secrets**.
4. `env: ... secrets....` injects secrets only into the build/deploy step, not every step in the workflow.
5. `umask 077` and `mktemp` create a temporary file in the runner environment; the file is passed via `-s` and removed in `trap` even if the Maven command fails.
6. Heredoc `<<'XML'` **is quoted**, so the shell **does not** expand `${env.MAVEN_REPO_PASSWORD}` into the file when writing it. Maven resolves the environment variable when reading settings.
7. `mvn -B -ntp -s "$settings_file" clean deploy` runs non-interactively, reduces transfer progress logs, selects the temporary settings file, and runs the lifecycle through `deploy`.
8. No `echo`, `cat`, or `set -x` command prints tokens/passwords. Neither the settings file, env vars, nor secret-bearing logs are attached to build artifacts.

**What must be updated before running for real:** the `repo.example.invalid` URL in the POM, service account permissions, CI secrets, and release environment policies. This is an example workflow about **credential provisioning**, not a production template ready for every repository.

#### Why Should the Temporary File Contain Placeholders Instead of Passwords?

If you wrote:

```bash
# Do not do this:
echo "<password>$MAVEN_REPO_PASSWORD</password>" > settings.xml
```

then the secret becomes **literal file content**. Even outside Git, it risks being logged, uploaded as an artifact, backed up, or read by another process with access. Keeping `${env.MAVEN_REPO_PASSWORD}` placeholders in the file avoids writing plaintext tokens to the settings file. **Secrets still exist in the process environment** while the job runs, so runner permissions and trust must still be restricted.

`rm -f` only unlinks the filename normally and **does not guarantee unrecoverable physical erasure**. Prefer isolated ephemeral hosted runners, and avoid reusing workspaces containing credentials or caching files with sensitive data.

## 6. Alternative: Letting `actions/setup-java` Generate Maven Settings

GitHub Actions `actions/setup-java` can automatically generate a Maven `settings.xml` configured with a server ID and **environment variable names**, avoiding a manual heredoc. This fits repositories with simple auth needs where you want less shell script.

Example **workflow snippet** (these steps go under `jobs.<job>.steps` of a valid workflow):

```yaml
- uses: actions/setup-java@v4
  with:
    distribution: temurin
    java-version: '17'
    server-id: internal-releases
    server-username: MAVEN_REPO_USER
    server-password: MAVEN_REPO_PASSWORD

- name: Deploy artifact
  env:
    MAVEN_REPO_USER: ${{ secrets.MAVEN_REPO_USER }}
    MAVEN_REPO_PASSWORD: ${{ secrets.MAVEN_REPO_PASSWORD }}
  run: mvn -B -ntp clean deploy
```

Here `server-username`/`server-password` are **variable names**, not literal values. `setup-java` generates Maven configuration referencing those variables. Depending on the action version, default settings placement and overwrite behavior may affect pre-existing runner settings; check the documentation for the action version you use.

**Choose one approach explicitly:** generate temporary settings yourself and pass `-s` when you need exact control over multiple servers/mirrors, or use `setup-java` when its built-in capability meets your needs. Avoid having both overwrite each other's settings unintentionally.

## 7. GitLab CI Example: Using Masked/Protected Variables

GitLab CI lets you configure **CI/CD variables** at the project/group level with variable protection controls. Example approach on a Linux runner with Maven 3.9 + JDK 17:

```yaml
stages:
  - build
  - publish

build:
  stage: build
  image: maven:3.9-eclipse-temurin-17
  script:
    - mvn -B -ntp clean verify

publish:
  stage: publish
  image: maven:3.9-eclipse-temurin-17
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - |
      set -eu
      : "${MAVEN_REPO_USER:?missing variable}"
      : "${MAVEN_REPO_PASSWORD:?missing variable}"
      umask 077
      settings_file="$(mktemp)"
      trap 'rm -f "$settings_file"' EXIT
      cat > "$settings_file" <<'XML'
      <settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
        <servers>
          <server>
            <id>internal-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_PASSWORD}</password>
          </server>
        </servers>
      </settings>
      XML
      mvn -B -ntp -s "$settings_file" clean deploy
```

The workflow above is only an illustration; **protected/masked variables**, runner permissions, protected tags, and approval policies must be configured in the GitLab project itself. `rules: if: '$CI_COMMIT_TAG'` only filters the job by tag events and **does not replace tag protection or variable access controls**. Verify the container image includes a compatible shell and Maven before using it directly.

### When Using Jenkins or Other CI Systems

The principle stays the same: Jenkins Credentials Binding or your CI secret manager supplies credentials via environment variables or files scoped strictly to authorized steps, while Maven uses a placeholder `settings.xml` or CI-generated temporary file. Never store real values in a Jenkinsfile, POM, or committed shell script. Separate release service accounts from personal accounts and rotate tokens on schedule.

## 8. Safe Testing: Verifying Configuration Without Exposing Secrets

You can split verification into three levels:

### Level A — Verify the POM Without Secrets

```bash
mvn -B -ntp clean verify
```

Local builds and unit tests do not require deploy rights. If it fails on private dependencies, configure **read-only credentials** for the download repository; never grant deploy rights just to compile and test.

### Level B — Confirm IDs and Variable Presence

Inspect the POM and settings template: `distributionManagement.repository.id` must match `servers.server.id`. Verify CI configured the secrets as *present* without printing values:

```bash
: "${MAVEN_REPO_USER:?Missing MAVEN_REPO_USER}"
: "${MAVEN_REPO_PASSWORD:?Missing MAVEN_REPO_PASSWORD}"
```

This Bash check only verifies the variables are non-empty and set; it prints no values. **Never** run `printenv`, `env`, `echo "$MAVEN_REPO_PASSWORD"`, or `set -x` inside steps handling secrets.

### Level C — Verify a Real Request in an Authorized Job

Running `mvn -s "$settings_file" validate` validates POM syntax and confirms Maven reads the settings file, **but does not verify repository access rights**. To confirm a token can actually deploy, publish to an authorized repository or designated test endpoint in a controlled environment.

When errors happen, distinguish:

| Signal | Common likelihood | Safe resolution |
| --- | --- | --- |
| HTTP 401 Unauthorized | Missing/wrong/expired credentials, server ID mismatch | Check ID, variable presence, and token expiration without printing values |
| HTTP 403 Forbidden | Authenticated but lacks permissions or blocked by policy | Check publish scope, repo/namespace, branch/tag permissions |
| HTTP 404 Not Found | Wrong target URL or repo, or service hides endpoint | Check URL, repository type, and policy; do not swap tokens blindly |
| TLS/certificate error | Wrong truststore/certificate chain/proxy | Fix CA/trust setup instead of disabling TLS verification |
| Artifact already exists / immutable release | Attempted to re-deploy the same release version | Bump version per policy or use snapshot repo properly |
| Empty environment variable | Secret not passed to job, typo in name, fork/Dependabot, or environment policy | Check secret scope and job permissions |
| Dependency fails to resolve before deploy | Private dependency/plugin repo needs separate read access | Configure repository/mirror ID and read-only credentials |

Error messages sometimes vary by repository manager; do not treat every 403 as a wrong password. Avoid passing `-X` or printing `help:effective-settings` in secret-bearing jobs without assessing leak risks: output/debug logs can reveal config details and paths, and masking is never foolproof.

## 9. What NOT to Do

**Do not hardcode tokens in the POM:**

```xml
<!-- Configuration example you MUST NOT use -->
<properties>
    <repo.password>my-real-secret-value</repo.password>
</properties>
```

Whether a plugin reads this property or not, the secret is now in Git. Never add it just to make a demo build pass.

**Do not embed credentials in URLs:**

```text
https://username:password@repo.example.invalid/repository/maven-releases/
```

URLs can be logged, stored in shell history, proxies, or telemetry. Use credential-free URLs and map `server.id` in settings.

**Do not pass secrets via CLI arguments if avoidable:** for example, `-Drepo.password=<secret>` can leak via process listings, audit logs, or debug scripts. Prefer CI secret → environment → Maven settings placeholder on a permission-restricted runner.

**Do not commit `settings.xml` containing plaintext or "encrypted" tokens alongside decryption data:** Maven password encryption mechanisms have specific purposes and limits. An encrypted blob is not safe to publish if the key can be obtained. In CI, use dedicated secret stores and short-lived tokens when possible.

**Do not upload temporary settings files as artifacts**, and never cache `~/.m2/settings.xml`. Maven dependency caching usually only needs the local repository `~/.m2/repository`; check each CI platform's caching docs.

**Do not print secrets to "debug"**: even hashed, base64-encoded, or truncated values can aid credential compromise. CI secret masking does not reliably catch every variant.

**Do not publish from untrusted pull requests using jobs with deploy tokens.** Control triggers, runner permissions, environment approvals, and the source code the job executes.

**Do not leave secrets without expiration or scope limits.** Prefer narrowly scoped publish-only tokens, rotation/revocation, and release event auditing.

## 10. Extension: Short-Lived Tokens and OIDC

When your repository manager or publishing platform supports **federated identity/OIDC** or a service that exchanges workload identity for a token, you can avoid storing long-lived secrets:

1. CI authenticates the job's workload (repository, branch/tag, environment) with the identity provider.
2. A trusted service issues a **short-lived, least-privilege token** for the registry/repository.
3. The runner places that token in an environment variable strictly for the deploy step.
4. Maven continues using `settings.xml` with `${env.MAVEN_REPO_PASSWORD}` placeholders or plugin/repository-supported auth.

**Do not assume Maven Deploy Plugin automatically supports every OIDC provider.** Exchanging an OIDC identity for repository credentials depends on the provider, registry, CI platform, and release mechanism. If your environment only supports service account tokens today, you can still operate safely using a secret store, least privilege, and rotation.

## 11. If Credentials Were Committed: Treat It as an Incident

If a token/password was accidentally committed to Git, **never just delete the line and consider it safe**. The token may already exist in past commits, forks, pull requests, caches, artifacts, or logs.

Basic response steps:

1. **Revoke/rotate the token immediately**, issuing a replacement with least privilege; check logs/audit trails for unauthorized access if available.
2. Move the new credential into the CI secret store; update POM/settings/workflows so no plaintext lives in the repo.
3. Assess exposure scope: commit history, clones/forks, CI logs, build artifacts, and related backups.
4. If history rewriting is needed, follow organizational procedures and coordinate with repo owners and teammates since rewriting history affects everyone; **rotation remains mandatory**.
5. Add secret scanning, pre-commit checks, code reviews, and policies preventing future credential commits.

The benefit of an env-based model is not merely "hiding passwords from the POM": it enables **revocation, rotation, and permission separation** without editing source code in Git.

## 12. Production Rollout Checklist

- [ ] `pom.xml` contains only HTTPS repo URLs and `distributionManagement` IDs, never passwords/tokens.
- [ ] `settings.xml` uses `${env.MAVEN_REPO_USER}` / `${env.MAVEN_REPO_PASSWORD}` (or controlled secret injection).
- [ ] `<server><id>` matches the exact ID of the repository/mirror actually used.
- [ ] Secrets are configured in the CI secret manager, never stored in committed workflows or exposed to untrusted PRs.
- [ ] Tokens/service accounts have **least privilege**, separating dependency read access from deploy access where possible.
- [ ] Temporary settings files stay outside the Git checkout with restricted permissions and are cleaned up after the job.
- [ ] Secrets are never printed, shell tracing is off around secret handling, and settings are never cached or uploaded.
- [ ] Publish jobs have proper triggers, tag/branch protections, or environment approvals.
- [ ] `mvn clean verify` succeeds without deploy credentials when dependencies are public.
- [ ] Deployment runs with the right `mvn -s <settings-file> ... deploy` or CI-generated settings.
- [ ] 401/403/404 errors are triaged systematically without logging plaintext secrets.
- [ ] Rotation, revocation, and audit plans exist in case a token is exposed.

**Remember:** POM answers **"which repository gets the artifact?"**; `settings.xml` answers **"which credentials apply to that server ID?"**; the CI secret manager decides **"which job receives real values and for how long?"**. When these three concerns are separated, source code can be inspected, shared, and reused without carrying login secrets.

## Official References

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Deployment Transports & Server IDs](https://maven.apache.org/guides/mini/guide-deployment-transports.html)
- [Apache Maven Deploy Plugin — Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html)
- [GitHub Docs — Using Secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
- [GitHub Docs — Secrets Security](https://docs.github.com/en/actions/concepts/security/secrets)
- [GitHub Docs — OpenID Connect in GitHub Actions](https://docs.github.com/en/actions/concepts/security/openid-connect)
