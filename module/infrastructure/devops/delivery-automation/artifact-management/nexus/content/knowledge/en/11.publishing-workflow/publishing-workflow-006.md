# Handling Failed or Partially Completed Uploads

> **Chapter:** Publishing Workflow. **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — operating Sonatype Nexus Repository to manage, distribute, and control artifacts via hosted/proxy/group repositories, Maven, npm, Docker registry, and CI/CD, including retention policies, access control, backup, and troubleshooting.

## 1. Real-World Scenario: CI Reports Failure, Yet the Artifact Is Already in Nexus?

A pipeline builds Java library `com.acme:pricing-core:1.4.2` and runs `mvn deploy` to upload to Nexus `maven-releases`. The job loses network connectivity mid-upload; the CI UI reports **FAILED**. On rerun, Nexus returns an overwrite error due to `Disable redeploy`. The question is not "how do I turn off overwrite protection," but rather:

- Were the POM, JAR, checksums, and classifiers (sources/Javadoc) **all completely stored**?
- Did the first run finish on the server while **the response was lost** on the return path, or did only a subset of assets reach Nexus?
- Does this touch a real release version already used by consumers?
- Can we **safely retry**, or must we halt to inspect and decide on remediation?

The same issue occurs when `npm publish` cuts off mid-flight or `docker push` uploads several layers without finishing the manifest/tag. Never treat a client-side error message as proof Nexus **received nothing**, nor treat a single HTTP `200`/`201` line as proof an **entire multi-component release** is ready.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish client/network errors, intentional policy rejections, server errors, and **indeterminate commit states**.
2. Inspect hosted repositories, asset paths, metadata, checksums/digests, and group downloadability before retrying.
3. Design bounded retries that avoid overwriting releases and prevent two publishers racing on the same version.
4. Apply appropriate recovery workflows for Maven multi-file deployments, npm packages, and Docker layers/manifests.
5. Operate incomplete-upload cleanup and safe recovery without manually deleting blobs or metadata.
6. Create a CI/CD runbook with clear success criteria and escalation paths for uncertain states.

**Scope:** examples use self-hosted Sonatype Nexus Repository 3 with hypothetical endpoint `https://nexus.example.internal`. Repository names, coordinates, and accounts are illustrative only. Verify against your software version, edition, repository policies, and official documentation before touching production data.

## 2. Properly Defining "Upload Succeeded" and "Partially Completed"

A release upload involves multiple steps, and not all formats provide the same level of **atomicity**:

| Layer | Completion condition | What can still be wrong? |
| --- | --- | --- |
| **HTTP Request** | Client receives a success response for that request | Other requests in the publish run may remain |
| **Single asset/blob** | Binary stored by server and linked to appropriate metadata | POM/manifest/classifiers or related metadata may still be missing |
| **Single component/version** | Required asset set for the version and metadata are valid | Consumers may point to wrong endpoint, lack permissions, or hit stale caches |
| **Application release** | All required packages/images verified, signed/scanned/approved, and distributable | Artifacts across multiple repositories may be only partially complete |
| **Runtime deploy** | Runtime consumes the exact approved checksum/digest | Mutable tags, environments, or operational policies can still cause drift |

**Nexus does not provide an automatic "all-or-nothing" transaction spanning Maven, npm, Docker, and multiple repositories in a single pipeline.** Completion criteria must be defined at the pipeline/release-record layer. A single Components API request can upload multiple assets for one component, yet that does not make a multi-request/multi-stage release workflow atomic.

### 2.1. States to Classify

