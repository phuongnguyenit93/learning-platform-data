# Evaluating Retries When Publication Results Are Unclear

## 1. Problem: Pipeline Reports Failure, Yet the Artifact May Already Be Stored

In a build and release workflow with **Sonatype Nexus Repository**, a CI job typically builds an artifact, runs tests, and publishes it to a **hosted** repository. The Maven Deploy Plugin can send JAR/POM files; Gradle <code>maven-publish</code> sends publications; npm publishes packages; Docker/OCI pushes image manifests and layers. Nexus persists metadata in its database and payloads in its blob store, then returns an HTTP response to the client.

A tricky incident occurs when **the client never receives the final outcome**. For example, CI finishes sending the JAR to Nexus, but the connection through a reverse proxy drops right before the HTTP response arrives. The job ends with a timeout or error code, even though Nexus may have saved the content successfully.

**You cannot conclude "publish failed" solely because the client command returned a non-zero exit code when server state is unconfirmed.** Retrying blindly can produce duplicate artifacts, alter snapshot metadata, overwrite tags, or collide with no-redeploy policies. Conversely, failing to retry when the upload genuinely never succeeded leaves the pipeline missing an artifact.

Lesson objectives in the **Publishing Workflow** chapter:

1. Distinguish known-cause errors from **indeterminate publication results**.
2. Understand why HTTP-level retries and **business-level idempotency** are not synonymous.
3. Verify state on the **exact hosted repository**, exact artifact, and exact checksum/digest before deciding.
4. Establish decisions to **accept success, safely retry, halt for investigation, or report a conflict**.
5. Apply these rules to Maven/Gradle releases, Maven snapshots, npm packages, and Docker/OCI images.
6. Build CI/CD workflows with logging, bounded retries, and protection against mis-releases or automatic data overwrites.

> **Most important rule:** When the outcome is unclear, **read and verify Nexus-side state before sending another write command**. A matching artifact name is not enough: verify identity, version, and the **content bytes** of that exact build.

## 2. How Does "Unclear Result" Differ from "Confirmed Failure"?

A publish operation does not have just two states—"success/failure"—from CI's viewpoint. Distinguish **client-observed status** from **server-committed state**.

| Client observation | What might the server have done? | Safe conclusion |
|---|---|---|
| HTTP success and client received full response | API-confirmed operation likely completed | Record result and perform post-publish readback |
| Client timeout waiting for response | Request may or may not have been processed | **UNKNOWN**: verify from server |
| TCP reset/disconnect after uploading data | Server may have written content before connection broke | **UNKNOWN** |
| Reverse proxy returns HTTP 502/504 | Backend may have committed while proxy missed response in time | **UNKNOWN**; check Nexus and proxy |
| HTTP 500/503 from publish path | Failure may have occurred before, during, or after metadata/blob writes | **UNKNOWN** until state is checked |
| HTTP 401/403 received cleanly | Request rejected due to authentication/authorization per endpoint | Usually deterministic error; fix credentials/roles, do not retry blindly |
| HTTP 400 from version/layout policy | Invalid data or repository policy mismatch | Fix configuration/version; do not retry unchanged request |
| HTTP 409 or "artifact already exists" | Conflict or overwrite-blocking policy | Inspect existing artifact before deciding |
| HTTP 429 / Retry-After | Rate-limited or gateway throttled | Assess how far request progressed; read state before retrying |

HTTP status codes vary by format, Nexus version, plugin, reverse proxy, and access path. **A 5xx code does not prove data was rolled back**, and HTTP 409 on a CI retry **does not prove the first attempt failed**. Define the **postcondition** of publishing: content accepted, stored in the exact repository, and downloadable back.

### Three Possible Server Outcomes

~~~mermaid
sequenceDiagram
    participant CI as CI / Publisher
    participant PX as Proxy / Gateway
    participant NX as Nexus Repository
    participant BS as DB & Blob Store
    CI->>PX: Upload artifact
    PX->>NX: Forward request
    NX->>BS: Write metadata / payload
    alt Saved successfully, response reaches client
        BS-->>NX: Written
        NX-->>PX: HTTP success
        PX-->>CI: HTTP success
    else Saved successfully, response lost
        BS-->>NX: Written
        NX--xPX: Response lost / timed out
        PX-->>CI: Timeout or gateway error
    else Write incomplete
        NX-->>PX: Error or no response
        PX-->>CI: Error / timeout
    end
