# Coordinate runs to avoid concurrently publishing the same coordinate

In CI/CD, multiple events can trigger releases nearly simultaneously: two tags created in succession, a maintainer clicking rerun on a workflow, two pipelines processing the same release, or a job retrying after a disconnect. If multiple jobs upload the same Maven coordinate together, they can create two deployments for the same version, overwrite SNAPSHOT metadata, or race to update repository state.

For fixed releases, the problem is more severe: Maven Central treats published components as immutable. One run might publish `com.acme.platform:date-utils:1.2.0`, while another run uses the same GAV but contains different bytes. In that case, you cannot fix it by overwriting the same version. The pipeline must coordinate by coordinate and store evidence to know how far a release has progressed.

This lesson belongs to the **CI/CD Integration** chapter in the Maven Central artifact management module. The module guides the workflow of consuming and publishing JVM libraries, from GAV identification, namespace verification, POM preparation, and artifact signing to verifying releases using Maven, Gradle, and CI/CD.

After this lesson, you can:

- Identify race conditions when multiple workflows publish the same GAV simultaneously.
- Design concurrency locks by repository and `groupId:artifactId:version` coordinate.
- Combine concurrency locks with a release ledger and idempotency controls.
- Configure GitHub Actions, GitLab CI, or Jenkins to serialize the publish step.
- Coordinate multi-module/BOM releases as a single release set.
- Handle retries, timeouts, and unknown states without blindly re-uploading.

## 1. Race condition when two pipelines publish together

Suppose two workflows are triggered nearly simultaneously for the same coordinate:

```text
Workflow A                         Workflow B
-----------                         -----------
Build date-utils 1.2.0             Build date-utils 1.2.0
Prepare bundle A                   Prepare bundle B
Upload bundle A                    Upload bundle B
Portal processes A                 Portal processes B
Publish A                          Publish B
       \                             /
        \                           /
         same GAV, two deployments
```

The two workflows may differ in:

- Source commit or tag contents.
- Dependencies resolved at build time.
- Plugin/compiler versions or environment variables.
- POM metadata generated from Git info.
- Artifacts signed or packaged from two different workspaces.

Consequences depend on the repository and timing:

| Scenario | Risk |
|---|---|
Two jobs submit the same release GAV | Creates duplicate deployments, one job is rejected, or status becomes hard to reconcile |
Two jobs use the same GAV but different bytes | Cannot determine which artifact is the intended release; published releases cannot be overwritten |
Two jobs publish SNAPSHOT | Concurrently update snapshot metadata; consumers may receive builds out of expected order |
Job retries after timeout | First upload may have succeeded even though client received no response; retry may create a second deployment |
Parallel multi-module publish | BOM may be published before some modules it manages are ready |

The problem is not merely two commands running at once. The pipeline needs to know **which coordinate is currently reserved, which contents are permitted for release, and what state the previous run ended in**.

## 2. Choosing lock scope by coordinate

For Maven, the basic coordinate is:

```text
groupId:artifactId:version
```

Example:

```text
com.acme.platform:date-utils:1.2.0
```

The coordination lock should include both the target repository/destination and the coordinate:

```text
central-release:com.acme.platform:date-utils:1.2.0
```

Adding the repository/destination name helps prevent accidental locking conflicts across independent environments or repositories. For an artifact with multiple classifiers such as the main JAR, sources JAR, and Javadoc JAR, they typically belong to the same release GAV; locking by GAV protects the entire file set of the component.

| Scope | Lock example | When appropriate |
|---|---|---|
One GAV | `central:com.acme.platform:date-utils:1.2.0` | Artifacts released independently |
One release set | `central:acme-platform:2.4.0` | BOM and multiple modules must be uploaded/published in the same wave |
Entire project repository | `central:acme-platform-release` | Small project wanting to simplify coordination before optimizing parallelism |

Locking by GAV allows two different artifacts to release in parallel. Broader locks reduce parallelism but make it easier to guarantee consistency of a release set. Choose the scope based on dependency relationships between components, not solely on pipeline speed.

