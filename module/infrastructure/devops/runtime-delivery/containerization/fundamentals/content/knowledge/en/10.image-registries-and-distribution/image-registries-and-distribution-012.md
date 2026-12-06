# Managing Retention and Distinguishing Tag Deletion from Blob Garbage Collection

Registries store images so build hosts and runtime environments can distribute, pull, and deploy them by digest or tag. As image counts grow, registries need retention policies to remove unneeded versions and control disk consumption. However, deleting a tag, deleting a manifest, and collecting unreferenced blobs are distinct operations. Deleting a tag does not necessarily free disk space; a layer blob may still be referenced by multiple other images. Conversely, garbage collection (GC) can purge unreferenced data and make older digests unpullable.

A safe retention workflow must specify which artifacts to keep, which references to drop first, when manifests are deleted, and when the registry is allowed to reclaim blobs. It must also account for release tags, running images, shared layers, multi-architecture manifests, signatures, SBOMs, provenance, replication, and rollback requirements.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Proper retention management keeps registry storage healthy without compromising deployment or rollback capabilities.

## 1. Objects Stored in a Registry

An OCI image is not merely a single compressed archive. An image is described by a manifest, a config, and layer blobs. For multi-architecture images, an image index can point to multiple manifests targeting different platforms.

Common components:

- **Tag:** human-readable reference name, such as `1.8.2`, `stable`, or `build-482`. Tags can move to another digest if registry and policies allow.
- **Digest:** hash-based content identifier, typically `sha256:...`; digest references identify immutable content.
- **Manifest:** document describing the config and layers of one concrete image.
- **Image index/manifest list:** document referencing multiple manifests, usually organized by OS and CPU architecture.
- **Config blob:** image configuration such as environment, entrypoint, user, history, and metadata.
- **Layer blob:** image filesystem data, identified by digest.
- **Related artifacts:** signatures, SBOMs, provenance, or other artifacts that may reference an image subject.

General relationships:

~~~mermaid
flowchart TD
    T1[Tag 1.8.2] --> I[Image index]
    T2[Tag stable] --> I
    I --> M1[Manifest linux amd64]
    I --> M2[Manifest linux arm64]
    M1 --> C1[Config blob]
    M1 --> L1[Layer A]
    M1 --> L2[Layer B]
    M2 --> C2[Config blob]
    M2 --> L1
    M2 --> L3[Layer C]
    M1 -. subject/referrer .-> S[Signature or SBOM]
~~~

The diagram shows that multiple tags can point to the same index and multiple manifests can share a layer. Artifacts such as signatures or SBOMs can attach to an image digest. Exact storage structures depend on image type and how a specific registry stores metadata.

### 1.1. A Tag Is Not a Copy of an Image

A tag is a pointer to a manifest or image index. Adding another tag for the same digest does not cause the registry to duplicate every layer. For instance, `release-1.8.2` and `stable` can both point to one digest. Deleting one reference name does not delete all underlying content that name pointed to.

Tags also change over time. If `stable` is updated to point to a new digest, clients pulling that tag afterward receive the new image. Workloads requiring reproducibility should record deployed digests rather than only mutable tags.

### 1.2. Blobs Can Be Shared

Registries usually store blobs by content digest. If multiple manifests reference the same layer digest, the registry stores only one physical copy in shared storage. Deleting one image does not mean its layers are unused elsewhere.

Example:

| Manifest | Referenced layers |
|---|---|
| `orders:1.0` | A, B, C |
| `orders:1.1` | A, B, D |
| `reports:2.0` | A, E |

If `orders:1.0` is deleted, layers A and B remain referenced by `orders:1.1`; layer C may become unreferenced if no other manifest uses it. The registry can reclaim blob C only after determining it is no longer reachable from any retained manifest or artifact under the registry's GC model.

## 2. Distinguishing Tag Deletion, Manifest Deletion, and Garbage Collection

Three operations have distinct purposes and effects:

| Operation | Object modified | Typical outcome |
|---|---|---|
| Deleting or untagging a tag | Tag name in registry | Tag no longer resolves to the digest; manifests and blobs may still remain |
| Deleting a manifest | Manifest or index document by digest | Image reference is no longer served via that manifest; blobs may remain in storage |
| Garbage collection | Unreferenced blobs | Unreachable blob data is reclaimed to free storage |