~~~

This is a **logical diagram**, not describing exact internal transactions of every Nexus version. A single publish can span **multiple requests** (JAR, POM, metadata, sources, checksums, manifest/layers). Some files succeeding does not mean **the entire publication** completed.

## 3. Why Is Retrying Not Automatically Safe?

Retrying means replaying an operation after a transient failure. However, "sending the exact same request again" has two distinct dimensions:

- **Method/transport idempotency:** HTTP <code>PUT</code> is designed with idempotent semantics for a target resource, yet that **does not guarantee** every registry implementation or multi-request publication produces identical side effects.
- **Business-level idempotency:** after one or more executions, repository state and the release still reflect **a single publishing intent**, without swapping binaries, leaving partial state, or violating policies.

For example, a Maven snapshot pipeline re-running <code>deploy</code> may generate a new timestamped snapshot and update <code>maven-metadata.xml</code>. A Docker push may repoint a tag to a new manifest. Reusing a logical version or tag does not guarantee immutable bytes or publish history.

### Typical Risks of Blind Retries

| Risk | Illustrative case | Consequence |
|---|---|---|
| **Duplicate artifact** | First upload succeeded; retry repeats it | Rejected by redeploy policy or creates extra versions |
| **Overwriting a release** | Hosted allows redeploy and same version is rebuilt | Breaks immutability and reproducibility |
| **Unintended new snapshot** | Re-running Maven/Gradle build + deploy | Metadata points to new snapshot timestamp |
| **Overwriting a Docker tag** | Tag like <code>staging</code> repushed from a different image | Consumers pull an image different from the tested one |
| **Concurrent publish collision** | Two CI runs publish the same GAV/version simultaneously | Outcome depends on finish order; unclear ownership |
| **Incomplete publication** | JAR saved, while POM or sources/Javadoc failed | Consumers resolve wrongly, missing dependencies or docs |
| **Resource exhaustion** | Continuous retries while storage/database is degraded | Amplifies load, worsening the Nexus outage |

**Design rule:** if a workflow allows retries, identify the **publishing intent** with an explicit key such as repository + package coordinate/version + CI run/commit + checksum/digest. Never use just a "tag/latest" as identity proof.

## 4. Classifying Errors by Decision Action

A good runbook does not map every non-zero exit code to one action. Group them into four categories:

| Category | Signals | Preferred action |
|---|---|---|
| **Deterministic config errors** | Bad credentials, missing permissions, wrong repository URL, disallowed version policy | **Stop**, fix root cause, then run a controlled new execution |
| **Ambiguous outcomes** | Timeout, 502/504, connection reset, certain 5xx errors | **Read back** from hosted, check logs and checksum before retrying |
| **Content conflicts** | Same GAV/version exists with a different checksum | **Stop and report conflict**; never overwrite |
| **Isolated transient errors** | Gateway overload, 429, brief DB/network blip with confirmed non-commit at target | **Bounded** retry, backoff with jitter, re-verify after each attempt |

Never treat a <code>404</code> from a read request as definitive proof an artifact is absent: the client might hit the wrong URL, wrong group, lack permissions, or encounter lagging search indexes or inconsistent state. For private resources, some systems intentionally mask resources with indistinguishable statuses. Before deciding "absent," confirm **exact hosted repo + valid read credentials + exact asset path**, checking server logs and metadata state when needed.

## 5. Decision Workflow Before Retrying

~~~mermaid
flowchart TD
    A["Publish returns error / lost response"] --> B["Record CI run, GAV/tag, repository, checksum, request logs"]
    B --> C{"Deterministic auth, policy, or config error?"}
    C -- "Yes" --> F["Stop, fix root cause, no blind retry"]
    C -- "No / unsure" --> D["Read back from exact hosted with proper permissions"]
    D --> E{"Downloadable and matches checksum/digest?"}
    E -- "Yes, all assets" --> S["Mark verified publish success; no retry"]
    E -- "Exists but differs" --> X["Stop: content conflict; investigate owner/version"]
    E -- "No / missing data" --> G{"Confirmed uncommitted or safe recovery path?"}
    G -- "No" --> U["UNKNOWN: preserve evidence, isolate, escalate manually"]
    G -- "Yes" --> H{"Retry permitted by policy and budget?"}
    H -- "No" --> U
    H -- "Yes" --> R["Bounded retry, backoff + jitter, same immutable inputs"]
    R --> D
