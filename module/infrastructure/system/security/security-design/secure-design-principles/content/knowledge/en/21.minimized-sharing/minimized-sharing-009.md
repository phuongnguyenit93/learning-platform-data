# Timely Deletion of Temporary Data

## Learning Objectives

After this lesson, you will be able to:

- Explain why **timely deletion of temporary data** is a **minimized sharing** control that reduces how long sensitive data remains exposed to regions and processes that no longer need it.
- Distinguish **temporary data**, **derived copies**, **caches**, **output artifacts**, **logs**, and **backups**; decide which must be deleted and which must be retained under authoritative policy.
- Design the lifecycle **create → use → controlled release → cleanup → verify** for files, objects, directories, caches, and async jobs.
- Define **timely**: neither retaining past necessity nor deleting while jobs still use it, while never relying solely on a `finally` branch that may not run when a process is killed abruptly.
- Understand the limits of logical deletion, `unlink`, TTLs, versioned deletion, encryption, and **secure erasure** concepts on SSDs, snapshots, backups, or distributed storage.
- Design **owners, tenant/job scopes, expirations, janitors, quotas, retry handling, and concurrency** so cleanup never deletes another subject's data by mistake.
- Build a threat model, negative test matrix, fault injection plan, and acceptance checklist for temporary data lifecycles before deployment.

## 1. Why Is Temporary Data Still an Asset Requiring Protection?

Systems routinely put data into temporary storage during processing: receiving uploads, unpacking archives, converting PDFs, generating thumbnails, exporting ZIP reports, extracting text, virus scanning, or writing intermediate job results. Calling something **temporary** describes intended short-term use; it **does not make the data any less sensitive**.

An invoice sitting in a temp folder for a few hours still holds customer info, identifiers, financial data, or cross-tenant records. If a job ends and the file stays on a shared volume, another process, operator, backup, or attacker can read it later.

Under **minimized sharing**, reduce all five:

1. **The number of people and workloads able to access** temporary data.
2. **The number of locations holding copies** of the data.
3. **The actions permitted** on those copies.
4. **The duration** copies exist and remain accessible.
5. **Opportunities for data to spread** into caches, logs, backups, exports, and other environments.

> **Core rule:** Temporary data should live only for **the shortest window that still satisfies task correctness, recoverability, and retention obligations**. Cleanup needs an accountable owner, trigger conditions, and verifiable proof.

### Opening Example

A SaaS service receives a PDF from tenant A, generates a thumbnail, and returns the result:

- **Weak design:** saves the PDF at `/mnt/shared/input.pdf` and thumbnail at `/mnt/shared/preview.png`; deletes only on success, with no TTL or permission checks. When a worker crashes, files remain behind.
- **Better design:** dedicated per-job workspace, restricted read/write permissions, server-assigned resource names, cleanup on job completion, and a reconciler cleaning verified crash orphans. Thumbnails needing longer storage are **promoted to artifacts with dedicated owners, permissions, and retention** before the workspace is wiped.

This clarifies: **timely deletion does not mean deleting everything immediately**. You must know which outputs were committed for authorized serving and which intermediates are no longer needed.

## 2. Distinguishing Data Classes and Lifetimes

| Data class | Examples | When does temporary need usually end? | Risk if forgotten |
| --- | --- | --- | --- |
| **Upload staging** | Unscanned/unvalidated PDF | After valid output moves to canonical store or is rejected | Unchecked files exposed or served |
| **Processing scratch** | Extracted files, rendered pages, intermediate images | When the step using it completes | Other jobs read/write it, disk fills |
| **Job workspace** | Directory holding job inputs/outputs | After job reaches terminal state and no valid readers remain | Data mixing on retries/name reuse |
| **Temporary export** | ZIP being built, CSV being exported | After result is published privately or job is canceled | Uncontrolled multi-tenant data copies |
| **Session cache** | Temp user and permission data | Per defined TTL/revocation/version | Reusing expired permissions or info |
| **Authorization cache** | `ALLOW` / `DENY` decisions | When policy, principal, resource/context changes or TTL ends | Unauthorized access after revocation |
| **Temp messages / payloads** | Queues carrying job refs or task data | After processing/ack per queue semantics and retention | Copies lingering in DLQ, unintended replay |
| **Memory buffers** | File bytes, tokens, secrets in RAM | Once operation no longer needs them | Core dumps, swap, traces, or wrong-region reads |
| **Published artifacts** | Download-authorized reports | Per product retention, not scratch TTL | Early deletion breaks feature; keeping forever raises risk |
| **Logs / audits / backups** | Event trails, data snapshots | Per justified separate policies | Leaked copies or wrongly deleting required evidence |

**Classification lesson:** moving a file from `/tmp` to object storage does not mean it is "handled." If it remains an intermediate copy lacking owner, scope, or retention, the problem merely relocated.

### Key Terms to Distinguish

- **Ephemeral:** expected to be short-lived or tied to process/pod lifecycle; does not automatically mean safely wiping every byte.
- **TTL (time to live):** expiration mark or duration; effective only if the system enforces corresponding expiration/cleanup.
- **Retention:** duration data must or may be kept per business/policy rules.
- **Deletion:** removing a reference, object, or record via storage interfaces.
- **Purge:** processing data per policy so known copies can no longer be accessed as live data.
- **Secure erasure:** goal of eliminating content recoverability per threat model and storage tech; **never infer this from a file delete call alone**.

## 3. "Timely" Is Both a Security and Correctness Decision

Deleting **too late** retains data unnecessarily. Deleting **too early** breaks jobs, valid users, or recovery flows. Design around **the end of usage need** rather than picking a fixed "24 hours" constant for every file.

### Scenario Matrix

| Scenario | Appropriate cleanup condition | What to avoid |
| --- | --- | --- |
| Synchronous request completes | After output is handled per contract, readers closed, and scratch unused | Deleting files before response/consumer finishes reading |
| Validation or scan fails | Clean staging on rejection path; keep minimal audit metadata | Moving unchecked files to public zones |
| Worker finishes successfully | After primary artifact persists durably and state publishes safely | Keeping the entire workspace just because job is `COMPLETED` |
| Retryable job failure | Define what must be reused vs. regenerated; clean when terminal or recovery window ends | Deleting the sole input needed for retries before a durable source exists |
| Job canceled | Stop worker from continuing output, sync with active ops, then clean up | Deleting another job's workspace due to name/tenant collision |
| Process / pod crash | Janitor scans orphans after verifying no owner is actively using them | Trusting `finally` always runs or deleting on a single lease timeout |
| Session revoked | Stop accepting token/authz state per validity commitment; purge matching cache entries | Reusing `lastAllow` or accepting tokens due to cache misses |
| Legal / retention limit applies | Enforce retention then delete scoped copies, including managed replicas | Arbitrarily deleting held records or keeping data forever |

