# Shared Filesystems and Cross-User Access

## Learning Objectives

After this lesson, you will be able to:

- Explain why a **shared filesystem** is a **common mechanism** and the risks when users, tenants, or workloads with different trust levels share that mechanism.
- Recognize **cross-user access** scenarios: principal A reads, writes, replaces, deletes, or infers information about principal B's files without authorization.
- Distinguish **OS/filesystem controls** (UID, GID, mode, ACLs, mounts) from **application business authorization** (principal, action, object, tenant).
- Analyze bugs involving temporary directories, inherited permissions, predictable filenames, symlinks, hardlinks, path traversal, TOCTOU, shared volumes, NFS/SMB, and overly broad worker permissions.
- Propose architectures separating storage regions, identities, processes, and access rights to reduce unnecessary shared mechanisms.
- Design negative tests and verify **zero cross-user access or side effects**, even across alternate access paths, concurrency, or failures.

## 1. Least Common Mechanism Through the Lens of Filesystems

**Least common mechanism** is a secure design principle encouraging **minimizing mechanisms, state, or resources shared between principals that do not need to trust each other**. A shared mechanism can become a channel carrying influence across boundaries: one bug, overly broad configuration, or user privilege can affect others.

A shared filesystem is a vivid example. A disk, directory, network filesystem, or volume can serve multiple users, tenants, containers, and jobs. If every process writes into one directory and reads using the same machine identity, you have **a shared impact path** across principals that ought to be isolated.

**Cross-user access** occurs when one principal accesses another principal's files, metadata, or operations **outside authorized bounds**. It can take several forms:

- **Read:** user A opens B's reports, uploads, temp files, or backups.
- **Write/replace:** user A alters content, swaps config files, or hijacks B's output.
- **Delete/lock:** user A removes or locks B's files, or squats on shared filenames.
- **Metadata inference:** user A learns filenames, sizes, timestamps, or whether a document exists.
- **Borrowing higher privileges:** user A tricks a trusted worker or service into reading B's file and returning the result to A.

> **Core takeaway:** The fact that two users share a service **does not mean they need to share an entire filesystem, access permissions, or a writable namespace**.

### Three Scenarios to Distinguish

| Scenario | Design Assessment |
| --- | --- |
| Two tenants have separate directories, controlled OS/app permissions, no cross-reads | Separated; still verify effective permissions and operational paths |
| Two users collaborate on the same project and were granted shared read access | **Intentional** sharing, not a cross-user access bug |
| All jobs share a temp directory with broad modes; clients specify output filenames | Risk of accessing/replacing others' files and mixing jobs |

The principle does not demand duplicating every component per user. It requires **assessing where sharing introduces more risk than benefit**, then isolating or placing sufficiently strong enforcement points.

## 2. Identifying Assets, Principals, and Trust Boundaries

Consider a SaaS service where users upload invoices, process PDFs, and download exported reports. All APIs and workers run on one host, sharing a directory for raw uploads, thumbnails, and temporary files.

**Assets to protect:** customer file bytes, metadata, exported content, processing configurations, logs, credentials, and job state integrity.

**Principals:** user A, user B, admin, API process, file-processing worker, job scheduler, operator, and processes potentially compromised by malicious input.

**Trust boundaries:**

1. Client → API receiving client-asserted IDs/filenames/tenants.
2. API → metadata table mapping business IDs to storage keys.
3. API/worker → filesystem holding many users' data.
4. Queue → worker holding OS or service-account permissions to read files.
5. Worker → output area or download URLs.
6. Operator/backup/indexer → copies or administrative filesystem privileges.

### Sample Data-Flow Diagram

```mermaid
flowchart TD
    UA["User A / Tenant A"] --> API["API: authn + object-level authz"]
    UB["User B / Tenant B"] --> API
    API --> META[("Metadata / policy source")]
    API --> Q["Queue: job by object ID"]
    Q --> WA["Worker A (restricted permissions)"]
    Q --> WB["Worker B (restricted permissions)"]
    API --> FS[("Shared filesystem / volume")]
    WA --> FS
    WB --> FS
    FS --> OUT["Output / download area"]
    OUT --> API
    ADM["Backup / admin service"] --> FS
```

The diagram shows **paths requiring analysis**, rather than assuming every flow is legitimate. The central question is: what **belonging to B can a process working for A read or write** simply because they mount the same volume?

### Criteria to Record During Review

