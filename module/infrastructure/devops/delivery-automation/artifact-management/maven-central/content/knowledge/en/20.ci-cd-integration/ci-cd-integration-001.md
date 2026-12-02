# Separate test builds from jobs with publishing permissions

## 1. Why separate permissions in a pipeline?

A pull request can come from a contributor branch, a fork, or unreviewed source code. The pipeline needs to check out the code, download dependencies, compile, and run tests to provide fast feedback. If this job also has the GPG/PGP key and Central Publisher Token, any vulnerability in the source code, build script, or invoked action can turn a test run into an opportunity to release a forged artifact.

The workflow for publishing a JVM library to Maven Central requires sensitive permissions:

- **Signing key:** generates OpenPGP signatures representing the publisher.
- **Central Publisher Token:** uploads a deployment and can request publishing.
- **Release/tag creation permission:** determines which commit and version are released.
- **Release artifact read permission:** receives the exact output that has been built and tested.

Therefore, a pipeline should have two zones:

1. **Verification CI:** runs on pull requests and development branches; has no signing key or Central token; repository permissions are read-only.
2. **Release/publish:** runs only from a protected tag or commit; takes the tested artifact, signs, uploads, and monitors validation; publishes only when it passes the project's approval gate.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson helps you design permission boundaries between building, testing, signing, and publishing so that distributed libraries have clear provenance. After this lesson, you can:

- Separate pull request CI and the release pipeline by permissions.
- Grant secrets only to protected release jobs.
- Pass artifacts between jobs without accidentally altering their contents.
- Integrate the Maven GPG Plugin, Central Publishing Maven Plugin, or Gradle Signing Plugin.
- Use protected tags, environment approvals, and least-privilege tokens.
- Track validation/publishing status and store release evidence.
- Investigate risks when workflows, runners, or artifact handoffs are compromised.

## 2. Trust boundaries: who is allowed to do what?

A good pipeline does not merely split work into sequential jobs. It clearly defines which job is allowed to run untrusted code, which job can read secrets, which job has upload permissions, and which job is allowed to publish.

| Task | Typical trigger | Has signing key? | Has Central Token? | Minimum Git permission |
| --- | --- | --- | --- | --- |
| Lint, compile, unit test | Pull request, branch push | No | No | `contents: read` |
| Metadata check and candidate packaging | Pull request or protected tag | No | No | `contents: read` |
| Sign release artifacts | Protected release tag, after checks | Yes, only in signing job | Not necessarily | `contents: read` |
| Upload deployment | Release tag, after approval | No need to hold key if bundle is already signed | Yes | `contents: read` |
| Publish deployment | After validation and approval | No | Yes | `contents: read` |
| Post-publish consumer verification | After publish | No | Only if API access is needed | `contents: read` |

Signing and uploading can be combined into a single job if the system is simple, but never put secrets into a job that runs on pull requests. For organizations requiring stricter separation, the signing job only receives the private key, the upload job only receives the Portal token, and the publish job uses a separate approval step.

A principle to uphold: **the stronger the permissions, the narrower the scope of code executed in the job**. A job with secrets should not run scripts arbitrarily modified by pull requests, load uncontrolled actions, or check out an unverified ref.

## 3. Pipeline model from pull request to release

Reference flow:

```mermaid
flowchart TD
    A["Pull request / push branch"] --> B["CI: lint, compile, test"]
    B --> C["Build candidate and create manifest"]
    C --> D["Store immutable artifact"]
    D --> E{"Protected release tag?"}
    E -->|"No"| F["End CI"]
    E -->|"Yes"| G["Protected release job"]
    G --> H["Download exact candidate artifact"]
    H --> I["Verify commit, manifest, and checksums"]
    I --> J["Sign artifacts/POM"]
    J --> K["Upload USER_MANAGED"]
    K --> L["Central validation"]
    L --> M{"VALIDATED?"}
    M -->|"No"| N["Stop, handle error"]
    M -->|"Yes"| O["Consumer test / release approval"]
    O --> P["Publish deployment"]
    P --> Q["Verify PUBLISHED and public repository"]
```

At the pull request stage, the goal is to prove that the code can build and pass tests. At the release stage, the pipeline must verify the tag, commit, version, and artifact permitted for release. Only then does it use the signing secret and upload token.

### 3.1. Pull request and release tag triggers

For example, with GitHub Actions, a workflow can run tests on pull requests and run the release job when a tag matching a convention is pushed:

```yaml
name: Maven Central release

on:
  pull_request:
  push:
    branches: [ main ]
    tags: [ "v*" ]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Verify
        run: mvn --batch-mode --no-transfer-progress clean verify
      - name: Prepare release candidate
        if: startsWith(github.ref, 'refs/tags/v')
        run: ./ci/prepare-candidate.sh
      - name: Upload candidate
        if: startsWith(github.ref, 'refs/tags/v')
        uses: actions/upload-artifact@v4
        with:
          name: release-candidate
          path: release-candidate/
          if-no-files-found: error

  release:
    if: startsWith(github.ref, 'refs/tags/v')
    needs: verify
    runs-on: ubuntu-latest
    environment: maven-central-release
    permissions:
      contents: read
    steps:
      - name: Checkout protected release tag
        uses: actions/checkout@v4
      - name: Download candidate from this workflow run
        uses: actions/download-artifact@v4
        with:
          name: release-candidate
          path: release-candidate/
      - name: Release
        run: ./ci/release-from-verified-artifact.sh
```

This is an illustrative skeleton. A real-world workflow needs to add steps for passing artifacts between jobs, signing, uploading, verifying, and publishing according to the organization's process. Actions are written with tags for readability; in a release repository, pin actions to a verified full commit SHA and update them in a controlled manner.

`needs: verify` ensures the release job starts only after the verification job succeeds within the same workflow run. The tag condition restricts the release job to refs matching `v*`; only use this pattern when tags are protected by a repository ruleset or corresponding governance process. Do not treat a tag name starting with `v` by itself as proof that the tag is safe.

### 3.2. Protecting tags and commits

Release tags must follow a clear convention, for example `v1.4.0`. Before signing and uploading, the release job should verify:

- The tag points to a commit that has been merged into a protected release branch.
- The tag was not moved or replaced after creation.
- The version in POM/Gradle matches the version in the tag and does not contain `-SNAPSHOT`.
- The checked-out commit is the exact commit confirmed by the verification job.
- The person creating the release has permission according to the repository's policy.

If the project uses signed Git tags, the tag signature can be verified before using the release key. A signed tag and a GPG signature of a Maven artifact are two different pieces of evidence: the tag confirms the source commit; the artifact signature confirms the bytes of the POM/JAR.

## 4. Build once, test, and hand off artifacts

If the release job rebuilds from source, the output may differ from the tested artifact due to dependency changes, timestamps, JDK, environment, or build scripts. A more reliable approach is to produce the candidate artifact in the build job, store it alongside a manifest/checksums, and pass that exact output to the signing and upload job.

### 4.1. Artifact handoff

The verification job can store:

```text
release-candidate/
├── manifest.txt
├── checksums.sha256
└── maven-staging/
    └── com/example/platform/report-core/1.4.0/
        ├── report-core-1.4.0.pom
        ├── report-core-1.4.0.jar
        ├── report-core-1.4.0-sources.jar
        └── report-core-1.4.0-javadoc.jar
```

The manifest should record the GAV, commit SHA, tag, JDK, Maven/Gradle version, and the name and path of each payload. SHA-256 checksums help the subsequent job confirm that the received files match the handed-off files.

Example of generating checksums on a Linux runner:

```bash
find maven-staging -type f -print0 |
  sort -z |
  xargs -0 sha256sum > checksums.sha256
```

The signing/packaging job re-verifies:

```bash
sha256sum --check checksums.sha256
```

This checksum serves as handoff control evidence between jobs. It does not replace Maven Central's OpenPGP signature and does not verify the publisher by itself.

### 4.2. Do not use cache as a release artifact transfer channel

Maven/Gradle dependency caches are optimized for performance and can change over time. Do not use cache as a handoff channel for release candidates. Use workflow artifacts or an artifact repository with clear versioning/retention and digests.

Handed-off artifacts must be tied to a specific workflow run, commit, and tag. The release job must not vaguely download the “latest successful build”; it must download the exact artifact from the completed run bound by `needs`.

### 4.3. Two release build strategies

| Strategy | Approach | Advantages | Trade-offs |
| --- | --- | --- | --- |
| **Hand off exact artifact** | Build/test creates staging; job with signing permission receives exact staging, signs, and uploads bundle | Tests and releases the exact same bytes | Requires clear design of staging/sign/upload steps |
| **Rebuild in release job** | Protected job checks out the same tag and re-runs build/test/sign/deploy | Easy to use with existing Maven lifecycle and plugins | Produces artifacts a second time; must ensure reproducible builds and compare checksums |

