# Image Retention, Deletion, and Garbage Collection Policies

> **Chapter:** Protecting the Registry  
> **Lesson:** Image Retention, Deletion, and Garbage Collection Policies  
> **Module Scope:** `DEVSECOPS_CONTAINER_SECURITY` — protecting containers across image design/building, vulnerability scanning, SBOM generation, registry distribution, and workload deployment. This lesson focuses on the **registry data lifecycle**: keeping enough artifacts for verification, deployment, and recovery; deleting expired objects accurately; and reclaiming blobs safely and auditably.

## 1. Why Are Retention and Garbage Collection Security Issues?

A registry holds much more than a few tags like `latest` or `v1.2.0`: it stores manifests, multi-architecture image indexes, image configs, layers, caches, and sometimes signatures, SBOMs, provenance, or other OCI artifacts. A simplistic policy of "delete images older than 30 days" causes two opposite failures:

- **Keeping too much:** vulnerable images, layers with accidentally embedded secrets, stale base images, unvetted artifacts, and sensitive tokens/metadata linger longer than necessary. Growing storage slows backups, replication, security scans, and recovery; unauthorized access gains more material to exploit.
- **Deleting too early or deleting the wrong objects:** new Pods fail to pull images, restarted nodes lose cache, rollbacks fail, digest-pinned images vanish, signatures/SBOMs become unreachable, or forensic evidence is destroyed. Deleting a manifest can affect multiple tags referencing the same digest.

**The goal is controlled lifecycle management**, not merely shrinking GBs: data still required must stay protected, while expired data must be purged per policy with reconciliation and auditable proof.

After this lesson, learners will be able to:

1. Distinguish tags, digests, manifests, image indexes, blobs, and referrer artifacts when assessing deletability.
2. Explain differences between **untagging**, **manifest deletion**, and **garbage collection (GC)** on the storage backend.
3. Design retention policies by environment, age, trust level, deployment state, rollbacks, evidence, and hold requirements.
4. Execute the workflow: inventory → dry-run/preview → approval → deletion → GC → verification → recovery.
5. Run labs on an isolated registry verifying retained images stay pullable and only unreachable data gets reclaimed.
6. Verify deletion permissions, audits, quotas, replication/sync behavior, and Kubernetes impact.

**Prerequisites:** familiarity with Docker/OCI images, registries, tags, digests, and basic Docker CLI. Labs use Docker Engine on Linux and `curl`; no production registry access is needed. All versions/tags and retention windows below are **training examples** and must be tuned to your vendor, SLOs, regulations, and organizational workflows.

## 2. What Does a Registry Actually Store?

### 2.1. Tags Are Reference Names; Digests Are Content Identifiers

A repository like `registry.example.invalid/platform/payments` might hold tags `pr-184`, `main-9f83ca1`, `v2.7.3`, and `prod`. Tags are mutable labels unless registry immutability is enabled. By contrast, a `sha256:...` digest identifies exact manifest bytes via cryptographic hash.

Example:

```text
registry.example.invalid/platform/payments:v2.7.3
    └── tag points to a manifest or OCI image index

registry.example.invalid/platform/payments@sha256:abc123...
    └── references the manifest/index object by digest

Do not infer:
  "deleted tag v2.7.3" == "freed every layer of v2.7.3"
  "tag prod still exists" == "all platform/child objects remain intact"
```

Deploying with `image@sha256:...` improves content immutability over overwritable tags. However, **digest pinning does not stop a registry from deleting a manifest**. The registry must still retain digests referenced by workloads, releases, or rollback systems.

### 2.2. Relationships Among Manifests, Indexes, and Blobs

An OCI image manifest typically references one configuration blob plus layer blobs. An **image index / Docker manifest list** can reference multiple child manifests for `linux/amd64`, `linux/arm64`, and other platforms. Blobs can be **shared** across multiple manifests and tags.

```mermaid
flowchart TD
    T1["tag: v2.7.3"] --> I["OCI index @sha256:I"]
    T2["tag: prod"] --> I
    I --> M1["Manifest amd64 @sha256:M1"]
    I --> M2["Manifest arm64 @sha256:M2"]
    M1 --> C1["Config blob C1"]
    M1 --> L1["Layer L1 (shared)"]
    M2 --> C2["Config blob C2"]
    M2 --> L1
    M2 --> L2["Layer L2"]
    S["SBOM / signature / provenance"] -. "Subject/referrer relation" .-> I
```

**Implications:** Deleting one tag may free zero bytes if another tag points to the same manifest/index. Deleting an index without checking child manifests can break multi-architecture pulls. Manually deleting a shared layer can corrupt unrelated valid images.

Some registries support **OCI referrers** for signatures, SBOMs, vulnerability reports, provenance, and other artifacts attached to an image digest. How these objects are stored, queried, and cleaned up depends on the registry. Never assume deleting an image automatically cleans up all referrers cleanly, or that a referrer remains discoverable once its subject is deleted.

### 2.3. Concepts Used in Policies