- Who owns and manages the directory? Which UID/GID, ACLs, namespaces, and mounts govern access?
- Can end users control **filenames, paths, prefixes, or symlinks**?
- Does a single service account hold permissions over the entire directory tree or only its assigned job?
- Do processes genuinely separate OS identities, or are they distinct containers sharing the same UID and volume?
- Do deleted files or completed jobs linger in temp directories, caches, backups, or logs?
- If the policy service fails, does the API/worker fall back to filesystem paths while skipping business authorization?

## 3. Filesystem Permission Mechanisms: Understanding Exact Scope

### 3.1. POSIX Owner, Group, and Mode

On Unix-like systems, files and directories typically carry an **owner UID**, **group GID**, and **read, write, execute** bits for owner/group/others, plus ACLs where supported.

Illustrative example:

```text
drwx------  app-a app-a  /srv/tenant-a/
-rw-------  app-a app-a  /srv/tenant-a/invoice.pdf

drwx------  app-b app-b  /srv/tenant-b/
-rw-------  app-b app-b  /srv/tenant-b/invoice.pdf
```

Basic semantics:

| Permission | For Files | For Directories |
| --- | --- | --- |
| Read (r) | Read file contents | List entry names in the directory (also depends on search permission) |
| Write (w) | Modify file contents | Create/delete/rename entries in the directory when paired with required permissions |
| Execute (x) | Execute file per OS rules | **Traverse/search** the directory to look up names inside |

**Critical trap:** permissions on the **directory** govern file deletion and renaming. Someone lacking write permission on a file can still delete or replace that entry if they have write and search permissions on its parent directory, absent additional protections like the sticky bit or appropriate ACLs.

Illustrative commands in a controlled deployment environment:

```bash
# Illustrative Unix file permission example only; never run blindly
# on live data and never treat chmod as sufficient for multi-tenancy.
chmod 700 /srv/tenant-a
chmod 600 /srv/tenant-a/invoice.pdf
```

POSIX permissions operate on **OS identities**. If the API and workers for multiple tenants all run under **the same UID**, creating `0700` directories owned by that same UID **does not separate tenants** at the OS level. Application-layer business authorization remains mandatory; consider separating workers/identities/volumes if risk demands stronger isolation.

### 3.2. Umask, ACLs, and Inherited Permissions

- **Umask:** governs default mode bits on newly created files/directories; does not fix existing files or files created by external components.
- **ACLs:** allow finer-grained permissions than basic mode bits; default ACLs on directories can produce unexpected inherited permissions.
- **Group membership:** a process can belong to multiple groups; granting group permissions on shared directories can expose read/write access to other processes.
- **Parent path permissions:** beyond the target file, every path component must be evaluated for search permissions and symlink controls.

### 3.3. Windows and Network File Shares

On Windows, access also depends on **DACL/NTFS permissions**, owners, groups, SMB share permissions, and identity mapping behavior. Never assume a POSIX `chmod` example transfers directly.

For NFS/SMB or shared filesystems, inspect **authentication and identity mapping between client and server**, export/share configs, ACLs, protocol semantics, and caching. A directory labeled "private" on a client means little if the server grants broad exports or maps UIDs/GIDs inconsistently. Controls such as NFS `root_squash` reduce certain risks where applicable, yet **never replace ACLs and end-user identity enforcement**.

## 4. Shared Mechanisms Prone to Cross-User Access

| Mechanism / Scenario | Common Flaw | Consequence |
| --- | --- | --- |
| **Shared temp directory** | Predictable names, overly broad modes, leftover files | Swapping/reading files across jobs |
| **Shared volume mount** | Multiple containers writing with shared UID or GID | Tenant A's job alters tenant B's output |
| **Disk-backed shared cache** | Cache key is filename only, missing principal/tenant | Serving someone else's content |
| **Shared download directory** | URLs directly concatenate filenames or object IDs | Cross-file reads or filename enumeration |
| **User-controlled paths** | Joining input into paths without boundary checks | Path traversal, reading/writing outside target folder |
| **Symlinks/hardlinks** | Following links to targets unintended by the app | Touching out-of-scope files or wrong assets |
| **Over-privileged workers** | OS/storage permissions can read all tenants | Confused deputy leaking data via exports |
| **Shared ACLs and groups** | Reusing an "app" group across mutually untrusted principals | Reads/writes beyond operational need |
| **Backup/indexer copies** | Originals private, copies or indices broadly shared | Side-door data exposure |
| **NFS/SMB shares** | Broad identity mapping, export, or share ACLs | Users on other hosts accessing unauthorized files |
| **Job retries/concurrency** | Shared filenames, overwriting or deleting another job's files | Integrity loss, data leaks, denial of service |
| **Logs containing paths/data** | Recording sensitive paths, file contents, or live URLs | Information exposed through observability tools |