Prefer handing off the exact artifact if the pipeline supports it. If rebuilding in the release job, re-run full tests, pin dependencies/toolchain, and compare checksums with the approved candidate. If checksums differ, halt the release and investigate rather than assuming the two builds are equivalent.

## 5. Integrating Maven in CI/CD

### 5.1. Separating the signing profile from the verification profile

Maven GPG Plugin typically binds the `sign` goal to the `verify` phase to sign artifacts, POMs, and attached artifacts. However, if this goal always runs in pull requests, every PR would require the secret key. Place the signing configuration in a release profile so the verification job does not need a signing key:

```xml
<profiles>
    <profile>
        <id>release-signing</id>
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
                            <configuration>
                                <bestPractices>true</bestPractices>
                            </configuration>
                        </execution>
                    </executions>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

The verification job runs:

```bash
mvn --batch-mode --no-transfer-progress clean verify
```

The release job can activate the profile:

```bash
mvn --batch-mode --no-transfer-progress \
  -Prelease-signing clean verify
```

In the rebuild model, the release command executes the lifecycle again and requires the signing secret. If you want to preserve the exact artifact handed off from the CI job, do not re-run the JAR-producing lifecycle; sign the staged payloads using a signing tool in the release job and package the bundle for upload.

### 5.2. Providing the passphrase to Maven GPG Plugin

In batch/CI mode, Maven GPG Plugin recommends using the `MAVEN_GPG_PASSPHRASE` environment variable or a properly prepared `gpg-agent`. Do not pass the passphrase via `-Dgpg.passphrase=...`, and do not write it into the POM or `settings.xml`.

Example secret configuration in a release job:

```yaml
- name: Sign Maven artifacts
  env:
    MAVEN_GPG_PASSPHRASE: ${{ secrets.MAVEN_GPG_PASSPHRASE }}
  run: mvn --batch-mode --no-transfer-progress -Prelease-signing verify
```

In the example, `MAVEN_GPG_PASSPHRASE` is mapped from the release job's environment secret; do not write real values into the workflow. This snippet only applies to a job that actually runs Maven GPG Plugin and has a keyring containing the corresponding secret key; a passphrase alone does not create a key. Keep `bestPractices=true` so the plugin rejects insecure secret configurations.

### 5.3. Central Publishing Maven Plugin

Central Publishing Maven Plugin creates a bundle and uploads it to the Central Publisher Portal. According to current documentation, version `0.12.0` is the version cited in Sonatype's documentation; the plugin generates checksums but does not automatically generate sources JARs, Javadoc JARs, or GPG/PGP signatures. The POM must still contain full metadata according to the publishing requirements.

Example configuration:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <version>0.12.0</version>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
    </configuration>
</plugin>
```

`autoPublish=false` retains manual publishing control after validation. `waitUntil=validated` makes Maven wait for the Portal to confirm that the bundle passed validation. If the workflow already has an independent approval gate and wants to auto-publish after upload/validation, `autoPublish=true` can be considered; enable it only when the release policy permits.

### 5.4. Providing the Central User Token via settings.xml

Do not commit the token into the project. The release job can generate a temporary `settings.xml` from the secret store or mount a protected configuration file:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>REPLACE_WITH_CENTRAL_TOKEN_USERNAME</username>
            <password>REPLACE_WITH_CENTRAL_TOKEN_PASSWORD</password>
        </server>
    </servers>
</settings>
```

`publishingServerId` must match `server.id`. Only the upload/publish job needs the Central User Token. Pull request jobs and candidate build jobs do not need this token.

After the job finishes, delete the temporary settings file and do not print its contents to logs. If the token is exposed, revoke it in the Portal and generate a new token.

### 5.5. Uploading via Publisher API when preserving built artifacts

If the release job receives a staged bundle from the verification job and does not want to re-run the Maven lifecycle, it can sign the payloads in staging, recreate the ZIP following the Maven Repository Layout, and then upload the bundle via the Publisher API:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=report-core-1.4.0&publishingType=USER_MANAGED"
```

The response returns a deployment ID. Save the ID into the release record, monitor its state via the status API until `VALIDATED`, and then run consumer tests or wait for release manager approval before calling the publish operation. Do not use `AUTOMATIC` if policy requires a verification step after validation.