### Two Different Clocks

Often you must distinguish:

- **Validity window:** when data/capabilities **are no longer permitted to be used**.
- **Cleanup deadline:** when and within what bounds storage must remove temporary data.

A revoked session must be rejected per validity policy **even while the record sits in storage awaiting cleanup**. Never confuse "bytes not yet deleted" with "still allowed." Conversely, if TTL passed yet the backend has not run the janitor, files remain reachable unless storage/IAM blocks read paths.

## 4. Temporary Data Lifecycle: Create, Process, Publish, Clean, Verify

Designs should clarify states, owners, and transition conditions for each artifact.

```mermaid
stateDiagram-v2
    [*] --> CREATED: Create isolated workspace
    CREATED --> PROCESSING: Start authorized job
    PROCESSING --> STAGED: Produce intermediate output
    STAGED --> PUBLISHED: Verify and place valid artifact in private zone
    PROCESSING --> FAILED: Unrecoverable error
    STAGED --> FAILED: Validation/publish failure
    PROCESSING --> CANCELLED: Controlled cancellation
    PUBLISHED --> CLEANUP_PENDING: No dependencies left on scratch
    FAILED --> CLEANUP_PENDING: Retry/retention window ended
    CANCELLED --> CLEANUP_PENDING: Stop writers and release leases
    CLEANUP_PENDING --> CLEANING: Safely claim cleanup
    CLEANING --> DELETED: Cleanup succeeded, record evidence
    CLEANING --> CLEANUP_PENDING: Transient error, reschedule
    DELETED --> [*]
```

This diagram is a **reference state model**, not mandatory exact states for every system. It highlights three points:

1. **Official artifacts and scratch differ.** Publish only guarded data; never return staging paths as download URLs.
2. **Cleanup can fail.** You need retries, monitoring, and verification rather than assuming calling delete finishes the job.
3. **Never delete while a writer is still active.** Janitors must coordinate with job state/leases and concurrency controls.

### Data Boundary Diagram

```mermaid
flowchart TD
    U["User / Tenant A"] --> API["Upload API: authn, authz, validation"]
    API --> S[("Per-job isolated staging")]
    API --> J[("Job store: owner, scope, expiry, generation")]
    J --> W["Least-privilege worker"]
    W --> S
    W --> V{"Output approved for release?"}
    V -->|"Yes"| P[("Private published artifact")]
    V -->|"No / error"| F["Job failed / rejected"]
    V --> C["Cleanup request with resource ID"]
    F --> C
    C --> Q["Cleanup registry / reconciler"]
    Q -->|"Verify owner, state, generation"| S
    Q --> M["Audit: IDs, outcome, errors; no bytes logged"]
    P --> DL["Download API enforcing permissions"]
```

**Trust boundary:** clients submit data but never choose deletion paths; API/workers store owner and scope in authoritative server records; cleanup accepts only **registered resource IDs**, never arbitrary client paths.

## 5. Commonly Forgotten Copies When Deleting

A system may delete the input file while data remains elsewhere. Build a **data-copy inventory** during design.

| Copy location | When it can appear | What to do |
| --- | --- | --- |
| HTTP reverse proxy | Buffers uploads/downloads to disk | Check buffer/temp dir config, permissions, and cleanup |
| Framework / runtime | Temporary multipart upload files | Close handles and inspect temporary upload lifecycle |
| Worker filesystem | Unpacking, rendering, conversion scratch | Isolated workspace, `try/finally`, and janitor |
| Object storage | Multipart parts, staging objects, object versions | Lifecycle / abort incomplete uploads, check versioning and policies |
| Cache | PDF contents, thumbnails, permission decisions | TTL, invalidation, proper tenant/permission partitioning |
| CDN / browser | Cached previews/downloads | Proper headers/auth paths, avoid uncontrolled private caching |
| Database | BLOBs or staging records | State/TTL and cleanup queries scoped by owner/generation |
| Queue / DLQ | Event bodies carrying data | Send IDs only when possible; retention/cleanup on DLQs |
| Logs / traces / APM | Paths, tokens, signed URLs, or content | Redaction, field restrictions, separate retention |
| Backups / snapshots | Volume or database snapshots | Retention/deletion schedules, restore controls |
| Memory / swap / crash dumps | Bytes/secrets during processing | Minimize copies, lifetimes, and debug/dump permissions |
| Staging / test | Real production data copies | Prefer synthetic/de-identified data; govern retention |

**You cannot prove complete erasure merely because** `Path.unlink()` **succeeded** if data passed through multiple storage layers. State claims accurately: "deleted temp object from staging and no longer served by API" differs from "unrecoverable bytes across all snapshots and devices."

## 6. Designing Ownership and Namespaces for Temporary Data

Temporary workspaces should be managed by **server-issued job or request IDs**, never using original client filenames to separate tenants.

### Partitioning Pattern

```text
temporary-root/
  job-<opaque-random-id-A>/
    input.bin
    page-01.bin
    output.partial
  job-<opaque-random-id-B>/
    input.bin
    output.partial
```

Follow these rules:

- **Every job has an owner and scope:** tenant, actor, action type, lifetime, and storage zone.
- **Server-assigned names:** sufficiently random and unique; client-supplied filenames are only sanitized metadata, never filesystem paths.
- **Restricted directory permissions:** appropriate UID/GID, ACLs, and mounts; never treat random names as authorization.
- **No shared mutable state:** no global `currentJob` or `lastTempPath` overwritten by other requests.
- **Quotas:** cap size, file count, CPU time, concurrent jobs, and storage per tenant.
- **Bounded deletion paths:** cleanup accepts no arbitrary paths, deleting only server-identified, owner-verified resources.
- **Isolation across trust tiers:** jobs processing untrusted files may need isolated processes/containers/volumes with least privilege.