| Concept | Example | Retention Significance |
| --- | --- | --- |
| Repository | `team/orders-api` | Scope for permissions, quotas, and policies |
| Tag | `pr-184`, `v2.7.3` | Mutable name; one digest can have multiple tags |
| Manifest digest | `sha256:…` | Content identifier to retain while referenced by deployments or artifacts |
| Image index | Multi-platform manifest | Must preserve links to all child manifests |
| Blob | Config/layer | Reclaimed only when **no longer reachable** from retained content, per vendor mechanics |
| OCI referrer | SBOM, signature, provenance | May depend on subject digest; needs coordinated retain/delete rules |
| Image cache / registry build cache | Manifest cache, layer cache | Separate lifecycle; may contain unwanted data |
| Soft delete/tombstone | Logical deletion marker | Does not mean bytes are freed or purged from backups |
| GC / storage reclamation | Scanning and deleting unreferenced blobs | May run in background, on schedule, or require separate procedures |

## 3. Distinguishing Untagging, Manifest Deletion, and Garbage Collection

| Operation | Logical Impact | Storage Impact | Special Attention Needed |
| --- | --- | --- | --- |
| **Delete tag / unlink tag** | Removes reference name to manifest/index | Usually does not reclaim blobs immediately | Other tags or direct digest refs may still reference the object |
| **Delete manifest by digest** | Removes manifest/index object from registry per product semantics | Blobs may remain in backend | Can affect **all tags sharing that digest**, child indexes, and referrers |
| **Retention policy expiration** | Controller selects eligible artifacts/tags and deletes per product logic | Does not necessarily free storage instantly | Must understand AND/OR expressions, exclusions, and rule precedence |
| **Garbage collection** | Identifies and removes unretained data | Reclaims physical storage under required preconditions | Race risks if concurrent pushes/uploads/deletes occur |
| **Replica/backup deletion** | Removes data from backup or replication targets | Depends on backup/replica lifecycle | Must honor evidence retention, backup windows, and legal rules |

**Core insight:** "Manifest deleted", "image unpullable", "storage usage dropped", and "all copies of a leaked secret in a layer erased" are **four different statements**. An API may return 404 while blobs await GC, replicas keep copies, object storage snapshots persist, or Kubernetes nodes hold cached images.

Many **managed registries** handle backend cleanup internally; users simply configure lifecycle policies and monitor outcomes. By contrast, **self-hosted Docker Distribution** may require explicitly enabling deletion and running GC separately. Never run Distribution GC commands against Harbor, ECR, ACR, Artifact Registry, or another product's storage without proper operational documentation.

## 4. Threat Model: Why Image Deletion Needs Authorization and Verification

Common risk scenarios:

| Scenario | Risk Path | Consequence |
| --- | --- | --- |
| PR CI holds delete access | Job token has `delete` on release repositories | Sabotages production images; disrupts deploys/rollbacks |
| Overly broad retention | Wrong regex/prefix, missing `release` exclusion | Purges images still deployed or awaiting release |
| Deleting shared manifest | Two tags share one digest; deletion by digest | Multiple tags lose pullability |
| GC runs during push | Mark/sweep sees intermediate upload state | Newly uploaded blobs treated as orphans and deleted, depending on implementation |
| Shared registry object store | Deleting keys/blobs directly in backend bypassing registry API | Corrupts reference graphs; hard to recover |
| Signing/SBOM artifacts purged | Cleanup ignores subject/referrers and evidence retention | Breaks supply-chain verification and investigations |
| Backups lack coverage | Deleting the sole copy when backups are missing or broken | Cannot restore needed image digests |
| Image has secret in layer | Deleting tag only, ignoring replicas, caches, backups | Exposed secret persists elsewhere |

Permissions to **delete manifests/tags**, **edit retention policies**, **run GC**, **delete backups**, and **administer repositories** must be separated from ordinary push/pull access. In particular, build jobs executing untrusted code must never inherit credentials capable of deleting or altering registry policies.

## 5. Designing Retention Policies Based on Origin and Operational Needs

### 5.1. Ask "Who Still Uses This Image?" Before Asking "How Many Days Old?"

Information to gather per digest:

1. **Creation source:** CI run, commit, Git branch/tag, build definition, base image, push timestamp.
2. **Trust tier:** PR test build, dev branch, staging, approved release, third-party image.
3. **Usage status:** Kubernetes Deployments/StatefulSets/DaemonSets/Jobs/CronJobs, GitOps charts/manifests, published releases, other clusters/regions, air-gapped mirrors.
4. **Recovery needs:** currently running versions, N rollback versions, RTO/RPO targets, golden images.
5. **Evidence and policies:** signed images, SBOMs, provenance, scan results, legal holds, incident holds, audit/regulatory retention.
6. **Replaceability:** can it be reproduced identically by digest and dependencies? Are verified copies stored? "Having source code" **does not mean** the exact old image can be rebuilt.
7. **Data relationships:** tags pointing to the same digest, image indexes and child manifests, OCI referrers, cache manifests, shared layers.

"Last pulled" timestamps help when reliably recorded by the registry, yet **cannot be the sole deletion criterion**: workloads run long-term without re-pulling, isolated clusters pull from mirrors, and nodes retain caches until replaced.

### 5.2. Example Retention Matrix