If a bundle contains a BOM along with multiple modules, protect the entire release set. You can use a single release-set lock or reserve all GAVs in one atomic operation. If separate locks must be acquired, sort coordinates in a fixed order before acquiring to avoid deadlocks.

## 3. Concurrency lock and release ledger are two separate layers

A **concurrency lock** prevents two jobs from entering the publish critical section at the same time. A **release ledger** records reserved coordinates, artifact digests, and release states. Both are needed.

A lock alone does not guarantee idempotency:

1. Job A acquires the lock, publishes GAV `1.2.0`, and releases the lock.
2. Job B was waiting to acquire the lock afterward.
3. Job B acquires the lock and can still run publish again for the same GAV.

The lock prevented concurrent uploads, but did not prevent a subsequent duplicate publish. The release ledger solves this by checking state before uploading.

### Release ledger model

The ledger can be stored in a database, release service, or storage system supporting atomic writes. A minimal record:

| Field | Meaning |
|---|---|
`repository` | Target publish destination, e.g. Central Portal |
`group_id` | Maven groupId |
`artifact_id` | Maven artifactId |
`version` | Maven version |
`source_ref` | Source tag/commit |
`artifact_digest` | Digest of the bundle or artifact manifest |
`state` | Internal coordination state |
`deployment_id` | Deployment ID returned by Central Portal |
`created_at`, `updated_at` | Creation/update timestamps |
`owner_run_id` | Workflow/job currently holding processing ownership |

A unique constraint on `(repository, group_id, artifact_id, version)` ensures at most one reservation exists per coordinate. For multi-module releases, create a release-set record and component records within the same transaction if the database supports it.

### Suggested ledger states

| Internal state | Meaning | Next action |
|---|---|---|
`RESERVED` | A job has claimed permission to release the coordinate | Only owner run may proceed |
`BUILT` | Artifact and digest are finalized | Compare against release request |
`UPLOADING` | Uploading bundle | Disallow other jobs from uploading the same coordinate |
`UPLOADED` | Has deployment ID | Poll deployment, do not re-upload |
`VALIDATED` | Portal validation passed | Await approval or auto-publish |
`PUBLISHING` | Publishing in progress | Continue monitoring |
`PUBLISHED` | Release is public and post-verified | Retries with same digest can return idempotent result |
`FAILED_RETRYABLE` | Error identified as retryable | Retry under same reservation and same digest |
`FAILED_FINAL` | Error requires changing content/config or investigation | Block automatic retry |

These states are an illustrative internal model, not Central Publisher API state names. Store `deploymentState` returned by Portal separately for reconciliation.

### Idempotency rules

When a job requests to publish:

1. Compute the digest for the finalized bundle/artifact manifest.
2. Reserve the coordinate via an atomic operation.
3. If no record exists, create the reservation and attach the owner run.
4. If the record is already `PUBLISHED` and the digest matches, return the published result; do not re-upload.
5. If a record already exists with a different digest, reject and require a new version.
6. If the record is currently `UPLOADING`, `UPLOADED`, or `PUBLISHING`, the new job waits or reads status; do not start an independent upload.
7. If the previous state is unknown due to timeout, query Portal using the deployment ID or reconcile the repository before deciding to retry.

For fixed releases, the same GAV with a different digest must be treated as an error requiring investigation. Never use “last writer wins” for release artifacts.

## 4. Coordinated publish flow

```text
Protected tag / approved release
                  |
                  v
         Build + test + sign
                  |
                  v
      Finalize bundle and SHA-256
                  |
                  v
      Acquire lock by GAV/set
                  |
                  v
     Reserve/check release ledger
             /           \
     Already PUBLISHED   Not yet released
      same digest             |
          |                   v
     Skip upload         Upload once
                              |
                              v
                     Save deployment ID
                              |
                              v
                     Poll Portal status
                              |
                 +------------+------------+
                 |                         |
              FAILED                   VALIDATED
                 |                         |
       Save error, stop         Approval / auto policy
                                           |
                                           v
                                      PUBLISHING
                                           |
                                           v
                                       PUBLISHED
                                           |
                                           v
                              Post-verify + ledger
                                           |
                                           v
                                      Release lock
```