~~~

The safe stopping point is **UNKNOWN** whenever evidence is insufficient. Automatically "deleting and redoing" in that state can wipe another pipeline's output or break references already in use by consumers.

### State Table Pipelines Should Record

| Internal state | Condition | Decision |
|---|---|---|
| <code>VERIFIED_SUCCESS</code> | All required assets read back; checksum/digest matches build; metadata valid | Accept publish; advance to next quality gate |
| <code>VERIFIED_ABSENT</code> | Reliable evidence request was not committed, no artifact exists, no active write | Eligible for policy-governed retry |
| <code>PARTIAL</code> | Some assets exist, publication incomplete | Stop and apply approved repair/re-publish procedure |
| <code>CONTENT_CONFLICT</code> | Same identity already exists with different content | Stop; never redeploy/overwrite |
| <code>UNKNOWN</code> | Insufficient permissions, missing logs, unreadable backend, or concurrent writers | Stop automation; notify owner |
| <code>CONFIG_ERROR</code> | Confirmed auth, path, version policy, or configuration failure | Fix config; never retry unchanged |

<code>VERIFIED_ABSENT</code> must rely on multiple context-appropriate signals; an empty Search API result right after upload is **insufficient** to set this state.

## 6. Preparing Evidence Before Release

To verify after a timeout, pipelines need data captured **before publishing begins**, not just the final error log.

| Evidence | Example | Purpose |
|---|---|---|
| **Package identity** | <code>com.example:catalog-api:2.4.0</code> | Identify the exact release to inspect |
| **Target repository** | <code>maven-releases</code> (hosted) | Avoid checking wrong group/proxy |
| **Build identity** | Full Git SHA + CI run ID | Distinguish builds sharing a version |
| **Actual files** | JAR, POM, sources, Javadoc, npm tarball, OCI manifest | Define scope of a publication |
| **Digests** | JAR SHA-256; npm integrity; OCI manifest digest | Verify bytes were not altered |
| **Timestamps** | Start/last-received time, failure time | Correlate CI, reverse proxy, and Nexus logs |
| **Publisher identity** | Service account/role name | Verify permissions and ownership |
| **Retry state** | Attempt ID and attempt count | Prevent multiple writers publishing concurrently |

Example publish intent saved in redacted CI artifacts/logs:

~~~yaml
publish_intent:
  id: "catalog-api-2.4.0-ci482"
  ci_run: "482"
  git_commit: "FULL_COMMIT_SHA"
  repository: "maven-releases"
  package: "com.example:catalog-api:2.4.0"
  expected_assets:
    - "catalog-api-2.4.0.jar"
    - "catalog-api-2.4.0.pom"
  sha256_jar: "SHA256_FROM_THIS_BUILD"
  sha256_pom: "SHA256_FROM_THIS_BUILD"
  publish_attempts: 1
  state: "UNKNOWN"
  approved_retry_count: 0
~~~

This is an **illustrative audit record**, not an automatic configuration Nexus is required to support. Populate only real digests from that exact build; never regenerate the JAR from source assuming hashes will match unless toolchain and timestamps are controlled.

**Never store passwords, access tokens, bearer tokens, raw Authorization headers, or URLs containing secrets** in intent records or investigation logs.

## 7. Post-Failure Verification: Read the Exact Hosted Repo and Exact Assets

### Verification Scope

To conclude a Maven publication is complete, inspect the **expected asset set**, not just one component row in the UI:

1. `groupId`/`artifactId`/`version` coordinates exist in the **target hosted repository**.
2. JAR/WAR or primary artifact is **downloadable**.
3. POM is downloadable and declares accurate dependencies/coordinates.
4. If required by pipeline, sources JAR, Javadoc JAR, signatures, or other metadata are present and valid.
5. Downloaded bytes match **pre-publish digests**; for snapshots, identify the exact timestamped asset before comparing.

Nexus provides REST APIs to browse/search components and assets, yet **Search API may not reflect an upload immediately** if indexes lag. An empty search query never proves data is absent. Reading assets directly from the hosted endpoint and checking logs/metadata gives stronger evidence.