| Observed state | Meaning | Default reaction |
| --- | --- | --- |
| **No assets** | No data found after verifying exact repo/version; likely never reached server | Inspect logs then bounded retry if safe |
| **Partial assets** | Some files/metadata exist while required parts are missing | **Stop automation**, assess whether protocol allows completion or manual fix is needed |
| **Complete and content matches** | Assets/manifests and checksums/digests complete; consumer readable | **Mark verified success**, do not re-push merely because client timed out |
| **Exists with different content** | Version/tag collides with existing artifact mismatching intended release | **Dangerous conflict**, never overwrite; investigate or bump version |
| **Unknown** | Server returned 5xx/timeout, UI/search lags, insufficient network/log evidence | No unbounded retries, no deletions; transition to **UNKNOWN / NEEDS_RECONCILIATION** |

Notably, a `502` from a reverse proxy can arrive **after** Nexus finished writing if the proxy failed to receive/relay the response in time. Always inspect server-side reality before deciding next steps.

## 3. Safe Handling Flow: Verify First, Act Second

```mermaid
flowchart TD
    A["Publish Maven / npm / Docker"] --> B{"Client reports success?"}
    B -- "Yes" --> C["Verify assets + metadata + checksum/digest"]
    B -- "No" --> D["Collect HTTP code, request ID, logs, repo/version"]
    D --> E["Inspect Nexus server-side and re-download as consumer"]
    C --> F{"Artifact complete and matches?"}
    E --> F
    F -- "Yes" --> G["Update release record, mark VERIFIED"]
    F -- "No; completely absent" --> H{"Retryable error?"}
    H -- "Yes" --> I["Bounded retry, backoff, same immutable inputs"]
    I --> D
    H -- "No" --> J["Fix auth/config/storage, then re-evaluate"]
    F -- "Missing or conflict" --> K["Quarantine / hold / approved remediation"]
    F -- "Indeterminate" --> L["UNKNOWN; inspect logs and halt automation"]
```

A practical workflow should comprise **five actions**:

1. **Halt mutating actions:** do not mash retry repeatedly, do not disable `Disable redeploy`, and do not delete components/manifests.
2. **Capture evidence:** format, target repository, coordinates/tag/digest, build ID, commit, publisher identity, timestamp, HTTP code, client error, gateway request ID (if any), and relevant Nexus logs.
3. **Determine Nexus server state:** inspect Browse/Search/API and **direct download from the exact hosted repo**, checking metadata and binaries. Search indexes can lag behind, so never rely solely on Search results.
4. **Compare against source of truth:** SHA-256 checksums (Maven/JAR), `dist.integrity` (npm), manifest/image digests (Docker), and expected asset inventory.
5. **Decide:** mark verified success, safely retry, fix configuration, cut a new release version, or escalate to clean/fix exact data inside a change window.

Throughout, **any artifact already used by production or other teams must remain intact** until impact scope is confirmed and a rollback plan exists. Never turn a publish error into a company-wide data outage.

## 4. Classifying Errors to Select Remediation

### 4.1. HTTP and Network Errors

| Indicator | Problem class | Should you retry immediately? |
| --- | --- | --- |
| `400 Bad Request` | Wrong format, metadata, version policy, or payload | **No**; fix request/client |
| `401 Unauthorized` | Authentication failed, missing or expired token | **No**; fix auth/realm/secret |
| `403 Forbidden` | Authenticated but lacks publish permission | **No**; fix RBAC on target hosted repo |
| `404 Not Found` | Wrong repository URL, routing path, or missing object | No; verify exact endpoint and state |
| `405 Method Not Allowed` | Wrong endpoint/HTTP method or registry/proxy restriction | No; verify protocol/client |
| `409 Conflict` or "already exists" | Version/tag/asset conflict; exact response varies by format | **Never overwrite**; verify existing content |
| `413 Payload Too Large` | Reverse proxy/client/server request size limit | No; adjust limits and controlled upload flow |
| `429 Too Many Requests` | Throttling or rate limiting | Can retry **after** checking state and respecting `Retry-After` if present |
| `500/502/503/504` | Server/gateway/upstream/memory/storage overload or unclear commit | **Unclear**; verify server state before retrying |
| TCP reset, timeout, network drop | Response may be lost even though server saved data | **Never assume not uploaded**; read back state |
| TLS/PKIX, DNS | Connection/certificate or routing error | Fix chain, CA, hostname, network; never disable TLS verification |