### Never Treat Separate Folders Alone as Complete Isolation

If all workers and APIs run under the same UID with read/write mounts over the entire `temporary-root`, jobs still **can** read each other's data at the OS level. Test app-level access control alongside actual machine/mount permissions. For high-sensitivity data or untrusted parsers, consider separate workload identities and filesystem namespaces.

## 7. Cleanup in Synchronous Requests and Processes

A standard mitigation is **scoped lifecycle management**: context managers, `try/finally`, or equivalent resource constructs. This cleans temp files on normal returns or exceptions caught by language unwinding.

### Python Example: Per-Job Temporary Directory

```python
from pathlib import Path
from tempfile import TemporaryDirectory


def convert_document(job_id: str, source_bytes: bytes, converter, publisher):
    # Illustrative example, not a production API.
    # precondition: job_id and source_bytes are already bound to an
    # authorized job, and the process holds minimal OS privileges.
    with TemporaryDirectory(prefix="document-job-") as temp_dir:
        workspace = Path(temp_dir)
        source = workspace / "source.bin"
        scratch = workspace / "converted.bin"

        # Workspace created exclusively by tempfile; "xb" prevents overwriting
        # an existing file if assumptions fail.
        with source.open("xb") as writer:
            writer.write(source_bytes)

        converter.process(source_path=source, output_path=scratch)

        # Publish only after validation/authorization/state guards
        # implemented inside publisher and job workflow.
        artifact_ref = publisher.publish_private(
            job_id=job_id, data=scratch.read_bytes()
        )
        return artifact_ref
    # Context manager attempts workspace cleanup on return or exception.
```

**Benefits illustrated:** dedicated folder via specialized API; client input never sets filenames; scratch does not linger after normal exit; clear boundary controlling artifact publication.

**Limitations to call out:**

- `TemporaryDirectory` cannot guarantee cleanup on power loss, uncatchable process kills, container/runtime crashes, or unresponsive disks.
- `converter` or `publisher` can create **copies outside the workspace** requiring their own lifecycles.
- `source_bytes` and `scratch.read_bytes()` allocate copies in RAM; unreferencing variables does not prove data is scrubbed from memory or swap.
- Calling `publisher.publish_private` must enforce correct artifact permissions, job binding, and state; method names **guarantee nothing by themselves**.
- If results stream to clients or are read by another job, **never delete the source before consumers finish per contract**.
- Real environments need size limits, streaming for large files, parent-directory permission checks, symlink protections, and cleanup error handling.

### Execution Order Matters

A sound flow follows this order:

```text
1. Verify actor + action + job scope.
2. Create protected temporary workspace/job.
3. Write input and process within resource limits.
4. Validate output/state and write durable private artifact.
5. Only after the primary artifact has valid permissions and state,
   update job to servable status.
6. Close handles, destroy scratch, and record cleanup.
7. Reconcile workspaces missed due to errors or crashes.
```

If step 4 or 5 fails, **never publish output**. If step 6 fails, mark the job cleanup-pending, monitor, and retry; never falsely assume all temporary data vanished.

## 8. Why `try/finally` Alone Is Insufficient

Inline cleanup can be skipped or fail when:

- Processes receive abrupt termination, kernel panics, or ungraceful container eviction.
- Hosts lose connectivity to volumes/network filesystems during cleanup.
- Cleanup hits open file handles or permission/lock errors.
- Workers time out while a child process keeps writing files.
- Jobs retry while an earlier attempt has not fully halted.
- APIs fail after creating files yet before recording them in the registry.
- Data sits in multipart uploads, caches, DLQs, or backups outside the workspace.
- Quota/disk exhaustion prevents writing cleanup metadata or audit entries.

Therefore, combine **in-scope cleanup** with a **durable stateful background reconciler** (*janitor/reconciler*), rather than trusting end-of-request callbacks alone.

### Two Complementary Cleanup Lines

| Line | When it runs | Purpose |
| --- | --- | --- |
| **Inline cleanup** | When requests/jobs finish normally or via catchable exceptions | Minimizes live exposure window |
| **Reconciliation cleanup** | Scheduled/conditional system scans after crashes or failed inline cleanup | Cleans orphans, transient failures, and state drift |

Janitors **must never delete folders simply because "older than 1 hour"** without checking owner, job state, and active workers. Conversely, janitors must not ignore trash forever just because a job never reached terminal state; define **orphan handling policies** and proof that no valid actor remains active.

## 9. Reconciling Cleanup in Asynchronous Systems

For a PDF pipeline, maintain a **cleanup registry** storing minimal server-managed metadata:

```yaml
# Illustrative schema for a temporary resource, not mandatory config.
temporary_resource:
  id: "tmp-opaque-id"
  tenant_id: "tenant-A"
  job_id: "job-opaque-id"
  storage_ref: "internal-key-not-client-path"
  generation: 7
  state: "ACTIVE"
  created_at: "2026-12-03T02:00:00Z"
  eligible_after: null
  cleanup_lease_owner: null
  cleanup_attempts: 0
  retention_class: "short-lived-processing"
```

The registry answers: **what exists, who created it, who owns it, who still uses it, when it qualifies for cleanup, and how far cleanup progressed**. Fields like `storage_ref` must be server-generated and controlled, never arbitrary paths from queue events.

### Safe Janitor Sequence

1. Query **eligible** entries: terminal jobs or verified orphans; no active leases/readers per model.
2. Acquire a **conditional claim** so only one janitor owns cleanup during that window.
3. Reload authoritative **tenant, job, storage reference, and generation**.
4. Delete **that exact resource** via a scoped storage API enforcing version/generation checks where supported.
5. Verify deletion status per backend semantics; store minimal evidence.
6. Mark `DELETED` only once defined conditions hold; transient failures retry with backoff, caps, and alerts.
7. Never delete mandatory audit logs or published artifacts merely because they share a `job_id` with scratch.

### Cleanup Worker Pseudocode