### Read-Only Example: Verifying a Release JAR over HTTPS

Suppose CI recorded <code>EXPECTED_SHA256</code> for the JAR pre-publish and has an **exact** hosted URL. This Bash script is read-only—it neither publishes nor deletes anything:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Variables must be provided by CI from the saved publish intent.
# ASSET_URL is the hosted JAR path, not a search/group URL.
test -n "$ASSET_URL"
test -n "$EXPECTED_SHA256"

DOWNLOADED="$(mktemp)"
trap 'rm -f "$DOWNLOADED"' EXIT

# For private repos, configure read credentials in the runner environment
# per org policy. Never append passwords/tokens to the URL.
curl --fail --silent --show-error \
  --proto '=https' --max-redirs 0 \
  --output "$DOWNLOADED" "$ASSET_URL"

# Succeeds only when the exact asset bytes match the recorded digest.
printf '%s  %s\n' "$EXPECTED_SHA256" "$DOWNLOADED" | sha256sum --check -
~~~

This example requires <code>ASSET_URL</code> and <code>EXPECTED_SHA256</code> to be set on the runner; <code>curl</code> will fail against private repos without read credentials. Use an approved secure auth mechanism (e.g., a least-privilege netrc file provisioned by CI or a configured Maven client), never printing secrets on command lines or logs. Using <code>--max-redirs 0</code> prevents accidentally leaking credentials across uncontrolled redirects; if valid infrastructure requires redirects, validate targets per policy.

**A mismatch** does not prove the previous publish failed. The artifact might already exist with **different** content, the read URL might be wrong, or the file changed post-upload. On hash mismatch, transition to <code>CONTENT_CONFLICT</code> and investigate—**never auto-retry**.

### Verifying Metadata and Logs

If reading the JAR succeeds while the POM is absent, that is an **incomplete publication**. Never mark <code>VERIFIED_SUCCESS</code> just because the JAR hash matched. Inspect Nexus access/request logs by timestamp, HTTP method, and asset path, verifying data in hosted rather than confusing cached copies from a group or local Maven repo.

## 8. Maven Release: Never Overwrite Published Versions

Typical Maven release:

~~~text
com.example:catalog-api:2.4.0
Hosted: maven-releases
Asset paths:
com/example/catalog-api/2.4.0/catalog-api-2.4.0.jar
com/example/catalog-api/2.4.0/catalog-api-2.4.0.pom
~~~

**Recommendation:** configure release hosted with **no redeploy**, and give the CI account only permissions required by workflow. If Nexus committed the first run while the client lost the response, a retry may receive "artifact already exists" or conflict. That can indicate **the first run actually committed**, not proof of failure.

### Release-Specific Runbook

1. CI must retain the JAR/POM and SHA-256 from the tested build. **Never rebuild while investigating.**
2. On client timeout/5xx, read the exact JAR and POM from <code>maven-releases</code> with appropriate permissions.
3. If **all required assets match hashes** and repository/paths are right: record <code>VERIFIED_SUCCESS</code> even though the prior deploy logged a connection error.
4. If assets exist with different hashes: **stop**; check duplicate version publishes, pre-existing versions, or another publisher overwriting.
5. If only the JAR or only the POM exists: **stop and handle partial state** per Nexus runbook, rather than enabling Allow redeploy repository-wide.
6. If confirmed absent with no active upload: retry **same files, same GAV, same account**, within a bounded retry budget, and re-verify.

Maven Deploy Plugin example:

~~~bash
mvn -B -ntp -s ci-settings.xml clean deploy
~~~

That command runs both build/test and deploy; **do not reuse it verbatim as a "transport retry"** when it can produce a different JAR. To recover only the publish step, use a pipeline with **frozen** artifacts and an authorized re-upload mechanism, or a controlled tool deploying the exact tested binary/POM. Without a safe split between build and publish, escalate the run for investigation instead of arbitrarily rebuilding.

## 9. Maven Snapshot: Same Base Version Can Differ in Binaries

A snapshot like <code>2.5.0-SNAPSHOT</code> is normally published as a **unique snapshot** with timestamp/build number and metadata pointing to the latest. A retry re-invoking the deploy plugin from the project can:

- Generate or upload a new timestamped build.
- Update <code>maven-metadata.xml</code> to point to a different snapshot.
- Produce hard-to-reconcile results when two pipelines share a baseVersion.
- Cause Maven consumers to receive newer content if metadata refresh policies allow.

Example:

~~~text
Logical coordinate: com.example:catalog-api:2.5.0-SNAPSHOT

Publish A: catalog-api-2.5.0-20261130.083000-2.jar
Publish B: catalog-api-2.5.0-20261130.083200-3.jar
~~~

Filenames are illustrative only. **A newer build is not automatically an "identical retry"**; it may be a brand-new publication.

Safer workflow:

1. Record the **unique snapshot version**, actual timestamp/build number, and checksum from the CI run where available.
2. Inspect <code>maven-metadata.xml</code> from hosted alongside related timestamped assets. Never check only whether the `2.5.0-SNAPSHOT` folder exists.
3. Match the exact file uploaded by that CI run, noting metadata may have been updated afterward by another run.
4. Serialize/lock publishes per baseVersion or use distinct build identifiers so two writers do not clobber each other's metadata.
5. Create a new snapshot only if it represents an **authorized new release intent**, not as a retry of an old artifact.

If the pipeline finds the unique snapshot from this run already in Nexus with a matching hash, **do not upload again just to make CI look green**. Record <code>VERIFIED_SUCCESS</code> with actual evidence.

## 10. Gradle `maven-publish`: Multi-Asset Publications

Gradle can publish JAR, sources JAR, Javadoc JAR, Maven POM, and Gradle Module Metadata via tasks like:

~~~bash
./gradlew --no-daemon \
  publishMavenJavaPublicationToNexusRepository
~~~

A timeout after Gradle uploads the binary JAR **does not guarantee** the POM, sources, Javadoc, or <code>.module</code> file uploaded. Moreover, re-running the Gradle task can produce different artifacts if builds are not fully reproducible.

Verify:

| Asset | Post-failure requirement |
|---|---|
| Binary JAR | Exact GAV and SHA-256 |
| POM | Matches expected metadata/dependencies |
| Sources/Javadoc JAR | If required by pipeline, present and matching |
| Gradle Module Metadata | If published, valid and accessible |
| Snapshot metadata | Points to intended build, or notes subsequent updates |

**Never manually edit files in the blob store or database records** to fill in missing pieces. Use publishing tasks, APIs, or Nexus-supported recovery procedures, preserving logs to investigate partial publications.

## 11. npm: Package Version, Integrity, and Duplicate Publish Risks

With an npm hosted repository in Nexus, <code>npm publish</code> can time out right after the registry accepts the tarball and package metadata. Whether overwriting the same name/version is permitted depends on registry settings, capabilities, and governance rules. **Never assume npm hosted behaves identically to `registry.npmjs.org` or allows republishing any version.**

Example package <code>@example/catalog-client@2.4.0</code>:

~~~bash
# Illustrative example; .npmrc and publish permissions must come from CI secret store.
npm publish ./example-catalog-client-2.4.0.tgz \
  --registry "https://nexus.example.internal/repository/npm-hosted/"
~~~

In an UNKNOWN case, instead of immediately republishing:

1. Query **the exact hosted registry**, not a group that might return packages from another member.
2. Confirm <code>name</code>, <code>version</code>, and distribution metadata; inspect <code>dist.integrity</code> or <code>dist.shasum</code> if returned by the registry.
3. Download the actual tarball with an authorized client and compare contents/hashes against **the frozen pre-publish tarball**.
4. If the exact version exists with matching integrity/hash and complete metadata, mark success.
5. If the same version exists with different content, stop and investigate. **Never use unpublish followed by republish** as an automated fix.
6. If uncommitted and free of conflicts, retry only within policy limits using the exact frozen tarball.

Illustrative read-only query:

~~~bash
npm view "@example/catalog-client@2.4.0" \
  dist.integrity dist.tarball --json \
  --registry "https://nexus.example.internal/repository/npm-hosted/"
~~~

This command may require auth configured via a temporary CI <code>.npmrc</code>. <code>dist.integrity</code>, if present, is typically formatted as **Subresource Integrity** (e.g., base64 SHA-512), not a hex SHA-256 string. Never compare two different hash formats raw. If the registry omits integrity, download the tarball and compare bytes per organizational policy.