The HTTP codes above are diagnostic guides, **not guaranteed fixed error codes across all Nexus endpoints**. Read response bodies, headers, and logs specific to your Maven plugin, npm CLI, Docker CLI, or REST API. For instance, `Disable redeploy` may surface as `400` or another rejection message rather than `409`.

### 4.2. Check System Health Before Blaming Data

Check on the machine running Nexus:

- Filesystem space, inodes, OS service account write permissions, blob store status, and mounts.
- Database (H2/PostgreSQL depending on architecture): connection pool, transactions, read-only status, and relevant logs.
- JVM heap/GC, CPU, file descriptors, request timeouts, and reverse proxy/load balancer health.
- Certs/CAs and TLS proxy traversal, upload-body buffering/max body size, and network reachability from runners.
- Nexus roles: `add`, `edit`, `browse`, and `read` privileges per format/repository; UI uploads also require `nx-component-upload`.

Example **read-only** Linux checks (adjust paths for your environment):

```bash
df -h /opt/sonatype-work/nexus3
df -i /opt/sonatype-work/nexus3
sudo journalctl -u nexus.service -n 100 --no-pager
sudo tail -n 100 /opt/sonatype-work/nexus3/log/nexus.log
```

Log files, mounts, and service names differ if Nexus runs in Docker/Kubernetes/Cloud. Never run Nexus as `root` or apply `chmod -R 777` to "fix" access errors. Notably, **soft quotas only warn and do not block writes**; monitor actual blob store and database capacity.

## 5. Maven: POM/JAR/Metadata May Reach Nexus Only Partially

### 5.1. Why Can `mvn deploy` Leave Inconsistent State?

A Maven release consists of more than a `.jar` file. Depending on the build, it may include:

```text
com/acme/pricing-core/1.4.2/
  pricing-core-1.4.2.pom
  pricing-core-1.4.2.jar
  pricing-core-1.4.2-sources.jar  # if published
  pricing-core-1.4.2-javadoc.jar  # if published
  *.sha1 / *.md5 / related metadata depending on tooling
```

Beyond the version directory, artifact/group-level metadata exists, and Gradle may also publish `.module` files. Standard Maven/Gradle deploys can make **multiple upload requests**. If a job dies mid-way, some files may appear while others are missing. A single Nexus API `POST /service/rest/v1/components` call for one Maven component can include **multiple assets**, yet that does not make other pipeline stages atomic.

Concrete examples:

| Scenario | Server state | Safe action |
| --- | --- | --- |
| No POM/JAR found after verification | Prior attempt likely never wrote | Fix network/auth; bounded retry once non-collision confirmed |
| POM present, JAR missing | **Incomplete** release | Do not expose to consumers; check policies and open incident |
| JAR and POM complete, checksums match; CI timed out | Server likely committed cleanly | Run consumer test, mark **VERIFIED** instead of redeploying |
| JAR/POM present, required sources/Javadoc missing | Release misses internal checklist | Halt promotion; remediate missing assets per approved runbook |
| Version exists with different checksum | Conflict or another build used the GAV | Never enable `Allow redeploy`; trace owner/build ID and bump version if needed |

### 5.2. Verifying Properly with Maven and HTTP

First verify on the target **Nexus hosted repository** (e.g., `maven-releases`), not just the `maven-public` group. Check coordinates, asset count, and component records. Then run a Maven consumer **with a fresh local cache** to prevent stale local files from faking success.

```bash
# settings-ci.xml points mirror to Nexus group and read credentials
# injected by CI via secret manager; never store real passwords in Git.
mvn -B -s settings-ci.xml \
  -Dmaven.repo.local=/tmp/maven-verify-1 \
  dependency:get \
  -Dartifact=com.acme:pricing-core:1.4.2 \
  -Dtransitive=false

# Verify POM by resolving pom packaging.
mvn -B -s settings-ci.xml \
  -Dmaven.repo.local=/tmp/maven-verify-1 \
  dependency:get \
  -Dartifact=com.acme:pricing-core:1.4.2:pom \
  -Dtransitive=false

sha256sum /tmp/maven-verify-1/com/acme/pricing-core/1.4.2/pricing-core-1.4.2.jar
```