```python
# PSEUDOCODE: registry/storage provide actual atomic operations.
def reconcile_temporary_resource(resource_id, registry, storage, now):
    record = registry.get_authoritative(resource_id)
    if record is None:
        return "NOT_FOUND"

    # Eligibility checks terminal job, owner/lease/fencing, and
    # allowed retention window; never file age alone.
    if not registry.is_safe_to_cleanup(record, at_time=now):
        return "NOT_ELIGIBLE"

    lease = registry.try_claim_cleanup(
        resource_id=record.id,
        expected_generation=record.generation,
        at_time=now,
    )
    if lease is None:
        return "ANOTHER_WORKER_OWNS_CLEANUP"

    try:
        # Delete only via server-owned storage reference; backend
        # must block out-of-scope deletes and check generation.
        storage.delete_temporary(
            tenant_id=record.tenant_id,
            storage_ref=record.storage_ref,
            expected_generation=record.generation,
        )
        registry.mark_deleted_if_claim_matches(
            resource_id=record.id,
            cleanup_claim=lease,
        )
        return "DELETED"
    except TemporaryStorageError:
        registry.schedule_retry_if_claim_matches(
            resource_id=record.id,
            cleanup_claim=lease,
        )
        return "RETRY_PENDING"
```

**This is a contract model, not runnable code.** Atomic operations, storage permissions, job-status freshness, fencing tokens, and idempotency depend on your actual backend. A "successful object delete" may only place a delete marker on versioned buckets; define `DELETED` in the registry precisely to avoid false claims.

### Dangerous Race Condition

Worker A stalls, its lease expires, and the janitor marks the resource eligible and begins deleting; just then Worker A recovers and keeps writing to the workspace. Relying only on TTL without **state/fencing coordination** lets the janitor wipe active data or lets the worker recreate files post-cleanup.

Mitigate via **job generations and fencing tokens**, transitioning jobs to non-continuable states before cleanup, rejecting stale writer tokens at storage, and having retries allocate fresh workspaces instead of reusing uncertain folders. Mechanisms depend on the actual job store and storage.

## 10. Deleting the Right Resource: Preventing Cleanup from Becoming an Attack Vector

Cleanup processes often hold broader delete rights than processing workers. If a `delete_temp(path)` API accepts user-supplied paths and the janitor runs with high privileges, attackers may try deleting other tenants' files or non-temporary assets.

### What to Avoid

- Concatenating client-supplied `tenant_id` or filenames into paths and recursively deleting.
- Accepting `path_to_delete` from queue messages and trusting it directly.
- Deleting by overly broad prefixes like `tenant-A/` instead of exact temp object IDs and generations.
- Running cleanup under a service account permitted to delete all production buckets when only staging prefixes need deletion.
- Following symlinks from attacker-writable folders to files outside the workspace.
- Deleting directories based on file age without checking active jobs.
- Marking `cleanup_success=true` when object versions or alternate-mode copies still persist.

### Recommended Defenses

| Boundary | Control |
| --- | --- |
| API → registry | Accept only job/resource ID; check caller permission to cancel job |
| Registry → janitor | Storage reference and owner come from authoritative source |
| Janitor → filesystem | Trusted root dir, never traverse attacker-altered paths; use OS-safe descriptor/path primitives |
| Janitor → object storage | IAM allows deleting only scoped staging resources; version conditions where supported |
| Retries / concurrent deletes | Claims/leases/fencing, idempotent ops, never delete reused IDs |
| Audit | Log resource ID, generation, outcome, timestamp; never log sensitive content |

**Warning on `shutil.rmtree` and recursive deletes:** if paths or subtrees can be altered by another actor during cleanup, address race/symlink hazards per platform and supported implementations. Never assume a single `path.startswith(root)` or `resolve()` check before a long deletion suffices.

### Resource Names Must Not Be Arbitrarily Reused

If job J1 uses `/tmp/result-123`, gets deleted, job J2 reuses that exact name, and a delayed cleanup retry from J1 runs, J2's data can be wiped. Use **non-reusable IDs/generations** and owner/version-conditional deletes to distinguish resource lifetimes.

## 11. Filesystem Deletion Semantics: `unlink` Does Not Scrub Every Byte

On Unix-like systems, `unlink(path)` removes a directory entry from the filesystem; data remains readable by any process holding an open file descriptor. Content can also persist in snapshots, backups, or device caches.

On Windows, deleting an open file depends on sharing modes, handles, and API/filesystem semantics. Never build cleanup assuming "deleting an open file always succeeds" across all operating systems.

### Distinguishing What Checks Prove

| Check | What it proves | What it does **not** prove |
| --- | --- | --- |
| Path no longer exists | Cannot be opened by that name in that namespace right now | No open handles or other hardlinks remain |
| Storage API returns delete success | Backend accepted/applied the operation per contract | All versions, replicas, and backups are permanently gone |
| Cannot download via API | Access policies / serving routes block retrieval | No raw copies remain on host or backups |
| Volume unmounted | Workload no longer mounts that volume | Underlying storage bytes are wiped |
| `tmpfs` / memory volume unmounted | Data left the workload's namespace | All traces in swap, dumps, or memory are unrecoverable |
| File overwritten then deleted | Bytes were written through the logical layer | Prior copies on SSD/wear-leveling/snapshots are unrecoverable |

### Do Not Roll Your Own "Secure Delete" via Overwrites

On SSDs, copy-on-write filesystems, journaled filesystems, virtualized storage, snapshots, or object storage, **overwriting a file N times then deleting** does not guarantee prior physical blocks were overwritten. **Cryptographic erasure** can help limit recovery when data was encrypted properly from creation and relevant keys can be destroyed appropriately; even then, evaluate copies, backup keys, key wrapping, retention, and implementation details.

When unrecoverable erasure or compliance obligations apply, rely on **storage platform standards, policies, and verified capabilities**, not a successful `rm` or `del` return code.

## 12. Containers, Kubernetes, and Temporary Volumes

In container orchestration, "ephemeral" is a lifecycle attribute, not a guarantee of safe deletion under all scenarios.

### Storage Types

| Storage location | Strength | Limitations to verify |
| --- | --- | --- |
| Container writable layer | Easy temp files | Lives with container/runtime; size and logs/snapshots still matter |
| Kubernetes `emptyDir` | Pod-bound workspace, convenient for jobs | Usually persists for pod lifetime; accessible to multiple containers in same pod |
| `emptyDir.medium: Memory` | Memory-backed storage for workloads | Counts against RAM limits; not proof all copies in swap/dumps are scrubbed |
| PersistentVolume | Survives pod termination | Needs independent owner, mount rights, cleanup, and retention |
| `hostPath` | Accesses host paths | Risks overly broad sharing and host compromise; restrict strictly |
| Object storage staging bucket | Easy lifecycle/TTL and separate policies | Versioning, multipart, consistency, replication, and backups need handling |