| Artifact Category | Illustrative Policy | Additional Protections |
| --- | --- | --- |
| PR / preview images | Keep 7–14 days after PR closes; cap max recent builds | If used in long-running test environments, register a time-bound exception |
| Feature branches | Keep 30 days and at least last 5 builds per active branch | Do not purge if the digest was promoted to a release |
| `main` / integration branch | Keep 90 days or last 30 builds | Avoid deleting digests used by staging or active investigations |
| Staging | Keep currently running plus 5–10 rollback builds | Retain at least across testing and rollout cycles |
| Production / release | Keep deployed builds, approved rollbacks, and policy-mandated history | Signed digests and related evidence must stay retrievable until expiry |
| SBOMs, provenance, signatures | Keep aligned with artifacts and audit requirements | Some evidence must remain independently after image deletion |
| Incident / legal hold images | Never auto-delete until hold is formally lifted | Restrict who can modify holds; store immutable evidence if needed |
| Build caches | Dedicated TTL and quotas, shorter than releases | Avoid breaking build reproducibility or leaking secrets from caches |

Day counts and thresholds here are **discussion starting points**. Real policies must fit release cadence, capacity, regulatory retention, rollback windows, and recovery capabilities.

### 5.3. "Keep If Any Valid Reason Applies" Rule

A safe design formulation for review:

```text
KEEP(digest) = deployed in any cluster/region
            OR in approved rollback list
            OR belongs to retained immutable release/tag
            OR within unexpired retention window
            OR within protected last-N builds
            OR referenced by policy-retained artifact
            OR under legal hold / security hold / audit hold
            OR required dependency of a retained OCI index

ELIGIBLE_FOR_DELETE(digest) =
    NOT KEEP(digest)
    AND past grace period
    AND reconciled against all related tags/referrers/clusters/replicas
    AND matching preview/approval recorded
```

This is **design logic**, not the policy syntax of a specific registry. Products evaluate rules differently (selecting tags by push time, count, name, retention rules, priority). Always verify real product semantics via preview before enabling.

**Timing nuance:** `pushedAt`, `lastUpdatedAt`, tag assignment time, manifest creation time, and `lastPulledAt` can differ. If `prod` is repointed today to a digest built six months ago, tag-age retention and manifest-age retention yield different outcomes. Policies must explicitly state "age of which object".

## 6. Identifying Active Images in Kubernetes and Pipelines

Inspect declared images in Pod templates of common workloads using **read-only** commands:

```bash
# Run with an appropriately scoped read/list kubeconfig per cluster/context.
kubectl get deployments,statefulsets,daemonsets -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,KIND:.kind,NAME:.metadata.name,IMAGES:.spec.template.spec.containers[*].image'

kubectl get cronjobs -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,IMAGES:.spec.jobTemplate.spec.template.spec.containers[*].image'

kubectl get pods -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,IMAGES:.spec.containers[*].image'
```

This is **baseline** data, not exhaustive: also check `initContainers`, `ephemeralContainers`, active/scheduled Jobs, GitOps desired state, rollback chart versions, images used outside Kubernetes, and unqueried clusters/regions. `image` fields may specify tags; getting actual digests requires checking image IDs/statuses and registries rather than assuming tags still point to what was originally pulled.

Example checking runtime digests on running Pods:

```bash
kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'
```

`imageID` reflects how the container runtime reports active content; normalize it to match manifest/index digests of the proper type. For multi-architecture images, the deployment's index digest can **differ** from the platform-specific manifest digest reported by the runtime.

A **complete usage inventory** cross-references the registry against build metadata, Git releases, multi-cluster inventories, deployment controllers, rollout histories, disaster recovery environments, mirrors, and subject-bound security artifacts.

## 7. Protecting Tags, Digests, and Supply-Chain Evidence

### 7.1. Immutable Tags for Releases

Tags like `v2.7.3` or `release-2026-12` should be protected against overwrites per policy. Mutable tags like `latest` or `main` help experimentation, yet cannot prove exact deployed bytes.

**Release workflow pattern:**

1. CI builds the image, scans CVEs and secrets, generates SBOM/provenance, and signs per policy.
2. Record the actual digest alongside commit/CI run ID in the release record.
3. Promote the vetted image by digest instead of rebuilding something "assumed identical" without re-checking.
4. Apply an immutable release tag if supported by the registry; pin the digest in deployments.
5. Keep the digest protected through rollout, rollback, and audit windows.

**Never rely solely on tag lists as your protected set.** Some systems pin digests in release records and workloads even after tags change or get removed.

### 7.2. SBOMs, Signatures, and Provenance Also Have Lifecycles

An OCI artifact can sign or attest a subject digest. If the subject is deleted:

- Workloads can no longer pull the subject to verify, even if the signature remains.
- Some tools cannot discover referrers once the subject is gone, or registries behave inconsistently.
- Audit regulations may require keeping evidence outside the registry.

Policies must answer: **how long to keep referrers with their subject**, **where to archive evidence copies once subjects expire**, **what grace period precedes orphan referrer cleanup**, and **who confirms data isn't under legal hold**. Never sweep and delete all "untagged manifests" blindly: index child manifests, referrers, and caches may lack tags while remaining essential.

## 8. Garbage Collection: Algorithms and Safety Conditions

### 8.1. Conceptual Mark-and-Sweep

A mark-and-sweep GC mechanism typically operates in two phases:

1. **Mark:** starting from retained objects (manifests/indexes or valid references), traverse links to child manifests, configs, and layers to mark them reachable.
2. **Sweep:** identify unreachable blobs meeting eligibility criteria and remove them from the backend per implementation semantics.

```mermaid
flowchart LR
    A["Retained references"] --> B["Mark: traverse all references"]
    B --> C["Reachable manifests / configs / layers"]
    D["Backend blob store"] --> E["Compare against reachable set"]
    C --> E
    E --> F["Referenced blob: KEEP"]
    E --> G["Eligible orphan blob: DELETE"]
    G --> H["Verify + audit + reclaimed bytes"]
```