Compare the downloaded JAR's SHA-256 against the **saved build artifact** (CI build artifact or protected release manifest). Consumer downloads via the group verify usability; checking **the target store** requires checking the hosted repository directly. If HTTP GET returns 200 yet bytes mismatch expected content, never treat it as success.

For publicly readable lab artifacts, you can use `curl --fail --location` directly against the hosted path. If the repository requires auth, use an approved secret/token mechanism and avoid leaking credentials on command lines, logs, or shell history. Never rely on `HEAD` as the sole check, as some reverse proxies or formats handle methods differently.

### 5.3. Recovering an Incomplete Maven Release

Especially on `maven-releases` with `Disable redeploy`:

1. If all assets exist and **match the build**, verify consumer download and complete the release record. Never retry solely because `mvn deploy` timed out.
2. If **completely absent** and the failure was transient, perform a bounded retry using **the exact same input artifacts** after confirming no competing job is publishing the same GAV.
3. If **partial assets exist**, retrying the full `deploy` will hit `Disable redeploy`. Never turn off the repository-wide policy or blindly overwrite targets.
4. Pick an approved remediation: **publish a new version** from the same source/build if feasible, or have an administrator clean up **the exact broken component/version** when nothing depends on it and backups/audits exist. Use delete APIs only within verified scope; never delete entire group contents.
5. If the release was already consumed or impacts production, preserve evidence, halt promotion, and coordinate with owner/SRE/security to remediate and notify consumers.

**Never delete artifacts via the blob store filesystem.** Repository data spans database metadata and blob bytes; direct file deletion leaves broken references.

Sonatype offers the **Nexus Repository Maven Plugin** with staging/tag workflows and `nxrm3:staging-delete` to roll back a release batch. That feature depends on plugin/edition/configured workflows; the command **can delete packages sharing the same tag across multiple repositories and formats**, rather than safely deleting a single GAV alone. Never run it as an automatic "cleanup" step without inspecting tag scope.

## 6. npm: Package May Exist While Metadata or Confirmation Failed

With npm, a package has a `name`, `version`, tarball, and registry-managed metadata/dist-tags. A pipeline might run:

```bash
# Example only; .npmrc and credentials must be supplied securely.
npm pack --dry-run
npm publish --registry=https://nexus.example.internal/repository/npm-hosted/
```

If `npm publish` times out, **do not reflexively re-run publish**. Inspect **npm hosted** first, then verify via the npm client at the read endpoint:

```bash
npm view @acme/ui-kit@2.1.0 \
  version dist.tarball dist.integrity \
  --registry=https://nexus.example.internal/repository/npm-hosted/

# Download tarball to an isolated lab folder to verify contents.
mkdir -p /tmp/npm-verify
npm pack @acme/ui-kit@2.1.0 \
  --registry=https://nexus.example.internal/repository/npm-hosted/ \
  --pack-destination /tmp/npm-verify
```

`npm view` returns registry metadata; `npm pack` downloads bytes. For private packages, configure npm auth for the **exact registry URL** without logging tokens. Verify the scoped package name, version, `dist.integrity`, and tarball against what CI packed.

| Case | Action |
| --- | --- |
| Version exists, metadata and tarball match | Verify install from consumer/npm group, then mark verified |
| Version absent, client reported connection error | After checking Nexus and confirming no duplicate job, bounded retry |
| Package/version exists but content mismatches | Treat as conflict; never delete/overwrite using publisher token |
| Metadata exists but tarball fails to download | Hold release; inspect logs/storage/format and notify admin |
| `npm group` does not reflect new version yet | Inspect hosted directly, caches/indexes, and group membership before calling publish broken |