### Illustrative Manifest: Isolated Pod Workspace

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: document-job-example
  namespace: processing
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 20001
    runAsGroup: 20001
  containers:
    - name: converter
      image: example.invalid/converter:reviewed-version
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          ephemeral-storage: "256Mi"
        limits:
          ephemeral-storage: "1Gi"
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "1Gi"
```

This is a **partial** configuration example. `emptyDir` is normally cleaned up when the pod is removed from the node under Kubernetes semantics; if a container restarts within the same pod, data persists. It **does not automatically delete right after each job**, replace application cleanup, or guarantee files on the node are unrecoverable.

`ephemeral-storage` and `sizeLimit` bound capacity yet do not replace access controls or cleanup if parsers write sensitive files elsewhere. If multiple containers in one pod mount `scratch`, they share contents; review UID/GID and effective permissions per threat model.

### Additional Operational Controls

- Give sensitive jobs isolated workspaces/volumes rather than one default cross-tenant path.
- Minimize security contexts, mount permissions, and machine privileges.
- Enforce temp-storage quotas so one tenant cannot fill node disks.
- Apply TTLs to completed jobs and orphan-reclamation policies.
- Never rely solely on `preStop` hooks or graceful shutdown windows when nodes die.
- Test container restarts, pod deletion, failovers, and worker crashes to verify where data/volumes persist.

## 13. Object Storage, Versioning, and Multipart Uploads

In object storage, "deleting an object" does not necessarily mean "every version vanished." This matters when buckets enable **versioning**, **replication**, or **retention/object lock** policies.

### Places Cleanup Can Miss

1. **Current object:** active staging key.
2. **Noncurrent versions:** older retained versions.
3. **Delete markers:** deleting by key may insert a marker instead of purging bytes across versions.
4. **Incomplete multipart uploads:** uncompleted upload parts persist under separate rules.
5. **Replicas / copies:** cross-region or cross-bucket copies.
6. **Derived objects:** thumbnails, previews, ZIPs, analytics outputs.
7. **Backups / archival:** copies in cold storage tiers or operational backups.

**Design approach:** use isolated staging buckets/prefixes with scoped permissions, track object IDs/generations, configure lifecycles **for every copy category**, and test deletion under the environment's actual versioning/replication settings. Provider lifecycle rules run asynchronously; **never treat exact TTL expiration as instant physical deletion** unless guaranteed by the provider.

### Minimal Model for Temporary Objects

```text
Staging:
  key = staging/<server-generated-job-id>/<opaque-object-id>
  owner = tenant + job
  access = only scoped worker/API
  lifecycle = cleanup when terminal + retry/reconcile
  maximum retention = policy-defined, enforceable target

Published:
  key = private-artifacts/<server-generated-artifact-id>
  owner = authorized recipient/tenant
  access = download only through approved policy/capability
  retention = product/business policy, separate from scratch