The lock must be held throughout the critical section: checking the ledger, uploading, recording the deployment ID, monitoring the outcome, and updating the final state. If you only lock the upload command and release the lock before saving the deployment ID, another job could slip into that gap.

For workflows requiring long Portal wait times, you can use a lease lock with periodic renewal. The lease needs a fencing token or owner token so an old job whose lease expired cannot continue writing states after a new job takes ownership. Do not use a lease shorter than upload/publish duration without heartbeat and fencing.

## 5. GitHub Actions configuration

GitHub Actions supports `concurrency` at the workflow or job level. The example below uses a shared group per tag so release workflows for the same tag in the repository do not publish concurrently:

```yaml
name: Publish Maven artifact

on:
  push:
    tags:
      - "v*"
concurrency:
  group: central-release-${{ github.ref_name }}
  cancel-in-progress: false

jobs:
  publish:
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.ref }}

      - name: Verify tag matches project version
        run: ./ci/verify-release-coordinate.sh $GITHUB_REF_NAME

      - name: Build and verify
        run: ./mvnw --batch-mode clean verify

      - name: Publish through release gate
        run: ./ci/publish-with-ledger.sh
        env:
          CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
```

The concurrency group in the example uses a common prefix and tag name, so workflows in the same repository releasing the same tag share one lock. If the same GAV can be released from multiple tags or multiple repositories, normalize the lock by verified GAV and use a shared release ledger/lock service; do not take coordinates directly from unverified inputs. Secrets are referenced via GitHub Secrets.

Notes on GitHub concurrency:

- Only one run in the same concurrency group executes at a time.
- `cancel-in-progress: false` preserves the running job when a new run arrives.
- GitHub can replace a pending run with a newer pending run; FIFO ordering is not guaranteed across all runs.
- A concurrency group is not a release ledger and does not detect two runs with different digests if they run sequentially.
- If multiple repositories need to lock a shared coordinate, single-repository concurrency is insufficient; use a shared release service/database.

If a workflow publishes a release set containing a BOM and multiple modules, use a release-set level group, e.g., `central-acme-platform-2.4.0`, rather than locking only the first module.

## 6. GitLab CI configuration with resource_group

GitLab CI has `resource_group` to serialize jobs sharing a resource. Example:

```yaml
publish_release:
  stage: deploy
  image: maven:3.9-eclipse-temurin-17
  rules:
    - if: '$CI_COMMIT_TAG'
  resource_group: "central-$GROUP_ID-$ARTIFACT_ID-$CI_COMMIT_TAG"
  script:
    - ./mvnw --batch-mode clean verify
    - ./ci/publish-with-ledger.sh
  variables:
    GIT_STRATEGY: fetch
  environment:
    name: maven-central
```

In practice, `GROUP_ID` and `ARTIFACT_ID` must be declared in project/group variables or read from verified metadata. Do not allow caller-supplied values without reconciling against the POM.

`resource_group` serializes jobs sharing the same resource group within a GitLab project scope. You can configure the resource group's process mode via API to control job processing order; the default ordering should not be assumed to be FIFO. If coordination across multiple GitLab projects is needed, use a shared lock service or release ledger.

Protected tags, protected environments, and protected variables must be configured together so only approved release pipelines can access the Central token.

## 7. Jenkins configuration with Lockable Resources

Jenkins can use the Lockable Resources Plugin to lock by coordinate:

```groovy
pipeline {
    agent any

    parameters {
        string(name: 'GROUP_ID', defaultValue: 'com.acme.platform')
        string(name: 'ARTIFACT_ID', defaultValue: 'date-utils')
        string(name: 'VERSION', defaultValue: '1.2.0')
    }

    stages {
        stage('Build and verify') {
            steps {
                sh './mvnw --batch-mode clean verify'
            }
        }

        stage('Publish') {
            steps {
                script {
                    def resourceName = 'central-' + params.GROUP_ID + '-' + params.ARTIFACT_ID + '-' + params.VERSION
                    lock(resource: resourceName) {
                        withCredentials([
                            usernamePassword(
                                credentialsId: 'central-portal-token',
                                usernameVariable: 'CENTRAL_TOKEN_USERNAME',
                                passwordVariable: 'CENTRAL_TOKEN_PASSWORD'
                            )
                        ]) {
                            sh './ci/publish-with-ledger.sh'
                        }
                    }
                }
            }
        }
    }
}
```

The credential name `central-portal-token` is an illustrative ID in Jenkins Credentials. Ensure the Lockable Resources plugin is installed and permissions to create/reserve resources are restricted. If dynamic resources are not pre-declared, check plugin policy and resource configuration per the Jenkins documentation in use.

For a Jenkins controller running multiple agents, locks must be managed centrally by the plugin; do not use local file locks on an agent because two agents may not share a filesystem.

## 8. Combining Maven and Gradle with a shared release gate

CI concurrency is only the outer layer. Both Maven and Gradle should invoke the same release gate to enforce identical reservation, digest, and state rules.

### Maven

```sh
./mvnw --batch-mode clean verify
./ci/create-release-bundle.sh
./ci/publish-with-ledger.sh \
  --repository central \
  --group-id com.acme.platform \
  --artifact-id date-utils \
  --version 1.2.0 \
  --bundle build/release/central-bundle.zip
```

### Gradle

```sh
./gradlew clean check
./gradlew publishToMavenLocal
./ci/create-release-bundle.sh
./ci/publish-with-ledger.sh \
  --repository central \
  --group-id com.acme.platform \
  --artifact-id date-utils \
  --version 1.2.0 \
  --bundle build/release/central-bundle.zip
```

The scripts in the examples represent an internal release gate interface, not built-in Maven or Gradle commands. The goal is for all build tools to share one lock and ledger mechanism; do not create two independent publishing paths with differing policies.

If Central Publishing Maven Plugin or a Gradle publishing plugin performs the upload itself, place the upload task/command inside the lock region and integrate ledger writes before/after the task. Never run two publishers in parallel for the same publication.

## 9. Handling retries and timeouts safely

The hardest failure is a client timeout after uploading but before receiving the deployment ID. It is not immediately knowable whether the server received the bundle. If the pipeline immediately re-uploads, it could create a second deployment.

Recovery procedure:

1. Mark the ledger `UPLOAD_OUTCOME_UNKNOWN`; do not delete the reservation.
2. Inspect saved HTTP/client logs and look for a deployment ID if the response recorded one.
3. If a deployment ID exists, call Publisher API status to reconcile.
4. If no ID exists, inspect Central Portal by timestamp, deployment name, and PURLs if possible.
5. If Portal received the bundle, attach the deployment ID to the ledger and continue polling; do not re-upload.
6. Retry uploading only when it is confirmed the previous request did not create a deployment.

Do not treat a timeout as proof that the upload failed. Likewise, do not treat a canceled client job as proof that Portal stopped processing.

### Retry classification

| Error | Action |
|---|---|
HTTP timeout after sending body | Unknown state; reconcile Portal first |
HTTP 401/403 | Do not retry repeatedly; fix token/permissions |
Validation `FAILED` | Fix artifact/POM/signature, create new bundle and new version if release GAV content was already used |
Portal `PUBLISHING` | Continue polling; do not re-upload |
Portal `PUBLISHED` | Mark ledger complete; retries with same digest return idempotent result |
Network error before sending request | Can retry with backoff if client proves request was not sent |
HTTP 5xx | Reconcile deployment first; retry with backoff and bounded attempts |

For fixed releases, do not modify the bundle after signing. If the digest differs from the reserved record, halt and create a new version per versioning policy. For SNAPSHOTs, the same version can change by design, yet metadata updates should still be serialized with digest/build timestamps recorded for traceability.

