# Image retention policies and the limits of deleting tags alone

## 1. Objectives and operational scenario

A registry holding application Docker images can grow rapidly when every commit, pull request, and deployment pushes another image. Operations begins deleting old tags to save storage, only to discover afterward: the storage bill does not drop immediately; some releases can no longer be pulled for rollback; or running images still work yet creating a new container fails to pull.

The issue stems from the fact that **a tag is not the entire image**. An image is stored in a registry via manifest documents, image configurations, and content-addressed blobs/layers. A tag is primarily a **mutable reference name** pointing to a manifest or image index. Deleting a tag, deleting a manifest, deleting unreferenced blobs, and reclaiming storage are related actions, yet **not synonymous**.

This lesson belongs to the **Registry** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. The topic connects with Docker Engine architecture, images, BuildKit/Buildx, Compose, supply chain security, build optimization, and managing image lifecycles from development to production.

After this lesson, you will be able to:

- Describe the relationship **repository – tag – manifest/OCI image index – config – layer/blob – digest**.
- Explain why **deleting a tag** may only remove an access name without freeing storage, and why deleting the wrong manifest can break multiple tags.
- Distinguish deleting **images/tags in a local Docker Engine** from deleting references/manifests in a **remote registry**.
- Design retention policies by environment, age, build count, deployment state, releases, and compliance requirements.
- Protect images by **digest** for deployment, rollback, incident investigation, SBOMs, signatures, and attestations.
- Understand **garbage collection (GC)**, layer sharing, delayed storage reclamation, and differences across registries.
- Run safety checks before/after cleanup to avoid accidentally deleting actively used artifacts.
- Troubleshoot "deleted tags yet storage did not shrink," "pull by digest failed," and "retention broke multi-platform images."

## 2. How is an image actually stored in a registry?

### 2.1 Reference model

A registry stores content that clients resolve by repository and reference. A reference such as `registry.example.com/team/api:1.4.2` consists of:

- **Registry**: `registry.example.com`, the server/service distributing artifacts.
- **Repository**: `team/api`, the named group managing images in the registry.
- **Tag**: `1.4.2`, a human-readable name pointing to a manifest or index at query time.
- **Digest**: content hash, e.g., formatted `sha256:...`, identifying a manifest, index, or blob by exact object.
- **Image manifest**: describes the image configuration and filesystem layers.
- **Image index/manifest list**: points to multiple manifests (typically by platform) and may include descriptors for artifacts/attestations depending on structure.

```mermaid
flowchart TD
    T1["Tag: team/api:1.4.2"] --> IDX["OCI image index (digest A)"]
    T2["Tag: team/api:stable"] --> IDX
    IDX --> AMD["Manifest linux/amd64 (digest B)"]
    IDX --> ARM["Manifest linux/arm64 (digest C)"]
    AMD --> C1["AMD64 Config"]
    AMD --> L1["Shared layer blob"]
    AMD --> L2["AMD64 layer blob"]
    ARM --> C2["ARM64 Config"]
    ARM --> L1
    ARM --> L3["ARM64 layer blob"]
    SB["SBOM / signature / attestation"] -.->|"Artifact/referrer relationship per registry"| IDX
```

The diagram shows one possible layout. Both `1.4.2` and `stable` can point to **one index digest**; AMD64 and ARM64 images have separate manifests; layers with identical content can share a digest.

**Deleting tag `stable` does not automatically trigger deletion of shared layer blobs.** If `1.4.2` still references the index, content along that reference path must remain available. Conversely, deleting a manifest or index via a broad-impact API can render multiple other names or references unusable, depending on how the registry manages data.

### 2.2 An image has multiple digest types

| Object | Digest identifying it | Role when retaining/deleting |
| --- | --- | --- |
| OCI image index / Docker manifest list | Digest of the index/list document | Locks the child manifest set and metadata of a multi-platform reference |
| Single-platform manifest | Digest of that specific manifest | Points to that platform's config and layers |
| Image config | Digest of the config document | Describes image configuration and properties |
| Layer/blob | Digest of blob content | Filesystem data that multiple manifests can share |
| Artifact/SBOM/attestation | Digest of artifact manifest and related blobs | Security/quality evidence whose lifecycle ties to the image |

The **index** digest does not equal the AMD64 manifest digest, nor does it equal any individual layer digest. In a multi-platform workflow, pinning the AMD64 manifest digest does not replace pinning the **index digest** if you want a single reference to auto-select both AMD64 and ARM64.

### 2.3 A tag is a name, not a full copy

A registry can attach many tags to the same manifest or index; thus tag count **does not equal** the number of independent layer sets.

Logical example:

```text
team/api:1.4.2  ─┐
team/api:stable ─┼──> sha256:<index-digest>
team/api:prod   ─┘
```

Here, three tags can point to a single artifact. Deleting one tag leaves the other two still pointing to the artifact. Conversely, deleting a **manifest/index by digest** in some registries can affect all tags pointing to that digest. Never assume "deleting one tag deletes one copy of the data" when planning storage.

### 2.4 Content-addressable storage and deduplication

Blobs are identified by digest. Registries can avoid storing duplicate copies of identical content depending on product deduplication mechanisms, storage backends, or repository scopes. Different images sharing a base image can reference the exact same blobs.

This leads to three consequences:

1. **Adding another tag** to the same digest usually does not create extra copies of all layers.
2. **Deleting a tag or manifest** does not necessarily free layers if other objects still reference that content.
3. **Billed storage** may follow service-specific logic—including blob storage, retention, replication, soft-delete, or snapshots—and will not match the bytes shown by `docker image ls`.