```

When copying a staging object **to a published zone**, verify the published result was created with proper permissions **before deleting** staging. If publishing fails, never expose a "half-published" object or lose retry-needed data against policy.

## 14. Caches, Sessions, and Non-File Temporary Data

"Deleting temporary data" includes transient state in Redis, process memory, CDNs, and query caches.

### Caches Need Two Distinct Mechanisms

- **Expiration:** TTL prevents using data past a defined validity window.
- **Invalidation:** when permissions/owner/state change before TTL, affected cache entries must be invalidated or re-evaluated.

For example, an `ALLOW` decision cached for 30 minutes when a user loses permissions after 2 minutes violates revocation requirements—even though the entry "deletes itself eventually."

### Expiration vs. Physical Removal

An expired Redis key **is not proof that every copy vanished from snapshots/AOF/backups or physical RAM at that exact moment**. APIs must reject expired or wrong-scoped data, while backend storage lifecycles are governed separately.

Cache keys must reflect attributes affecting content/permissions: principal, tenant, action, resource, version, context, or policy state per design. A key `lastAllow:userA` can leak another user's access **even with a few-second TTL**.

### Temporary Data in Memory

- Minimize copying raw secrets, tokens, or sensitive bytes when unneeded.
- Never keep mutable globals like `currentUser`, `lastToken`, or `currentTenant` across requests.
- Prevent debug/traces/core dumps from capturing unneeded sensitive bytes.
- Use scoped resource management and minimize buffer lifetimes where possible.
- Never claim garbage collection "wiped RAM clean" when an object loses references.
- For high-assurance needs, use KMS/HSM or isolated execution zones rather than passing raw keys across modules.

## 15. TTL and Retention: Setting Policy by Data Class

A useful retention table records **why data is kept and who owns it**, not just "delete after X days."

| Class | Owner | Condition when no longer needed | Cleanup target | Other retention rules to check |
| --- | --- | --- | --- | --- |
| Rejected upload | Upload service | Validation/scan failed, no inspection needed | Early cleanup after error handling | Minimal metadata if investigation required |
| Render scratch | Conversion worker | Consumer no longer uses it | Immediately after job; janitor on crash | Quotas and orphan handling |
| Failed-job diagnostics | Job operator | Approved diagnostic window ends | Bounded short retention | Avoid keeping full sensitive input needlessly |
| Export artifact | Document service | Download window / product retention ends | Revoke access then clean up | Copies already downloaded by recipients |
| Share capability | Grant service | Expired or revoked | Block use per contract; clean record later | Audit events / consent history |
| Authz cache | Policy/cache service | Permission/state change or TTL ends | Invalidate per validity rules | Cache snapshots / AOF |
| Payload-bearing DLQ | Messaging service | Retry/investigation complete | Purge per policy | Event/log copies |
| Backups | Data/operations owner | Backup retention ends | Authoritative lifecycle/rotation | Legal holds / restore needs |

Timelines in the table are **conditions**, not universal hour counts. Set concrete SLOs/retention per classification, business logic, and obligations, then verify infrastructure can enforce them.

### Never Fix Retention by Over-Deleting

When an incident requires keeping valid evidence or records carry mandatory retention, cleanup must never blindly wipe them just to score "0 temp files." Instead, **move qualifying objects to an appropriately permissioned, retention-governed store**, separate from unneeded processing workspaces.

## 16. Security Failure Patterns to Spot

| Scenario | Design flaw | Consequence | Fix |
| --- | --- | --- | --- |
| Delete only on success | Error paths lack cleanup | Sensitive files persist forever | Context/`finally` + reconciler |
| Delete by shared name `output.pdf` | No owner/generation | Job A deletes job B's output | Unique IDs and version conditions |
| Janitor deletes everything >60 min | Ignores active writers/leases | Active processing data lost | Job state + fencing |
| Delete using client path | Confused deputy / arbitrary delete | Deletes out-of-scope files | Server-issued IDs, storage scope |
| Shared `/tmp` with broad mode | Cross-user read/write | Reads/alters another tenant's files | Isolated workspace + ACL/UID |
| API links directly to staging | Releases data before guards | Unscanned files accessed | Private staging, conditional publish |
| Versioned object storage | Deletes current key, leaves versions | Old versions persist | Version-aware lifecycles / tests |
| Cleanup errors swallowed | No retry/monitoring state | Prolonged leakage | Retries, deadlines, and alerts |
| TTL expired yet authz cache trusted | Validity decoupled from cleanup | Revoked rights keep working | Invalidation / re-evaluation |
| Abandoned multipart uploads | Incomplete parts never aborted | Wastes storage and retains bytes | Abort policy + reconcile |
| Tokens/signed URLs logged | File cleanup misses logs | Bearer capability leaked | Redaction, log retention |
| Scratch volumes backed up | Copies unneeded transient data | Short-lived data lives long | Exclude staging where suitable, backup policy |
| Delete workspace while job still retries | Overly eager cleanup | Loses sole input, retries fail | Separate durable input from scratch |
| Workers share admin permissions | Overbroad cleanup identity | One bug wipes multiple tenants | Narrow IAM delete scope |

### Metrics Fallacy

"The janitor deleted 10,000 files" does not tell you how many were deleted **safely**. It might have wiped active artifacts. Metrics must track **overdue resources, cleanup failure rates, cleanup latency, accidental deletes/rollbacks, and cross-tenant denials**.

## 17. Threat Modeling Temporary Data Deletion

Consider a multi-tenant document conversion platform. Assets include source files, unpacked content, thumbnails, reports, download tokens, and metadata. Principals include users A and B, API, workers, janitor, operators, backup service, and attackers controlling upload filenames or file contents.

### Threat Table

| Scenario | Crossed trust boundary | Consequence | Mitigation |
| --- | --- | --- | --- |
| Worker A crashes, file A stays on shared volume | Job → filesystem | B or another workload reads file A | Isolated workspace, ACLs, orphan cleanup |
| User A requests deleting `../../tenant-B/...` | Client → cleanup API | Deletes B's data | Reject paths, server-owned IDs, validation + IAM |
| Symlink swapped while janitor recursively deletes | Untrusted workspace → privileged cleanup | Deletes outside root | Follow no symlinks / OS-safe descriptors, minimize privileges |
| Lease expires while worker still alive | Reconciler → writer | Active files lost | Fencing, terminal states, activity checks |
| Output ZIP left in temp area | Worker → download | Exposed exports | Private publish, scratch cleanup, separate artifact retention |
| Versioned objects uncleaned | Object storage | Old data persists | Version-aware lifecycles across copies |
| Incomplete multipart upload | Client/API → storage | Bytes retained forever | Abort multipart per policy |
| Admin downloads workspace for debugging | Operations → data | Copies data to laptop/logs | Scoped support workflow and retention |
| Preview cache not invalidated | API → cache | Data served post-revocation | TTL/permission-aware invalidation |
| Janitor holds bucket-wide admin rights | Cleanup service → storage | Large blast radius if compromised | Scope strictly to staging/resources |
| Cleanup fails yet marks DELETED | State store → monitoring | Orphans go undetected | Evidence, retries, reconciliation |
| One tenant fills `/tmp` | Shared resource | Denial of service for others | Quotas, disk alerts, job isolation |

### Alignment with Secure Design Principles

- **Minimized sharing:** shrinks how long transient files/bytes and cleanup credentials are reachable.
- **Least privilege:** workers and janitors read/delete only required resources; no system-wide admin accounts.
- **Secure defaults:** staging is private by default; unapproved files have no download URLs.
- **Fail secure:** cleanup or policy errors never publish files; error states grant no permissions.
- **Defense in depth:** app guards + OS/ACL/IAM + private storage + monitoring + cleanup.
- **Complete mediation:** previews, downloads, exports, workers, and direct storage never skip authorization just because files sit in staging.
- **Least common mechanism:** avoid sharing workspaces unnecessarily across tenants/jobs.
- **Economy of mechanism:** use clear lifecycle APIs and a unified janitor rather than ad-hoc ownerless cleanup scripts.

## 18. Test Matrix: Timely Deletion Without Accidental Data Loss

Use **synthetic data** for at least two tenants, two concurrent jobs, a retried job, a simulated process crash, and an object storage backend matching production features.

| ID | Test | Expected security outcome | Evidence |
| --- | --- | --- | --- |
| D01 | Job succeeds | Scratch cleaned after private artifact is ready | Job DB + workspace + artifact |
| D02 | Conversion throws exception | Workspace cleaned or registered cleanup-pending | Filesystem + registry |
| D03 | Process killed before `finally` | Reconciler detects and handles orphan | Registry + storage |
| D04 | Jobs A and B use identical input filename | No overwrites or cross-reads | Per-job input/output hashes |
| D05 | User A requests cleanup of resource B | Does not delete resource B | IAM + DB/storage state |
| D06 | Client sends path traversal as delete ID | Cannot delete out of scope | API + file state |
| D07 | Janitor encounters malicious symlink | Deletes no assets outside workspace | File state in test sandbox |
| D08 | Lease times out while writer still running | Does not delete active job's data | Job state + fencing |
| D09 | Cleanup retry runs after ID reuse | Does not delete new generation | Object versions + registry |
| D10 | Storage delete returns transient error | Retries and alerts; never falsely marks complete | Registry + metrics |
| D11 | Published artifact created then scratch deleted | Artifact remains downloadable under authz | E2E download |
| D12 | Validation fails | No public staging copy exists | API/storage policy |
| D13 | Key deleted in versioned bucket | Versions handled per policy | Version listing / lifecycle |
| D14 | Incomplete multipart upload | Cleaned up per lifecycle | Multipart state |
| D15 | Cached permission revoked before TTL | Returns no ALLOW against validity | Policy + cache + API |
| D16 | Log reader inspects access logs | Sees no raw bearer tokens/URLs or bytes | Redacted logs |
| D17 | Worker scoped to job A | Cannot read/delete B's staging | IAM/ACL test |
| D18 | Tenant creates excessive temp files | Quotas contain impact on other tenants | Disk/queue metrics |
| D19 | Pod/container restarts | Data behavior matches defined lifecycle | Node/pod volume |
| D20 | Backups/replicas hold copies | Retention/deletion scope accurate; no false full-wipe claims | Backup policy + evidence |

### Given–When–Then: Three Representative Cases

```text
Given: Job J1 created an isolated workspace and output is unpublished.
When: Worker fails while processing the file.
Then: API returns no output and cleanup runs or queues for retry.
And: No public path exists to the staging copy.