A file may be protected when downloaded via the API yet exposed when **copied into a shared export folder**, or when a worker accepts a client-modifiable path. Therefore, never test only the primary download route.

## 5. Logic Attacks to Understand

### 5.1. Path Traversal

If an API builds paths by simple concatenation from untrusted input, users can reference targets outside the intended directory.

**Anti-example:**

```python
# Anti-example for learning; DO NOT use in production.
from pathlib import Path

BASE = Path("/srv/app/uploads")


def read_unsafe(tenant_name, filename):
    path = BASE / tenant_name / filename  # Both come from client.
    return path.read_bytes()                # No resource authorization.
```

The flaw has two layers: client-influenced paths and missing **object-level authorization**. Stripping special characters from `filename` alone does not prove authorization; unusual encodings, symlinks, race conditions between check and open, or a valid path belonging to another user can remain.

**Better design:** the client sends a **business object ID**; the server reads authoritative metadata to resolve tenant and storage key, verifies `principal–action–object` permission, and uses a trusted storage layer to open **only the authorized key**. If filenames must be accepted, normalize and validate format for the purpose without letting user filenames become arbitrary filesystem paths.

### 5.2. Symlinks and TOCTOU

A process checks that `path` lies within a valid directory, and another process swaps an entry for a symlink before the file is opened. This is a **time-of-check to time-of-use (TOCTOU)** race. Calling `Path.resolve()` or checking a string prefix once **is insufficient** against concurrent path modification.

Where supported by the platform, open files **relative to a trusted directory file descriptor**, disable following symlinks on the final component (`O_NOFOLLOW` where available), and verify metadata on the opened handle. Complex multi-level paths require per-component controls and platform-specific semantics, not a single flag claimed to solve all race conditions.

### 5.3. Predictable Temporary Filenames

If jobs create `/tmp/report-123.pdf` or `/tmp/output.pdf`, two jobs can collide and one can overwrite the other's file. On many Unix systems, `/tmp` sets the **sticky bit** to limit deleting/renaming others' entries; the sticky bit does not prevent all reads/writes, symlink traversal, broad file modes, or same-UID interference.

For sensitive temp files, prefer **dedicated directories with restricted permissions** and the language's secure random temp-file APIs (`tempfile` in Python). File lifecycles need clear owners and cleanup rules, including on job failure or retry.

### 5.4. Service Permissions Turning into User Permissions

A worker may run under an account able to read all of `/mnt/shared`. If a job accepts filenames or object IDs from user A **without checking permissions and job scope**, the worker can read B's file and bundle it into A's ZIP. This is a **confused deputy** bug: a trusted component exercises its own broad privileges instead of the requester's actual authority.

Reduce shared mechanisms by narrowing worker permissions, binding jobs to verified scopes, checking resource authorization, and never accepting client-asserted `tenantId` or paths as authorization proof.

## 6. Architectures to Reduce Unnecessary Sharing

Different separation levels apply depending on sensitivity:

| Isolation Level | Implementation | Limitations to Know |
| --- | --- | --- |
| **Logical naming and metadata** | Each object has owner/tenant ID and opaque storage key; API checks authz | If API is compromised and holds store-wide perms, impact is broad |
| **Directories and ACLs** | Separate directories per principal with restricted OS modes | Does not isolate if all processes share one UID or broad admin perms |
| **OS processes/identities** | Workers with distinct UIDs/GIDs, mounts scoped strictly to target | Must audit directory permissions, ACLs, groups, and privileged access |
| **Containers/namespaces/volumes** | Separate mounts, security contexts, volumes; avoid `hostPath` | Containers are not an automatic absolute boundary; config and runtime decide |
| **Service accounts and storage policies** | Distinct IAM, buckets/prefixes/scopes where appropriate | Machine perms must stay narrow; prefixes do not replace user authz |
| **Brokered file service** | All file access passes through a guarded file service | File service becomes critical infrastructure needing inspection, isolation, and monitoring |
| **Stronger isolation** | Dedicated workers per tenant/trust tier and separate storage zones | Higher cost and ops burden; decide based on threat model |