`CENTRAL_TOKEN` in the example is the Base64 value of the User Token username/password pair joined by a colon. This is merely encoding; treat it as a secret and do not log it. You can track the deployment:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

After consumer tests and release approval pass, request Portal to publish:

```bash
curl --fail-with-body --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

Continue polling until the `PUBLISHED` state; a successful HTTP response from the upload/publish command only indicates that the API accepted the request, not the final state of the deployment.

In this model, `prepare-candidate.sh` must generate staging in the proper Maven layout along with the payload manifest; `release-from-verified-artifact.sh` verifies checksums, signs each payload (POM/JAR/sources/Javadoc/classifier), rebuilds the bundle, and uploads it. Do not sign checksum files or signature files as if they were payloads; double-check the final file list before sending.

## 6. Integrating Gradle in CI/CD

### 6.1. Verification job without a signing key

In `build.gradle.kts`, `maven-publish` and `signing` can be configured, while providing the key only in the release job. The verification job runs:

```bash
./gradlew --no-daemon clean test
```

When the build is not given signing properties and signing is not required, the job does not need permission to read the private key. Ensure the release configuration does not accidentally make signing tasks mandatory on every pull request.

### 6.2. Loading the key in the release job

The Gradle Signing Plugin supports ASCII-armored in-memory keys:

```kotlin
signing {
    val signingKey = providers.gradleProperty("signingKey").orNull
    val signingPassword = providers.gradleProperty("signingPassword").orNull

    useInMemoryPgpKeys(signingKey, signingPassword)
    sign(publishing.publications["mavenJava"])
}
```

In CI, variables prefixed with `ORG_GRADLE_PROJECT_` are mapped to Gradle project properties:

```text
ORG_GRADLE_PROJECT_signingKey
ORG_GRADLE_PROJECT_signingPassword
```

Provide these two secrets only to the release job. Do not put them in a committed `gradle.properties` or pass them directly on the command line. If using a GnuPG agent, configure `useGpgCmd()` and restrict the keyring/agent to the release runner.

### 6.3. Gradle publish and Central Portal

`maven-publish` creates Maven publications and pushes them to the declared Maven repository. The Signing Plugin signs the publication and generates accompanying signatures. Uploading to the Central Publisher Portal is a separate step; currently Sonatype documents the official Maven flow and separate Gradle/community integration options. If using an external uploader, grant the Central token only to the protected upload job.

Do not assume `./gradlew publish` succeeding means the deployment has passed Portal validation or appeared publicly on Maven Central. The pipeline must monitor status from the uploader/API and verify the artifact after publish.

## 7. GitHub Actions: protecting environments and secrets

GitHub Actions Environments can store separate secrets, restrict which branches/tags are allowed to deploy, and require reviewer approval before a job runs. Environment secrets are only provided after protection rules pass.

Create an environment `maven-central-release` and configure:

- Deployment branches/tags allowing only release tags by convention, e.g. `v*`.
- Required reviewers set to maintainers or release managers.
- Enable Prevent self-review if the process requires the initiator not to self-approve.
- Store `MAVEN_GPG_PASSPHRASE`, private key, and Central token in environment secrets.
- Only the release job declares `environment: maven-central-release`.

Example job:

```yaml
publish:
  needs: verify
  if: startsWith(github.ref, 'refs/tags/v')
  environment: maven-central-release
  permissions:
    contents: read
  runs-on: ubuntu-latest
  steps:
    - name: Checkout release tag
      uses: actions/checkout@v4
    - name: Publish
      env:
        CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
        CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
      run: ./ci/publish-release.sh