## 10. Coordinating multi-module and BOM releases

A platform release may contain:

```text
com.acme.platform:acme-platform-bom:2.4.0
com.acme.platform:acme-core:2.4.0
com.acme.platform:acme-json:2.4.0
com.acme.platform:acme-http:2.4.0
```

If each module is uploaded independently and published immediately, consumers might see the BOM before the JARs are public. A safer approach is creating a release set:

1. Build and test the entire reactor/project.
2. Finalize GAVs and digests for each component.
3. Reserve a release-set ID along with the GAV list in one transaction.
4. Create one bundle containing the BOM and modules belonging to the same release.
5. Upload the bundle once and store the deployment ID.
6. Wait for validation across all components.
7. Review the PURL list and publish the deployment.
8. Post-verify the BOM and each module after publishing.
9. Mark the release set complete in the ledger.

If the repository/publisher does not support one atomic bundle for the entire release set, enforce a clear dependency order: publish the modules first, verify they are downloadable, and only then publish the BOM referencing them. Never let the BOM become a public entry point before its managed dependencies exist.

For multiple GAV locks, using a single release-set lock is usually simpler than acquiring individual locks. If individual locks are unavoidable, sort lock keys by GAV string before acquiring, hold all until the release set reaches its terminal state, and release in reverse order.

## 11. Protecting trigger sources and publish permissions

Concurrency locks do not replace access control. A release pipeline should:

- Run only from protected tags or approved workflows.
- Verify the tag matches the exact version in the Maven POM/Gradle project.
- Never grant publishing tokens to pull requests from forks or untrusted branches.
- Use environment approvals or protected environments for the publishing step.
- Separate build/test permissions from publish permissions; builds do not need Central credentials.
- Restrict permissions to modify workflows, secrets, and release tags.
- Record commit, tag, digest, deployment ID, and approver.
- Never print tokens, private keys, passphrases, or settings files with credentials to logs.

If using reusable workflows or a centralized release service, verify the caller repository is allowed to invoke the workflow and authorized to request publishing for the corresponding coordinates. Do not trust `groupId`, `artifactId`, `version` inputs unless reconciled against the POM and built artifacts.

## 12. Common errors

| Symptom | Possible cause | Mitigation |
|---|---|---|
Two jobs upload the same GAV almost simultaneously | Missing concurrency group/lock by coordinate | Add locking at repository + GAV or release-set level |
Job B runs after A and re-uploads the same release | Only lock exists, no ledger/idempotency | Check ledger; skip if same digest already published, fail if different digest |
Retry creates a second deployment | Previous upload timed out but server received it | Reconcile deployment ID/status before re-uploading |
GitHub pending run disappears | Concurrency group keeps only one pending run and newer replaces older | Do not use concurrency as a durable release queue; use a release ledger/queue |
Two repos publish the same GAV | Lock scope limited to one repo/project | Use a shared lock service/database across all publishers |
BOM becomes public before modules | Component-by-component publish without release-set gate | Bundle together or publish dependencies before BOM |
Old job continues writing ledger after lease expires | No fencing token/owner validation | Use fenced leases and validate owner before every transition |
SNAPSHOT consumers receive unexpected metadata | Multiple publishers write same snapshot version | Serialize publishes, avoid parallel metadata writes, and record digests |
Workflow runs wrong version | Tag and POM/Gradle version mismatch | Verify release coordinates before acquiring/publishing |
Lock held forever after crash | No timeout/lease/owner recovery | Use heartbeat leases and state reconciliation procedure |

## 13. Pipeline design checklist

### Before publish

- [ ] Triggers accept only protected release tags/branches.
- [ ] Version in tag matches version in POM/Gradle.
- [ ] Build, tests, metadata, and signatures complete prior to upload.
- [ ] Bundle finalized with SHA-256 manifest.
- [ ] Lock key includes repository and GAV or release-set ID.
- [ ] Release ledger reserves coordinates atomically.
- [ ] Digest compared against any existing release records.

### During publish