### Reference Architectural Rules

- **Clients never see physical paths.** APIs accept business IDs instead of `/srv/tenant-a/...`.
- **Metadata is the authoritative source.** The server determines tenant, owner, version, and storage key.
- **Check permissions at point of use.** Guard reads, exports, shares, deletions, and derived files—not only uploads.
- **Never use a global temp area for sensitive data.** If a disk must be shared, isolate directories/lifecycles and drop privileges.
- **Workers accept only valid jobs.** File sets and scope are server-bound, never arbitrary paths.
- **Separate machine identities where feasible.** Each component reads/writes only what it needs.
- **Fail securely.** When authorization cannot be verified, serve no data and issue no valid download links.
- **Cover derived copies.** Thumbnails, ZIPs, caches, logs, backups, and temp files need explicit policies.

### Recommended Design Diagram

```mermaid
flowchart TD
    A["User A"] --> API["File API: authn + authz"]
    B["User B"] --> API
    API --> DB[("Metadata: owner, tenant, object, version")]
    API --> P{"Valid permission and state?"}
    P -->|No / error| DENY["Emit no data or job"]
    P -->|Yes| JOB["Job with scope, principal, request ID"]
    JOB --> WA["Isolated / least-privilege worker"]
    WA --> FA[("Job-scoped file region")]
    FA --> RESULT["Private artifact"]
    RESULT --> API
    OPS["Backup/operations with separate perms"] --> FA
```

A "job-scoped file region" can be implemented via separate directories and UIDs, dedicated filesystem mounts, object-storage policies, or a guarded file service depending on platform. Diagrams never substitute for config verification and real permission tests.

## 7. Pseudocode: Separating Object IDs from Physical Paths

### Anti-Example: Direct Download from a Shared Directory

```python
# ANTI-EXAMPLE, DO NOT USE IN PRODUCTION.
from pathlib import Path

SHARED = Path("/mnt/shared")


def download_unsafe(user, filename):
    # No permission check on file owner/tenant.
    # Client controls filename, and everyone shares the store.
    return (SHARED / filename).read_bytes()
```

This path combines **untrusted path input** and **missing object-level authorization**. Even replacing `filename` with an unguessable UUID without checking permissions still fails least privilege and complete mediation.

### Service Pattern with Explicit Permission Contract

```python
# PSEUDOCODE illustrating service contract. StorageService must enforce
# scope, paths, and OS/backend permissions; not a complete library.

def download_document(identity, document_id, metadata_repo, authorizer, storage):
    if identity is None or not identity.verified:
        raise Unauthorized()

    doc = metadata_repo.get_by_id(document_id)
    if doc is None:
        raise NotFound()

    # tenant/owner/storage_key come from authoritative server source.
    # Never use client-asserted paths or tenant values as authorization proof.
    decision = authorizer.evaluate(
        principal=identity.user_id,
        action="document:download",
        resource=doc.id,
        tenant=doc.tenant_id,
        version=doc.version,
    )
    if decision != "ALLOW":
        # DENY, timeout, error, and unknown states never grant access.
        raise AccessNotGranted()

    if doc.state != "AVAILABLE":
        raise DocumentUnavailable()

    # StorageService accepts server-managed opaque key, never arbitrary
    # user-supplied path strings.
    return storage.read_scoped(
        tenant_id=doc.tenant_id,
        opaque_object_key=doc.storage_key,
        expected_version=doc.version,
    )
```

**Limitations:** define exception handling across metadata/policy/storage so no content leaks, prevent **TOCTOU** between authorization evaluation and object read, and verify `storage`'s actual machine permissions. The code above only states the security conditions; if an all-powerful service account can still access every tenant, the **blast radius** upon API compromise remains large.

### Safer Temporary File Creation

The Python example below shows using platform APIs for random temp names **inside a dedicated protected directory**:

```python
import os
import tempfile
from pathlib import Path


def create_private_job_file(job_private_dir: Path, payload: bytes) -> Path:
    # Precondition: directory provisioned solely for this job,
    # non-modifiable/non-renameable by other actors; verified via deployment.
    with tempfile.NamedTemporaryFile(
        mode="wb", prefix="work-", suffix=".bin",
        dir=job_private_dir, delete=False
    ) as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
        return Path(handle.name)
```

