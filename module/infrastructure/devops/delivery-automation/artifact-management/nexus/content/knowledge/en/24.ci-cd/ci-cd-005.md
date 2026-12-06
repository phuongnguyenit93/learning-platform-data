# Integrating Maven or Gradle with GitHub Actions

## 1. Objectives and Scope

GitHub Actions can build, test, and publish Java artifacts to Sonatype Nexus Repository. To keep the pipeline secure and reproducible, you must separate pull request testing jobs from release publishing jobs, configure Maven/Gradle to point to the correct Hosted repository, manage credentials via GitHub Secrets/Environments, and verify artifacts after upload.

This lesson belongs to the **CI/CD** chapter, focusing on **integrating Maven or Gradle with GitHub Actions**. Contents include the repository model, Maven `distributionManagement` and `settings.xml`, Gradle `maven-publish`, workflow YAML, protecting release environments, User Tokens, permissions, versioning, checksums, troubleshooting, and operations.

After this lesson, you will be able to choose Nexus Hosted as the publish target and Group as the consume endpoint; configure Maven server IDs to match `distributionManagement`; configure Gradle `maven-publish` with environment credentials; write PR/release workflows; use Environment secrets/protection; protect secrets against fork PRs; manage snapshots/releases and verify checksums; and troubleshoot HTTP/TLS/deployment policy errors.

> **Example scope:** Nexus Repository 3 self-hosted or Cloud with Maven Hosted; GitHub repository using GitHub Actions; Maven or Gradle running on GitHub-hosted runners. Replace URLs, repository names, versions, Java distributions, and entitlements according to your actual environment.

## 2. Pipeline Architecture

~~~mermaid
flowchart TD
    A["Developer opens Pull Request"] --> B["GitHub Actions: checkout + build + test"]
    B --> C{"Checks pass?"}
    C -->|No| D["Fail PR checks"]
    C -->|Yes| E["Merge into protected branch"]
    E --> F["Release tag / approved deployment"]
    F --> G["Protected GitHub Environment"]
    G --> H["Nexus token from Environment secrets"]
    H --> I["Maven/Gradle publish"]
    I --> J["Nexus Maven Hosted"]
    J --> K["Verify version/checksum"]
    K --> L["Consumer resolves via Maven Group"]
~~~

Separate three flows:

| Flow | Trigger | Nexus Credential | Result |
|---|---|---|---|
| PR validation | `pull_request` | No publish token needed | Build/test/package |
| Snapshot/integration | Push to trusted branch | Token writing only to Snapshot Hosted if needed | Snapshots may change per policy |
| Release | Protected tag or workflow dispatch with approval | Narrowly scoped release token | Publish new version to Release Hosted |

No publish credential is needed to run unit tests or local packaging. Only jobs that actually upload artifacts receive a Nexus token.

## 3. Preparing Nexus Repositories

### 3.1. Create Hosted Repositories

| Repository | Purpose | Recommended Deployment Policy |
|---|---|---|
| `maven-snapshots` | Development artifacts, versions ending with `-SNAPSHOT` | Allow redeploy as needed |
| `maven-releases` | Release artifacts with immutable versions | Disable redeploy |

The names above are examples. Maven Hosted requires selecting the appropriate version policy (Snapshot/Release/Mixed if supported by the recipe) and deployment policy matching the release process.

### 3.2. Create a Group for Consumers

~~~text
maven-public
  ├── maven-releases
  ├── maven-snapshots
  └── maven-central-proxy
~~~

Developers/CI builds resolve dependencies through the Group. Always publish to a specific Hosted repository; never deploy to a Group.

### 3.3. Minimum Permissions

| Principal | Required Permissions | Do Not Grant |
|---|---|---|
| PR build | No Nexus write token needed; if private dependencies are required, only read Group | Add/edit/delete |
| Snapshot publisher | Add to Snapshot Hosted; add edit only if required by client/repository and tested | Delete, repository admin |
| Release publisher | Add to Release Hosted | Delete, redeploy override, repository admin |
| Consumer | Read/browse `maven-public` | Publish |