Given: Job J2 is actively running and its heartbeat/lease lags.
When: Janitor spots an old workspace.
Then: Do not delete J2 solely because file age exceeded a threshold.
And: Delete only after verifying the job qualifies.

Given: User A in tenant A knows tenant B's temporary file ID.
When: A sends a cancel/cleanup request or payload containing B's path.
Then: System neither deletes nor reads resource B.
And: Logs capture only denial metadata without leaking bytes.
```

### Integration Test Pseudocode

```python
# Pseudocode: replace helpers with real system test implementations.
def test_success_deletes_only_scratch(
    runner, job_a, staging, artifacts
):
    runner.complete(job_a)
    assert artifacts.is_private_and_available(job_a.output_id)
    assert not staging.exists_for_job(job_a.id)
    assert artifacts.owner(job_a.output_id) == job_a.tenant_id


def test_crash_then_reconcile_orphan(
    runner, janitor, job_a, staging, registry
):
    runner.crash_after_staging_write(job_a)
    assert staging.exists_for_job(job_a.id)

    registry.mark_verified_orphan_for_test(job_a.id)
    janitor.reconcile_once()

    assert not staging.exists_for_job(job_a.id)
    assert registry.cleanup_status(job_a.id) == "DELETED"


def test_cleanup_cannot_delete_other_tenant(
    cleanup_api, actor_a, temp_resource_b, staging
):
    response = cleanup_api.request_delete(
        actor=actor_a,
        resource_id=temp_resource_b.id,
    )
    assert response.is_denied()
    assert staging.exists(temp_resource_b.storage_ref)


def test_active_job_not_removed_by_age_only(
    janitor, active_job, staging, test_clock
):
    test_clock.advance_far_beyond_nominal_ttl()
    janitor.reconcile_once()

    assert staging.exists_for_job(active_job.id)