`NamedTemporaryFile` avoids predictable names and creates files via platform mechanisms, yet **does not solve** parent directory permissions, process permissions, crash cleanup, logged content, or multiple tenants sharing one UID. Enforce per-job cleanup, disk quotas, and race-condition tests. Never expose files created this way as public downloads without an explicit authorization flow.

## 8. Shared Filesystems in Containers and Kubernetes

Separating containers does not automatically separate filesystem permissions. If two Pods mount the same writable `PersistentVolume` or `hostPath`, one Pod can affect the other's files depending on UID/GID, ACLs, filesystem, and mount policy.

### Commonly Misunderstood Details

- **`runAsUser`** often determines the process's execution UID, yet if multiple tenants share that UID, POSIX permissions cannot tell them apart.
- **`fsGroup`** can grant group permissions on volumes depending on storage/driver support; broad configuration can expand the shared area beyond intent.
- **`readOnly` on `volumeMount`** and **`readOnlyRootFilesystem`** reduce write risks, yet **do not replace read authorization** or volume separation across principals.
- **PersistentVolume access modes** such as `ReadWriteOnce` primarily describe node/pod mount attachment rules per mode and driver; **they are not tenant isolation controls**.
- **`hostPath`** shares host paths with containers; handle cautiously because it weakens file boundaries and can affect the host depending on configuration.
- **Privileged containers**, overly broad mounts, or shared credentials across processes can bypass application-level isolation intent.
- **NetworkPolicy** governs network traffic within plugin enforcement limits; it **never prevents** a process from reading a local volume it already mounted.

### Illustrative Workload Configuration

The YAML snippet below shows only **part** of a config for a worker with a dedicated provisioned volume, not a ready-to-deploy manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: invoice-worker-example
  namespace: processing
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 20001
    runAsGroup: 20001
  containers:
    - name: worker
      image: example.invalid/invoice-worker:reviewed-version
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      volumeMounts:
        - name: workspace
          mountPath: /work
          readOnly: false
  volumes:
    - name: workspace
      emptyDir: {}