- [ ] Only the owner run holding the lock is permitted to upload.
- [ ] Deployment ID saved immediately after upload response.
- [ ] Timeouts transition to unknown outcome state for reconciliation.
- [ ] Portal status polled until terminal state.
- [ ] Other jobs for the same coordinate cannot upload independently.
- [ ] Multi-module release sets verified for all components prior to publish.

### After publish

- [ ] Deployment reaches `PUBLISHED`.
- [ ] Artifacts re-downloaded and hashes match manifest.
- [ ] Signatures verified with trusted fingerprint.
- [ ] Consumer smoke test resolves the exact GAV.
- [ ] Ledger records `PUBLISHED`, deployment ID, digest, tag, and commit.
- [ ] Lock released only after terminal state is recorded.
- [ ] Retries with the same digest return idempotent results; differing digests are rejected.

## 14. Self-check exercises

**Exercise 1.** Two workflows both publish `com.acme.platform:date-utils:1.2.0`. Is adding only a concurrency group enough to prevent the second run from re-publishing after the first finishes?

**Answer:** No. Concurrency only serializes simultaneous runs. A release ledger or reservation with a unique constraint is needed to detect that the GAV is already `PUBLISHED`; skip if the digest matches, fail if it differs.

**Exercise 2.** Central Portal upload times out after the client sends the bundle. Should the upload command be re-run immediately?

**Answer:** No. The server may have received the bundle while the client lost the response. Keep the reservation, look up the deployment ID/status in Portal, and retry only after confirming the previous request created no deployment.

**Exercise 3.** GitHub Actions uses `cancel-in-progress: false`. Does that guarantee all pending releases run in creation order?

**Answer:** No. GitHub concurrency keeps only one running run and one pending run; a newer pending run can replace an older pending run. If a durable FIFO queue is needed, use a dedicated release queue or ledger.

**Exercise 4.** A BOM and three modules are published as four independent deployments. How do you avoid consumers seeing the BOM before the modules?

**Answer:** Combine the BOM and modules into a single release bundle if the workflow supports it; otherwise, publish and post-verify the modules first, then publish the BOM. Coordinate with a release-set lock.

**Exercise 5.** Two runs for the same GAV have different digests, and the first is already `PUBLISHED`. Should the second run be allowed to upload to “update” it?

**Answer:** No. Fixed releases on Maven Central are immutable. Reject the second run and release a new version per versioning policy.

## 15. Recommended operational workflow

1. **Authenticate trigger source.** Accept only protected and approved release tags/workflows.
2. **Verify coordinates.** Reconcile GAV in POM/Gradle with the tag and workflow inputs.
3. **Build once.** Test, package, sign, and generate the manifest digest for an immutable bundle.
4. **Acquire lock.** Lock by repository + GAV or release set.
5. **Reserve ledger.** Check existing records, digests, and states; reject conflicting contents.
6. **Upload once.** Save the deployment ID immediately upon response.
7. **Monitor Portal.** Poll validation/publishing; do not re-upload while processing.
8. **Publish and post-verify.** Confirm `PUBLISHED`, hashes/signatures, and consumer resolution.
9. **Commit ledger.** Record terminal state, digest, deployment ID, tag, commit, and approval.
10. **Release lock.** Release only after the state is recorded; retries using the same digest must be idempotent.

## References

- [GitHub Actions — Control workflow concurrency](https://docs.github.com/en/actions/using-jobs/using-concurrency)
- [GitLab CI — Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [Jenkins — Lockable Resources Plugin](https://plugins.jenkins.io/lockable-resources/)
- [Sonatype — Central Publisher Portal API](https://central.sonatype.org/publish/publish-portal-api/)
- [Sonatype — Publishing requirements and immutability](https://central.sonatype.org/publish/requirements/)

Safe release coordination requires both **serialization** and **idempotency**. Locks prevent two jobs from writing the same coordinate simultaneously; ledgers determine which contents already processed the GAV and prevent retries from releasing a different build under the same version. For multi-module releases, manage the entire release set so the BOM and libraries become public consistently.
