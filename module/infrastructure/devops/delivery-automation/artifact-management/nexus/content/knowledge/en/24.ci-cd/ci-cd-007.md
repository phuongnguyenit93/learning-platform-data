# Using Unique Versions and Controlling Concurrent Publishing Runs

> **Chapter:** CI/CD  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts in the build and release pipeline; including hosted/proxy/group repositories, Maven, npm, Docker registry, retention, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Design a unique version identity for each release and distinguish release versions from build/run IDs.
2. Prevent two concurrent pipelines from publishing the same coordinate/version.
3. Choose lock scopes matching the repository, package identity, and version.
4. Understand the race condition between checking artifact existence and uploading.
5. Design idempotent publishing, handle retries, and reconcile partially uploaded artifacts.
6. Apply immutable releases, staging/promotion, and readback verification.
7. Test two runners contending for the same version and safely handle lock expiration or pipeline cancellation.

## 1. Why Does Every Release Need a Unique Version Identity?

Artifacts are referenced by consumers using ecosystem identifiers. For Maven, identifiers are typically `groupId`, `artifactId`, `version`, and packaging/classifier; npm uses package name and version; NuGet uses package ID/version; Docker typically uses repository plus tag or digest.

If two pipeline runs publish the same identifier but produce different content, consumers can receive content depending on upload order, cache state, or repository policy. This breaks build reproducibility and complicates incident investigation.

Distinguish between:

| Identifier | Purpose | Should It Change on Retry? |
| --- | --- | --- |
| Release version | Public identifier pinned by consumers | No; must stay identical for the same release |
| Source revision | Commit/tag producing build inputs | No for the same release |
| Build/run ID | Identifies a single pipeline execution | Can differ between runs |
| Artifact digest | Identifies actual byte content | Changes only when content changes |
| Publication attempt ID | Identifies an upload/retry attempt | Can differ; does not replace release version |

For example: `payments-api:2.8.1` is the release version; `release-4812` is the CI run ID; SHA-256 or OCI digest identifies the generated content. Do not generate a new `2.8.1` for every retry just to avoid conflicts. If content changes, a new version/build identity is required per release policy.

## 2. Unique Version Rules by Ecosystem

Version policies must be defined before pipelines run:

| Format | Typical Identity | Notes |
| --- | --- | --- |
| Maven | `groupId` + `artifactId` + `version` + extension/classifier | Separate releases and snapshots; release versions need immutable policy |
| npm | package name + version | A package version is a release identifier; do not reuse versions for different content |
| NuGet | package ID + normalized version | Clients normalize versions; check if version exists before publishing |
| PyPI | project name + version + distribution filename | One release can include multiple wheels/sdists; per-file collisions must be managed |
| Go | module path + module version | Follow `/v2`+ major paths; do not alter content for the same module version |
| Docker/OCI | repository + tag; digest identifies content | Tags can be mutable; deployments should pin digests |
| Raw | repository + path in versioned layout | Organization must define immutable paths and collision policies |

Do not assume every format shares the same duplicate-rejection behavior. Nexus repository recipes, redeploy policies, client protocols, and editions/versions can differ. Version policies should be verified against the actual behavior of each hosted repository.

### 2.1. Generate the Version Once from the Release Source

Release versions should come from an authoritative source, such as a protected Git tag or an approved release manifest. All stages must consume that same value.