```

`emptyDir` is tied to the Pod's lifecycle, fitting some temporary-file cases, yet **is unencrypted and not automatically isolated across containers inside the same Pod**. If multiple containers mount `workspace`, they still share contents; distinct UIDs/ACLs or splitting Pods/volumes must be designed as needed.

Production manifests must also govern service accounts, network egress, quotas, how the image processes files, and residual node data after termination. Sensitive data requires retention/deletion policies and explicit lifecycle checks.

## 9. Analyzing Whether Sharing Is Justified

**Least common mechanism does not forbid all sharing.** Features like document collaboration, package distribution, or public data caching need shared storage to operate effectively. The question is **who needs to share what, and through which interface**.

| Need | Preferred Design | What to Avoid |
| --- | --- | --- |
| Two users viewing the same project report | Object-level sharing grants, explicit identities, revocation, and audit | Granting read access to an entire tenant or system directory |
| Multiple workers reading input files for one job | Job-scoped capability/handle or object storage with matching IAM | Mounting read/write access to all files across all jobs |
| Caching libraries or public data | Cache holding only non-sensitive content with split read/write perms | Sharing a tenant data cache whose keys lack tenant/permissions |
| Pipeline temporary files | Per-job workspace, safe filenames, lifecycle cleanup | One global temp folder with user-controlled filenames |
| Centralized backups | Dedicated backup role, restricted storage, controlled restores | Backups readable by regular users or public endpoints |
| Inter-service file transfer | Guarded API/file service checking permissions, scope, and audit | Broadly writable shared filesystem mounted across all containers |

In smaller teams, a **shared file service** with accurate authorization can be easier to maintain than hundreds of copies; however, that file service becomes a **critical common mechanism** requiring isolation, minimal privileges, bypass auditing, and failure testing. Weigh operational overhead alongside blast radius rather than assuming many microservices are automatically safer.

## 10. Threat Modeling: Scenarios to Actively Test

| Scenario | Asset/Consequence | Root Cause | Recommended Control |
| --- | --- | --- | --- |
| A learns B's storage filename | B's content exposed | API relies on filename instead of object authz | Business IDs + server-side authz + internal keys |
| A submits job pointing to B's directory | Worker reads/writes B's file | Worker trusts client path and holds broad machine perms | Immutable job scope, limited machine perms, origin validation |
| A swaps symlink just before worker opens file | Reads/writes outside workspace | TOCTOU and modifiable path | Trusted workspace, descriptor-relative open/no-follow per platform |
| Two jobs pick the same temp filename | Mixed outputs, overwrites | Shared namespace, predictable names | Random names, dedicated workspace, exclusive creation |
| One compromised process reads entire mount | Multi-tenant data breach | Shared UID/GID/IAM, overly broad volume | Split identities/mounts/prefixes, appropriate process isolation |
| Parent directory writable by others | File replaced or deleted despite tight file mode | Bad directory permissions and ACLs | Restrict directory owner, mode, ACLs; test rename/delete |
| Inconsistent NFS UID mapping | Unauthorized reads/writes from another client | Misconfigured export/identity mapping | Server-side permission enforcement, authentication, mapping, and ACLs |
| Finished exports linger in shared download folder | Others download stale artifacts | Missing lifecycle and derivative authorization | Private artifacts, TTL, cleanup, scope, and testing |
| Scan/policy failure flag skipped | Unapproved file becomes public | Fail-open | Serve only valid-state files; errors never produce ALLOW |
| Cache key missing tenant | Serves B's file from A's cache | Shared state lacks context | Scoped cache keys/partitions, policy-driven invalidation |

### Look Beyond Confidentiality Leaks

Cross-user access can also break **integrity**: tenant A swaps a file so tenant B's worker executes or displays altered content. It can also degrade **availability**: squatting on filenames, creating excessive files, or filling a shared disk so no user can proceed. Therefore, beyond ACLs and authz, inspect **per-tenant/job quotas, resource limits, temp cleanup, and monitoring**.

## 11. Negative Test Matrix and Verifying Side Effects

Test with **at least two users/tenants and two workloads** using synthetic data for unauthorized read and write attempts. Verification must check **filesystem or storage state**, not solely HTTP status codes.

| ID | Test Case | Expected Result | Evidence |
| --- | --- | --- | --- |
| F01 | User A requests B's object ID | Returns no bytes, URL, or protected metadata of B | API response + storage |
| F02 | A sends filename with invalid path segments | Zero reads/writes outside granted object | API + filesystem state |
| F03 | A tries modifying B's output via shared workspace | B's hash and content unchanged | File checksum + audit |
| F04 | Two concurrent jobs use identical output filenames | No mixed or overwritten artifacts | Job ID → artifact mapping |
| F05 | Worker receives job missing valid source or permission | Never reads B's file; emits no ZIP containing B | Queue + worker + artifact |
| F06 | Symlink swapped during job processing | Zero access outside granted scope | Race test result in authorized env |
| F07 | Pod with different user/group attempts reading shared mount | Denied per isolation policy | UID/GID/ACL + live test |
| F08 | ACL/group altered in misconfiguration scenario | Security test fails rather than reporting pass | Drift detection + effective perms |
| F09 | Job retried after timeout | Emits no unauthorized export or overwrite of another job | Job DB + file state |
| F10 | Policy service times out | Serves no B file and generates no new capabilities | API + artifact + URL |
| F11 | Original file private while thumbnail/backup exists | B cannot access A's copies | Preview/export/backup policy |
| F12 | One tenant creates a flood of temp files | Does not exhaust shared resources unboundedly | Quotas + metrics + cleanup |

### Given–When–Then for Three Key Cases

```text
Given: A may view file A1; B owns private file B1.
When: A requests to download B1 by ID or original name.
Then: Return no B1 content and issue no valid download URL.

Given: Worker processes a job requested by A.
And: A has no permission on file B1.
When: A attempts to inject B1 or its path into the job payload.
Then: Worker does not read B1 and produces no artifact containing B1.
And: Actual reads by the worker match the approved job scope.

Given: Two jobs from two users share temporary resources.
When: One job retries or errors mid-write.
Then: Neither user's files are modified or deleted by the other's job.
And: Cleanup affects only that job's own workspace and artifacts.
```

### Integration Test Pseudocode

```python
# Assumed fixtures and helpers; adapt to the actual application.
def test_user_cannot_read_another_users_file(
    client, user_a, file_b, storage_audit
):
    response = client.download(user_a, file_b.id)
    assert response.status_code in {403, 404}
    assert not response.contains_bytes(file_b.content)
    assert not response.has_valid_download_link(file_b)
    assert not storage_audit.has_unauthorized_read(user_a, file_b.id)