**A single blob can serve multiple images.** As long as at least one valid manifest needs that blob, never delete it just because an older image expired. Self-hosted registries can manage cross-repository links and metadata in product-specific ways; never manually delete files/objects via `rm`, object-storage deletes, or filename guesses.

### 8.2. Race Risk When GC Runs Concurrently with Pushes

Suppose a client uploads layers before committing the manifest, and GC sees blobs not yet referenced by any manifest and classifies them as orphans. If GC deletes those blobs before manifest commit, pushes fail or images lose layers. Risk severity depends on registry implementation and version.

For **self-hosted Docker Distribution** using offline GC, the safe sequence is pausing writes or switching the registry to read-only mode per version docs, waiting for active uploads to finish, running GC, and verifying before re-enabling writes.

For Harbor or managed registries, rely on **product-supported GC mechanisms**, schedules, queues, and synchronization—never force Distribution's stop-the-registry workflow onto them.

### 8.3. Garbage Collection and Object Storage

With S3/GCS/Azure Blob or distributed backends:

- Registry metadata, object versioning, replication, bucket lifecycle rules, and backups can stagger physical space reclamation.
- Logical deletion via registry API **does not guarantee** object versions or snapshots are gone.
- Eventual consistency, replication lag, or retrying controllers can skew storage measurements temporarily.
- Bucket lifecycle rules must never expire blobs directly by object age while the registry still references them.

An appropriate success metric is **data becomes unreachable after the verification window and physical usage drops per system semantics**, not "all GB vanish the instant DELETE returns".

## 9. Safe Standard Operating Procedure (SOP) for Retention, Deletion, and GC

### Phase 1 — Inventory and Candidate Selection

Collect at least: registry/repository, tag, manifest digest, media type, push/update timestamps, logical size, owner, CI source, scan status, signature/SBOM/provenance presence, active deployments, rollback status, replicas, legal holds, and deletion rationale.

**Never build candidate lists solely from tag regexes.** For instance, `pr-123` may have been promoted to `v2.7.3`; two tags sharing one digest must not be counted as independent storage items.

### Phase 2 — Preview / Dry-Run and Validation

Run the registry's **preview** feature if available, or compute candidate lists and cross-check against deployment/release inventories. Save a report showing digests, associated tags, rationale, **estimated** bytes, policy, and effective date—excluding secrets.

Enforce invariants:

- Zero digests marked deployed, rollback, or held appear in the deletion list.
- Never delete an index whose child manifests serve a protected artifact; never delete a child manifest still required by a retained index.
- Every tag pointing to a deleted digest has owner approval, or use tag unlinking where appropriate.
- Never delete referrers tied to retained artifacts, and never equate untagged with unused.
- **Verified** backups/recovery paths exist for recoverable images—not just an assumption that "backups exist".
- Abort, monitoring, and rollback/restore plans align with product limits.

### Phase 3 — Grace Period and Approval

Use a waiting period so cluster/service owners can spot issues and object. For example, after retention expires, hold objects in a "candidate" state for 7 more days prior to deletion while notifying owners, registry admins, cluster ops, and security teams. Never replace statutory retention rules with arbitrary default grace windows.

For releases, investigation artifacts, or critical systems, require two-person approval and change/ticket records. Bind every approval to **specific digests and tag sets**, preventing tag retargeting between preview and delete (TOCTOU).

### Phase 4 — Delete via Supported API/Mechanism

- Use supported admin APIs or registry UIs to unlink tags/delete manifests/expire artifacts.
- Immediately before deleting, **re-verify** digests and references; abort and re-evaluate if anything changed since preview.
- Rate-limit deletions and proceed in small batches, auditing who/what/when/why.
- Never run deletion commands against default endpoints, wildcards, or entire registries.
- In multi-region/replicated setups, know whether deletes replicate and whether replication lag can recreate stale tags.

### Phase 5 — Storage Reclamation

Run only if required and supported by the product. For registries needing offline GC, halt writes, drain in-flight uploads, run a dry-run on the exact backend, then execute GC per tested runbooks. Monitor runtime, performance, errors, expected deleted blobs, and reclaimed capacity.

### Phase 6 — Verification and Change Closure

- Pull a representative sample of retained active deployments, a rollback version, and a multi-architecture image **by digest**.
- Verify pull/resolution of manifests, indexes, signatures, SBOMs, and provenance per policy.
- Confirm targeted deleted images are no longer reachable per registry mechanics, accounting for replication/TTLs.
- Reconcile deleted counts, API errors, and actual reclaimed blobs against projections.
- If unexpected impact appears, halt subsequent batches, restore from trusted copies, and investigate root cause.

## 10. Exercise A — Making Retention Decisions from a Mock Inventory

**Objective:** Practice reviewing candidate lists before touching a registry. The mock table below uses this policy: keep PRs 14 days; keep `main` 90 days or last 20 builds; always protect running, rollback, and legal-hold images; keep full child manifests for retained image indexes.