**Pack once and publish everywhere from the same tarball when permitted**, rather than re-running build/pack steps that can alter bytes. Any upload retry must preserve the exact tested content.

## 12. Docker/OCI: Verify Manifest Digest, Not Just Tag

Docker push is multi-step: uploading or confirming layer/config blobs, then pushing the **manifest** identifying the image. A registry may hold some layers without a manifest, or have written the manifest while the client lost the response.

A tag like <code>registry.example.internal/catalog-api:staging</code> is a **mutable reference label**. Distinguish:

| Identifier | Meaning | Verification reliability |
|---|---|---|
| <code>catalog-api:staging</code> | Logical tag; can be reassigned | Does not prove image is still what CI pushed |
| <code>catalog-api:2.4.0</code> | Version tag; should be policy-protected | Still verify digest; tags can move if registry allows |
| <code>catalog-api@sha256:...</code> | Digest of a specific manifest (or index) | Precise content identifier when comparing matching manifest type |

After a <code>docker push</code> timeout, check:

1. Correct **Docker hosted** registry/namespace—not a proxy/group or wrong hostname.
2. Whether the manifest exists at the expected tag or digest.
3. Whether the registry digest matches the **expected manifest/index digest** recorded from build/push.
4. Whether layers pull cleanly and the image passes pipeline checks.
5. If the manifest is absent, check logs and resumable upload support; existing layers alone are **insufficient** to consider publish successful.

Example using Docker Buildx when tooling supports registry inspection:

~~~bash
docker buildx imagetools inspect \
  "registry.example.internal/catalog-api:2.4.0"
~~~

This reads metadata on the registry and may require Docker credentials. For full verification, use the image/manifest digest recorded from the same CI run—never blindly compare local <code>docker image inspect</code> image IDs with **remote manifest digests**, as they are different identifiers. For multi-platform images, distinguish the **OCI image index/manifest list digest** from individual platform manifest digests.

**Never retry Docker push onto a mutable production tag** without locking write access/tag ownership. Prefer publishing a unique per-build tag, deploying by verified digest, and handling promotions/tag moves through an approved policy step.

## 13. Retry Policy: Limits, Backoff, Jitter, and Ownership

Retries should occur only **after verifying state** and when grounds exist to believe replaying is safe. Never use infinite retry loops or retry every HTTP code.

Illustrative policy:

| Condition | Action |
|---|---|
| Timeout/502/504, yet readback complete and hashes match | **Stop retrying; record verified success** |
| Readback shows version exists with different hash | **Stop**, report conflict |
| Readback missing partial assets | **Stop**, follow partial-recovery procedure |
| Readback impossible due to Nexus DB/storage failure | **UNKNOWN**, perform no further writes |
| Confirmed request uncommitted and endpoint recovered | Retry **same inputs**, bounded attempts |
| HTTP 429 with <code>Retry-After</code> | Respect wait duration and limits; still verify state before retry |
| HTTP 401/403/400 from policy | Fix configuration or permissions; never retry unchanged |

Conceptual algorithm example, independent of any specific CI tool:

~~~text
publish_with_verification(intent):
    freeze_binary_and_metadata(intent)
    acquire_lock(intent.repository, intent.coordinate_or_tag)

    for attempt in 1..MAX_ATTEMPTS:
        outcome = publish_same_frozen_input(intent)

        if outcome.is_confirmed_success:
            if remote_readback_matches_every_required_asset(intent):
                return VERIFIED_SUCCESS
            return PARTIAL_OR_UNKNOWN

        if outcome.is_deterministic_configuration_error:
            return CONFIG_ERROR

        observation = inspect_remote_hosted_and_logs(intent)
        if observation.matches_all_required_digests:
            return VERIFIED_SUCCESS
        if observation.has_different_content:
            return CONTENT_CONFLICT
        if observation.is_partial_or_inconclusive:
            return UNKNOWN

        if not observation.confirms_not_committed:
            return UNKNOWN
        if attempt == MAX_ATTEMPTS:
            return UNKNOWN

        sleep_with_bounded_exponential_backoff_and_jitter()

    return UNKNOWN
~~~

This is **pseudocode**, not a runnable script. Each environment must design appropriate publish locks, logging, and query interfaces. On CI runners, locking by coordinates/version or tag lowers the risk of concurrent uploads, yet **CI locks do not replace Nexus permissions and policies** when publishers exist outside CI.