```

Helpers are **illustrative only**. Real tests must exercise real lifecycles, leases, and versions without exposing `mark_verified_orphan_for_test` in production. What matters is proving the janitor **never deletes the wrong thing**, not merely counting deleted files.

## 19. Measuring and Monitoring Cleanup

You cannot improve temporary lifecycles without visibility into what persists. Collect metrics that expose no content:

- **Active, cleanup-pending, and overdue temp workspaces** by job type/tenant (within authorized observability bounds).
- **Scratch storage usage** and growth rate over time.
- **Cleanup latency:** time from eligibility to verified completion.
- **Cleanup retry counts**, failure reasons, and backoff durations.
- **Verified orphans** and reconciliation failure rates.
- **Incomplete multipart uploads** and object versions past target lifetimes.
- **Jobs accidentally deleted/disrupted by cleanup** — an incident to investigate, not a success metric.
- **Cross-tenant denial events** on cleanup APIs or storage.
- **Retention exceptions** with owners, scopes, justifications, and review deadlines.

### Setting Risk-Based Alerts

For example, private conversion scratch lingering past need may trigger an alert; a published export artifact with longer product retention needs a different threshold. Base alerts on **data class and lifecycle state**. Never auto-delete every resource breaching a threshold just to clear alerts without verifying eligibility.

### Evidence of a Cleanup Action

```yaml
# Illustrative event, carrying no temporary data.
event_type: temporary-resource-cleanup
resource_id: tmp-opaque-id
job_id: job-opaque-id
tenant_ref: tenant-pseudonymous
generation: 7
trigger: terminal-job-reconciliation
started_at: "2026-12-03T03:00:00Z"
outcome: logical-deletion-verified
backend_scope: staging-only
storage_versions_considered: "per-policy"
cleanup_claim_id: claim-opaque-id
bytes_content_logged: false
```

These fields are **observability samples**, not proof of full physical erasure. If the action was merely unlinking or deleting the current key, name the outcome accurately. Avoid logging full paths, signed URLs, or file contents unless specifically approved and controlled.

## 20. Hands-On Exercise: Multi-Tenant PDF Pipeline

**Context:** A system allows tenants A and B to upload PDFs. The API writes directly to `/mnt/shared/{filename}`. Workers use client-supplied filenames, extract images into `/mnt/shared/export/output.zip`, and issue download links. On job success, the API calls `delete(source)`. When conversion errors, files are never cleaned. A nightly cronjob recursively deletes any folder modified over an hour ago. All workers share one UID and one service account allowed to delete across the whole bucket. Staging object storage enables versioning; incomplete multipart uploads occur occasionally. Ops claims: "We delete the file after success, so temporary data carries zero risk."

### Requirements

1. **Identify at least ten issues**, covering arbitrary filenames, shared UID/mounts, storage permissions, post-failure temp files, backups, ZIP artifacts, overly broad cron, active writers, versioning, multipart uploads, missing quotas, and logs.
2. **Draw lifecycles** for input, scratch, and published artifacts; define when each becomes **eligible for deletion**.
3. **Redesign the storage namespace:** every job gets a server-assigned ID, isolated workspace, and owner/tenant; client filenames remain metadata only.
4. **Design two-tier cleanup:** inline cleanup plus a janitor with registry, leases/fencing, retries, and evidence; never accept deletion paths from clients.
5. **Explain why "mtime older than one hour" alone cannot be used** for deletion given retries, long jobs, or dropped heartbeats.
6. **Propose least-privilege IAM/ACLs:** workers operate only in processing scope; janitors delete only in staging; published artifacts are protected from janitor deletion.
7. **Define policies for object versions, incomplete multipart uploads, and backups**, distinguishing logical deletion from unrecoverable erasure.
8. **Write at least eight negative tests**, covering cross-tenant cleanup, path traversal, symlinks, crashes, delayed retries, active writers, failed storage deletes, and exports containing B's files.
9. **Write a safe recovery plan** if the janitor deletes files erroneously: isolate flawed permissions/paths, halt related auto-deletes, bound impact, restore from authoritative sources where permitted, without enabling allow-all.
10. **List residual risks:** snapshots, RAM retention, operator privileges, compromised credentials, or uninspected preview paths.

### Solution Hints

- API never uses client filenames as physical paths; register records by `job_id` and create restricted isolated workspaces.
- Separate transient from canonical: ZIP artifacts are never downloadable until permission, state, and owner checks pass.
- Inline cleanup shrinks exposure after success/failure; janitor deletes only verified orphans with no valid active writers.
- Janitor uses **ID/generation** to avoid wiping new attempts; delete commands target only IAM-permitted staging zones.
- Object versioning and multipart uploads need explicit rules; `delete key` does not prove all versions vanished.
- On negative paths, assert **bytes, files/objects, job states, IAM, registry, and logs**, not just HTTP responses.
- "Timely" deletion must pair with restricting who can access data **throughout its lifetime**.

## 21. Common Misconceptions

**"Temporary means access control isn't needed."** False. Sensitive data does not lose sensitivity inside `/tmp`, `emptyDir`, or staging buckets.

**"Calling `unlink` successfully means bytes are gone forever."** False. Open file descriptors, hardlinks, snapshots, backups, and physical storage semantics keep data alive.

**"`finally` alone is enough."** False when processes are killed or power fails; orphan reconciliation is mandatory for crash leftovers.

**"TTL always deletes at the exact second it expires."** Not necessarily. TTL often governs validity or cleanup eligibility; actual deletion timing and guarantees depend on the backend.

**"A more aggressive janitor is always safer."** False if it holds overbroad rights or deletes valid active assets. Cleanup itself requires authorization, transactions, and testing.

**"Deleting the source file leaves zero copies."** False when thumbnails, ZIPs, queues, caches, logs, backups, or published outputs exist.

**"Using memory volumes eliminates leftover data concerns."** Insufficient. Check swap, dumps, pod lifecycles, access rights, and app-created copies.

**"Deleting immediately after job failure is always right."** False if retries need inputs lacking another durable source; separate durable inputs from scratch with bounded retry windows.

**"Encrypting a file and deleting the main copy equals crypto erasure."** Not necessarily. Crypto erasure works only when keys and all related copies are handled under a provable design.

## 22. Timely Temporary Data Deletion Checklist

- [ ] Inventoried all temporary data types: upload staging, scratch, previews, caches, job payloads, multipart parts, logs, snapshots, and backups.
- [ ] Sensitive assets are classified with authoritative owner, tenant, job, state, timestamp, and retention class.
- [ ] **Deletion eligibility** is defined by usage need rather than file age alone.
- [ ] Scratch is separated from published artifacts, mandatory audits, and retained records.
- [ ] Staging data is private by default; download links are never issued before checks pass.
- [ ] Workspaces/namespaces are server-assigned; client filenames/paths are never concatenated into storage/delete paths.
- [ ] UID/GID, ACLs, mounts, IAM, and cleanup rights are bounded strictly to job/staging scope.
- [ ] No worker, controller, or janitor holds cross-tenant read/delete access without justification.
- [ ] Inline cleanup runs across completion, rejection, catchable error, and cancellation paths.
- [ ] A reconciler handles process crashes, network/storage failures, and verified orphans.
- [ ] Janitors check terminal job state/lease/fencing and version rather than deleting solely by `mtime`.
- [ ] Deletes are idempotent or generation-conditional so reused IDs are never deleted by mistake.
- [ ] Accidental/denied deletes produce logs, alerts, and handling procedures; cleanup errors are never silently swallowed.
- [ ] Retry-needed resources are separated from unneeded scratch with bounded input retention.
- [ ] Raw deletion paths or `approved=true` from queues/clients are never trusted as authority.
- [ ] Object storage lifecycles cover versioning, delete markers, multipart uploads, replication, and retention.
- [ ] Filesystem handling accounts for open handles, symlinks, hardlinks, ACLs, snapshots, and `unlink` limits.
- [ ] Containers/Kubernetes configs verify real `emptyDir`, restart, pod deletion, volume mount, and quota behavior.
- [ ] Caches distinguish TTL from invalidation when permissions or state change.
- [ ] Secrets/buffers minimize memory/log copies without making unproven zeroization claims.
- [ ] Separate policies govern backups, audits, published artifacts, and recipient-downloaded copies.
- [ ] Tracking metrics distinguish **logical deletion** from **complete purge/secure erasure** without overstating guarantees.
- [ ] Positive tests verify valid flows and negative tests verify cross-tenant, crashes, cleanup races, symlinks, retries, versioning, and policy faults.
- [ ] Tests inspect DB, registry, storage, IAM, artifacts, caches, and logs rather than HTTP status alone.
- [ ] Owners, remediation windows, retention policies, and re-review triggers (storage/job/container/cloud changes) exist.

## Conclusion

**Timely deletion of temporary data** is an essential pillar of **minimized sharing**: shrinking **the time and places** sensitive data remains reachable while preserving data needed by legitimate workflows. Good designs classify data by lifecycle, isolate workspaces with restricted privileges, clean up as soon as eligibility triggers, run post-crash reconcilers, bound deletes by owner/generation, and verify real storage side effects. Never equate `unlink`, TTL, or key deletion with unrecoverable erasure; copies, versions, caches, backups, and RAM carry distinct semantics. Combining **least privilege, secure defaults, fail secure, complete mediation, isolation, and defense in depth** ensures cleanup shrinks attack surface instead of becoming a new source of data loss or privilege escalation.