Many registries disallow republishing **the same `name@version`** in ways users might expect. Immutability and redeploy policies also depend on Nexus hosted settings and versions. Once a faulty package is released, the normal safe approach is **cutting a new version** rather than silently patching the old tarball; any unpublish/delete must follow policy and assess active consumers.

## 7. Docker: Layer Uploads, Manifests, and Tags Must Be Verified Separately

Docker Registry HTTP API v2 supports **chunked layer uploads**, allowing uploads to resume if both client and registry support upload state. After layers, the client pushes the **manifest** and tag. If the network drops, the server may retain partial uploads or unreferenced blobs without a complete image/tag.

Example on Nexus with **path-based routing**, TLS, and `docker-hosted` configured (older versions may use host/port connectors):

```bash
docker build -t payment-api:1.8.0 .
docker tag payment-api:1.8.0 \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker login nexus.example.internal
docker push nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0
```

If push fails, check logs to determine whether:

- Connection dropped while uploading a **layer/chunk**.
- Layers finished, yet uploading the **manifest** did not complete.
- Manifest was written, yet the client missed confirmation.
- The tag now points to a different manifest due to a concurrent job.

Some layers may already exist on the server while **no tag exists**. Observing blob store disk usage grow never proves an image push succeeded.

### 7.1. Verifying a Published Docker Image

From a **read-only** consumer account, test:

```bash
docker pull \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0

docker image inspect \
  nexus.example.internal/docker-hosted/team-payment/payment-api:1.8.0 \
  --format '{{json .RepoDigests}}'
```

Compare the returned digest against the manifest/digest recorded in the release pipeline. If Docker Buildx is available, run `docker buildx imagetools inspect <image-reference>` to inspect the manifest/index on the registry; do not assume every runner has Buildx. For multi-platform images, distinguish the **index/manifest list** digest from per-platform manifest digests. If a mutable tag points to an unexpected digest, that is a **content conflict**, not success.

**Do not pull directly through `/repository/docker-hosted/` using Maven/npm syntax** unless routing has been specifically configured and verified for Docker clients. For Docker port connectors, image references and `docker login` must use the registry's exact hostname/port.

### 7.2. Retrying and Cleaning Incomplete Docker Uploads

1. Verify whether the tag/manifest exists and whether the digest matches.
2. If present, digest matches, and consumer pull succeeds: do not push again merely because CI timed out.
3. If the tag is absent, you may retry `docker push` with **the exact same image digest** after fixing the error and confirming no competing publisher. Clients may reuse existing layers or resume uploads per protocol, though never assume every retry automatically resumes at the exact byte offset.
4. If the tag exists pointing to a different manifest: **stop** and investigate; never force-overwrite production.
5. On an operational schedule, administrators can configure the **Docker - Delete incomplete uploads** task to purge abandoned temporary uploads. Sonatype provides an **Age in Hours** setting to avoid disrupting active uploads. Choose a threshold exceeding the longest real push time for your largest images.
6. The **Docker - Delete unused manifests and images** task is different: it can delete manifests/layers no longer referenced by tags. **Very dangerous for digest-only workflows**: images/manifests lacking tag references can be purged even though runtimes pull by digest. Verify tag/digest retention policies before enabling.

Never delete `/blobs` or temporary upload folders using `rm -rf`; use official tasks and monitor capacity.

## 8. Safe Retries in CI/CD

### 8.1. "Retry" Does Not Mean "Re-Run Everything"

A proper retry requires **immutable inputs and identity**:

- A stable `release_id` or `build_id` tied to the finalized Git commit.
- Maven GAV, npm `name@version`, or Docker reference + expected **digest**.
- Checksum of the artifact built **once**—never rebuilding a different artifact under the same version.
- Exact hosted repository and publisher account.
- Bounded retry count, observable backoff duration, and timeouts.
- A **single publisher** mechanism (lock/concurrency group) so two jobs never publish the same coordinates simultaneously.