def test_export_job_cannot_read_out_of_scope(
    api, user_a, file_a, file_b, jobs, artifacts
):
    response = api.export(user_a, [file_a.id, file_b.id])
    assert response.is_denied()
    assert not jobs.has_authorized_job_with(user_a, file_b.id)
    assert not artifacts.has_file_in_user_export(user_a, file_b.id)


def test_two_jobs_never_share_output(
    runner, job_a, job_b, storage
):
    runner.start_concurrently(job_a, job_b)
    assert storage.get_output(job_a.id) != storage.get_output(job_b.id)
    assert storage.owner_of_output(job_a.id) == job_a.owner
    assert storage.owner_of_output(job_b.id) == job_b.owner
```

The helpers above are **pseudocode** and cannot run verbatim. For jobs, thorough testing must also exercise **OS/storage permissions** of the worker, not only the API submitting the job. A `403` response is still a bug if the worker already read an unauthorized file or wrote an artifact before the API returned.

## 12. Handling Hard Boundaries: Machine Permissions, Concurrency, Backups, and Revocation

### When All Tenants Share One UID

If one process handles all tenants under a single UID with `rw` permissions across the entire tree, **per-tenant OS modes cannot separate requests inside that same process**. Application object-level auth rules become the primary control; reduce service permissions, use per-job capabilities, or separate processes/mounts when sensitivity requires it.

Never claim "directories are separated so it's secure" without checking the actual OS identity and worker permissions.

### When Resources Are Created and Renamed Concurrently

Check-then-open path patterns are vulnerable to race conditions. For job outputs, use server-assigned random IDs, write into private regions, use atomic creation primitives where supported by the platform, mark status after completion, and serve artifacts only via authorized routes.

Defend against **directory traversal and symlinks across every component** if any path segment can be altered by an untrusted process. Passing `O_NOFOLLOW` on the final entry alone does not protect a multi-level path.

### Backups and Restores

Backups are typically a shared mechanism holding broader read privileges than the application. They require **dedicated identities, restricted storage channels, encryption where appropriate, auditing, restore controls, and separation of duties**. Leaving a backup copy of sensitive files in a shared download folder nullifies the original file's protections.

Test access permissions on **backup copies** and **restore workflows**, not only primary file locations.

### When a User's Access Is Revoked

Changing ACLs or app permissions must have clear semantics for already-open files, existing handles, in-flight jobs, and issued URLs. Depending on OS semantics, a process holding an open file descriptor may retain access even after path/ACL updates; therefore, "instant revocation" requires deliberate design rather than assuming a single metadata update suffices.

For sensitive jobs, consider checking permission state right before execution or issuing time-bounded, explicitly scoped capabilities. Only policy-authorized operations should proceed.

## 13. Pre-Deployment Design Review

A review session can follow these steps:

1. **Identify who shares the mechanism:** tenants, users, workers, containers, batch jobs, admins, and backups.
2. **Inventory shared data:** directories, temp files, caches, metadata, logs, outputs, volumes, and copies.
3. **Map trust boundaries:** API to filesystem, queue to worker, storage to download, operator to backup.
4. **Analyze effective permissions:** UID/GID, groups, ACLs, mounts, volume modes, IAM, read/write rights of service identities.
5. **Validate sharing requirements:** what must be shared for collaboration versus what can be split without excessive complexity.
6. **Design enforcement points:** object-level auth, scoped storage, process/volume separation, and least privilege.
7. **Run negative tests and fault injection:** unusual paths, temp files, concurrency, retries, policy timeouts, cross-user exports.
8. **Record evidence and residual risk:** empirical results, owners, exception deadlines, and re-review triggers.

### Decision Tracking Table Template

| Shared Component | Risk | Chosen Control | Acceptance Evidence |
| --- | --- | --- | --- |
| Shared upload directory | A accesses B's file | Authoritative metadata, internal file keys, object guard | A cannot read/write B via API or worker |
| Shared temp area | Jobs swap files/collide on names | Job-private directory, unique files, cleanup | Concurrent/retry tests show zero file mixing |
| Shared PVC | Pods share filesystem rights | Separate volumes/UIDs or vetted service guard | Unauthorized Pod cannot read/write |
| Backup filesystem | Copies escape protection scope | Dedicated backup IAM, encryption/ACLs, controlled restores | Unauthorized read tests and restore audits |
| Shared cache | Cache keys omit tenant | Permission partitioning or fully scoped keys | Interleaved A/B tests leak zero data |

## 14. Practice Exercise: Multi-Tenant PDF Processing

**Context:** An app accepts PDF uploads from tenants A and B. The API places files at `/mnt/shared/uploads/{filename}` using the client-sent filename. Workers run under the same UID as the API, read any file in `/mnt/shared` for conversion, and write outputs to `/mnt/shared/output/{request_id}.pdf`. Afterward, the API returns a download link based on `request_id`. The team set mode `0700` on `/mnt/shared` and concluded all tenants are isolated.

### Tasks

1. **Identify at least six design flaws** covering shared UID, client-controlled filenames, output naming, over-privileged worker, download links, derived-file permissions, and job retries.
2. **Diagram the data flow** across client, API, metadata, queue, worker, and download, marking where permission checks belong.
3. **Propose a minimal fix:** server-issued object IDs, metadata holding owner/tenant/storage key, API authz, job scope, and private workspaces.
4. **Propose a stronger isolation option** for untrusted PDF processing: per-job/tenant workers or restricted OS/storage permissions, CPU/disk/network caps, mounting only needed files.
5. **Design six negative tests**, including A accessing B by ID, A passing B's path into a job, two jobs using the same filename, symlink/race, downloading stale artifacts, and policy timeout.
6. **Document residual risks** if cost limits the design to one worker with shared UID and shared filesystem; specify which safeguards need extra verification before production.

### Suggested Solution

Setting `0700` on **a shared directory owned by the same UID running every workload** does not isolate tenants. If user A controls filenames and workers hold broad rights, a single authz or path bug enables cross-tenant reads/writes. Similarly, a `request_id`-based link is insufficient if the API skips artifact authorization.

The minimal fix **stops clients from dictating physical paths**, binds objects to owner/tenant in metadata, verifies permissions on submit and download, assigns server-side job scopes, and isolates output IDs. The stronger option isolates worker permissions/mounts or runs untrusted parsing in a sandboxed environment with minimal file and network access. Tests must check **bytes, filesystem state, machine permissions, and side effects**, not just status codes.

## 15. Least Common Mechanism Checklist for Shared Filesystems

- [ ] Identified every user, tenant, process, and service sharing a filesystem or volume.
- [ ] Clear source of truth for owner, tenant, object ID, storage key, and file state; never trust client-asserted values.
- [ ] Checked permissions on **files and every parent directory**, real UID/GID/group/ACLs, and delete/rename capabilities.
- [ ] Never treat `0700` as tenant isolation if multiple tenants run under one UID.
- [ ] Business authorization enforced on every read, download, preview, export, share, delete, and secondary path.
- [ ] Users cannot supply arbitrary absolute paths or traversal; storage keys are server-managed.
- [ ] Temp files use private workspaces and unique names, created collision-safely with explicit cleanup and quotas.
- [ ] Evaluated symlinks, hardlinks, TOCTOU, job races, and mid-flight permission changes.
- [ ] Workers/jobs do not trust unverified payloads; machine permissions are restricted to task scope.
- [ ] Containers/PVCs/mounts tested on real runtimes; `fsGroup`, UID, volume access modes, and `hostPath` not misunderstood.
- [ ] For NFS/SMB, verified identity mapping, effective ACL/export/share rights, and access from other clients.
- [ ] Thumbnails, ZIPs, caches, indices, backups, logs, and download paths have protections no weaker than the primary asset.
- [ ] On policy/worker/storage failures, no unauthorized content or capabilities are emitted.
- [ ] Positive tests cover authorized sharing; negative tests cover cross-user read/write/delete, concurrency, retries, and revocation.
- [ ] Audits support investigation without leaking secrets, file contents, or unnecessary live URLs.
- [ ] Any data-sharing exception has an owner, purpose, scope, expiry, and re-review trigger on architecture changes.

## Conclusion

**Shared filesystems and cross-user access** directly illustrate **least common mechanism**: shared resources create influence channels between principals that do not need to trust one another. Secure design cannot rely solely on a private directory or hard-to-guess filenames; it requires understanding **effective OS permissions, process identities, mount scopes, data paths, and business authorization**. Minimizing unnecessary sharing, separating workspaces and rights, binding jobs to authorized assets, failing securely, and testing every read/write path cut attack surface and blast radius before deployment.