Operation names and capabilities depend on the registry product. The standard OCI Distribution API defines manifest deletion by digest; do not assume every registry exposes a standard endpoint strictly to delete a tag alone. Some registries provide separate UI controls or management APIs to untag, delete images by tag, or remove artifacts.

### 2.1. Deleting a Tag Does Not Guarantee Reclaiming Space

Suppose tag `candidate-482` points to `sha256:abc...` containing layers A, B, and C. After deleting the tag, the registry may still preserve the manifest and blobs for other references, untagged retention policies, or subsequent GC.

As long as the manifest exists and references layers, those blobs must be kept. If a blob is shared with another image, it must remain even if the old image's manifest is deleted.

Therefore, fewer tags do not immediately imply less storage consumption. Registry dashboards may compute artifact counts, manifest counts, and blob storage sizes differently.

### 2.2. Deleting a Manifest Does Not Necessarily Delete Blobs Immediately

When a manifest is deleted, the registry removes one reference pointing to configs and layers. Blobs become candidates for collection only when no remaining manifest or GC-recognized object references them.

Some registries retain untagged manifests for a grace period; some enforce untagged artifact policies; some offer soft delete or separate recovery mechanisms. Always consult the documentation for the specific registry version in operation.

### 2.3. GC Is Not a Command to Delete Images by Name

Garbage collection analyzes reference graphs in storage and reclaims unused blobs. It generally does not make business decisions about which images to retain. Retention decisions must occur beforehand by managing tags or manifests per policy.

GC operates on the reference state visible to the registry during execution. If a blob is marked unused while another process concurrently creates a new reference during the scan, unsafe deletion could occur unless the registry supports online GC or enters read-only mode. Always follow locking, read-only, or write-pause instructions per registry documentation.

## 3. Designing a Retention Policy

Retention consists of rules determining which artifacts must stay and which qualify for removal. Never rely solely on image age as the only criterion. An old image could still be running in production or serve as the last known good rollback target; a brand-new image might just be a throwaway experimental build.

Policies should classify by tag category and lifecycle:

| Image category | Example tags | Reference policy |
|---|---|---|
| Stable releases | `1.8.2`, `1.8.1` | Keep by version count or support window; protect currently deployed builds |
| Release channels | `stable`, `production` | Never delete while referenced by an environment; update per release workflow |
| Development branches | `main`, `develop` | Retain the N most recent builds or a short age window |
| Pull requests | `pr-482`, `review-91` | Retain briefly after PR closure or testing window |
| Temporary CI builds | `build-482`, `sha-...` | Keep by recent build count or retention days for debugging |
| Internal base images | `base-jre-21`, `base-python` | Retain per support schedule and downstream app dependencies |
| Images under legal hold | `incident-2026-04` | Protect until an explicit hold-release decision |

Exact numbers should match release frequency, rollback windows, audit requirements, storage costs, and organizational compliance obligations.

### 3.1. Protecting Critical Tags

Certain tags must be shielded from automated retention:

- Tags or digests currently referenced by production environments.
- Release versions within their support lifecycle.
- Releases needed for approved rollback plans.
- Images preserved for incident investigation or audit compliance.
- Base images consumed across multiple projects.
- Images referenced by pipelines or deployment systems that have not rotated to newer digests.

Do not rely solely on tag names to identify production workloads. A tag like `stable` can move; query authoritative deployment inventories or orchestration systems for the exact list of digests actively running.

### 3.2. Combining Count and Age

Retention policies can combine criteria:

- Keep the N most recent versions.
- Keep images for at least X days.
- Purge temporary builds once a branch or pull request closes.
- Protect releases flagged as `keep` or under legal hold.
- Remove artifacts no longer belonging to any supported release channel.

Illustrative policy example:

~~~text
Release tags:
  keep: 20 versions
  minimum age before deletion: 90 days
  protect: currently deployed digests and legal holds