### Operational Rules for Backoff

- Keep **MAX_ATTEMPTS** small and explicit per SLO; each retry requires a fresh readback result.
- Use **exponential backoff with jitter** so runners do not slam Nexus simultaneously as it recovers.
- Honor <code>Retry-After</code> from gateways/registries if present, without skipping commit verification.
- Retry with the **exact same hosted path, account, and immutable content**; never change GAV, bump version, or switch URLs just to clear errors.
- Once budget runs out or evidence is lacking, **return UNKNOWN** rather than inventing false success or failure.

## 14. Concurrent Collisions and Release Immutability

A dangerous scenario:

~~~text
CI #482  builds commit A  -> com.example:catalog-api:2.4.0
CI #483  builds commit B  -> com.example:catalog-api:2.4.0

CI #482 upload completes, loses response.
CI #483 runs next and sees version 2.4.0 already exists.
~~~

If CI #483 only checks "does GAV exist," it could mistake #482's artifact for its own. **Comparing checksums against that CI run's own artifact** catches the binary mismatch. Never auto-delete the Nexus version so #483 can re-upload.

Recommended design:

1. **Single owner per release version**: versions/tags are issued by one release workflow.
2. **Disable release redeploys** wherever tooling and edition support appropriate policies.
3. **Lock publishes** by GAV/tag to prevent two CI runs colliding.
4. **Build once, publish/promote the exact artifact**: keep tested binaries; never rebuild on retry.
5. **Digest as final proof**: GAV/tag states the name; digest states the exact content.
6. **Separate stages**: CI build → verify → publish → readback → approve → CD deploy.

An "already exists" event with a **matching** hash can confirm the intended operation completed, once metadata and ownership are verified. If hashes **differ**, the outcome is a conflict—not an invitation to "force push."

## 15. When Data Was Only Partially Written

In a multi-asset Maven/Gradle publication, the server may accept the JAR yet fail writing the POM or metadata; in OCI, layers may exist without a manifest; in npm, metadata and tarball may be out of sync. Never paper over this with a naive "repo has package" check.

**Handling procedure:**

1. Isolate the publish decision: pause consumers from using the suspect version if risk exists.
2. Inventory **all present assets** and each digest, not just the component name.
3. Inspect Nexus logs, blob store, DB, and policies to see which uploads truly completed.
4. If a **repair/redeploy-missing-part** workflow supported by your Nexus version/format is approved by the owner, execute using the original binary/POM.
5. If no safe repair exists, retire that version, log the incident, and consider releasing a **new version** once broken-artifact handling is complete.
6. Re-enable CD only after readback, checksum, and dependency resolution checks pass.

**Never directly edit metadata DBs, delete blob store files, or call delete APIs on a component consumers actively rely on.** Recovery and cleanup must follow Nexus-supported procedures with backup/rollback plans.

## 16. Field Runbook When CI Reports a Publish Timeout

Suppose Java release CI for <code>catalog-api:2.4.0</code> uses Maven Deploy Plugin to Nexus hosted <code>maven-releases</code>. The job logs:

~~~text
Upload artifact... connection reset / read timeout
Process exit code: non-zero
Did not receive final HTTP response
~~~

### Phase A — Isolate

1. **Do not click retry immediately** and do not re-run <code>mvn clean deploy</code> if it might rebuild the JAR.
2. Record timestamp, target URL, CI user, version, commit, CI run, and built JAR/POM checksums.
3. Confirm the exact repository <code>maven-releases</code>, not the <code>maven-public</code> group.
4. Locate matching HTTP requests in Nexus/reverse proxy logs by timestamp, method, path, and correlation IDs if available; never log secrets.

### Phase B — Verify Nexus-Side State

1. Download the JAR directly from hosted using a valid read account and compare SHA-256.
2. Download the POM, inspect GAV/dependencies, and compare against built content or publication records.
3. Check sources/Javadoc/signatures if required by the release workflow.
4. If UI/Search API does not list it yet, do not rush to conclude absent; check real asset URLs and logs.
5. Check whether another publisher recently wrote the same version.

### Phase C — Decide