Never auto-retry `400`, `401`, `403`, version conflicts, or checksum mismatches. For `429`/`503`/timeouts, **verify server state first** before considering a retry. Use exponential backoff with jitter to avoid thundering herds against Nexus, remembering backoff **cannot resolve** a partial upload that already conflicts with deployment policies.

### 8.2. State Machine Pattern for Pipelines

```text
BUILD_OK
  -> PUBLISHING
  -> [after any client outcome] VERIFYING
       -> VERIFIED            if complete + checksum/digest match
       -> ABSENT              if confirmed not present
       -> PARTIAL             if missing assets/manifest
       -> CONFLICT            if same version/tag has different content
       -> UNKNOWN             if insufficient evidence

ABSENT + RETRYABLE + retry_count < max_retry
  -> BACKOFF -> PUBLISHING

PARTIAL / CONFLICT / UNKNOWN
  -> HOLD + ALERT + MANUAL_REVIEW

VERIFIED
  -> MARK_RELEASE_READY -> CONSUME/DEPLOY
```

```yaml
# Descriptive pseudocode; NOT syntax for any specific CI tool.
release:
  id: "pricing-core-1.4.2-build-381"
  immutable_inputs:
    git_commit: "<commit-sha>"
    gav: "com.acme:pricing-core:1.4.2"
    artifact_sha256: "<sha256-from-build>"
  publish:
    target: "maven-releases"
    max_retries: 2
    retry_only_if: ["ABSENT", "TRANSIENT_ERROR"]
    on_partial: "HOLD"
    on_conflict: "HOLD"
    on_unknown: "HOLD"
  verify:
    required_assets: ["pom", "jar"]
    consumer_download: true
    checksum_match: true
    repository: "maven-releases"
  promote_only_if: "VERIFIED"
```

In real CI systems, `TRANSIENT_ERROR` must be separated from **artifact state on the server**. The retry condition above is only valid when **ABSENT is verified**, not simply because a transient HTTP error occurred. For pipelines releasing multiple packages/images, track **independent state per artifact** and gate the overall release until all required items pass.

### 8.3. Preventing "False Success" and "False Failure"

| Situation | Mistake | Proper verification |
| --- | --- | --- |
| Maven build passes right after timeout | Local Maven cache masks missing Nexus artifact | Consumer uses clean cache; GET from Nexus hosted/group |
| Docker blob store usage increases | Assuming image/tag published | Confirm manifest/tag exists and digest/pull match |
| npm `npm view` returns version | Assuming tarball is intact | Run `npm pack` or consumer install; verify integrity |
| Nexus UI Search doesn't show artifact yet | Concluding server never stored it | Check Browse/assets/direct URL/logs; search index can lag |
| CI lost 2xx response | Immediately retrying into immutable release | Verify server state; mark verified if content matches |
| JAR exists without POM | Letting consumers use it anyway | Hold, handle partial; Maven consumers may lose transitive dependencies |

## 9. Handling Incomplete Data: Mutate Only Under Control

Not all "incomplete" data should be deleted immediately:

- **Temporary Docker uploads:** appropriate for `Docker - Delete incomplete uploads` with a safe age threshold.
- **Maven component missing assets:** verify component ID/repository/version, who depends on it, backups, and cutting a new version. Deleting a version already in use can break other pipelines.
- **Invalid npm version:** follow unpublish/deprecate policies and protect consumers; cutting a new version is usually much cleaner to trace.
- **Blob/DB inconsistency:** this is a **data incident**, not routine cleanup. Requires backups and controlled repair procedures.

**Nexus version warning:** Sonatype disclosed an issue affecting **3.83.0–3.89.1**: `Verify and Repair`/`Data Repair Plan` tasks could **erroneously delete valid assets**. Fixed in **3.90.0**. Therefore, **never run repair tasks on affected versions** to "fix" failed uploads; upgrade per official guidance, check patch/release notes, and run repair only for genuine data recovery scenarios with backups and change approval. These tasks **do not replace** client-side publish error handling.