Never assume every registry shares blobs, bills storage, or scopes GC the same way.

## 3. Deleting tags, deleting manifests, and deleting blobs: three distinct actions

### 3.1 Deleting or unlinking a tag (untag)

On registries supporting individual tag deletion, this removes a **reference name** from the repository. The manifest/index that the tag pointed to may:

- Still be referenced by another tag in the same repository.
- Remain accessible by digest if the product retains the content.
- Become untagged or marked for cleanup policy.
- Enter soft-delete, a grace period, or a GC queue depending on the registry.

**You cannot assert a universal rule that deleting a tag always keeps or always deletes its manifest.** Read the docs and test the behavior of your actual registry: Docker Hub, GitHub Container Registry, GitLab Container Registry, Harbor, Amazon ECR, Azure Container Registry, Google Artifact Registry, self-hosted Docker Distribution, and others have different API, retention, and storage lifecycle models.

A successful tag deletion only confirms an operation on the **reference/tag** under that service's semantics; it does not prove physical storage bytes have been reclaimed.

### 3.2 Deleting a manifest or image version

Some products provide "delete image version," "delete digest," or "delete manifest" actions. The blast radius can be wider than deleting a single tag:

- The deleted manifest may be the target of **multiple tags**.
- Deleting a **multi-platform index** can break multi-platform resolution even if child manifests/blobs still exist.
- Deleting a child manifest leaves the index referencing that digest **incomplete or unpullable** on the affected platform.
- If the deleted artifact is the target of signatures/SBOMs/attestations, evidence may become orphaned or cleaned up per product policy.

Many registry UIs do not clearly distinguish "delete tag" from "delete version/digest." Before clicking Delete, determine the **actual object being deleted**, not just the button label.

### 3.3 Deleting blobs and reclaiming storage

Blobs/layers can remain even after no retained manifest references them. Reclaiming unused blobs generally requires **garbage collection**, lifecycle tasks, or registry storage cleanup procedures.

**Reachable** generally refers to content still along a retained reference path (tag, manifest, index, artifact, or metadata per product rules); **unreferenced** means content no longer within the retained set as defined by the registry.

Only the registry/backend has complete visibility to decide which blobs are safe to reclaim. Never manually delete files directly in the storage backend via filesystem commands outside the product's supported procedure: doing so can corrupt the registry, break other images sharing blobs, or desynchronize metadata.

### 3.4 Why doesn't `docker image rm` delete from the registry?

```bash
docker image rm my-app:old
```

This command affects the **image store in the Docker Engine connected to the CLI**. It does not send a request to delete `my-app:old` from a remote registry simply because the image originated there.

Distinguish:

| Operation | What is affected | What does NOT happen automatically |
| --- | --- | --- |
| `docker image rm ...` | Images/tags/metadata in the local or context-selected remote Engine | Does not delete tags/manifests in a remote registry |
| `docker system prune` | Various unused objects on the target Engine, per flags | Not a registry retention tool; risks deleting active workload/cache data |
| Delete tag via registry UI/API | Reference name on the registry, per product semantics | May not immediately delete blobs or shrink storage |
| Delete digest/version on registry | Manifest/index and related links per product API | Not guaranteed to affect only a single tag |
| Registry GC | Blobs/artifacts no longer kept per registry graph/policy | Not a command to clean running containers on hosts |

If the CLI uses a remote Docker context, `docker image rm` affects the **remote Engine**, not necessarily your laptop. Always run `docker context show` before acting.

## 4. When does deleting a tag actually free storage?

Consider three cases:

### Case A — Two tags sharing one digest

```text
api:1.4.2  ─┐
api:stable ──┴──> manifest/index A --> blobs B, C, D
```

Deleting `api:stable` usually does not reclaim blobs B, C, and D because `api:1.4.2` still needs manifest/index A. Reducing tag counts cleans up naming but does not necessarily free bytes.

### Case B — Last tag of an older version removed

```text
api:old --> manifest/index X --> blobs P, Q, R
api:new --> manifest/index Y --> blobs P, Q, S
```

Suppose no remaining tag/digest/metadata requires keeping X under registry policy. Once X is excluded from the retained set and GC runs, blob R **can** be reclaimed; blobs P and Q **must be kept** because the new image still references them.

Thus, reclaimed space does not equal the full apparent size of `api:old`. It depends on **newly unreferenced content**, GC policy, and the storage mechanism.

### Case C — Image untagged, yet deployment pins digest

```text
Deployment: api@sha256:<old-digest>
Tag api:old --> old-digest
```

If deployments pin digests, removing `api:old` might not stop running containers. However, a new node or future scale-out event needs to **pull by digest**; the registry may allow or deny this depending on whether the manifest was kept.

**Special note:** "Running containers kept working after deleting the tag" does not prove rollback, disaster recovery, or scaling new instances will succeed. Existing nodes may hold content in local caches while the registry no longer has the artifact to pull.

## 5. Registry garbage collection: why doesn't space drop immediately?

A registry typically needs to determine the retained content set and then reclaim unused data. Actual implementations include **mark-and-sweep**, asynchronous cleanup, background jobs, lifecycle services, or provider-specific sweeps.