Pull request tags:
  keep: 5 most recent builds per open pull request
  delete: 14 days after pull request is closed

Branch build tags:
  keep: 10 most recent successful builds per branch
  delete: older than 30 days unless pinned

Untagged manifests:
  retain for review: 7 days
  then eligible for manifest cleanup and later blob GC
~~~

This is strictly an illustrative policy design. A registry might not support all these conditions in a single rule; combine lifecycle rules, automation, and approval gates when needed.

### 3.3. Determining the Rollback Window

Image retention duration must equal or exceed the organization's committed rollback window, accounting for:

- Time to detect defects after a release.
- Time to investigate and approve a rollback.
- Time to redeploy onto affected environments.
- Time to restore registry or storage systems if needed.
- Audit or compliance intervals requiring artifact retrieval.

If deployments pin digests and retention purges a digest before the rollback window ends, systems may fail to pull the image during recovery. Retention must always cross-check deployment inventories and version support policies.

## 4. Lifecycle from Tag to Blob

A registry cleanup workflow generally proceeds through these stages:

1. Identify expired tags or artifacts per retention policy.
2. Untag or delete manifests via registry-supported mechanisms.
3. Keep untagged manifests through a grace period if needed for rollback or investigation.
4. Delete unneeded manifests per policy.
5. Run GC to mark and sweep unreferenced blobs.
6. Re-measure storage usage and record audit logs.

General flow:

~~~mermaid
flowchart TD
    A[Evaluate retention] --> B[Select expired tags or artifacts]
    B --> C[Untag or remove references]
    C --> D[Grace period and dependency check]
    D --> E[Delete unneeded manifests]
    E --> F[GC marks reachable blobs]
    F --> G[Sweep unreferenced blobs]
    G --> H[Measure storage and record audit]
~~~

Some registries combine or automate several of these stages. The diagram shows general logic; exact operational ordering must follow product documentation.

### 4.1. Why Is a Grace Period Needed?

A grace period creates a buffer between removing an artifact from active tags and permanently reclaiming its data. During that window, operators can catch accidental tag deletions, check whether deployments still reference the digest, and restore references if the registry supports it.

A grace period does not replace backups. Once GC collects blobs and no replicas or backups remain, recovery may be impossible.

### 4.2. Avoid Running Retention on Naive Tag Patterns

A rule like "delete every tag not matching the release regex" can accidentally wipe out:

- `production` or `stable` tags.
- Tags used by active pipelines.
- Shared base image tags.
- Tags using legacy formats or symbols.
- Tags preserving incident investigation artifacts.

Before enforcing a rule, inspect dry-run candidate lists, cross-check against actively deployed digests, and save snapshots or reports of impacted objects.

## 5. Deleting Tags and Manifests via API

The OCI Distribution API and compatible registries support referencing manifests by tag or digest. A client can issue a `HEAD` request to retrieve the manifest digest a tag currently resolves to:

~~~bash
curl --head \
  -H "Accept: application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json" \
  https://registry.example.com/v2/team/orders/manifests/1.8.2
~~~

The registry may return a `Docker-Content-Digest` header. That digest identifies the manifest or image index referenced by the tag at query time. Verify media type and permissions before issuing any deletion.

The OCI Distribution API defines manifest deletion by digest, for example:

~~~bash
curl --request DELETE \
  -H "Authorization: Bearer $REGISTRY_TOKEN" \
  https://registry.example.com/v2/team/orders/manifests/sha256:0123456789abcdef...
~~~

This is an illustrative example; tokens must be provisioned securely and digests must be verified full values. Never copy snippets with truncated digests or sample tokens into production.

Key points to keep in mind:

- The standard API focuses on deleting manifests by digest; untagging a single tag may require the registry's management API.
- Deleting a manifest by digest can affect every tag referencing that manifest depending on how the registry links tags.
- Registries may disable deletion by default or require enabling deletion in configuration.
- Multi-architecture manifest indexes reference child manifests; know whether you are deleting the index or a platform manifest.
- Deleting a manifest does not guarantee blobs are collected immediately.

Never automatically delete a digest just because one tag expired. Check whether other tags, running deployments, manifest indexes, or related artifacts still reference that digest.