For blob store cleanup/compaction, remember soft-deleted blobs can still occupy disk until compacted; never manually delete files in backend storage. Backups must include **consistent database and blob store snapshots** to enable recovery if remediation causes data loss.

## 10. Production Incident Runbook

### 10.1. Minimum Information in an Incident Ticket

| Group | Fields to record |
| --- | --- |
| Identification | Incident ID, timestamp with timezone, responder, CI run, commit/tag |
| Publish target | Nexus version/edition, hosted repository, URL, Maven/npm/Docker format |
| Artifact | GAV or npm `name@version` or Docker image/tag/digest, SHA-256/Integrity |
| Client | Maven/Gradle/npm/Docker version, flags, timeouts, proxy, account/role (no secrets) |
| Symptoms | Redacted HTTP status/body, request ID, gateway logs, Nexus `nexus.log` |
| Server state | Existing components/assets, manifests/tags, metadata, checksums, consumer downloadability |
| Actions | Any retries attempted, policy changes, deletion/repair approval tickets opened |
| Outcome | VERIFIED / ABSENT / PARTIAL / CONFLICT / UNKNOWN, approver, next steps |

### 10.2. 12-Step Procedure

1. **Scope:** confirm exact format, target hosted repo, version, and timestamp. For multi-module pipelines, pinpoint which modules succeeded/failed.
2. **Pause auto-retries** and block concurrent jobs using the same version; inspect concurrency locks.
3. **Collect evidence** from CI and Nexus/gateways, redacting tokens and sensitive values.
4. **Check system health:** Nexus online, disk space, blob store, database, reverse proxy, TLS, and auth/RBAC.
5. **Inspect hosted state:** files/metadata/manifests for the intended artifact.
6. **Test consumer readback:** test GET/Maven dependency, `npm pack`, or Docker pull from a properly scoped environment.
7. **Compare against baseline:** checksum/digest from build record vs. live artifact in Nexus.
8. **Classify state:** VERIFIED, ABSENT, PARTIAL, CONFLICT, or UNKNOWN.
9. **Select path:** if verified, conclude cleanly; if absent + transient, retry boundedly; if partial/conflict/unknown, hold and escalate.
10. **If modification/deletion is needed:** confirm exact repository/component scope, active consumers, backup/restore readiness, change approval, and authorized operator.
11. **Post-remediation:** release a new version or remediate per process; re-verify from a clean cache/consumer and log audit outcomes.
12. **Prevent recurrence:** tune timeouts/body-size limits, quota/disk alerts, CI gates, release manifests, retry logic, and monitored cleanup tasks.

**Required output:** a release transitions to `READY` only once every required artifact is readable by a consumer, checksum/digest-verified, and matches the release manifest; if unverifiable, keep in `HOLD`. Never "provisionally approve" a package just because CI triggered deploy.

## 11. Hands-On Lab with Acceptance Criteria

**Lab context:** dedicated Nexus Repository environment with `maven-releases-lab` (`Disable redeploy`), `npm-hosted-lab`, and `docker-hosted-lab` with TLS/routing, one CI runner with publish permissions, and one read-only consumer. Never induce outages or run cleanup on production.

### Test 1 — Interrupted Multi-Asset Maven Publish

1. Prepare library `com.acme:pricing-core:1.4.2`; generate and save JAR/POM checksums.
2. In the **lab**, simulate a network drop or manually publish an incomplete asset set; record exactly what Nexus received. Never touch internal blob store filesystems.
3. Observe Maven/HTTP responses, inspect hosted directly, and test downloading from a clean consumer cache.
4. Re-run `mvn deploy` only after evaluating state and obtaining approval. Observe `Disable redeploy` behavior when one asset already exists.
5. Classify the case as PARTIAL and write a **HOLD** decision; explain when to cut version `1.4.3` versus needing admin intervention on the broken component.