```mermaid
flowchart LR
    RET["Retention selects candidates"] --> GUARD["Check protected references"]
    GUARD --> DEL["Untag / delete version via supported API"]
    DEL --> WAIT["Soft delete, grace period, or GC schedule"]
    WAIT --> MARK["Registry marks retained blobs"]
    MARK --> SWEEP["Reclaim eligible content"]
    SWEEP --> MET["Measure actual bytes and pullability"]
```

### 5.1 Reasons storage has not decreased yet

- **Another tag points to the same digest**: no content is actually unreferenced yet.
- **Other images share layers**: base images and common libraries still need those blobs.
- **Registry defers GC**: deletion only marks items pending cleanup.
- **Soft-delete or retention window**: data is kept for recovery per policy.
- **Artifacts/attestations/caches**: related manifests or blobs are still referenced by another object.
- **Replication, backups, snapshots, or backend policies**: data has not been reclaimed across all replicas or remains counted in billing.
- **Caching / metric lag**: storage dashboards do not update instantaneously.
- **Different quota/size definitions**: logical size, physical used bytes, and billable bytes can differ.

Never conclude GC is broken merely because a chart hasn't dropped minutes after deleting tags.

### 5.2 Self-hosted vs. managed registries

With self-hosted registries based on Docker Distribution, deleting manifests and running garbage collection have specific configuration, permission, and consistency requirements. Some traditional GC modes require **blocking new writes or operating in maintenance/read-only mode** during GC to prevent newly pushed data from being deleted by mistake. Other versions/configs support different strategies.

With managed registry services, the provider usually handles GC, deletion APIs, soft-delete schedules, and storage metrics; users **cannot** run GC commands directly on the backend.

**Operational rule:** never copy a GC command from another registry's guide and run it on production. Verify **exact product, version, storage backend, replication, backups, read/write mode, and official documentation** first.

### 5.3 Which storage metrics can be trusted?

| Metric | What it tells you | What it does NOT prove |
| --- | --- | --- |
| Tag count in repository | How many reference names are managed | Total actual stored bytes |
| Manifest/version count | How many artifact records or manifest versions exist | Unique blob count |
| Sum of image sizes displayed | Logical size of manifests/layers from a tooling view | Physical bytes after dedup/GC |
| Registry used storage | Stored capacity per provider/backend metrics | Total billable storage when snapshots/replicas exist |
| Billable storage | Metric used for provider billing | Actual availability on deployment nodes |
| Digest pull test | Whether the artifact remains retrievable | Whether the registry can restore any older version |

To evaluate retention effectiveness, record metrics **before and after across a sufficiently long window**, while verifying protected digests remain pullable.

## 6. Designing retention policies around operational goals

A retention policy is a set of rules defining **which artifacts must be kept, which can be removed, and when execution occurs**. Good rules reflect environment and risk—not simply "delete every tag older than 30 days."

Typical goals:

- Control storage costs and the volume of CI-generated artifacts.
- Keep enough versions to roll back failed deployments.
- Ensure active production/staging images remain pullable when replacing nodes or scaling out.
- Preserve evidence for incident response, provenance, SBOMs, signatures, audits, and compliance.
- Remove abandoned or expired experimental artifacts.
- Prevent overwriting or accidentally deleting critical release tags.

### 6.1 Illustrative retention matrix

These are **reference example policies**, not mandatory universal timeframes:

| Artifact group | Illustrative rule | Protection conditions |
| --- | --- | --- |
| PR/feature branches | Consider deleting 7–14 days after creation or after PR closes | Keep if still used by tests/incidents or flagged as exempt |
| Development CI | Keep latest 20–50 builds, plus TTL as needed | Do not delete digests running in dev that need reproduction |
| Integration/staging | Keep 30–90 days or enough recent test cycles | Protect builds under test and candidates awaiting promotion |
| Production releases | Keep at least running builds plus defined rollback set | Protect approved releases, deployed digests, and related evidence |
| Security/incident snapshots | Keep until investigation closes or legal hold ends | Legal hold, audit, and owner sign-off |
| Internal base images | Based on support lifecycle/upstream and child image dependencies | Do not prune bases still needed for rebuilds/rollbacks per policy |
| Build cache artifacts | Separate TTL/size thresholds for cache | Separate cache from release images and enforce access controls |

Numbers must be derived from **RTO/RPO, rollback needs, release velocity, storage capacity, legal constraints, and upstream reliability**. Never treat 7 or 30 days as a universally correct security default.

### 6.2 Count-based and age-based rules

Two common rule types:

- **Keep last N:** retain the N newest versions by an ordering criterion supported by the registry.
- **Expire older than X:** mark artifacts exceeding an age threshold for cleanup evaluation.

Clearly define what "newest" is based on: push timestamp, manifest creation time, tag update time, last pull time, or pipeline metadata timestamps. **Last pulled** is not a reliable standalone indicator of active use, because node caches, pull policies, and missing logs skew that data.

A production image rarely pulled for months **can still be critical** for disaster recovery. Never delete solely because of low pull counts.

### 6.3 Protecting via labels, tags, and digest allowlists

Image names can be organized by purpose, for example:

```text
team/api:pr-381-a91e2b4
team/api:commit-a91e2b4
team/api:release-1.4.2
team/api:staging
team/api:stable
```

- PR/commit tags easily identify short-lived artifacts, though policies must verify whether the PR/commit is still actively referenced.
- `release-*` tags can be protected, ideally paired with immutable tag policies and release records.
- `staging`/`stable` tags are usually moving pointers. They give humans convenient references yet do not replace immutable digest records.
- A **digest allowlist** built from running deployments, approved releases, and the rollback set is generally more trustworthy than tag-name regexes alone.

