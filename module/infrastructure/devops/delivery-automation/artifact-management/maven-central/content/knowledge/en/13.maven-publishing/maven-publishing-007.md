# Distinguishing Upload for Validation From Automatic Publishing With autoPublish

When releasing a JVM library to Maven Central, **uploading a bundle for Portal validation** and **publishing a version to the public repository** are two separate stages. Central Publisher Portal receives the bundle, creates a deployment, runs validation, and then handles publication. A deployment can stop at the validated state waiting for a user to click Publish, or automatically proceed to publish if configuration allows.

In Central Publishing Maven Plugin, `autoPublish` decides **what happens after validation succeeds**. Setting `false` keeps the deployment in user-managed mode; setting `true` lets Portal auto-publish a valid deployment. This setting does not skip uploading, does not skip validation, and does not make an invalid bundle valid.

This lesson belongs to the **Publishing with Maven** chapter of the JVM library lifecycle management service. It focuses on the deployment lifecycle, `autoPublish` configuration, how pipelines wait for the right state, and controlling risks during automatic publishing.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish upload, validation, manual publish, and automatic publish.
2. Explain the states `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED`, and `FAILED`.
3. State the default value and impact of `autoPublish` in Central Publishing Maven Plugin.
4. Configure user-managed mode to hold deployments awaiting approval.
5. Configure automatic publishing after validation and choose an appropriate `waitUntil`.
6. Distinguish `BUILD SUCCESS` from proof that a version is public.
7. Track `deploymentId`, handle validation failures, and verify releases after publishing.

## 2. Upload and Publish Are Two Distinct Stages

A typical Maven Central release goes through these steps:

1. Maven builds and tests source code.
2. The plugin collects POM, JAR, sources/Javadoc, signatures, and checksums to create a bundle.
3. The bundle is uploaded to Central Publisher Portal.
4. Portal creates a deployment and validates metadata, coordinates, signatures, checksums, and bundle structure.
5. The deployment passes validation.
6. The deployment is published manually or automatically.
7. Portal distributes artifacts to Maven Central for consumers to download by GAV coordinates.

```mermaid
flowchart TD
    A["Build, test, and package"] --> B["Create Central bundle"]
    B --> C["Upload bundle"]
    C --> D["Portal creates deployment"]
    D --> E["Validation"]
    E --> F{"Validation passed?"}
    F -->|"No"| X["FAILED<br/>Read errors, fix bundle"]
    X --> A
    F -->|"Yes"| G["VALIDATED"]
    G --> H{"autoPublish?"}
    H -->|"false"| I["Wait for authorized user to click Publish"]
    H -->|"true"| J["Automatically transition to publish"]
    I --> K["PUBLISHING"]
    J --> K
    K --> L["PUBLISHED"]
    L --> M["Consumers download from Maven Central"]
```

| Milestone | What has happened | What cannot yet be concluded |
| --- | --- | --- |
| Upload succeeded | Portal received the bundle and created a deployment | Bundle is not yet guaranteed valid or public |
| Validation succeeded | Bundle passed Portal's checks | Deployment may still be awaiting Publish |
| Publish succeeded | Portal distributed the deployment to Maven Central | Consumers still must verify exact GAV and resolution |
| Consumer verification succeeded | An independent project downloaded and used the released GAV | Practical evidence of consumability now exists |

A single `mvn deploy` command can finish upload and validation without making the artifact public when publish mode is manual. Never rely solely on a `BUILD SUCCESS` message to conclude a release is live on Maven Central.

## 3. Deployment States in Central Publisher Portal

The Portal Publisher API provides the `deploymentState` field to track progress of each deployment:

| State | Meaning | Next action |
| --- | --- | --- |
| `PENDING` | Bundle uploaded, awaiting processing by validation service | Monitor deployment |
| `VALIDATING` | Portal is checking the bundle | Wait for result |
| `VALIDATED` | Bundle passed validation; in manual mode, awaiting user publish | Review result and Publish if workflow permits |
| `PUBLISHING` | Publish was requested and deployment is being pushed to Maven Central | Wait for completion |
| `PUBLISHED` | Deployment was successfully uploaded to Maven Central | Verify artifacts and consumers |
| `FAILED` | Deployment hit an error; API may return an `errors` field | Read errors, determine validation vs. publish failure |