~~~bash
set -eu
RELEASE_VERSION="${CI_COMMIT_TAG:?release tag is required}"
case "$RELEASE_VERSION" in
  v[0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "Invalid release tag: $RELEASE_VERSION" >&2; exit 1 ;;
esac

printf 'Release version: %s\n' "$RELEASE_VERSION"
~~~

This is a sample check, not a full SemVer parser. Use version-aware libraries/tooling if policy requires prerelease/build metadata or specific normalization rules. Do not generate versions from individual runner clocks in a way that could cause two pipelines for the same release to generate two different names.

## 3. Race Condition When Two Pipelines Publish Simultaneously

A common mistake is executing this sequence:

1. Pipeline A searches Nexus and finds version `2.8.1` does not exist.
2. Pipeline B searches at the same time and also finds that version absent.
3. Both build or obtain different outputs.
4. Both upload the same coordinate/version.

This is a check-then-act race condition. The Search API reports observable state at query time; it is not a lock or compare-and-set operation on a coordinate. Two separate check requests cannot guarantee only one publisher is allowed to write.

~~~mermaid
sequenceDiagram
    participant A as Pipeline A
    participant N as Nexus
    participant B as Pipeline B
    A->>N: Search version 2.8.1
    B->>N: Search version 2.8.1
    N-->>A: Not found
    N-->>B: Not found
    A->>N: Upload 2.8.1 (digest A)
    B->>N: Upload 2.8.1 (digest B)
    Note over A,B: Both passed pre-check
~~~

The repository may reject the second write, allow redeploy, or partially process it depending on format/policy. Do not rely on that behavior as a global synchronization mechanism. Results must be tested against your Nexus version, repository configuration, and client.

## 4. Serializing Publication in CI

A simple and usually effective approach is ensuring only one release job executes concurrently within a conflict scope. Lock keys should be narrow enough that independent releases can still run in parallel.

Lock key pattern:

~~~text
publish:<nexus-instance>:<repository>:<format>:<package-coordinate>:<release-version>
~~~

Example:

~~~text
publish:nexus-prod:maven-releases:maven:org.example/payment-api:2.8.1
~~~

Locking solely by project name can unnecessarily serialize two different packages. Locking too broadly by repository reduces throughput. Locking too narrowly without coordinate/version lets two pipelines still contend for the same artifact.

### 4.1. GitHub Actions: concurrency Group

Illustrative example:

~~~yaml
jobs:
  publish:
    runs-on: ubuntu-latest
    concurrency:
      group: nexus-publish-${{ vars.NEXUS_REPOSITORY }}-${{ github.repository }}-${{ github.ref_name }}
      cancel-in-progress: false
    steps:
      - uses: actions/checkout@v4
      - name: Publish approved release
        run: ./ci/publish-release.sh
        env:
          NEXUS_PUBLISH_USER: ${{ secrets.NEXUS_PUBLISH_USER }}
          NEXUS_PUBLISH_PASSWORD: ${{ secrets.NEXUS_PUBLISH_PASSWORD }}
~~~

This is an example for GitHub Actions. `concurrency` groups manage runs sharing the same key within the GitHub Actions workflow/repository scope per platform semantics; it is not a distributed lock shared across multiple CI platforms or multiple independent repositories. If different pipelines can publish the same coordinate, an external shared lock scope or consolidation into one authoritative release workflow is needed.

### 4.2. GitLab CI: resource_group

~~~yaml
publish_release:
  stage: publish
  resource_group: "nexus-${CI_PROJECT_PATH_SLUG}-${RELEASE_VERSION}"
  script:
    - ./ci/publish-release.sh
~~~

`resource_group` serializes jobs sharing the same resource key within a GitLab project. If multiple projects can contend for the same coordinate on the same Nexus instance, a per-project key is insufficient; a locking mechanism scoped across all relevant publishers is required.

### 4.3. Jenkins: Lockable Resource

With the Jenkins Lockable Resources plugin, you can lock a resource by package/release key:

~~~groovy
lock(resource: "nexus-maven-org.example-payment-api-2.8.1") {
    sh './ci/publish-release.sh'
}
~~~

The plugin, resource names, and resource creation must be configured on the Jenkins controller. Locks in Jenkins only coordinate jobs using that same lock service; they do not prevent another publisher outside that scope.

## 5. Distributed Locks for Multiple Independent Pipelines

If multiple CI platforms, projects, or controllers can publish the same coordinate, use a shared-scope lock service or a single authoritative release coordinator.

A lock record should include:

- A normalized lock key by repository + format + package coordinate + version.
- Owner/run ID to identify which pipeline holds the lock.
- Lease/TTL so locks do not persist forever if a runner dies.
- Heartbeat/renewal for long-running jobs.
- Acquire/expire timestamps and audit logs.
- Safe release mechanism on success, failure, or cancellation.
- Fencing tokens or generation numbers if supported by the system, so an old publisher cannot continue writing after its lease expires.

### 5.1. Why Is TTL Alone Not Enough?

Suppose pipeline A holds a lock and pauses longer than the TTL; pipeline B acquires the lock after the lease expires. If A resumes running without knowing its lock was lost, A and B can still publish concurrently.

Fencing tokens solve this when the resource accepts tokens and rejects operations from owners with stale generations. Nexus Search/Upload endpoints do not generally provide a universal fencing protocol across all formats. Thus, a lock service can prevent most conflicts at the orchestration layer, but it does not automatically turn Nexus into a transactional compare-and-set store.

Reduce risk by:
1. Allowing only the publisher wrapper to retrieve publish credentials.
2. Checking lease/ownership immediately before upload operations.
3. Limiting execution duration and sending periodic heartbeats.
4. Never letting an old runner continue after lease loss; terminate the upload process.
5. Reading back and comparing digests after publishing.
6. Using Nexus repository policies that reject release redeploys where supported by the recipe.

## 6. Version Immutability and Redeploy Policy

For stable releases, the same coordinate/version/path should always map to the same content. If content must be fixed, create a new release version instead of replacing files at the old version.

In Nexus, redeploy behavior depends on the repository format and hosted repository configuration. Some Maven hosted repositories have deployment policies such as `Disable redeploy`, `Allow redeploy`, or `Read-only` (exact names and availability may vary by version/edition). Select the appropriate policy in your instance's UI and test with lab packages.

Operational recommendations:
- Release repositories: disable redeploy when compatible with workflows and clients.
- Snapshot repositories: allow updates per snapshot policy; never use snapshots as immutable release identities.
- Do not grant delete/edit permissions to regular publishers.
- If a published artifact must be fixed, release a new version and record a changelog/incident reference.
- For npm/NuGet/PyPI/Go/Docker/Raw, verify format-specific duplicate/version/tag semantics; do not assume Maven deployment policies apply to every format.

Repository policies are an additional defense layer. They do not replace CI locking and do not guarantee that multi-asset packages are always written as an atomic transaction.

## 7. Idempotent Publishing and Retry Handling

Idempotency means that when the same release job is re-run with the same release identity and the same content, the system reaches the same final state without creating different artifacts or overwriting with different content.

The publish wrapper should distinguish three cases:

| Case | Action |
| --- | --- |
| Version does not exist | Publish artifact and evidence |
| Version already exists, identical digest | Treat previous publish as succeeded; verify/readback and finish successfully per policy |
| Version already exists, different digest | Fail, quarantine/investigate; do not overwrite |

Do not treat every HTTP 409/400/5xx as "already published". Use the Search API or download the artifact to verify the exact component, assets, and digest. A network error after upload may leave the client unsure whether the server received everything.

### 7.1. Preflight and Reconciliation

Reference procedure:

1. Obtain the release version from the source of truth and lock the coordinate/version.
2. Compute the digest of the built artifact.
3. Search the hosted repository to see whether the coordinate already exists.
4. If absent, publish.
5. If present, download the relevant assets and compare digests.
6. Matching digest: record that a previous run published the same content, check evidence, and finish idempotently.
7. Different digest: stop and raise an alert; do not enable redeploy to retry.
8. Release the lock in a `finally`/cleanup path and save audit records.

Preflight searches remain useful to avoid redundant uploads, but they do not close the race window. Protection against concurrent publishing must come from serialization/locks and repository policies, not solely from searching.

## 8. Multi-Asset Uploads and Partial Publish States

A release format can consist of multiple files. For example, a Maven component has a POM, JAR, sources JAR, and checksums; a Python release has wheels for multiple platforms plus an sdist; a Docker image has a manifest/config/layers.

If an upload is interrupted after several files, the repository may hold a component missing some assets. Blind retries can:
- Be rejected because some assets already exist.
- Overwrite files if redeploy is enabled.
- Create a release with a manifest but missing binary, or vice versa.
- Cause Search API to see the component before consumers can fully use it.

To prevent partial publishes from becoming official releases:
1. Build all assets first, compute digests, and generate a manifest/release file list.
2. Verify local outputs contain all files before uploading.
3. Use staging repositories/workflows if supported by edition and format.
4. If staging transactions are unavailable, publish using a locked workflow and candidate state.
5. After upload, check the component and every mandatory asset.
6. Only promote or announce the release once all files and evidence are verified.

Do not assume a single multi-asset client upload call creates an atomic transaction on Nexus.

## 9. Staging, Candidates, and Promotion

For release workflows needing multi-step control, separate candidates from consumer releases:

~~~mermaid
flowchart TD
    A["Build once"] --> B["Generate version + manifest + digest"]
    B --> C["Acquire lock on coordinate/version"]
    C --> D["Publish to candidate/staging"]
    D --> E["Verify complete assets and evidence"]
    E --> F{"Approval/policy pass?"}
    F -->|No| G["Hold in quarantine or discard candidate per policy"]
    F -->|Yes| H["Promote to release hosted"]
    H --> I["Readback and verify digest"]
    I --> J["Publish release record"]
~~~

Nexus Repository staging capabilities and plugin support depend on edition/version and format. When atomic promotion is unavailable, design an explicit state machine and update release indexes/consumer pointers only after all artifacts are ready.

Maintain an immutable release manifest containing source commit, build ID, repository/path, version, and digest. Consumers should pin versions/digests rather than relying on mutable `latest` aliases.

## 10. Docker/OCI: Tags Are Not Digests

A Docker tag such as `service:2.8.1` is a label that can be updated depending on registry policy and push behavior. A digest like `sha256:...` identifies a content-addressed manifest.

For container releases:
- Lock pushes by registry/repository/tag if pipelines have multiple publishers.
- Record the digest returned after pushing.
- Verify pulling by digest from the Nexus registry endpoint.
- Deploy by digest when you need to guarantee the exact approved image bytes.
- Do not treat tag existence as proof that the tag points to the expected digest.

Post-publish example:

~~~bash
docker push docker.example.com/team/payments-api:2.8.1
docker buildx imagetools inspect docker.example.com/team/payments-api:2.8.1
~~~

Inspect output must be parsed by appropriate tooling to extract the digest; do not hard-code a single text format assumed stable across all Docker CLI versions. Record the digest in the release manifest and verify pulling by digest.

## 11. Observing and Handling Contending Pipelines

Logs for each publish should record:

- Lock key, owner/run ID, acquire/release timestamps, and lease renewals.
- Repository, format, package coordinate, release version.
- Source commit, toolchain/build ID.
- Asset list, sizes, and pre-publish digests.
- HTTP result or client result for each upload step.
- Search/readback results and post-download digests.
- Candidate/staging/promoted state.
- Reasons for lock timeouts, retries, conflicts, or manual overrides.

Never log credentials, bearer tokens, API keys, or Authorization headers.

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Two pipelines both see version absent | Check-then-act race | Use CI concurrency or distributed lock; do not rely solely on search |
| One publish gets 400/409 after another pipeline runs | Duplicate/version conflict or format behavior | Search component/assets and compare digests |
| Same version but different digests | Two different sources/builds claimed the same identity | Fail, quarantine, review tag/approval; do not overwrite |
| Retry rejected despite prior timeout | Server already received part or all of upload | Read back each asset, reconcile before retrying |
| Component appears but missing files | Multi-asset upload interrupted | Compare manifest/file list, proceed per repair policy or new version |
| Lock expires while runner still executes | Lease/heartbeat failure | Stop old publisher, check fencing/owner, reconcile Nexus |
| Two CI controllers still publish concurrently | Lock scope covers only one platform/project | Move to a shared coordinator/lock service |
| Docker tag changes digest | Mutable tag or another publisher pushed | Pin/verify digest; lock tag publishing |
| Release version redeployed | Repository policy allows it or overly broad permissions | Adjust policy/roles and audit |

### 11.1. Runbook When Version Contention Is Detected

1. Stop involved publishers or revoke publish capability per incident procedure.
2. Identify owner/run ID and source commit for each pipeline.
3. Search for the component and all assets by repository/coordinate/version.
4. Download key artifacts and compute digests; compare against each build output.
5. Check redeploy policy and upload timestamps of each asset.
6. Do not overwrite just to "make the pipeline green".
7. Select the rightful release based on approval/source provenance; if content cannot be reliably distinguished, cut a new version after investigation.
8. Record the incident/release record and fix lock scope/version source to prevent recurrence.

## 12. Lab Exercise: Two Runners Publishing the Same Maven Release

**Scenario:** Two CI runners can process the same Git tag `v2.8.1`. Both publish `org.example:payment-api:2.8.1` to `maven-releases` on Nexus.

### Task A — Reproduce the Race Condition in the Lab
1. Create two pipelines/run IDs A and B.
2. Have both run Search API before publishing and record the results.
3. Use a barrier in the test harness so both runners proceed together after both complete preflight.
4. Have A/B publish two lab artifacts with different digests to the same coordinate/version.
5. Record status codes, server logs, asset lists, and final digests.
6. Confirm actual behavior of the hosted repository under test; do not assume one Nexus version's behavior applies to every version.

### Task B — Enable Serialization
1. Create a lock key from Nexus instance + repository + Maven GAV.
2. Configure both pipelines to use the same lock service/key.
3. Re-run concurrently; only one runner may publish at a time.
4. The second runner, after acquiring the lock, must check whether the version already exists and compare digests.
5. If digests match, treat as an idempotent retry; if different, fail and require a release owner decision.

### Task C — Test Failure Recovery
1. Cancel a runner mid-upload of an asset.
2. Let a lock lease expire in the lab and observe the stale runner.
3. Verify the publisher wrapper stops uploading upon losing its lease.
4. Trigger a retry and reconcile existing components/assets.
5. Test with redeploy policy disabled and record how the client reports duplicates.
6. Perform readback from the group using a read-only identity.

### Acceptance Record

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Repository | `maven-releases` and redeploy policy |
| Coordinate | `groupId`/`artifactId`/`version` |
| Version source | Git tag/release manifest |
| Lock mechanism | CI concurrency or distributed lock |
| Lock key | Repository + coordinate + version |
| Owner/run ID | Pipeline A/B and lease details |
| Build identity | Commit SHA, toolchain, build ID |
| Artifact list | POM/JAR/classifiers and digests |
| Race test | Search results, upload results, final content |
| Retry test | Same digest / different digest behavior |
| Recovery | Partial upload, lock loss, reconciliation |
| Verification | Group readback, checksum/digest |

### Self-Assessment Questions
1. How does a release version differ from a build ID and a publication attempt ID?
2. Why must versions come from a single source of truth?
3. Between which two steps does a check-then-act race condition arise?
4. Why is the Search API not a distributed lock or compare-and-set?
5. Which components should a lock key contain?
6. How are GitHub `concurrency` or GitLab `resource_group` scopes limited?
7. Why do TTL locks require heartbeats and fencing when a runner might continue after lease expiry?
8. How does an idempotent retry differ from enabling redeploy?
9. What must be done when the same version already exists with a different digest?
10. Why are multi-asset uploads not necessarily atomic transactions?
11. How do Docker tags differ from digests?
12. How do you test two runners and prove only one publisher is allowed to announce a release?

## 13. Key Takeaways

- **A single release identity should map to only one content payload.** Release versions come from a source of truth such as an approved tag/manifest; build IDs and attempt IDs trace individual runs.
- Searching before publishing helps preflighting but does not prevent race conditions because two pipelines can both observe the version as absent.
- Serialize by Nexus instance + repository + format + package coordinate + version; choose CI concurrency or a distributed lock based on actual publisher scope.
- CI-level locks only coordinate jobs using that same mechanism. Multiple CI controllers/projects need a shared lock service/coordinator.
- TTL alone does not stop stale publishers from continuing; heartbeats, stopping on lease loss, and fencing (where supported by the resource) are needed.
- Keep stable releases immutable and disable redeploys per repository capabilities/policies; verify behavior separately for each format.
- Retries must be idempotent: if the version exists with the same digest, verify/reconcile; if the digest differs, fail and investigate—do not overwrite.
- Multi-asset uploads can end up partial. Only promote when all assets/evidence are complete and readback verification passes.
- Docker tags can be mutable; store and deploy by digest when content must be pinned.

## References

- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html)
- [Sonatype — Maven Deployment Policy](https://help.sonatype.com/en/maven-repositories.html)
- [Sonatype — Search API](https://help.sonatype.com/en/search-api.html)
- [Sonatype — Staging and Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html)
- [GitHub Actions — Control workflow concurrency](https://docs.github.com/actions/using-jobs/using-concurrency)
- [GitLab CI/CD — Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [Jenkins — Lockable Resources plugin](https://plugins.jenkins.io/lockable-resources/)
- [OCI Image Specification — Descriptors and digests](https://github.com/opencontainers/image-spec/blob/main/descriptor.md)