**Never rely on a simple regex as your sole protection layer.** A production digest might not carry a `prod-*` tag in the registry after promotion or digest-based deployment.

## 7. Identifying actively used images before deletion

### 7.1 A running image does not mean its tag still exists

Once a container is created, Docker Engine keeps the image data needed for that container to run. Deleting a tag in the registry does not cause running containers to stop immediately. However, these situations require re-pulling from the registry:

1. A new node joins the cluster or a new replica is scheduled.
2. A workload is rescheduled from node A to node B.
3. A node's cache/image store is cleared during maintenance or disk loss.
4. A rollback needs to recreate an earlier version.
5. Disaster recovery rebuilds infrastructure from deployment specs.
6. A digest-pinned image is re-pulled to verify or scan.

Hence, **currently running** is only part of the retention criteria. You must ensure **artifacts remain redistributable** across all committed recovery scenarios.

### 7.2 Gathering the protected inventory

Data sources to combine:

| Source | Important info | Limitation |
| --- | --- | --- |
| Deployment manifests / Compose | Image references configured for services | Tags may have changed content since deployment |
| Docker Engine inspect | Image IDs and runtime info on each host | Image ID/config digest does not always equal registry manifest digest |
| Registry/API metadata | Which digest tags currently point to, repo, manifest/index, status | Unaware of everywhere the artifact is used |
| CI/CD release records | Commits, build outputs, index digests, approved stages | Must be recorded accurately and protected from overwrites |
| Multi-node/cluster inventory | Actually running versions and pinned digests | Does not cover all rollback artifacts |
| Incident/Compliance inventory | Artifacts under legal hold or needed as evidence | Often managed outside pipelines |
| Security attestations/signatures | Evidence bound to image digests | Must verify digest linkage and retention policy |

Never take `docker image inspect .Id` on a host and assume it is the **registry manifest/index digest**. Docker Image IDs usually reflect image configuration, whereas `RepoDigests` or registry inspection provides the registry perspective. To build an allowlist, use **registry digests** from push/promotion records or registry queries.

### 7.3 Multi-platform requires protection at the index level

In an AMD64 + ARM64 release:

```text
team/api:1.4.2
  -> index digest I
      -> amd64 manifest digest A
      -> arm64 manifest digest B
```

To retain the release for both platforms, protect **index I and all required reachable artifacts**, not only the AMD64 manifest. Accidentally deleting B can break pulls on ARM64 nodes while AMD64 CI continues passing.

When an index includes SBOM/provenance/attestation descriptors or external referrer artifacts, inspect and protect them according to your registry/product model.

## 8. Designing guardrails to prevent accidental deletion

A safe image cleanup workflow should layer multiple safeguards:

1. **Inventory:** enumerate repositories, tags, manifests/digests, platforms, sizes, and management state.
2. **Protected set:** identify digests of running deployments, rollback targets, approved releases, and held artifacts.
3. **Candidate selection:** find expired/excess artifacts **only after excluding the protected set**, not by tag pattern alone.
4. **Dependency graph:** check other tags sharing the digest, multi-platform indexes, signatures, SBOMs, OCI referrers, and linked artifacts.
5. **Dry-run/report:** generate a proposed deletion list with reasons, digests, tag counts, and owners; delete nothing on dry runs.
6. **Grace period:** notify/mark candidates before deletion so owning teams can retain or contest items.
7. **Approval:** require sign-off for production, shared bases, or regulated data.
8. **Delete via supported API:** act at the exact scope (tag or manifest) with least privilege.
9. **Verify:** confirm protected digests remain retrievable from the registry and new deploys/rollbacks succeed.
10. **GC/metrics:** wait for backend reclamation per schedule; compare logical, physical, and billable storage.
11. **Audit:** record requester/approver, candidate set, actions, and outcomes, including partial failures.

This is a business workflow, not an invitation to write scripts directly modifying storage backends. When a registry provides a native retention engine, map these guardrails onto the product's actual capabilities and require preview reports.

### 8.1 Do not infer safety from `latest` or tag ordering

`latest` is merely a reference name—never guaranteed to be the newest or safe to roll back to. Conversely, a stable rollback build might carry a very old `release-1.2.0` tag that must still be kept to meet RTO.

A policy keeping only the 10 most recent tags could wipe out the single rigorously tested release while keeping 10 experimental builds. Classify artifacts by approval state and purpose.

### 8.2 Tag immutability and preventing overwrites

In registries supporting immutable tags, you can prohibit updating `release-1.4.2` once published. This reduces tag drift to other digests and improves traceability.

However:

- **Immutable tags** do not automatically prevent tag deletion by accounts with sufficient rights, unless the product offers an explicit delete-lock policy.
- An immutable tag can still point to a vulnerable image or faulty release.
- Emergency administrative rights may be needed to yank a malicious image; define an exceptional audited process for this.
- Moving tags like `stable` should not be mixed under immutability rules meant for versioned tags.

## 9. Retention for multi-architecture images and security artifacts

### 9.1 Indexes, child manifests, and shared blobs

A multi-platform tag may point to an index shared across multiple tags. Before deleting that tag, consider:

- Do other tags still point to the index?
- Is the index referenced by digest-pinned deployments or rollback records?
- Are the AMD64/ARM64 manifests referenced by another index?
- Are shared layers used by other images?
- Will the image store and registry still serve every required platform after cleanup?