```

Environment approval is a protection gate of GitHub Actions. It does not replace verifying tags, signatures, checksums, Central validation, or project release reviews.

## 8. GitLab CI and other CI platforms

The same principles apply to GitLab CI, Jenkins, Azure Pipelines, and internal CI systems:

| Capability | How to apply |
| --- | --- |
| Protected tag/ref | Allow only maintainers or release managers to create release tags |
| Protected environment | Allow only approved deploy jobs to access secrets |
| Protected/masked variables | Store Central token, signing key, and passphrase; limit environment scope |
| Manual approval | Pause before upload or publish for reviewer confirmation |
| Artifact dependency | Release job receives artifacts from tested pipeline/job |
| Isolated runner | Use clean, short-lived runners for signing and upload jobs |
| Job permissions | Grant only necessary permissions to each job |

Feature names differ across platforms, but the boundaries must be the same: pull requests cannot read release secrets; releases run only from protected refs; artifact handoffs are verifiable; upload/publish permissions are restricted and have an audit trail.

## 9. Managing secrets and runners

### 9.1. Three types of secrets to separate

| Secret | Used for | Job needing access |
| --- | --- | --- |
| OpenPGP private key | Generate artifact/POM signatures | Release signing job |
| Key passphrase | Unlock private key | Release signing job |
| Central User Token | Upload, query deployment, and publish | Upload/publish job |

It is not necessary to give all three secrets to the same job. If the pipeline can separate signing and uploading, the signing job receives the private key/passphrase; the upload job receives the Central token and the signed bundle. This reduces blast radius if one step is compromised.

### 9.2. Loading and cleaning up keys on the runner

The signing job should use an ephemeral runner and a dedicated GnuPG directory for the run:

- Load the private key from an environment secret or protected secret file into a temporary keyring.
- Restrict read permissions on the keyring directory and temporary files; do not include them in workflow artifacts or caches.
- Use a GnuPG agent or plugin-supported passphrase mechanism; do not pass the passphrase in plaintext on the command line.
- After signing, verify the signature against the expected public key/fingerprint.
- When the job finishes, delete the temporary keyring and ensure the runner is destroyed or cleaned.

Never store the private key in the source repository, Maven artifacts, Gradle cache, or staging directory handed off to another job. The upload job only needs the signed bundle and Central token.

### 9.3. Things you should not do

- Do not use secrets in `pull_request` from forks or workflows running unreviewed code.
- Do not use `pull_request_target` to check out and run untrusted pull request code in a privileged context.
- Do not print environment variables, `settings.xml`, private keys, passphrases, or Central tokens to logs.
- Do not pass passphrases as command-line arguments or write them to plaintext files stored as artifacts.
- Do not share a self-hosted runner that has signing permissions with untrusted pull request jobs.
- Do not grant `contents: write` or repository admin permissions to the entire workflow when a job only needs read access to source.
- Do not load actions from moving tags without evaluating the source; pin actions to verified commit SHAs and update deliberately.

GitHub notes that secrets should follow the principle of least privilege; environments with required reviewers only supply environment secrets after approval. Self-hosted runners are not cleanly isolated like GitHub-hosted runners and may have untrusted code persist or access local resources. Therefore, use short-lived/ephemeral runners and separate release runners from PR runners whenever possible.

## 10. Checks before upload and after publish

The release job should re-verify these conditions before sending the bundle:

1. Tag and commit match the approved release.
2. GAV and version in POM match the tag; version does not end with `-SNAPSHOT`.
3. Handed-off artifact has the correct workflow run, commit SHA, and manifest.
4. SHA-256 checksums of payloads match the manifest from the build job.
5. POM, JAR, sources JAR, and Javadoc JAR are present as required.
6. Each payload has a corresponding `.asc` signature.
7. Signatures verify against the public key; fingerprint matches the published publisher key.
8. Bundle contains only files belonging to the release manifest.
9. Central token is used only after the release job passes protection rules.

After upload, monitor the deployment state:

| State | Action |
| --- | --- |
| `PENDING` / `VALIDATING` | Wait for Portal processing |
| `VALIDATED` | Run consumer tests or await publish approval |
| `PUBLISHING` | Monitor synchronization |
| `PUBLISHED` | Verify GAV on Maven Central |
| `FAILED` | Read validation errors, stop pipeline, and create a fixed bundle |

After `PUBLISHED`, download the POM/JAR from the public repository, verify checksums/signatures, and run a consumer smoke test. Record the deployment ID, tag, commit SHA, bundle digest, key fingerprint, workflow run URL, and final state in the release record.

## 11. Manual approval or automatic publish?

Central Publishing Maven Plugin defaults to `autoPublish=false`. After upload and validation succeed, the publisher can review the results and explicitly publish. Setting `waitUntil=validated` makes the job wait for validation to complete.

Two common implementation approaches:

| Approach | When appropriate | Configuration |
| --- | --- | --- |
| **Manual publish** | Release needs reviewer inspection of deployment, consumer tests, or Portal contents | `autoPublish=false`, `waitUntil=validated`; publish after approval |
| **Automatic publish** | Workflow is fully automated, tags/reviews/tests are all protected | `autoPublish=true`, optionally `waitUntil=published` to wait for completion |

Do not enable automatic publish just to make the pipeline turn “green” faster. Clearly define who has permission to create tags, who approves the environment, who can access the Central token, and what happens if validation fails.

## 12. Risk scenarios and mitigations

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| Pull request can read Central token | Untrusted code can upload or publish artifacts | Move token to a protected environment; do not grant to PRs |
| Build job can read private key | PR can sign forged artifacts with publisher identity | Only protected release jobs receive the key |
| Release job checks out wrong branch | Artifact does not correspond to approved tag | Check out specific tag/ref, verify commit SHA and tag |
| Release job rebuilds different artifact from tested one | Published contents are not the approved output | Hand off immutable artifact or compare checksums of both builds |
| Artifact downloaded from “latest” | May receive candidate from a different workflow run | Bind artifact to specific run ID, commit, and tag |
| Central plugin auto-publishes immediately | No inspection step remains after validation | Keep `autoPublish=false` when a manual gate is needed |
| Release runner shared with PRs | Untrusted code can access data or other processes | Separate runners, use ephemeral environments |
| Secret appears in logs | Token/passphrase can be used by others | Revoke/rotate secret, scrub logs, and investigate exposure scope |
| Workflow action modified | New action code can access secrets | Pin SHA, review updates, and restrict job permissions |
| Validation fails | Bundle does not meet Central requirements | Do not publish; read errors, fix bundle, and create a new deployment |
| Bug discovered after publish | Release cannot be overwritten or deleted like a normal file | Release a fix version and notify consumers |

## 13. Self-check exercises

1. Why should a job running on a pull request not have the Central Publisher Token?
2. What two distinct purposes do the GPG/PGP key and Central User Token serve?
3. How does `needs: verify` in GitHub Actions help control the release step?
4. Why should the release job receive artifacts from a specific workflow run instead of downloading the “latest successful build”?
5. If the release job rebuilds artifacts, what checks are needed to increase reliability?
6. How do `autoPublish=false` and `waitUntil=validated` support an approval gate?
7. Why are environment secrets and required reviewers more useful than repository secrets shared across all jobs?
8. If a Central token is discovered in logs, what must be done?
9. After the Portal returns `VALIDATED`, can we conclude that the artifact is public yet?
10. Why does a Git tag signature not replace `.asc` signatures of JAR/POM files?

**Suggested answers:** (1) Because PRs may contain untrusted code, risking token misuse. (2) The private key signs contents; the Central token authenticates upload/status/publish APIs. (3) Release runs only after the verify job succeeds in the same workflow run. (4) To bind artifacts to the exact commit/run and avoid picking the wrong candidate. (5) Re-run tests, pin toolchain/dependencies, and compare checksums with the approved candidate. (6) The plugin waits for validation without auto-publishing; reviewers can inspect before releasing. (7) Only jobs referencing the environment after passing protection rules receive the secrets. (8) Revoke/rotate the token, handle logs, and investigate usage. (9) Not yet; `VALIDATED` only passes validation, `PUBLISHED` means released. (10) A signed tag verifies the commit; `.asc` verifies the bytes of the specific artifact.

## 14. Official references

- [GitHub Actions — Secure Use Reference](https://docs.github.com/en/actions/reference/security/secure-use): least privilege, secret management, untrusted pull request code, runners, and pinning actions.
- [GitHub Actions — Deployments and Environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments): environment secrets, required reviewers, and branch/tag restrictions.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): configuring `central-publishing-maven-plugin`, user tokens, checksums, `autoPublish`, and `waitUntil`.
- [Apache Maven GPG Plugin — Usage](https://maven.apache.org/plugins/maven-gpg-plugin/usage.html): signing artifacts, using gpg-agent, and passing passphrases in CI.
- [Apache Maven GPG Plugin — gpg:sign](https://maven.apache.org/plugins/maven-gpg-plugin/sign-mojo.html): configuring `bestPractices` and passphrase environment variables.
- [Gradle — The Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html): signing publications and configuring OpenPGP keys.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): required POM, sources/Javadoc, checksums, and signatures.

Separate building/testing from publishing permissions by keeping pull request jobs free of signing keys and Central tokens, using protected tags/environments for releases, and handing off artifacts with clear manifests/checksums. The release job re-verifies the candidate, signs the exact payloads, uploads for Portal validation, and publishes only after the project's control conditions are met.