## 6. Garbage Collection and Mark-and-Sweep Mechanics

Many registries use a variant of the mark-and-sweep algorithm:

1. **Mark:** starting from retained root objects, traverse manifests and descriptors to mark reachable blobs.
2. **Sweep:** identify unmarked blobs and remove them from storage.

Root objects and traversal logic depend on the implementation. A registry may traverse tags, manifests, indexes, artifact referrers, incomplete uploads, or internal metadata. Never assume a registry only tracks layer blobs while ignoring other artifact types.

### 6.1. Shared Blobs Are Collected Only When Zero References Remain

If layer A is used by multiple manifests, A remains marked reachable when only one manifest is deleted. Only when every valid reference to A disappears and GC determines A is unneeded does the blob become eligible for sweeping.

Consequently, reclaimed space may be smaller than the sum of deleted image sizes. Large base layers shared across hundreds of images must stay retained.

### 6.2. Untagged Manifests vs. Unreferenced Blobs

A manifest without a tag can still exist inside a registry. As long as that manifest remains stored and GC treats it as a root, its referenced blobs are kept. Some registries provide explicit options or retention rules to purge untagged manifests.

An unreferenced blob is different: it is no longer used by any retained manifest and can be swept by GC. Thus, "untagged" does not mean "safe to delete blobs."

### 6.3. Registries Must Control Writes During GC

Some GC tools require halting writes or switching the registry to read-only mode. If the registry keeps accepting pushes, tag updates, or manifest uploads while GC scans, reference states can shift between the mark and sweep phases.

Run GC strictly using mechanisms supported by the registry. This may require:

- Stopping the registry process or switching it to read-only mode.
- Pausing pushes and publishing pipelines.
- Waiting for in-flight uploads to finish or expire.
- Running GC matching the installed tool version.
- Restarting or returning the registry to read-write mode after GC completes.

Even with registries supporting online GC, follow product rules regarding locking, concurrency, and grace periods.

## 7. Example with Docker Distribution Registry

Docker Distribution Registry supports deleting manifests by digest when storage deletion is enabled. Blob reclamation runs via the registry's `garbage-collect` command. Exact mechanisms and flags can vary across versions, so consult the documentation for the running version.

### 7.1. Enabling Deletion

In the registry configuration file, storage deletion must be enabled. Example YAML snippet:

~~~yaml
storage:
  delete:
    enabled: true
~~~

This is an illustrative snippet for Distribution Registry. Place it within the proper configuration structure and verify the registry reloaded the updated config. Never modify live configuration files without controlled rollout procedures.

### 7.2. Deleting a Manifest by Digest

Before deleting, query the tag to retrieve `Docker-Content-Digest`, then issue a `DELETE` API call with that digest. Confirm the digest is no longer used by critical tags or deployments. Distribution Registry should not be assumed to have a separate OCI-standard tag-delete endpoint; deleting a manifest can affect all tags pointing to that manifest depending on implementation.

### 7.3. Running Garbage Collection

In traditional Distribution Registry workflows, GC requires pausing writes or switching the registry to read-only mode to avoid removing newly referenced blobs. Illustrative command:

~~~bash
registry garbage-collect --dry-run /etc/docker/registry/config.yml
~~~

If your version supports dry-run, run it first to preview candidate blobs. After verifying output, execute actual GC during a maintenance window:

~~~bash
registry garbage-collect /etc/docker/registry/config.yml
~~~

These commands illustrate common syntax; binary paths, config file paths, and flags must match your installed version. Some versions expose separate flags for untagged manifests. Never enable untagged-manifest deletion without understanding impacts on rollbacks, signatures, SBOMs, and dependent objects.

After GC, inspect registry logs, verify pulling retained images, and check storage metrics. If backed by object storage, reported capacity may lag due to listing, lifecycle rules, or provider metering delays.

## 8. Managed Registries and Provider Retention Policies

Managed registries typically offer built-in lifecycle policies or retention rules. Policies can purge images by tag prefix, age, count of newest images, untagged status, or other criteria. Providers may run manifest cleanup and blob GC at the service layer out of direct user control.

When using a managed registry:

- Read carefully whether rules target tags or entire image digests.
- Check images carrying multiple tags and what happens when one tag is deleted.
- Verify whether retention rules respect immutable tags.
- Check latency between deletion and quota reduction.
- Determine whether soft delete, recovery windows, or backups exist.
- Evaluate effects on replication, cross-region copies, and pull-through caches.
- Use preview mode or dry-run reports if supported.

Never assume a drop in dashboard image count means blob storage has already been reclaimed. Verify using actual storage metrics, GC reports, and provider documentation.

## 9. OCI Artifacts, Signatures, and SBOMs

Modern images often carry supply-chain security artifacts:

- Signatures attesting image provenance.
- SBOMs listing packages and components.
- Provenance describing build workflow and inputs.
- Attestations for verification or policy results.

OCI artifacts can reference an image via subject digest or referrer relationships. If an image subject is deleted while signatures/SBOMs remain, registries may handle them according to separate rules. If GC fails to track referrer relationships properly or retention purges artifacts prematurely, verification metadata can be lost.

Retention policies should decide:

1. Whether security artifacts share the exact lifecycle of the image subject.
2. How long signatures and provenance must stay for auditing.
3. Whether SBOMs of deployed or retired releases must be retained.
4. Whether the registry supports referrer-aware retention and GC or needs extra tooling.
5. Whether artifacts are also archived in an external system outside the registry.

Never delete an image tag assuming all associated metadata will automatically stay or purge cleanly. Verify the exact behavior of your registry and signing/scanning tools.

## 10. Retention Across Multiple Registries and Replication

An image may be replicated across a central registry, regional registries, cluster-local caches, and disaster-recovery registries. Deleting an artifact in one registry does not necessarily delete copies elsewhere; conversely, replication may propagate deletions depending on policy.

Before enforcing retention:

- List all source and target registries holding copies of images.
- Distinguish authoritative source registries from caches.
- Verify whether replication propagates deletions, tag mutations, and artifact referrers.
- Retain sufficient images in DR regions to meet recovery objectives.
- Confirm pull pipelines can fail over to backup registries.
- Avoid deleting all copies of a digest still required for rollback simultaneously.

With pull-through caches, cached data can be re-fetched from upstream if still available and permitted by policy. However, never treat a cache as a guaranteed release archive; upstream images might be deleted or become unreachable.

## 11. Measuring Effectiveness After Retention and GC

After running retention or GC, evaluate both object counts and actual storage consumption:

| Metric | Question to answer |
|---|---|
| Tag count | How many reference names remain? |
| Manifest/index count | How many image descriptors remain stored? |
| Untagged manifest count | How many manifests lack tags yet have not been deleted? |
| Blob count | How many blobs is the registry managing? |
| Storage bytes | How much physical or logical storage was freed? |
| Shared blob ratio | How much data remains shared? |
| Pull success | Do retained images still pull successfully? |
| Deployment references | Were any actively running digests impacted by retention? |

Never sum the logical sizes displayed per tag to estimate how much space deletion will reclaim. Shared layers get double-counted in logical totals. Actual storage depends on unique blobs, compression, replication, deduplication, and object storage mechanics.

Some systems retain deleted objects in object storage soft-delete or versioning buckets. In those cases, registry GC deletes logical references, while physical space and billing drop only after object storage lifecycle rules expire the versions.

### 11.1. Comparing Before and After

Capture a baseline before running retention:

- Timestamp and target registry/project/repository.
- Counts of tags, manifests, and untagged manifests.
- Storage capacity and measurement method.
- List of actively deployed or protected digests.
- Related artifacts such as signatures and SBOMs.

After execution, collect the exact same metrics across the same scope. If storage did not shrink as expected, check shared blobs, remaining untagged manifests, replication, soft delete, object storage lifecycle rules, and metric refresh delays.

## 12. A Safe Retention Workflow

An operational workflow can be broken into stages:

### Stage 1: Identify Candidates

1. Review the approved retention policy.
2. List tags, digests, creation timestamps, last pull times (if available), and repositories.
3. Cross-check digests against deployment inventories, release records, and rollback windows.
4. Flag artifacts with legal holds, incident holds, or audit requirements.
5. Identify signatures, SBOMs, and provenance requiring preservation.