Never define GC as "delete a layer if no tag directly carries its name." Layers do not carry tags that way; cleanup must traverse the manifest/index graph and valid retention rules.

### 9.2 Signatures, SBOMs, and OCI referrers

In supply chain security pipelines, images may be accompanied by:

- **SBOMs** listing packages/dependencies for component tracking.
- **Signatures** proving an artifact/digest was signed by a policy-approved identity or key.
- **Provenance/attestations** recording source, builder, and release process details.
- **Scan reports** and evaluation history.
- **OCI referrers** or separate artifact stores linking evidence to digests.

These artifacts have **related retention lifecycles yet do not always share deletion semantics**. Some registry GC implementations understand artifact references; others use separate tags or paths; others store referrers externally.

If you delete an index manifest while keeping a signature targeting the old subject digest, you retain evidence without an image to recover. Conversely, careless GC can delete evidence while the image remains. Policies must **retain and delete as linked sets**, verified against your actual registry/toolchain.

### 9.3 Security does not mean keeping everything forever

An image with critical vulnerabilities or policy violations should not remain deployable just because it is needed for investigation. You can **block deployment, revoke normal pull access, or quarantine it** while retaining the artifact in a controlled evidence area if needed.

Separate two concepts:

- **Deployable availability:** who is allowed to pull/run this image in production.
- **Evidentiary retention:** whether the original artifact, scan reports, and provenance must be preserved for forensics or compliance.

A sound security policy does not force "delete everything banned immediately" if doing so destroys legally held evidence.

## 10. Safe pre-deletion verification workflow

### 10.1 Select the right Docker Engine and registry

Before acting, confirm what you are inspecting:

```bash
docker context show
docker version
docker info
```

`docker context show` indicates which Engine the CLI targets. That Engine may be a remote host; **it does not define the registry's permissions or retention settings**. The target registry must be checked separately via its URL/repository and management plane.

Only perform deletions in registries you are authorized to manage and with a retention plan in place.

### 10.2 Inspect manifests/indexes without modifying the registry