Some Nexus entitlements support User Tokens. Sonatype recommends using tokens instead of plain username/password for client tools like Maven. User Tokens are only available in eligible licensed entitlements; verify edition/license before designing credentials. [Sonatype User Tokens](https://help.sonatype.com/en/user-tokens.html).

### 3.4. Verify URLs and Permissions

Record the Nexus public Base URL, Maven Hosted URL, Maven Group URL, service account token name/passcode, and effective publisher roles/privileges.

~~~text
https://repo.example.com/repository/maven-releases/
https://repo.example.com/repository/maven-snapshots/
https://repo.example.com/repository/maven-public/
~~~

Test with publisher credentials on staging before configuring GitHub Secrets. If a push returns 403, check roles/privileges on Hosted instead of granting `nx-admin`.

## 4. Designing the Maven Project

### 4.1. Choose Versions

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>orders-service</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
~~~

Releases use fixed versions, such as `1.4.0`. Snapshots use formats like `1.5.0-SNAPSHOT` on Snapshot Hosted. Do not publish different content under the same release version when the deployment policy locks redeploys.

### 4.2. Configure distributionManagement

In `pom.xml`:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <name>Nexus Maven Releases</name>
    <url>https://repo.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <name>Nexus Maven Snapshots</name>
    <url>https://repo.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

The two server IDs `nexus-releases` and `nexus-snapshots` must match the IDs in Maven `settings.xml`. URLs must be Hosted endpoints intended for publishing. Dependency resolution can declare the Group in `repositories` or a Maven mirror. Do not point `distributionManagement` to a Group.

### 4.3. Configure Credential-Free settings.xml

In `~/.m2/settings.xml`, declare server IDs and read credentials from the environment:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USERNAME}</username>
      <password>${env.NEXUS_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Maven matches servers by ID; if the ID does not match `distributionManagement`, requests may omit credentials even when username/password are present in the file. When using a User Token, put the token name in `NEXUS_USERNAME` and the passcode in `NEXUS_PASSWORD`. Do not use admin tokens.

### 4.4. Generate Settings in the Workflow

~~~yaml
- name: Configure Maven credentials
  shell: bash
  run: |
    mkdir -p "$HOME/.m2"
    cat > "$HOME/.m2/settings.xml" <<'EOF'
    <settings>
      <servers>
        <server>
          <id>nexus-releases</id>
          <username>${env.NEXUS_USERNAME}</username>
          <password>${env.NEXUS_PASSWORD}</password>
        </server>
      </servers>
    </settings>
    EOF
~~~

Do not echo or `cat` secret contents into logs. Clean up temporary files when the job finishes if runners are reused; GitHub-hosted runners are normally destroyed after a job, whereas self-hosted runners require cleanup.

## 5. Designing the Gradle Project

### 5.1. Declare Plugins and Publishing

Example `build.gradle.kts`:

~~~kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.acme.platform"
version = providers.gradleProperty("releaseVersion")
    .orElse("1.4.0-SNAPSHOT")
    .get()

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
            groupId = "com.acme.platform"
            artifactId = "orders-service"
            version = project.version.toString()
        }
    }

    repositories {
        maven {
            name = "nexusReleases"
            url = uri("https://repo.example.com/repository/maven-releases/")
            credentials {
                username = providers.environmentVariable("NEXUS_USERNAME").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
        maven {
            name = "nexusSnapshots"
            url = uri("https://repo.example.com/repository/maven-snapshots/")
            credentials {
                username = providers.environmentVariable("NEXUS_USERNAME").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
    }
}
~~~

This is a basic example for a Java project. Multi-module projects, Android, custom artifacts, or publications with custom POM metadata need adjustment to fit the actual structure.

### 5.2. Select Repository by Version

~~~kotlin
publishing {
    repositories {
        maven {
            name = "nexus"
            url = uri(
                if (version.toString().endsWith("-SNAPSHOT")) {
                    "https://repo.example.com/repository/maven-snapshots/"
                } else {
                    "https://repo.example.com/repository/maven-releases/"
                }
            )
            credentials {
                username = providers.environmentVariable("NEXUS_USERNAME").orNull
                password = providers.environmentVariable("NEXUS_PASSWORD").orNull
            }
        }
    }
}
~~~

If a build runs a PR from a fork, do not pass credentials and do not invoke the publishing task. Build/test can run independently; the publication task runs only in a protected release job.

### 5.3. Gradle Properties via Environment

Gradle supports providing credentials via properties, environment variables, and other property mechanisms. With `PasswordCredentials`, base property names can be mapped automatically when using the Gradle publishing DSL; see [Gradle Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html).

Do not commit `gradle.properties` containing credentials. Keep non-sensitive configuration in the project, and supply secrets only in the publish job's environment.

## 6. GitHub Actions: Designing a Secure Workflow

### 6.1. Triggers and Default Permissions

Workflows typically need:

- `pull_request`: compile/test; no Nexus publish secret needed.
- `push` to main branch: build/test and optionally publish snapshots if policy allows.
- Release tag: run release publish after the tag is protected.
- `workflow_dispatch`: use for controlled releases if needed.

Set minimal permissions. If writing to the repository is unnecessary, use `contents: read`; do not grant `write-all`.

### 6.2. Secrets and Environments

Create a GitHub Environment such as `nexus-release` or `production-release`, then declare:

| Secret | Value |
|---|---|
| `NEXUS_USERNAME` | Nexus User Token name or service username |
| `NEXUS_PASSWORD` | User Token passcode or service password |

Place secrets at the Environment level rather than Repository-wide when only release jobs need them. Enable required reviewers, deployment branch/tag rules, and appropriate environment protections.

GitHub confirms that secrets (except `GITHUB_TOKEN`) are not passed to `pull_request` workflows from forks. Do not bypass this protection by switching to `pull_request_target` and checking out/running untrusted PR code with secrets; GitHub warns that this pattern can allow attackers to steal secrets or tokens. [GitHub: Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets), [Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).

## 7. Complete Maven Workflow

Example `.github/workflows/maven-ci.yml`:

~~~yaml
name: Maven CI and Release

on:
  pull_request:
  push:
    branches: [ main ]
    tags: [ "v*" ]

permissions:
  contents: read

jobs:
  verify:
    name: Build and test
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Verify
        run: mvn --batch-mode --no-transfer-progress verify

  publish:
    name: Publish release to Nexus
    needs: verify
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: nexus-release
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Configure Nexus credentials
        env:
          NEXUS_USERNAME: ${{ secrets.NEXUS_USERNAME }}
          NEXUS_PASSWORD: ${{ secrets.NEXUS_PASSWORD }}
        shell: bash
        run: |
          mkdir -p "$HOME/.m2"
          cat > "$HOME/.m2/settings.xml" <<'EOF'
          <settings>
            <servers>
              <server>
                <id>nexus-releases</id>
                <username>${env.NEXUS_USERNAME}</username>
                <password>${env.NEXUS_PASSWORD}</password>
              </server>
            </servers>
          </settings>
          EOF

      - name: Publish
        run: mvn --batch-mode --no-transfer-progress deploy
~~~

This workflow assumes the POM already has `distributionManagement` with server ID `nexus-releases`. The `verify` job runs on PRs without Nexus write secrets; the `publish` job runs only when the ref is a `v*` tag and uses a protected Environment.

### 7.1. Tag and Version Rules

~~~text
Git tag:       v1.4.0
Maven version: 1.4.0
Nexus path:    com/acme/platform/orders-service/1.4.0/
~~~

A step can be added to check the POM version before publishing to prevent tag `v1.4.0` from publishing a POM stating `1.3.9`. Release tags should be protected with repository rulesets/tag protection and created only by authorized maintainers.

## 8. Complete Gradle Workflow

Example `.github/workflows/gradle-ci.yml`:

~~~yaml
name: Gradle CI and Release

on:
  pull_request:
  push:
    branches: [ main ]
    tags: [ "v*" ]

permissions:
  contents: read

jobs:
  verify:
    name: Build and test
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Verify
        run: ./gradlew --no-daemon clean check

  publish:
    name: Publish release to Nexus
    needs: verify
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: nexus-release
    permissions:
      contents: read
    env:
      NEXUS_USERNAME: ${{ secrets.NEXUS_USERNAME }}
      NEXUS_PASSWORD: ${{ secrets.NEXUS_PASSWORD }}
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Publish
        run: ./gradlew --no-daemon publish
~~~

The Gradle build script must include the corresponding publication and Release Hosted URL. Because only `publish` attaches the `nexus-release` Environment, secrets do not need to exist in the `verify` job.

**Note on action versions:** examples use major tags for readability. Production setups can pin actions to reviewed full commit SHAs; update periodically per the organization's dependency and action supply-chain policy.

## 9. Separate Snapshot Pipeline

If snapshots need to be published after every merge to `main`, create a separate Hosted repository and a service token with only add permissions on the Snapshot repository. Avoid using the Release token for frequently running jobs.

Example Maven command:

~~~bash
mvn --batch-mode --no-transfer-progress deploy
~~~

The POM version must end with `-SNAPSHOT`, and `distributionManagement.snapshotRepository` must point to `maven-snapshots`.

With Gradle, the version can derive from the branch/build number, but must produce non-colliding versions if multiple builds run concurrently:

~~~text
1.5.0-SNAPSHOT
1.5.0-ci.1842
1.5.0-branch-feature-x.1842
~~~

Choose a convention compatible with Maven repository metadata and consumers. Do not use immutable release versions for snapshot jobs.

## 10. Post-Publish Artifact Verification

A successful publish command only proves the client received a success response. You must verify the repository and artifact:

1. Confirm the build log shows the GAV coordinates and target Hosted repository.
2. Query the Nexus Search API or component UI using a read-only account.
3. Check the POM, JAR, sources/javadoc/signatures if the project publishes those assets.
4. Compute local SHA-256 and compare it against the asset re-downloaded from Nexus.
5. Attempt to resolve that exact version through the Maven Group in a clean job.
6. Record a release manifest containing the Git commit, tag, GAV, repository, timestamp, SHA-256, and workflow run.

Example checksum calculation:

~~~bash
sha256sum target/orders-service-1.4.0.jar
~~~

Consumer verification must use the Group URL. The upload pipeline uses the Hosted URL.

### 10.1. Release Manifest

Store metadata for each release:

| Field | Example |
|---|---|
| Source commit | SHA of the tagged commit |
| Git tag | `v1.4.0` |
| Maven coordinates | `com.acme.platform:orders-service:1.4.0` |
| Nexus repository | `maven-releases` |
| Artifact URL | Component download URL from Nexus |
| SHA-256 | Checksum of the JAR |
| Workflow run | GitHub Actions run ID/URL |
| Published by | Release service account |
| Approval | Environment review/change reference |

The manifest enables release traceability, reproducible deployments, and investigation if a digest changes.

## 11. Protecting GitHub Actions and Nexus Secrets

### 11.1. Do Not Expose Secrets to PR Code

- `pull_request` jobs from forks do not need Nexus publish tokens.
- Do not expose secrets in workflows executing code controlled by external contributors.
- Do not use `pull_request_target` to check out and run untrusted PR code in a job with secrets.
- Use Environment secrets only in publish jobs.
- Require reviewers/protected branches/tags before granting environments.
- Do not print environments, `settings.xml`, or command lines containing tokens to logs.

### 11.2. Nexus Tokens

A User Token has two parts: token name and passcode. For HTTP Basic, the token name is the username and the passcode is the password. Tokens are available only in certain licensed Nexus entitlements; if token features are unavailable, use protected, least-privilege dedicated service account credentials.

Create separate tokens for publishers; set expiry/rotation and revoke if a runner or workflow is compromised. Do not use admin accounts.

### 11.3. GitHub Workflow Token

`GITHUB_TOKEN` serves GitHub API operations, not Nexus authentication. Grant only `contents: read` if the workflow does not need to write to the repository. If creating GitHub releases/comments/packages is required, grant specific permissions on the exact job; do not elevate workflow-wide permissions by default. [GitHub Workflow permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

## 12. Separating Build, Publish, and Release Approval

A workflow can be organized as:

| Job | Task | Credentials |
|---|---|---|
| `verify` | Compile, test, static analysis | No Nexus write secret |
| `package` | Build JAR/POM and checksums | No Nexus write secret |
| `publish-snapshot` | Deploy Snapshot | Snapshot token |
| `publish-release` | Deploy Release from protected tag | Release Environment token |
| `verify-consumer` | Download via Group and compare checksums | Read-only token or endpoint read policy |

Packages can be passed between jobs using GitHub Actions artifacts, but check artifact retention and do not treat GitHub workflow artifacts as a replacement for a Nexus release repository. Nexus manages versioned artifacts and policies for consumers; GitHub Actions artifacts mainly transfer outputs between jobs or store temporary workflow outputs.

## 13. Maven and Gradle Dependency Resolution via Nexus Group

Beyond publishing, builds also need reliable dependency resolution from a Nexus Proxy/Group:

~~~text
https://repo.example.com/repository/maven-public/
~~~

With Maven, a mirror can be configured in `settings.xml`:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://repo.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

With Gradle, declare repositories in settings/build scripts per dependency repository policy. If the Group requires authentication, use a separate read-only credential; do not reuse publisher tokens.

Check repository ordering/content filtering to avoid dependency confusion. Do not leak private package namespaces to public upstreams without explicit policy.

## 14. Release Promotion and No Overwrites

Release Hosted should use `Disable redeploy` when supported by the workflow and format. If publishing partially fails:

1. Check how many components/assets were created.
2. Inspect logs and checksums.
3. Do not automatically delete/redeploy an existing version.
4. If the artifact is complete and valid, do not republish it.
5. If the content is wrong, create a new version or follow an approved exception process.

Separate publisher permissions from delete permissions. Release jobs should not have permission to delete components or alter repository deployment policies.

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Maven deploy 401 | Missing/wrong credentials, expired token, or server ID mismatch so Maven omits credentials | Check `settings.xml`, token, and ID in POM |
| Maven deploy 403 | User authenticated but lacks add privilege on Hosted | Check repository-scoped roles/privileges |
| Maven deploy 400/409 | Version/redeploy policy violation or invalid POM metadata | Check deployment policy, version, and server response |
| Maven upload to Group fails | Group is for consumption only, not a publish target | Use Hosted URL in `distributionManagement` |
| Gradle publish missing credentials | Environment unset or provider fails to resolve | Verify job env and `credentials` block |
| Gradle 401 | Wrong token or client sends wrong credentials | Compare Nexus User Token name/passcode and TLS |
| Gradle 403 | Missing add/edit privilege or role mapping | Grant proper Hosted permissions, not `nx-admin` |
| GitHub secret empty in job | Secret in wrong scope/Environment or event not granted secrets | Check job environment, event, and secret access policy |
| Fork PR cannot publish | GitHub does not pass secrets to fork PRs | Expected protective behavior; PR job only verifies |
| Publish job does not run | Tag does not match condition or verify job failed | Check `refs/tags/v*` ref, `needs`, and branch/tag protection |
| Checksum mismatch | Artifact altered, non-deterministic build, or wrong asset downloaded | Compare local artifact, GAV, asset path, and pipeline provenance |
| TLS handshake failure | Runner does not trust Nexus certificate chain | Configure CA trust properly on runner; do not disable verification |
| Incorrect snapshot overwrite | Wrong Hosted policy or version convention | Check `-SNAPSHOT`, repository policy, and concurrent builds |

### 15.1. Ordered Diagnostic Procedure

1. Confirm workflow trigger, ref, and job condition.
2. Confirm the job has the right Environment and secrets are populated.
3. Check Nexus URL, DNS, TLS, and Hosted endpoint.
4. Check Maven server ID or Gradle credentials provider.
5. Distinguish 401 from 403.
6. Check user token/expiry and effective privileges.
7. Check version/redeploy policy and whether the component already exists.
8. Verify the artifact via checksum after publishing.

Do not print tokens or `settings.xml` containing secrets when debugging. You may log server IDs, non-sensitive repository URLs, versions, and HTTP statuses.

## 16. Lab Exercise: Releasing Maven and Gradle from GitHub Actions

**Scenario:** a Java team has two independent projects: a Maven service and a Gradle library. Nexus has `maven-snapshots`, `maven-releases`, and `maven-public`. The GitHub repository uses the `main` branch and release tags formatted `vX.Y.Z`.

### Task A — Nexus

1. Create Snapshot and Release Hosted repositories.
2. Create a read Group containing Hosted and Maven Central Proxy.
3. Create service account `gha-maven-snapshot` with add only on Snapshot Hosted.
4. Create `gha-maven-release` with add only on Release Hosted.
5. Configure `Disable redeploy` on Release Hosted.
6. Create a read-only consumer account for the verify step.

### Task B — Maven

1. Declare `distributionManagement` with IDs `nexus-releases` and `nexus-snapshots`.
2. Configure `settings.xml` using environment variables.
3. Create GitHub Environment `nexus-release` and add token secrets.
4. Write a `verify` job running on `pull_request` without publisher secrets.
5. Write a `publish` job running only on `v*` tags after `verify` passes.
6. Test publishing a new version to staging/release test Hosted.

### Task C — Gradle

1. Apply `maven-publish`.
2. Create a `MavenPublication` from the Java component.
3. Configure Hosted URL and credentials sourced from the environment.
4. Use the version tag as the artifact version.
5. Create `verify` and `publish` workflows with the same protection boundaries.

### Task D — Verification

- Pull request from internal branch: verify passes; no release token present.
- Pull request from fork: verify runs per policy; no Nexus publish secret present.
- Tag `v1.4.0`: release workflow runs after protected Environment approval.
- Maven deploy: POM/JAR reside in Release Hosted.
- Gradle publish: POM/JAR reside in Release Hosted.
- Consumer job: downloads artifacts via `maven-public`.
- Local and downloaded asset checksums match.
- Publisher token cannot delete components or modify repository configs.
- Republishing the same version is rejected under immutable release policy.

### Deliverables

| Evidence | Content |
|---|---|
| Nexus repository design | Hosted/Group and deployment policies |
| Role matrix | Snapshot/release/consumer principals and privileges |
| Maven config | POM `distributionManagement` + settings template |
| Gradle config | `publishing` block and credentials provider |
| GitHub workflow | PR verify, protected release publish |
| Security evidence | Fork PR receives no secrets, tokens absent from logs |
| Publish evidence | Nexus component, version, and assets |
| Integrity evidence | SHA-256 match and successful consumer resolve |

**Passing criteria:** Maven and Gradle build/test automatically on PRs; releases publish only from trusted triggers and protected Environments; Nexus receives exact GAVs into Hosted; consumers download via Group; publishers lack destructive permissions; no secrets exist in repositories or logs.

## 17. Production Checklist

- [ ] Nexus Maven Hosted Snapshot and Release are separated for their respective purposes.
- [ ] Group endpoint is used only for dependency resolution.
- [ ] Maven `distributionManagement` points to Hosted, not Group.
- [ ] Maven server IDs match `settings.xml` server IDs exactly.
- [ ] Gradle publication uses the right group/artifact/version and Hosted URL.
- [ ] Nexus publisher accounts have minimal `add` privileges on specific repositories.
- [ ] Delete and repository administration are excluded from publisher roles.
- [ ] User Token entitlement/expiration/rotation are verified.
- [ ] Nexus secrets reside in appropriate GitHub Environments/secret scopes.
- [ ] PR validation receives no publisher tokens.
- [ ] Untrusted PR code is never checked out/executed in jobs holding secrets.
- [ ] Release triggers/tags are protected and versions match POM/Gradle.
- [ ] Environments have required approvals/branch protections.
- [ ] `GITHUB_TOKEN` permissions are minimal, typically `contents: read`.
- [ ] Release Hosted disables redeploy per policy.
- [ ] Post-publish includes read-back via Group and checksum verification.
- [ ] Release manifest/build ID/source commit are recorded.
- [ ] CI tokens have expiry/rotation/revocation and an owner.
- [ ] Action dependencies are pinned/reviewed per organizational policy.
- [ ] Workflow logs contain no secrets, Authorization headers, or settings with passwords.

## 18. Official References

1. [Sonatype — User Tokens](https://help.sonatype.com/en/user-tokens.html): token authentication for Maven/build clients, entitlements, and lifecycle.
2. [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven Hosted/Proxy/Group, releases, and snapshots.
3. [Sonatype — Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/): Maven deploy lifecycle and repository distribution.
4. [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): `MavenPublication`, repositories, and publishing tasks.
5. [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): credentials and environment/property-backed configuration.
6. [GitHub — Using secrets in GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): repository/environment secrets and fork PR restrictions.
7. [GitHub — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): events, jobs, permissions, environments, and conditions.
8. [GitHub — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): risks of running untrusted PR code with elevated permissions/secrets.

**Key takeaway:** building and testing on PRs does not require a Nexus write token. Maven/Gradle publishing must use Hosted endpoints and properly scoped credentials; Maven server IDs must match `settings.xml`, and Gradle credentials should come from the environment. Only release jobs from trusted tags/branches receive tokens via a protected GitHub Environment. Use Nexus User Tokens when supported by entitlement, keep publisher permissions to minimal `add`, disable redeploy for releases, verify checksums after upload, and ensure no secrets appear in source or logs.