### Stage 2: Preview and Approve

1. Generate a report listing candidate tags or manifests for removal.
2. Check for multiple tags pointing to the same digest.
3. Inspect multi-architecture manifest indexes and platform manifests.
4. Estimate blobs that may become unreferenced without double-counting shared layers.
5. Have service owners confirm those digests are no longer needed.
6. Archive the report and approver record.

### Stage 3: Untag and Delete Manifests

1. Untag or remove references via registry-supported APIs.
2. Delete manifests by digest when policy requires and references are verified.
3. Maintain the mandated grace period.
4. Monitor pull errors or pipelines for retained artifacts.

### Stage 4: Reclaim Blobs

1. Check registry GC prerequisites.
2. Switch the registry to read-only or pause writes if required by implementation.
3. Run preview/dry-run if available.
4. Run GC following maintenance procedures and verified tool versions.
5. Restore normal operational mode and verify registry health.

### Stage 5: Verify and Audit

1. Test pulling critical retained digests.
2. Confirm running images and rollback readiness.
3. Re-measure storage usage, blob counts, and manifest counts.
4. Store operation logs, digest lists, operator identity, and timestamps.
5. Update retention dashboards or reports.

## 13. Common Risks

**Deleting production tags due to an overly broad pattern.** A retention rule can accidentally match critical tags. Use previews, protected tags, and deployment inventory checks before enabling.

**Assuming tag deletion frees storage.** Manifests and blobs may remain. Separate tag deletion, manifest deletion, and GC.

**Deleting a manifest shared by multiple tags.** A digest-level deletion can affect every tag referencing that manifest depending on implementation. Check all references before deleting.

**Running GC while the registry accepts pushes.** References can shift mid-scan. Use read-only mode, maintenance windows, or supported online GC mechanisms.

**Deleting shared layers.** Blobs may only be collected once zero valid references remain. Never delete blob files directly from storage using scripts outside registry tooling.

**Deleting an image while forgetting signatures and SBOMs.** Related artifacts may be needed for audits and verification. Define referrer lifecycles alongside image subjects.

**Retention shorter than the rollback window.** Deployments may fail to pull old digests during recovery. Protect deployed images and releases throughout their support windows.

**Assuming quota drops immediately after GC.** Object storage versioning, replication, and metric lag can delay capacity updates. Verify at the actual storage layer.

**Using GC commands from a different version.** Syntax, flags, and safety requirements change across registry releases. Check version and documentation before running.

## 14. Retention Design Checklist

- Policy distinguishes releases, branch builds, pull requests, temporary CI builds, and base images.
- Digests currently deployed, needed for rollback, or held for audit are protected.
- Immutable tags and mutable tags are handled according to their distinct roles.
- Previews/dry-runs or candidate reports are reviewed before deletion.
- Clear distinction among untagging, manifest deletion, and blob GC.
- Other tags pointing to the same digest and shared layers are checked.
- Multi-architecture manifest indexes and platform manifests are properly accounted for.
- Signatures, SBOMs, provenance, and referrers have matching retention policies.
- Grace period covers investigation and rollback needs.
- GC executes under concurrency/read-only safeguards supported by the registry.
- Registry backups, replication, and disaster recovery are accounted for.
- Before/after metrics track tags, manifests, blobs, and storage.
- Audit logs, owners, approvers, and recovery paths are documented.

## 15. Concluding Principles

Retention decides which artifacts remain needed; tag deletion drops a reference name; manifest deletion removes an image document by digest; garbage collection reclaims unreferenced blobs. These steps relate within one lifecycle, yet cannot be treated as a single operation. Shared layers must persist as long as any valid manifest references them, and security artifacts such as signatures or SBOMs must be governed alongside image subjects.

Build retention policies around release lifecycles, rollback windows, and audit needs; preview candidate lists before deleting; honor registry GC prerequisites; and verify both storage capacity and pullability of retained images afterward. Controlled procedures help registries trim excess data without losing images needed for deployment, investigation, or recovery.