Given pull permissions or a public repository:

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
docker buildx imagetools inspect --raw registry.example.com/team/api:1.4.2
```

These are **illustrative references**, not a live lab registry. These read-only commands inspect metadata to show whether the reference points to a single manifest or a multi-platform index, along with platforms and digests.

Record:

- Inspected repository/tag.
- Index/manifest digest the tag resolves to.
- Platform list and child manifests if present.
- Inspection timestamp plus related environment and pipeline names.
- Protected set and retention rationale for each digest.

### 10.3 Compare whether two tags actually represent different data

Suppose you have `team/api:release-1.4.2` and `team/api:stable`:

```bash
docker buildx imagetools inspect registry.example.com/team/api:release-1.4.2
docker buildx imagetools inspect registry.example.com/team/api:stable
```

If the root digest is identical, both tags currently point to the same manifest/index. Deleting one tag usually preserves data needed by the other, depending on registry support, yet you must not infer storage has shrunk.

If the digests differ, inspect the graph and retention needs; never assume differing digests mean completely disjoint layer data.

### 10.4 Registry API: read the digest before deciding

Registry Distribution APIs typically provide manifest inspection via requests like:

```http
HEAD /v2/team/api/manifests/1.4.2 HTTP/1.1
Host: registry.example.com
Accept: application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json
Authorization: Bearer <valid-issued-access-token>
```

This is an **HTTP structure example**, not a literal command to execute; the token is a placeholder. On success when supported, the response may contain a `Docker-Content-Digest` header giving the manifest/index digest for the returned media type. Registries may require login/appropriate token scopes or handle content negotiation differently.

**Never delete by digest merely because you fetched a digest via HEAD.** Confirm whether it is a root index or child manifest and check all tags/digests still in use before deciding.

### 10.5 Delete APIs can reach further than a single tag

In many Docker Distribution Registry HTTP API v2 implementations, deleting a **manifest by digest** uses the conceptual endpoint:

```http
DELETE /v2/team/api/manifests/sha256:<manifest-or-index-digest>
```

This is **not a direct execution guide**: the digest is fake, a registry might disable or require explicit config for deletion, and other products have dedicated tag/version delete operations. Deleting by digest can break multiple tags or indexes you did not intend to remove.

Never assume a registry supports deleting a tag by sending `DELETE` to a tag name. Some APIs only accept **digests** for manifest deletion, while managed products provide specialized endpoints or admin UIs to delete a single **tag**.

Check your product/version docs and use least privilege; before real deletion, prepare a candidate report, protected digest list, and recovery/fallback plan.

## 11. Lab A — Observing the limits of deleting tags in a local image store

**Goal:** observe that multiple tags can point to a single image ID and removing one tag does not mean content was deleted; then contrast that with remote registries. This lab touches only a **test Docker Engine** using tags prefixed `retention-lab-010`, performing no registry deletions.

### Step 1 — Check Engine and lab image names

```bash
docker context show
docker version
docker image ls --filter reference='retention-lab-010:*'
```

If images with this name already exist on a shared Engine, **do not overwrite or delete them**; pick a unique lab prefix. Remember the CLI may be pointing to a remote Engine.

### Step 2 — Pull a public base image for study

```bash
docker pull alpine:3.21
docker image inspect --format '{{.Id}}' alpine:3.21
```

Requires registry reachability and pull access. The base image is only for the example, not an artifact you own in a registry.

### Step 3 — Create two local tags for the same content

```bash
docker tag alpine:3.21 retention-lab-010:release
docker tag alpine:3.21 retention-lab-010:old
docker image ls --filter reference='retention-lab-010:*'
docker image inspect --format '{{.Id}}' retention-lab-010:release
docker image inspect --format '{{.Id}}' retention-lab-010:old
```

Both lab tags will yield the **same image ID** because you created two local names for one existing image. Tagging does not duplicate layer blobs in the local image store.

### Step 4 — Remove only one lab tag

```bash
docker image rm retention-lab-010:old
docker image inspect --format '{{.Id}}' retention-lab-010:release
docker image ls --filter reference='retention-lab-010:*'
```

`:old` disappears from the local image store after unlinking, yet `:release` and `alpine:3.21` continue pointing to the same image content.

**Lab limitation:** `docker image rm` unlinking a local tag **is not evidence of how tag-deletion APIs behave on Docker Hub, ECR, ACR, or any other registry**. Registries have their own retention/GC and billing semantics.

### Step 5 — Clean up only the remaining lab tag

```bash
docker image rm retention-lab-010:release
```

There is no need to delete `alpine:3.21` or run `docker system prune`. If an image is in use by a container or returns an error, inspect first and only perform authorized cleanup.

**Observations to record:** the image IDs of both tags before removal; the tag list after removing one tag; and why you cannot conclude registry storage shrinks from this local exercise.

## 12. Lab B — Designing a retention report before real deletion

**Goal:** practice determining candidate and protected references **without executing delete commands**. Suppose repository `team/api` has the following simulated inventory:

| Tag | Hypothetical root digest | Hypothetical push date | Purpose |
| --- | --- | --- | --- |
| `release-1.4.2` | `D4` | Nov 15 | Running in production |
| `stable` | `D4` | Nov 16 | Production alias |
| `release-1.4.1` | `D3` | Nov 01 | Approved rollback |
| `staging` | `D5` | Nov 26 | Under testing |
| `pr-317-a1` | `D1` | Oct 01 | Closed PR |
| `pr-341-b2` | `D2` | Nov 10 | Closed PR |
| `pr-399-c3` | `D6` | Nov 28 | Open PR |

Values `D1` through `D6` **are not valid digests**, only labels to practice logic. Assume the evaluation date is Nov 30, policy marks PRs closed >14 days as cleanup candidates, and production releases and rollbacks must be retained.

### Step 1 — Build the protected set

From deploy/release/test/hold inventory, mark:

- `D4`: active production and `stable` tag.
- `D3`: approved rollback build.
- `D5`: staging under testing.
- `D6`: open PR needed for testing.

Being older than 14 days does not make `D3` eligible for deletion: it belongs to the rollback release tier, not ephemeral PR builds.

### Step 2 — Build the candidate set

`D1` and `D2` are **candidates** based on age and closed PR status, yet before deleting, verify:

- No deployment or incident job references those digests.
- No legal hold or retention exemption applies.
- No other tag points to those digests that policy requires keeping.
- No inseparable image indexes/referrers/signatures/attestations must be preserved.
- A recovery mechanism exists, or losing pullability after GC is acceptable.

### Step 3 — Dry-run report

```text
Retention plan (DRY RUN ONLY)
Repository: team/api
Policy: PR closed > 14 days, exclude protected digests
Keep: D3, D4, D5, D6
Candidates: D1, D2
Proposed action: review tag/version deletion semantics of registry
Deletion executed: NO
Validation: active/rollback/staging references must remain pullable
```

In real systems, the report should include **full digests, platforms, artifact references, owners, inventory sources, timestamps, approvers, and exclusion reasons**; never rely solely on a date rule as proof of safe deletion.

### Step 4 — Post-execution acceptance checks (when authorized)

If the organization actually executes cleanup after approval, measure:

- Were candidate tags/manifests processed per registry semantics?
- Are `D3`/`D4`/`D5`/`D6` still pullable via approved references?
- Are both AMD64 and ARM64 still intact for multi-platform releases?
- Are retained signatures/SBOMs/attestations still retrievable and verifiable?
- Did storage decrease **after** backend GC/retention finished on schedule?
- Do audit logs record the right actor, scope, and outcome?

## 13. Retention automation in CI/CD

A retention pipeline should typically split into two jobs: **candidate reporting** and **post-eligibility deletion**. Never allow a job with production delete rights to run on every code push.

```mermaid
flowchart TD
    SCHED["Scheduled periodic inventory"] --> INV["Registry inventory + CI/deploy inventory"]
    INV --> POLICY["Apply per-environment retention rules"]
    POLICY --> PROTECTED["Exclude protected/rollback/legal-hold digests"]
    PROTECTED --> PREVIEW["Dry-run: manifest/index, tag, size, reason"]
    PREVIEW --> APPROVE{"Approved?"}
    APPROVE -->|"No"| KEEP["Keep unchanged, log audit"]
    APPROVE -->|"Yes"| DELETE["Delete via supported registry API"]
    DELETE --> VERIFY["Verify pull by digest and evidence"]
    VERIFY --> GC["Wait for GC/soft-delete and check storage"]
    GC --> AUDIT["Archive report, metrics, and errors"]