| ID | Tag / Short Digest | Age | Status | Recommended Decision |
| --- | --- | --- | --- | --- |
| A | `pr-101@sha256:A` | 30 days | PR closed, unused, no hold | Candidate for deletion after grace & preview |
| B | `main-c42@sha256:B` | 120 days | Within last 20 builds | **Keep** via count condition |
| C | `v2.7.3@sha256:C` | 210 days | Running in production and rollback target | **Keep** regardless of age |
| D | `test-old@sha256:D` | 200 days | Under active investigation legal hold | **Keep** until hold lifted |
| E | `pr-109@sha256:C` | 45 days | Shares digest with release C | Consider unlinking PR tag only; **never delete manifest C** |
| F | Manifest `arm64@sha256:F` | 210 days | Child of index C, no own tag | **Keep** because index C needs it |
| G | SBOM `sha256:G` | 210 days | Referrer of release C | **Keep** per evidence policy |
| H | `pr-110@sha256:H` | 20 days | PR closed, unreferenced, past grace | Candidate for deletion once confirmed unused |

**Question:** Suppose A and H share a base layer with C. After deleting manifests A/H, may that layer blob be deleted? **No**, because C still references it. Conversely, a unique layer used solely by A/H can be reclaimed once GC confirms zero remaining references.

**Review question:** If E is removed via "delete manifest by digest", what happens? **Risk of deleting C as well**, since E and C are two tags pointing to the same digest. Use a product-supported tag-unlink operation, or leave it alone if safe unlinking isn't supported.

## 11. Exercise B — Manifest Deletion and GC on an Isolated Docker Distribution Registry

This lab demonstrates the gap between **logical deletion** and **storage reclamation**. Run only on a **test machine/VM** Docker Engine—never against real registries. Commands assume Docker CLI, `curl`, and Bash on Linux, permission to run Docker Engine, and network access to pull public images. Never use shared team registry hostnames.

### 11.1. Start a Dedicated Registry with an Isolated Volume

```bash
LAB_REGISTRY=registry-retention-lab
LAB_VOLUME=registry-retention-lab-data
LAB_API=http://127.0.0.1:5005
LAB_REPO=demo/image

docker volume create "$LAB_VOLUME"

docker run -d \
  --name "$LAB_REGISTRY" \
  -p 127.0.0.1:5005:5000 \
  -e REGISTRY_STORAGE_DELETE_ENABLED=true \
  -v "$LAB_VOLUME":/var/lib/registry \
  registry:2

curl -fsS "$LAB_API/v2/"
```

**Limits:** `registry:2` represents traditional Docker Distribution v2; the GC flags here apply to that product, not all registries. On some Docker Desktop or remote-daemon setups, `127.0.0.1` may need adjustment while staying strictly scoped to the private lab. Production registries should pin vetted image digests.

### 11.2. Push Two Images with Different Contents

```bash
docker pull alpine:3.20
docker pull alpine:3.21

docker tag alpine:3.20 127.0.0.1:5005/demo/image:old
docker tag alpine:3.21 127.0.0.1:5005/demo/image:keep

docker push 127.0.0.1:5005/demo/image:old
docker push 127.0.0.1:5005/demo/image:keep

curl -fsS "$LAB_API/v2/$LAB_REPO/tags/list"
```

**Expected:** The API lists `old` and `keep`. These two tags must point to **two distinct digests** so deletion affects only `old`. Never guess from tag names: verify in the next step.

### 11.3. Fetch Digests via HEAD API with Appropriate Accept Headers

Registries can return Docker schema 2 manifests, OCI manifests, or OCI indexes. The `Accept` header selects the desired media type so you don't receive the wrong digest.

```bash
ACCEPT='application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json'

OLD_DIGEST="$(curl -fsSI -H "Accept: $ACCEPT" \
  "$LAB_API/v2/$LAB_REPO/manifests/old" |
  tr -d '\r' |
  awk -F': ' 'tolower($1)=="docker-content-digest" {print $2}')"

KEEP_DIGEST="$(curl -fsSI -H "Accept: $ACCEPT" \
  "$LAB_API/v2/$LAB_REPO/manifests/keep" |
  tr -d '\r' |
  awk -F': ' 'tolower($1)=="docker-content-digest" {print $2}')"

printf 'OLD_DIGEST=%s\nKEEP_DIGEST=%s\n' "$OLD_DIGEST" "$KEEP_DIGEST"

test -n "$OLD_DIGEST"
test -n "$KEEP_DIGEST"
test "$OLD_DIGEST" != "$KEEP_DIGEST"
```

If any `test` fails, **stop the lab before running DELETE**. For multi-arch indexes, also inspect the index and child manifests; this lab demonstrates deleting a single standalone manifest.

### 11.4. Delete the Old Manifest by Digest and Observe

Proceed only after confirming lab endpoint `127.0.0.1:5005`, repository `demo/image`, distinct digests, and zero external workloads using it:

```bash
test "$LAB_API" = "http://127.0.0.1:5005"
test "$LAB_REPO" = "demo/image"
test -n "$OLD_DIGEST"
test "$OLD_DIGEST" != "$KEEP_DIGEST"

curl -i -X DELETE \
  "$LAB_API/v2/$LAB_REPO/manifests/$OLD_DIGEST"

# Retained image must still be reachable.
curl -fsSI -H "Accept: $ACCEPT" \
  "$LAB_API/v2/$LAB_REPO/manifests/$KEEP_DIGEST"
```

In delete-enabled Docker Distribution v2, a valid delete typically returns HTTP `202 Accepted`. Inspect the **actual status** rather than assuming `curl` succeeding guarantees deletion. Other registries may require distinct admin APIs/permissions for tag or digest deletion.