### Test 2 — npm Timeout After Publish

1. In the lab, publish `@acme/ui-kit@2.1.0` with `npm publish`.
2. Simulate CI **failing to receive confirmation** after server commit by failing the CI stage artificially (no production network tampering needed).
3. Inspect `npm view`, `npm pack`, and `dist.integrity`. If matching the built tarball, mark **VERIFIED**; do not republish just because the simulated stage failed.
4. Test consumer installation through a group and note any differences between hosted and group/cache behavior.

### Test 3 — Docker Layers Uploaded, Tag Not Yet Ready

1. Build a small image and record its tag and expected digest from the pipeline.
2. Against the lab registry, simulate an interrupted push; distinguish layer upload logs from manifest/tag publication steps.
3. Attempt `docker pull` and compare digests. Never mark success merely because layers consume disk space.
4. Inspect the `Docker - Delete incomplete uploads` task and its **Age in Hours** parameter; **do not run deletion** without confirming no active uploads are running.

### Acceptance Sheet

| Code | PASS criterion | Evidence |
| --- | --- | --- |
| `PUB-01` | Distinguish client errors from server state | HTTP/client logs, asset inventory, ticket decision |
| `PUB-02` | Multi-asset Maven fully verified | GAV, POM/JAR and checksums, clean cache test |
| `PUB-03` | Existing releases never overwritten | `Disable redeploy` policy and HOLD behavior on conflict |
| `PUB-04` | npm metadata and tarball match | `npm view`, `npm pack`, integrity |
| `PUB-05` | Docker manifest/tag and digest verified | `docker pull`, `RepoDigests`, and push logs |
| `PUB-06` | Bounded retries without collisions | State machine diagram, mock run, single publisher |
| `PUB-07` | Safe cleanup | Appropriate task chosen; no manual blob deletion or purging digest-only images |
| `PUB-08` | Runbook and release gate in place | VERIFIED/HOLD status, approver, release record |

### Self-Check Questions

1. Why is an `mvn deploy` timeout insufficient to conclude neither JAR nor POM exists on the server?
2. What happens when retrying a release that already has a POM but no JAR under `Disable redeploy`?
3. Why is `npm view` returning a version insufficient to mark a release complete?
4. Why does pushing all Docker layers without uploading the manifest still leave no complete image?
5. When should `Docker - Delete incomplete uploads` be used, and why should `Delete unused manifests and images` not be substituted?
6. Why is running `Verify and Repair` to fix routine publish errors dangerous, especially on Nexus versions with advisories?
7. If a release includes two Maven modules and one Docker image, and both modules succeed while the image fails, what is the overall release state?

Learners pass when they can **verify state before retrying, preserve valid releases, and restore publish/consume flows without losing other data**, backed by checksum/digest evidence and clear operational decisions.

## 12. Official References

- [Sonatype — Uploading Components](https://help.sonatype.com/en/uploading-components.html): UI upload, `nx-component-upload` privilege, and supported formats.
- [Sonatype — Components API](https://help.sonatype.com/en/components-api.html): `POST /service/rest/v1/components`, multi-asset Maven uploads, and success responses.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): `Disable redeploy`, `Allow redeploy`, and `Read-only`.
- [Sonatype — Pushing Images](https://help.sonatype.com/en/pushing-images.html): Docker push, interrupted uploads, and incomplete upload cleanup tasks.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): `Docker - Delete incomplete uploads`, `Docker - Delete unused manifests and images`, and warnings regarding digest-only images.
- [Sonatype — Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): Docker tags, manifests, layers, and resumable uploads.
- [Sonatype — Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html): staging/tags, rollback, and `nxrm3:staging-delete` scope limits.
- [Sonatype — Nexus Repository 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html) and [Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): data repair bug fix and controlled recovery workflows.
- [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html) and [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): capacity, metadata/blobs, and backups.