| Post-investigation observation | Decision | Final state |
|---|---|---|
| JAR + POM + required assets complete, hashes match, exact repo | Do not retry; record verified success | <code>VERIFIED_SUCCESS</code> |
| Same version exists with different checksum | Stop, check source/owner; preserve evidence | <code>CONTENT_CONFLICT</code> |
| JAR complete but POM missing, or broken metadata | Pause, follow approved recovery procedure | <code>PARTIAL</code> |
| Cannot query because Nexus offline/DB error | Wait for observability recovery; emit no new writes | <code>UNKNOWN</code> |
| Confirmed uncommitted, no competing writer | Retry same artifacts within bounded budget | <code>RETRY_ALLOWED</code> |

### Phase D — Close Out

1. Archive investigation logs, checksum outputs, artifact links, and decision rationale.
2. Update CI outcome to the true verified state; if still UNKNOWN, never fake a green status.
3. Unblock consumer/CD only once artifacts are complete, immutable per release policy, and pass quality gates.
4. Update retry policies, client/proxy timeouts, Nexus monitoring, and runbooks if recurring.

## 17. Testing Retry Policies Safely with Fault Injection

An untested policy tends to fail right when production breaks. Test in a **Nexus lab** or staging environment using dummy artifacts, never touching active releases.

| Test scenario | Controlled way to induce | Expected outcome |
|---|---|---|
| Client receives success | Normal test publish | Readback matches, <code>VERIFIED_SUCCESS</code> |
| Server saves, client loses response | Simulate response drop at test gateway after backend finishes | Readback matches, **no retry** |
| Request blocked before reaching Nexus | Block request at test gateway with confirmed logs | After verified absent, bounded retry |
| Artifact exists with same hash | Replay publish intent for matching version/content | Confirm exact content; skip re-upload |
| Artifact exists with different hash | Two test builds share GAV with differing bytes | Stop with <code>CONTENT_CONFLICT</code> |
| Publication missing POM | Simulate failure between assets in test environment | <code>PARTIAL</code>, no auto-delete/overwrite |
| Docker tag changed by another writer | Authorized test publisher moves tag | Digest check detects drift; not treated as success |
| Nexus/search temporarily unavailable | Simulate read errors/latency on test infra | <code>UNKNOWN</code>, no further writes |

The key test is **recognizing a server-committed, lost-response scenario**. A proper retry system must avoid issuing duplicate publishes in that case.

## 18. Checklist for Integrating Retries into CI/CD

- [ ] Pipeline records explicit **publish intent**: hosted repository, package identity, commit, CI run, asset list.
- [ ] Computed checksums/digests of the **frozen build** before publishing.
- [ ] Treats timeouts, HTTP 502/504/5xx, and connection resets as **indeterminate** until readback completes.
- [ ] Verifies all required assets rather than relying solely on Search API or "component exists."
- [ ] For Maven/Gradle, checks JAR/POM plus sources/Javadoc/module metadata per policy.
- [ ] For snapshots, identifies the **unique timestamped asset** and related metadata updates.
- [ ] For npm, verifies exact package version and integrity/tarball; never auto-unpublishes.
- [ ] For Docker/OCI, verifies manifest/index digest rather than tags or layer existence alone.
- [ ] CI never rebuilds to retry the same version unless an explicit process guarantees byte-identical output.
- [ ] Releases enforce anti-redeploy policies, publish locks, and explicit ownership.
- [ ] Retries have bounded attempts, exponential backoff/jitter, and honor `Retry-After` when applicable.
- [ ] <code>PARTIAL</code>, <code>UNKNOWN</code>, and <code>CONTENT_CONFLICT</code> states all block CD progression.
- [ ] Observability logs, least-privilege read verification accounts, and approved recovery runbooks exist.
- [ ] Policy has been exercised safely against lost-response and partial-write scenarios.

## 19. Summary

In Nexus Repository, a publish is not "guaranteed failed" merely because CI lost the response. Client commands can time out after the server already wrote the artifact; in multi-asset publications, outcomes can also be **partially successful**. Therefore, before retrying, **check state directly from the target hosted repository, compare full contents against original build checksums/digests, and classify success/conflict/partial/unknown** before considering bounded retries.

This principle holds across Maven, Gradle, npm, and Docker/OCI despite format-specific verification details. A safe CI/CD workflow treats **immutability, publish permissions, and artifact traceability** as prerequisites for retrying—never afterthoughts after data has been overwritten.