```

### 13.1 Illustrative policy-as-code

This is a **hypothetical YAML structure for discussion**, not an immediately usable config for ECR, ACR, Harbor, GitLab, or any specific product:

```yaml
policy: example-only
repository: team/api
rules:
  - name: keep-active-and-rollback
    action: protect
    source: deployment-and-release-inventory
  - name: remove-expired-pr-artifacts
    action: candidate
    tag_pattern: "^pr-"
    pr_status: closed
    older_than_days: 14
    exclude_protected_digests: true
  - name: keep-security-evidence
    action: protect-related-artifacts
    include: [sbom, signature, provenance, legal-hold]
execution:
  dry_run: true
  approval_required: true
  grace_period_days: 7
  verify_protected_pulls: true
```

The purpose of this example is showing required conditions. To implement it, translate those conditions into the official schema/capabilities of your registry and deployment tooling. Some products do not directly understand digest protections or PR status, in which case the orchestrator must evaluate those checks before calling delete APIs.

### 13.2 Race condition concerns

Between report generation and actual deletion, `:stable` might be updated, a deployment might roll back, or a PR might reopen. Therefore:

- Re-verify **digests and protected set status** immediately before deleting.
- Never delete by mutable tag without confirming it still points to the expected digest.
- Use concurrency locks/transactions/conditional deletes when supported by the registry.
- Restrict delete permissions and never run competing retention jobs on the same repository.
- Record per-artifact deletion results and handle partial failures explicitly.

A pipeline using yesterday's dry-run **must not blindly delete** that same candidate set today without re-verifying.

### 13.3 Separating tag management from manifest deletion rights

Release teams may need permission to push version tags without needing permission to delete arbitrary manifests in production repositories. Conversely, retention automation needs controlled delete rights and should never leave registry-wide admin tokens in untrusted CI jobs.

Apply least privilege, short-lived credentials where appropriate, environment separation, and auditing for all sensitive actions. Registry permission management is part of supply chain security, not just storage optimization.

## 14. How can bad deletions break deployments?

### 14.1 Rollback fails because the old release disappeared from the registry

Suppose production runs `1.4.2` and needs to revert to `1.4.1`. If retention deleted the `1.4.1` manifest/index, existing nodes with cached layers might keep running, yet new nodes cannot pull, causing inconsistent rollbacks.

Prevention: retain **approved index digests** for all rollback versions within the support window; periodically test pulls in a clean environment rather than relying on old node caches.

### 14.2 Only AMD64 remains pullable

A multi-architecture release was protected by a rule keeping only the **AMD64 child manifest**. Subsequent cleanup removed the index or the ARM64 manifest. AMD64 CI stays green, yet ARM64 deployments fail.

Prevention: inventory and protect the index/manifest graph across all required platforms; verify both platforms via `imagetools inspect` and matching smoke tests.

### 14.3 Signatures no longer match the artifact

A signature is bound to index digest `I1`. After rebuilding or re-indexing with a new child manifest, the index has digest `I2`, while the pipeline kept only the signature for `I1`. Verifying `I2` fails or lacks policy evidence.

Prevention: publish, sign, and store evidence per **actual artifact**; generate fresh attestations/signatures whenever a digest changes rather than assuming matching tag names imply identical artifacts.

### 14.4 Tags deleted, yet billing stays flat

When versions share most layers, deleting tags reduces logical tag counts while physical blob usage barely moves. With soft-delete or replication, lag persists even longer.

Prevention: measure storage per provider definitions, check GC policy, reachable blob sets, and metric refresh intervals. Never delete additional critical images just to force a dashboard downward immediately.

## 15. Troubleshooting table

| Symptom | Causes to check | How to resolve |
| --- | --- | --- |
| Tags deleted, yet storage did not shrink | Other tags share digest, shared blobs, deferred GC, soft-delete | Inspect root digest, manifest graph, lifecycle, and metrics after proper delay |
| Cannot pull by tag after cleanup | Tag removed or moved; registry auth error | Distinguish 404/401/403, verify repo and release digest |
| Tag deleted, yet pull by digest still works | Manifest still retained and accessible by registry | Do not treat that as permanent retention; verify policy |
| Pull by digest fails even though old container runs | Registry lost manifest or pull rights; old host holds cache | Check release record, replicas/backups, and recovery plan |
| Multiple tags vanished after deleting one digest | Tags shared one manifest; broad-impact delete API | Investigate graph, audit, and registry semantics; restore if possible |
| `docker image rm` succeeded, tag still in registry | Only deleted in local/remote Engine per Docker context | Use authorized registry UI/API to delete remote registry tags |
| Retention deleted rarely pulled production build | Age/last-pull rule unaware of active deployments | Protect digests using deploy/release inventory |
| Multi-platform image missing ARM64 after cleanup | Child manifest/index deleted or tag overwritten | Check index and child digests; republish tested artifact |
| Restored same tag name, yet different digest | Mutable tag republished without digest lock | Use verified digests and trustworthy release records |
| Signature/SBOM reported missing | Evidence deleted, referrers unkept, or digest changed | Inspect artifact graph, retention policy, and signing/attestation flow |
| GC errors or inconsistent storage | Registry version/backend, concurrent writes, missing permissions | Pause auto-cleanup; follow vendor maintenance/backup procedures |
| Bill rises even as image count drops | Replicas, snapshots, storage metrics, orphaned blobs, or caches | Reconcile billable storage per backend/provider, not tag count alone |
| Cleanup job hit wrong repository | Wrong namespace, environment, credentials, or pattern | Enforce repo allowlists, dry-runs, approvals, and scoped tokens |
| Parallel retention runs give nondeterministic results | Race as tags change or overlapping delete jobs | Locking, re-check digest pre-delete, audits, idempotent logic |
| Registry lacks standard API tag deletion | Product requires digest deletion or custom API | Read provider docs; never extrapolate from Docker Engine CLI |
| Nodes run inconsistent versions post-deploy | Tag reused/overwritten, differing pull policies/caches | Pin release digests; verify resolved digests on every node |

### 15.1 Concise investigation workflow

When a registry cleanup breaks deployment:

1. Confirm **registry, repository, environment, and acting account**.
2. Compare **before/after tags** and root manifest/index digests from history/CI release records.
3. Test whether the artifact remains accessible by **digest**; distinguish missing permissions from missing data.
4. For multi-platform images, inspect child manifests and required platforms.
5. Check running deployments, rollback set, and which nodes have/lack cached images.
6. Check deletion audits and GC/soft-delete policies; avoid extra manual deletions until impact is understood.
7. Restore from verified replicas/artifacts where feasible, then re-test pulling and running in a clean environment.
8. Tighten policy guardrails and run a dry-run before the next cleanup.

## 16. Pre- and post-cleanup checklist

### Before deletion

- [ ] Verified exact registry, repository, environment, and permission scope.
- [ ] Inventoried tags, root digests, platforms, and linked artifacts.
- [ ] Built protected set from active deployments, rollback releases, and legal holds.
- [ ] Distinguished whether the operation deletes a **tag** or a **manifest/index/version**.
- [ ] Checked tags sharing digests and shared blobs/manifests.
- [ ] Evaluated OCI referrers, SBOMs, provenance, signatures, and scan evidence.
- [ ] Executed dry-run, owner review, and appropriate approvals.
- [ ] Confirmed grace period and backup/recovery options per requirements.
- [ ] Prevented races from changing tags or concurrent jobs.
- [ ] Identified when storage GC runs and which metrics confirm acceptance.

### After deletion

- [ ] **Protected** digests remain pullable from the registry.
- [ ] Multi-platform releases still have all required manifests.
- [ ] Fresh container creation and rollback tests succeed within committed scope.
- [ ] Retained signature/SBOM/provenance evidence still validates.
- [ ] Audit log captured candidates, actions, actor, and outcomes.
- [ ] No job confusingly rewrote intentionally pruned tags.
- [ ] Monitored GC and physical/billable storage after appropriate metric lag.
- [ ] Documented soft-deletes, partial failures, and policy adjustments.

## 17. Self-check questions

1. **Does a tag in a registry hold a full copy of image layers?** No. A tag usually references a manifest/index; blobs/configs/layers are content-addressed by digest.
2. **Does deleting a tag guarantee saving storage space?** No. Manifests/blobs may still be referenced by other tags or images, and GC may not have run yet.
3. **Can two differently named tags point to the same digest?** Yes. Hence tag count does not equal independent blob sets.
4. **Why can deleting a manifest by digest be riskier than merely untagging?** It can affect multiple tags and dependent references, depending on the registry.
5. **Does `docker image rm` delete tags in a remote registry?** No; it operates on the Docker Engine image store per context.
6. **Does a container still running after tag deletion prove rollback will succeed?** No. New nodes need to pull the matching image/manifest again.
7. **What is GC?** The registry mechanism that identifies and reclaims eligible data no longer kept by the reference graph or policy.
8. **Why aren't shared blobs deleted when an old image is removed?** Other images may still reference the same blob digests.
9. **What is wrong with a "delete every image older than 30 days" policy?** Without exceptions, it can delete active deployments, rollback releases, or legal-hold artifacts.
10. **Does last-pull time reliably determine whether an image is still used?** No. Node caches, pull policies, and missing logs can skew it.
11. **Which digests must be protected in a multi-platform release?** The index digest, required platform manifests/blobs, and linked evidence.
12. **If you delete an AMD64/ARM64 index while keeping the AMD64 child manifest, what can fail?** The multi-platform tag breaks, ARM64 cannot pull, or root reference resolution fails.
13. **When deleting a tag, are signatures and SBOMs automatically retained/deleted properly?** Never assume so; it depends on the artifact/referrers model and registry.
14. **Can you infer how many bytes a registry uses from `docker image ls`?** No. Local engine stores and registry backends differ.
15. **Why require dry-runs and re-checks before deleting?** To prevent accidental deletion and catch tags or deployments updated during the waiting window.
16. **Does an immutable tag mean it cannot be deleted?** Not necessarily. Immutability prevents overwriting; deletion blocking is a separate policy.
17. **Should retention treat PR images and production images identically?** No. Purpose, lifetime, approval gates, and rollback needs differ.
18. **How do you evaluate whether retention succeeded?** Not merely by tag count dropping; protected artifacts must remain pullable/runnable, evidence valid, and storage/billing reduced as expected after GC.
19. **Should an image discovered to have a critical vulnerability be deleted everywhere immediately?** Not by default. Block deployment and handle the incident; the artifact may need quarantined retention as evidence.
20. **Why never delete blobs directly in the storage backend?** You can corrupt shared manifests/images and desynchronize metadata; follow registry-supported procedures.

**Key takeaway:** **A tag is only a reference layer in a registry**, not a copy of image data. Deleting a tag removes a version name yet **does not guarantee deleting manifests or reclaiming layer storage**. Safe retention policies must be built around **digests, reference graphs, active deployments, rollbacks, multi-platform images, SBOMs/signatures, GC, and registry-specific semantics**. Delete only after inventory, dry-run, protected set exclusion, approval, and verification/recovery planning.