After DELETE, the old image stops being pullable, yet blobs remain in the volume. That is normal pre-GC behavior. Never delete files directly inside the Docker volume.

### 11.5. Run Dry-Run GC While the Registry Is Stopped

This lab uses **offline** GC to avoid concurrent push races. Ensure no other jobs use this lab registry.

```bash
docker stop "$LAB_REGISTRY"

docker run --rm \
  --entrypoint /bin/registry \
  -v "$LAB_VOLUME":/var/lib/registry \
  registry:2 \
  garbage-collect --dry-run /etc/docker/registry/config.yml
```

Inspect the blob list slated for removal in the output. If it lists objects belonging to `keep`, or you are uncertain references are protected, **do not run live deletion**; investigate and explain the cause first.

Once dry-run passes and you confirm **this is your isolated lab volume**, run GC:

```bash
docker run --rm \
  --entrypoint /bin/registry \
  -v "$LAB_VOLUME":/var/lib/registry \
  registry:2 \
  garbage-collect /etc/docker/registry/config.yml

docker start "$LAB_REGISTRY"

curl -fsS "$LAB_API/v2/"
docker pull 127.0.0.1:5005/demo/image:keep
```

**What to observe:**

- Before GC, deleting a manifest does not automatically free layers.
- After GC, unreachable blobs are reclaimed. Freed space may be less than the full image size when layers are shared.
- Image `keep` must remain pullable; if not, treat the lab as **FAILED** and retain lab data to diagnose.
- If `old` lingers in tag listings due to metadata storage quirks, never rely on tag lists alone to judge storage or pullability; verify via real HEAD/GET requests and logs.
- You can compare volume disk usage before/after with an appropriate container tool, keeping in mind physical bytes depend on filesystems and metadata.

### 11.6. Clean Up Lab After Verification

Remove only the **exact** registry container and volume created by this lab once confirmed unused elsewhere:

```bash
test "$LAB_REGISTRY" = "registry-retention-lab"
test "$LAB_VOLUME" = "registry-retention-lab-data"

docker rm -f "$LAB_REGISTRY"
docker volume rm "$LAB_VOLUME"
```

Never use `docker system prune -a --volumes` for lab cleanup, as it can wipe other applications' images/volumes on the host. Never run this lab on production hosts or shared runners.

## 12. Managed Registry Policy Example: Amazon ECR

A simple lifecycle policy on an **Amazon ECR private repository** can expire **untagged** images pushed more than 30 days ago. This is an example lifecycle rule JSON, **not an instruction to apply immediately to a real repository**:

```json
{
  "rules": [
    {
      "rulePriority": 1,
      "description": "Expire untagged images older than 30 days (lab example)",
      "selection": {
        "tagStatus": "untagged",
        "countType": "sinceImagePushed",
        "countUnit": "days",
        "countNumber": 30
      },
      "action": {
        "type": "expire"
      }
    }
  ]
}
```

**Explanation:** ECR selects untagged images by push timestamp and expires matching objects. This rule **does not prove** untagged images are unused by workloads: Kubernetes may pin digests, other artifacts may reference digests, or releases may remain rollback targets despite untagging. Real policies need additional checks and non-tag protections where necessary.

Steps before enabling:

1. Inventory each repository against cluster digests, release systems, SBOMs/signatures, and exceptions.
2. Run **lifecycle policy preview** (or ECR's equivalent) and record which images are targeted and why.
3. Verify policy-edit and delete permissions belong solely to approved admin roles, separated from CI builds.
4. Monitor events/audits, expired image counts, and pullability of retained digests.
5. Understand ECR manages backend reclamation automatically; **never run Distribution `garbage-collect`** on ECR.

Harbor, Azure Container Registry, Google Artifact Registry, GitHub Container Registry, and other registries have **distinct APIs, retention semantics, and GC models**. Read version-specific docs and test on non-critical repositories first.

## 13. Securing Delete Permissions and Policy Edits

Registry permissions span multiple tiers:

| Role | Recommended Permissions | Should Not Hold by Default |
| --- | --- | --- |
| Workload runtime | Pull needed running images | Delete, edit retention, registry admin |
| PR CI build | Push to test repositories if needed, short-lived tokens | Delete/push to releases or alter immutable tags |
| Release CI | Push/promote approved release artifacts | Registry-wide retention/GC management |
| Registry operator | Configure policies, preview, coordinate GC per SOP | Using high-privilege tokens inside untrusted build jobs |
| Security/compliance | Audit, place/lift holds per authorization | Manual ad-hoc deletions lacking justification and evidence |
| Backup/DR operator | Back up and restore per SOP | Sharing publish accounts without controls |

Required controls:

- Scoped RBAC/IAM per repository and action; short-lived tokens kept in secret vaults, never in Dockerfiles/CI logs.
- Protect release tags from overwrites; restrict manifest deletion by digest and lifecycle policy edits.
- Multi-factor authentication for admin accounts where supported; audit every policy change.
- Approve deletions by digest and manifest/tag lists; retain change request IDs and previews.
- Never allow PR pipelines to execute registry deletes, even if CI builds images.
- Maintain an emergency stop or ability to pause cleanup if pull/rollback errors spike.

## 14. Recoverability: Can Deleted Images Be Recovered?

### 14.1. Never Rely on Node Local Caches

Kubernetes may start Pods successfully on a node **already holding a cached image** right after the registry loses that image. Yet Pods on new nodes, rescheduled Pods, or workloads with `imagePullPolicy: Always` will fail. Neither `IfNotPresent` nor `Always` is a backup/storage mechanism.

Retain images in the registry long enough to support **rescheduling, autoscaling, disaster recovery, blue/green, canary, rollouts, and rollbacks**. Digests used by external clusters, registry mirrors, or air-gapped deployments also need explicit retention agreements.

### 14.2. Backups and Restores Must Verify Metadata Too

Depending on the product, backups should cover:

- Manifests/indexes, config/layer blobs, tag links, artifact/referrer links.
- Administrative metadata: projects/repositories, policies, roles, immutable-tag rules, audits, or configs required to restore.
- Encryption keys, KMS policies, storage credentials, and matching replication links.
- Consistent backup checkpoints ensuring restored manifests do not point to missing blobs.

**Practical DR test:** pick a mock release image in a lab registry → record digest → back up via product-supported tooling → delete per test procedure → restore into an isolated environment → pull by digest across both platforms if multi-arch → verify signatures, SBOMs, and provenance. Only after passing can you claim recoverability for that artifact class.

Restoring old data can accidentally reintroduce vulnerable images or exposed secrets. Therefore, **restores must pass security checks and permission re-evaluation**, never auto-promoting every restored tag back into production.

### 14.3. Recovering from Accidental Deletion

1. **Halt** subsequent retention/GC runs and block operations that might overwrite data.
2. Record digests, tags, timestamps, delete logs, executing identity, and affected regions/replicas.
3. Cross-check cluster/release inventories to see which workloads cannot pull or roll back.
4. Restore the **exact digest** from verified backups/replicas/sources; if rebuilding yields a different digest, re-evaluate/re-approve the new artifact.
5. Verify image pulls, scans, signatures, SBOMs, and workload health; revoke tokens or fix policies if abuse occurred.
6. Fix root causes (wrong rule, preview bug, TOCTOU, GC race, excessive permissions) before re-enabling cleanup.

## 15. Observation, Metrics, and Alerting

Do not judge retention solely by "how many images were deleted". A helpful metric set includes:

| Category | Metrics to Observe | When to Alert |
| --- | --- | --- |
| Storage | Logical bytes, physical bytes, object count, growth rate, quotas | Quota nearly full or cleanup fails to reclaim space |
| Policy | Candidate count, protected count, held count, preview rejections | Sudden spike in candidates after a rule change |
| Deletion | Deleted tags/manifests, error codes, retries, executing actor | Deletions exceed threshold or touch active digests |
| GC | Runtime duration, blobs/bytes reclaimed, dry-run mismatches, errors | GC runs concurrently with writers or anomalous blob counts |
| Availability | Pull 401/403/404/5xx, `manifest unknown`, `blob unknown` | Pull errors spike post-retention/GC |
| Supply chain | Signature/SBOM/provenance checks post-cleanup | Retained images missing required referrers |
| DR | Last restore drill time, restore duration, digest match | Failed digest match or missing platform manifests |
| Audit | Policy edits, privileged deletes, unapproved deletions | Unexpected role executing deletes |

**Thresholds and SLOs** must be tuned to operations. If `lastPullTime` is unreliable, never use "no pulls in 30 days" as the sole deletion trigger. Prefer **negative signals**: the digest no longer appears in deployment/rollback/hold/release inventories.

## 16. Common Operational Failures and Diagnostics

| Symptom | Possible Causes | Controlled Diagnostic Check |
| --- | --- | --- |
| Deleted tag, storage usage didn't shrink | Blobs shared by other manifests or GC hasn't run | Compare manifest digests and references; inspect GC/lifecycle reports |
| API `DELETE` returns `405`/`UNSUPPORTED` | Registry disallows deletion or wrong endpoint/method | Check permissions, product capabilities, and delete config |
| Deleting `old` broke `prod` | Both tags shared the same manifest digest | Check tag-to-digest mappings before deleting; use tag unlink if supported |
| Pushes/pulls break after GC | GC race deleted in-flight uploads or metadata inconsistency | Stop GC, collect logs, check read-only/writers, restore |
| `amd64` pulls fine, `arm64` fails | Index/child manifest or platform blobs deleted | Inspect manifest/index and test multi-arch pulls in test environment |
| Release image remains, signature/SBOM vanished | Referrers/subjects purged by separate rule | Check artifact policies, OCI referrer discovery, and evidence backups |
| Retention deleted images from "idle" cluster | Inventoried only one cluster or relied only on last-pull | Expand inventory to multi-cluster/DR/GitOps sources |
| Delete succeeded, objects persist in backup | Versioned object storage or snapshots with distinct TTLs | Check replica lifecycles, retention policies, and legal holds |
| Cleanup slow or out of memory | Huge repository; GC graph traversal resource-heavy | Measure metrics; use maintenance windows/vendor-supported tuning |
| Restored image has a different digest | Rebuilt instead of restoring exact artifact, or missing manifest metadata | Compare original digests; re-verify signatures and release records |

## 17. Analysis Scenarios

### Scenario A — Keep Only the Latest 10 Tags

A repository mixes `main-<commit>` tags and immutable release tags. A "keep newest 10 tags" policy deletes a running production image because it updates infrequently.

**Resolution:** separate production/rollback artifacts into a verified protected set; retain immutable release tags and pinned digests; apply age/count pruning strictly to separate test-build tiers.

### Scenario B — Delete All Untagged Manifests

A multi-arch index carries tag `v3.0.0`, while its child manifests have no individual tags. A cleanup job purges all untagged manifests.

**Resolution:** never treat tags as the entire reference graph. Retain index child manifests and policy-covered referrers. Use product-supported GC/retention with previews.

### Scenario C — Wanting to Delete a Secret-Exposing Image Immediately

A layer contains a production credential. An operator deletes tag `v2.1.0` and declares the secret remediated.

**Resolution:** **revoke/rotate the secret immediately**, and trace propagation across image layers, registry replicas, caches, CI artifacts, nodes, and backups. Use controlled deletion policies to remove the image while preserving investigative evidence without destroying logs/audits. Deleting a tag never invalidates an exposed credential.

### Scenario D — Daily GC Runs While Builders Push

A self-hosted registry runs offline GC nightly while builds run 24/7. Afterward, `blob unknown` errors appear.

**Resolution:** stop GC, investigate races between uploads and mark/sweep, enforce maintenance/read-only windows or switch to product-supported online GC, and verify data integrity before re-enabling.

### Scenario E — Digest Deleted While Pods Keep Running

Operations thinks everything is fine because existing Pods stay healthy; when a node fails and Pods reschedule onto a fresh node, image pulls fail.

**Resolution:** inventory digests from live workloads and release records; protect active digests even if untagged. Never treat node caches as DR copies.

### Scenario F — Storage Grows After Deleting Thousands of Tags

An administrator deletes thousands of old tags, yet storage consumption keeps climbing.

**Resolution:** distinguish tag counts, unique manifests, shared layers, unreferenced blobs, and physical bytes; inspect replication/versioning/backups, GC timing, and backend lag. Consider pruning build caches while retaining justified digests.

## 18. Pre-Production Checklist for Real Registries

### Design and Inventory

- [ ] Agreed on owners, repositories, SLAs/SLOs, retention windows, rollback counts, and grace periods.
- [ ] Inventoried **all** clusters, namespaces, regions, GitOps/release records, DR/mirrors, and artifact referrers.
- [ ] Distinguished tags, manifest digests, image indexes, platform manifests, and shared blobs.
- [ ] Protected deployed, rollback, legal-hold, and forensic/evidence digests.
- [ ] Separate policies exist for PRs, features, `main`, staging, releases, caches, and SBOMs/signatures/provenance.
- [ ] Clearly defined whether rules evaluate tag age, push age, manifest update, or pull time.

### Deletion and GC

- [ ] Ran preview/dry-run and saved digest/tag lists alongside approver records.
- [ ] Re-validated candidate lists immediately prior to deletion with abort controls if references changed.
- [ ] Separated delete, policy-edit, and GC permissions from CI push/pull access.
- [ ] Enforced grace periods and owner notifications; skipped all held objects.
- [ ] Used supported product APIs/GC rather than deleting directly from storage backends.
- [ ] For offline GC, halted writes/uploads inside an approved maintenance window.
- [ ] Tested on lab repositories, including multi-architecture images and security artifacts if supported.
- [ ] Never confused tag deletion with manifest deletion or physical byte reclamation.

### Verification and Recovery

- [ ] Post-cleanup, successfully pulled active and rollback images **by digest** across required platforms.
- [ ] Retained signatures, SBOMs, provenance, and referrers remain retrievable.
- [ ] Measured logical/physical bytes, GC output, audit events, and pull errors.
- [ ] Tested backup/restore preserving original digests, manifests/indexes, and required metadata.
- [ ] Recovery, incident containment, and cleanup-pause runbooks exist.
- [ ] Credential revocation and copy-tracing steps exist when images leak secrets.

## 19. Self-Check Questions

1. An image has three tags pointing to one manifest. Does deleting one tag definitely free storage?
2. Why can a `linux/amd64`/`linux/arm64` image index break if untagged manifests are purged?
3. Why must deployed digests be collected across all clusters and release inventories prior to deletion?
4. Why can an image whose tag was deleted still persist in the registry backend or backups?
5. What is the difference between an object **eligible for delete** and a blob **eligible for GC**?
6. What is the first required action when a secret leaks in an image layer: deleting the tag only, or revoking the secret?
7. Why shouldn't offline GC run concurrently with image pushes?
8. If you track only deleted tag counts without monitoring reclaimed bytes and pull errors, what evidence is missing?

**Suggested answers:** (1) No—other tags or shared blobs remain; (2) untagged child manifests are still referenced by the index; (3) to preserve running and rollback images; (4) logical deletion differs from GC and replica lifecycles; (5) manifests/tags slated for policy removal vs. unreachable blobs; (6) revoke/rotate credentials and investigate while handling artifacts per workflow; (7) avoid upload/mark/sweep races; (8) actual backend storage impact, availability, and artifact integrity.

## 20. Key Takeaways

**Retention answers "what must be kept and why"; deletion answers "which referenceable objects can be removed"; garbage collection answers "which blobs are truly no longer used".** The three are related, not identical. In DevSecOps workflows, digest-pinned images, rollbacks, signatures, SBOMs, provenance, and investigative materials all need protection. A sound registry policy combines multi-environment inventories, permission separation, previews, grace periods, pull verification, and tested restores—only then reclaiming storage through product-supported mechanisms.