```mermaid
stateDiagram-v2
    [*] --> PENDING: Upload
    PENDING --> VALIDATING
    VALIDATING --> VALIDATED: Validation passed
    VALIDATING --> FAILED: Validation failed
    VALIDATED --> PUBLISHING: Manual or automatic publish
    VALIDATED --> FAILED: Processing error
    PUBLISHING --> PUBLISHED: Distribution succeeded
    PUBLISHING --> FAILED: Publish failed
    FAILED --> [*]: Investigate and create new deployment
    PUBLISHED --> [*]
```

In `USER_MANAGED` mode, the deployment reaches `VALIDATED` and waits for a user to click Publish in Portal. In `AUTOMATIC` mode, if validation passes, Portal starts publishing automatically; `VALIDATED` may exist very briefly or not serve as a human approval stop.

**`VALIDATED` does not equal `PUBLISHED`.** This is the most important boundary when reading states or designing pipelines. [Sonatype — Publisher API: deployment states](https://central.sonatype.org/publish/publish-portal-api/)

## 4. How Does autoPublish Work in the Maven Plugin?

Central Publishing Maven Plugin provides the option:

```xml
<autoPublish>true</autoPublish>
```

Meaning:

- `false`: after upload and validation finish, the deployment waits for manual Publish action.
- `true`: if validation succeeds, Portal automatically proceeds to publish the deployment.
- Default: `false`.

When `autoPublish` is omitted, the plugin uses user-managed mode. This is useful when teams want to review the deployment and confirm exact version, namespace, and bundle before going public. When using release CI with pre-upload tests and approval gates, `autoPublish=true` can eliminate manual Publish clicks.

`autoPublish` decides only the step after validation. If Portal returns `FAILED` due to missing POM, signatures, checksums, or metadata, the deployment still fails; the automatic option cannot bypass validation. [Sonatype — Maven plugin: Automatic Publishing](https://central.sonatype.org/publish/publish-portal-maven/)

## 5. Configuring Maven in User-Managed Mode

Example POM using Central Publishing Maven Plugin:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
        <deploymentName>telemetry-core-1.4.0</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

`0.12.0` is the plugin version documented at the time of writing. Projects should pin a tested version.

Portal credentials belong in `settings.xml`, not in the POM:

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

`publishingServerId` must match the server's `id`. In CI, both token values must come from a secret manager or secret variables. Never commit tokens into Git and never print them to logs.

Run the release:

```bash
mvn -B clean deploy
```

Typical output in this mode:

```text
Uploaded bundle successfully
Deployment will require manual publishing
Waiting until Deployment <deployment-id> is validated
Deployment <deployment-id> has been validated
To finish publishing visit https://central.sonatype.com/publishing/deployments
BUILD SUCCESS
```

These messages mean:

- Maven built and uploaded the bundle successfully.
- Portal confirmed the deployment passed validation.
- The deployment still requires manual Publish action.
- `BUILD SUCCESS` reflects that the goal met its configured wait condition; it does not mean the artifact is public.

An authorized publisher logs into [Central Publisher Portal — Deployments](https://central.sonatype.com/publishing/deployments), locates the deployment by name or ID, checks GAV and validation results, and selects **Publish**. Then monitor until `PUBLISHED`.

### 5.1. When Should User-Managed Mode Be Used?

This mode fits when:

- A team is newly setting up a namespace or release workflow.
- An initial release requires inspecting POM, GAV, license, signatures, and bundle.
- One person builds while another reviews and approves public release.
- A release is high-risk or requires approval under internal policy.
- CI should only stage deployments so an owner decides the publish timing.

An approval gate is meaningful only if someone actually inspects the deployment. The approver must confirm the deployment matches the release tag, version, and namespace scope.



## 6. Configuring Automatic Publishing After Validation

Once a trusted pipeline exists, you can configure `autoPublish=true`:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>true</autoPublish>
        <waitUntil>published</waitUntil>
        <deploymentName>telemetry-core-1.4.0</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

With this configuration:

1. Maven builds and creates the bundle.
2. The plugin uploads the bundle to Portal.
3. Portal runs validation.
4. If validation passes, Portal automatically begins publishing.
5. The plugin continues monitoring until the deployment reaches `PUBLISHED` or errors.

`autoPublish=true` does not mean Maven skips validation or Portal immediately pushes the JAR to the public repository upon receipt. Validation remains mandatory; only after it passes does automatic publishing proceed.

### 6.1. When Should autoPublish Be Enabled?

Automatic mode can be used when:

- Releases are triggered only by protected Git tags.
- Unit tests, integration tests, static analysis, and dependency checks all pass.
- POM, sources/Javadoc, signatures, and checksums are verified prior to upload.
- Namespace and Portal token belong to the right authorized account/team.
- The team has tested the workflow with manual deployments and understands validation results.
- Logs, deployment ID, commit SHA, and release tag exist for traceability.
- Alerts exist for publish failures along with a workflow for releasing patch versions.

Do not enable autoPublish merely to speed up pipelines when pre-upload quality gates are absent. Once Portal publishes a release, artifacts on Maven Central are immutable; mistakes must be fixed with a new version.

## 7. waitUntil: Does the Pipeline Wait for Upload, Validation, or Publish?

`autoPublish` decides whether a deployment auto-publishes after validation. `waitUntil` decides **which state the Maven plugin waits for before ending the goal**.

| waitUntil | Condition plugin waits for | Meaning for pipeline |
| --- | --- | --- |
| `uploaded` | Bundle uploaded to Central | Confirms upload only; validation may still be running or fail later |
| `validated` | Bundle uploaded and validation finished | Confirms Portal validated it; does not assert it is public |
| `published` | Bundle uploaded, validation passed, and publish finished | Confirms deployment is public; only usable with automatic publishing |

By default `waitUntil=validated`. If `autoPublish=true` yet this default stays unchanged, Maven can exit as soon as Portal confirms validation while publishing is still underway. If CI needs to wait until the artifact is truly public, configure `waitUntil=published` alongside `autoPublish=true`.

Example:

```xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <autoPublish>true</autoPublish>
  <waitUntil>published</waitUntil>
  <waitMaxTime>1800</waitMaxTime>
  <waitPollingInterval>5</waitPollingInterval>
</configuration>
```

`waitMaxTime` is the maximum wait duration in seconds; documentation specifies not less than 1800 seconds. `waitPollingInterval` is the interval between status checks, minimum 5 seconds. Defaults can be kept unless the team has specific needs.

| Configuration | Behavior | When to use |
| --- | --- | --- |
| `autoPublish=false` + `waitUntil=validated` | Upload, validation, then pause awaiting manual Publish | Need a manual review gate |
| `autoPublish=true` + `waitUntil=validated` | Auto-publish after validation; Maven waits only until validation | Pipeline does not need to wait for publish completion in the same job |
| `autoPublish=true` + `waitUntil=published` | Auto-publish and wait until public state | Pipeline needs final release outcome |
| `autoPublish=false` + `waitUntil=published` | Invalid combination; no auto-publish occurs to reach wait state | Never use this combination |
| `waitUntil=uploaded` | Exits after upload without waiting for validation | Use only when another workflow tracks validation independently |

**Note:** `BUILD SUCCESS` with `waitUntil=uploaded` proves only that the bundle uploaded. `BUILD SUCCESS` with `waitUntil=validated` proves validation passed. Only `BUILD SUCCESS` with `waitUntil=published` is the plugin's signal that the deployment reached the published state it awaited.

## 8. The Same Choice in the Publisher API

If automating via the Central Publisher API instead of the Maven plugin, the `publishingType` parameter carries the corresponding meaning:

| publishingType | Behavior |
| --- | --- |
| `USER_MANAGED` | Default; upload and validation, then user publishes via Portal UI |
| `AUTOMATIC` | Upload, validation, and automatic publish if validation passes |

Example API bundle upload in user-managed mode:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?publishingType=USER_MANAGED"
```

For automatic mode, change the parameter to `publishingType=AUTOMATIC`. The API returns a `deploymentId` for status tracking; the token must be a valid Portal user token. Never put real tokens into scripts, command history, or CI logs.

Query status by deployment ID:

```bash
curl --request POST \
  --header "Authorization: Bearer <PORTAL_TOKEN>" \
  "https://central.sonatype.com/api/v1/publisher/status?id=<DEPLOYMENT_ID>"
```

The JSON response contains `deploymentState` and may include a list of PURLs or error details. When a `USER_MANAGED` deployment reaches `VALIDATED`, users can Publish via Portal UI or call the corresponding publish endpoint if the system is authorized. With `AUTOMATIC`, Portal transitions the deployment to `PUBLISHING` automatically after validation passes.

Documentation: [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

## 9. Tracking Deployments and Retaining Release Evidence

Each upload creates a `deploymentId`. This ID is the key to looking up status, troubleshooting incidents, and matching CI logs to Portal deployments.

Retain at minimum:

| Field | Purpose |
| --- | --- |
| GAV of each module | Know precisely which components were released |
| Git tag and commit SHA | Trace back to the source code producing the release |
| Deployment name | Identify the release on the Deployments page |
| `deploymentId` | Query status in the Portal API |
| Publish mode | Know whether the deployment used USER_MANAGED or AUTOMATIC |
| `autoPublish` and `waitUntil` | Understand how the pipeline waited/progressed the deployment |
| Upload, validation, publish timestamps | Investigate delays or errors |
| Validation result | Know which checks the bundle passed |
| Build logs and plugin version | Reproduce bundle creation process |

Never store user tokens, passphrases, or private keys in release records. Store only safe identifiers and secret-scrubbed logs.

### 9.1. Post-Check After Portal Reports PUBLISHED

Once the deployment reaches `PUBLISHED`:

1. Confirm GAV on the deployment page.
2. Check POM and artifacts at Maven Repository Layout paths.
3. Download POM/JAR from the public repository and verify checksums/signatures.
4. Create a clean consumer project, declare the GAV, and run `mvn dependency:tree` or unit tests.
5. Record results alongside commit/tag and deployment ID.

Search in the Central UI may update slower than publish status or repository endpoints. Therefore, verifying by direct coordinates and an independent consumer is more reliable than merely spotting the artifact name on the search page.

## 10. Handling Validation and Publish Failures

### 10.1. Validation Returns FAILED

Common causes:

- POM missing mandatory metadata or wrong GAV.
- Unverified namespace or account lacking publishing rights.
- Missing sources/Javadoc, signatures, or checksums.
- Invalid signature or mismatch with file.
- Bundle has incorrect layout or contains invalid components.
- Release version already exists on Central.

Remediation:

1. Read the `errors` field or Validation Results in Portal.
2. Identify the specific failing file/coordinate.
3. Fix the POM or build configuration.
4. Rebuild the bundle from the exact source/tag and re-sign modified files.
5. Upload a new deployment.
6. Publish only after the new deployment passes validation.

Do not attempt to edit contents of an already-uploaded deployment directly. A bundle is the input to a specific deployment; after fixing, create a new deployment with the rebuilt bundle.

### 10.2. Upload Succeeded Yet Not PUBLISHED Yet

This can be expected behavior if:

- `autoPublish=false`: deployment is `VALIDATED` and awaiting a user.
- `autoPublish=true` yet `waitUntil=validated`: Maven exited after validation; Portal is still publishing.
- Deployment is `PUBLISHING`: Portal started syncing to Central.
- Pipeline only used `waitUntil=uploaded`: validation result is not yet known.

Query Portal status by deployment ID before re-running upload. Do not create duplicate deployments merely because the pipeline exited before publishing finished.

### 10.3. Publish Fails After Validation

If `FAILED` appears after `PUBLISHING`, read error details in Portal/API and save the deployment ID. Check Central Status for service issues, then follow support guidance.

If requesting support for a FAILED deployment, do not delete the deployment before gathering evidence; API documentation notes deployment files may be needed for investigation. If the deployment was merely a test and need not be kept, Portal API allows dropping deployments in `VALIDATED` or `FAILED` state. Never drop published deployments.

### 10.4. Published Versions Cannot Be Modified

Maven Central does not allow editing or deleting published release artifacts under normal workflows. If a bug is discovered after `PUBLISHED`, create a new version (e.g., `1.4.1`), fix source code, build, sign, upload, and publish again. Never reuse an old GAV/version with different contents.

## 11. Distinguishing autoPublish, skipUpload, and skipPublishing

These three options are easily confused because all contain "publish", yet their effects differ:

| Option | Effect | Does it upload a bundle? |
| --- | --- | --- |
| `autoPublish` | Decides whether to auto-publish after validation or wait for user | Yes, if upload steps are not skipped |
| `skipUpload` | Builds/stages bundle and stops without sending to Portal | No |
| `skipPublishing` | Excludes a module's artifacts from staging/bundle | Bundle may still upload for other modules |

For instance, `skipUpload=true` suits creating `central-bundle.zip` for internal inspection or later manual upload. `skipPublishing=true` does not build a full bundle and pause; the module's artifacts are excluded from the bundle. In multi-module builds, this option applies per module independently.

Never use `skipPublishing` as a way to "defer publishing" when the goal is holding a bundle for review; use `skipUpload` or `autoPublish=false` depending on the desired stop point. [Sonatype — Maven plugin configuration](https://central.sonatype.org/publish/publish-portal-maven/)

## 12. Designing a Gated CI/CD Pipeline

A pipeline can split into two phases:

- **Preparation and validation phase:** build/test, create bundle, upload, wait for validation. Useful for release candidates or human review.
- **Publishing phase:** runs only when a protected tag and release conditions pass; manual publish or `autoPublish` per policy.

Example automatic release configuration in POM:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
    <deploymentName>release-telemetry-core</deploymentName>
  </configuration>
</plugin>
```

Abbreviated CI workflow:

```yaml
name: Publish Maven release

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up JDK and Maven credentials
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: "17"
          cache: maven
          server-id: central
          server-username: CENTRAL_TOKEN_USERNAME
          server-password: CENTRAL_TOKEN_PASSWORD

      - name: Build, validate and publish
        run: mvn -B clean deploy
        env:
          CENTRAL_TOKEN_USERNAME: SECRET_CENTRAL_TOKEN_USERNAME
          CENTRAL_TOKEN_PASSWORD: SECRET_CENTRAL_TOKEN_PASSWORD
```

This is an illustrative structure; real jobs must also configure private key/passphrase import and Maven GPG Plugin per the project's signing policy. `setup-java` creates Maven server configuration so the Central plugin reads credentials. Secret values must map from CI's secret manager; never put real values into workflows or logs. Never expose secrets to jobs triggered by untrusted pull requests.

For workflows requiring manual review, set `autoPublish=false` and `waitUntil=validated`. The pipeline finishes after validation; an assigned owner reviews and clicks Publish in Portal. For automatic workflows, set `autoPublish=true` and `waitUntil=published`; the job succeeds only after Portal confirms the deployment is public.

### 12.1. Prerequisites Before Enabling autoPublish

- Release tags are protected and cannot be altered arbitrarily.
- CI runs on the exact reviewed commit.
- Unit/integration tests, dependency checks, and license checks pass.
- POM, GAV, namespace, sources/Javadoc, signatures, and checksums are verified.
- Portal token has rights to the right namespace and sits in a secret manager.
- Deployment ID, commit SHA, and logs exist for traceability.
- Pipeline checks published status and alerts if upload, validation, or publishing fails.
- A workflow exists to release a new version if errors are discovered post-publish.

Never allow builds on arbitrary branches to publish artifacts publicly. Secret access, release triggers, and approval gates must match the pipeline's trust level.

## 13. Practice Exercise: Two Release Modes for the Same Library

**Scenario:** The team is releasing `com.acme.platform:telemetry-core:1.4.0`. POM, JAR, sources/Javadoc, and signatures are ready.

### Part A — Upload for Validation

1. Configure `autoPublish=false` and `waitUntil=validated`.
2. Run `mvn clean deploy`.
3. Record the deployment ID and final Maven status.
4. Open Portal and confirm the deployment is `VALIDATED`.
5. Inspect GAV, filenames, and validation results.
6. Do not click Publish yet; describe who has approval authority and which evidence they must inspect.

### Part B — Automatic Publishing

1. Set `autoPublish=true` and `waitUntil=published`.
2. Run the release from a controlled tag.
3. Record deployment ID, Portal status, and Maven result.
4. Confirm `PUBLISHED` status.
5. Download the artifact from Maven Central and run consumer tests.

### Assessment Questions

1. If Part A returns `BUILD SUCCESS` and `VALIDATED`, is the artifact public yet? Explain.
2. If Part B returns `BUILD SUCCESS` with `waitUntil=validated`, can you conclude publishing finished?
3. Does `autoPublish=true` skip validation?
4. Why must `waitUntil=published` be paired with automatic publishing?
5. If a deployment is `FAILED` during validation, should Publish be clicked?
6. If a deployment stays `PUBLISHING` too long, what should be checked before re-uploading?
7. If CI uses `waitUntil=uploaded`, which errors might not yet appear in the job's exit code?
8. If a bug is found after `PUBLISHED`, can the JAR be replaced under the same GAV/version?

**Suggested Answers:**

| Question | Answer |
| --- | --- |
| 1 | No. `VALIDATED` means only that the bundle passed checks and awaits manual Publish. |
| 2 | Not yet. `waitUntil=validated` waits only until validation; publishing may still be in progress. |
| 3 | No. Portal still validates and auto-publishes only when validation passes. |
| 4 | `published` is the final state the pipeline must confirm; automatic publishing is required so the deployment advances without a user clicking Publish. |
| 5 | No. Read errors, fix the bundle, and create a new deployment. |
| 6 | Query deployment ID, Portal/API status, Central Status notices, and logs; never create duplicate deployments while old status is unclear. |
| 7 | Validation and publish failures can occur after upload already succeeded. |
| 8 | No. Releases on Central are immutable; publish a new version. |

## 14. Checklist for Choosing Publish Mode

- [ ] Accountable release approvers are identified.
- [ ] If manual review is required, set `autoPublish=false`.
- [ ] If automatic publishing is used, set `autoPublish=true` and allow only from trusted pipelines/tags.
- [ ] `waitUntil` matches what the pipeline needs to prove.
- [ ] Upload or validation success is never mistaken for publish success.
- [ ] Deployment ID and GAV are recorded in release logs.
- [ ] A `FAILED` handling workflow exists and re-uploading is blocked until prior deployments are checked.
- [ ] Post-`PUBLISHED` verification checks repository URLs and an independent consumer.
- [ ] A workflow exists to release a new version when a published artifact needs fixes.

## 15. Official References

- [Sonatype — Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin configuration, autoPublish, waitUntil, skipUpload, skipPublishing, and defaults.
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): publishingType, deployment ID, deployment states, publish, and drop.
- [Sonatype — Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): uploading bundles via Portal UI.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM, metadata, sources/Javadoc, checksum, and signature requirements.
- [Sonatype — Component Immutability](https://central.sonatype.org/publish/requirements/immutability/): rule against modifying or deleting public components.
- [Sonatype — Maven plugin release notes](https://central.sonatype.org/publish/publish-portal-maven/): plugin version changes and new options.

GAV, deployment name, and secret variable examples in this lesson are hypothetical. When releasing for real, pin a tested plugin version, use the authorized namespace/account, and cross-check Sonatype documentation before enabling autoPublish in pipelines.
