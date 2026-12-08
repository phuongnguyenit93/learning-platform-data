# File Permissions, Concurrent Access, and File Locking on Alibaba Cloud NAS

## Learning Objectives

After completing this lesson, learners can:

1. Describe the access control layers for a file on **Apsara File Storage NAS**: VPC, mount target, permission group, Linux/Windows identities, mode bits, and ACLs.
2. Distinguish **NFSv3**, **NFSv4.0**, and **SMB**; choose protocols based on client types and multi-machine concurrent access needs.
3. Configure Linux permissions using **UID/GID, `chmod`/`chown`, POSIX ACLs**, and **NFSv4 ACLs**, avoiding identity mismatches between ECS and ACK pods.
4. Explain SMB authentication via **Active Directory (AD)**, Windows-style ACL permissions, and limitations of anonymous/Everyone access.
5. Distinguish **shared file namespaces**, **data consistency**, **file locking**, and **transactions**; know when locking is needed vs. when files should be separated.
6. Apply coordinated read/write patterns using locks, temp files, and renames, handling retries, client caching, network drops, and lock errors.
7. Design shared directories for ECS/ACK apps with security, monitoring, backups, performance optimization, and cost control.

## 1. Shared NAS Differs From an ECS's Own Disk

In the **CLOUD_PROVIDERS_ALIBABA** module, applications can run on ECS, ACK, or Function Compute; relational data resides in ApsaraDB RDS, static objects in OSS, while **File Storage NAS** provides a **mounted file system** accessed via familiar file APIs. For example, two ECS instances serving a Spring Boot app need to share customer-uploaded input documents, or multiple workers process a shared file repository.

~~~mermaid
flowchart TB
    subgraph VPC["Alibaba Cloud VPC"]
      A["ECS-A: API / worker"]
      B["ECS-B: API / worker"]
      K["ACK Pod: processor"]
      MT["NAS mount target"]
      A -- "NFS" --> MT
      B -- "NFS" --> MT
      K -- "NAS PVC / NFS" --> MT
    end
    MT --> NAS["NAS file system\n/shared/orders, /shared/assets"]
    IAM["Mount permission group + POSIX/NFSv4 ACL"] -. "Access control" .-> NAS
~~~

Key differences:

| Criterion | **ECS cloud disk** | **NAS** | **OSS** |
| --- | --- | --- | --- |
| Data model | Block device; OS creates filesystem | Files and directories via NFS/SMB | Objects via HTTP/SDK APIs |
| Access method | Attach disk to ECS per supported capabilities | Mount the same filesystem on multiple clients | Get/Put/List objects |
| Concurrent access | Depends on disk category and multi-attach; does not auto-ensure safe filesystem sharing | Multiple ECS/pods can mount concurrently | Many clients call object APIs |
| Permissions | OS filesystem, disk controls | Permission groups + POSIX/NFSv4 ACLs or SMB ACLs | Bucket policies, RAM, STS, signed URLs |
| Write coordination | Decided by application/filesystem | File locks, rename, and NFS/SMB rules | Versioning, conditional requests, and app logic |
| Best suited for | Boot disks, single-VM private data | Home directories, shared artifacts, pipelines, shared file data | Media, backup objects, large static content |

**A successful NAS mount does not prove every user can read files.** Conversely, a file with `chmod 777` remains unreachable from an ECS blocked by a NAS permission group. Inspect the entire path.

## 2. NAS Protocols: Choose Before Designing Permissions and Locks

Alibaba Cloud NAS supports common protocols whose availability depends on filesystem type:

| NAS Type / Protocol | When to Use | Access and Locking Notes |
| --- | --- | --- |
| **General-purpose NAS – NFSv3** | Linux ECS/ACK, read-heavy, independent per-file writes | Per NAS guides, best when ECS instances **do not need to edit the same file concurrently**; limited locking features |
| **General-purpose NAS – NFSv4.0** | Multiple Linux clients editing the same file using locks | NFSv4.0 is **stateful** and supports file locking |
| **Extreme NAS – NFSv3** | Workloads matching Extreme NAS | Do not apply NFSv4.0 guides to Extreme NAS |
| **General-purpose NAS – SMB** | Windows ECS, file shares, AD groups | SMB ACLs, share modes, client opportunistic locking |

According to NAS docs updated November 2026, **General-purpose NAS supports NFSv3 and NFSv4.0**, whereas **Extreme NAS supports NFSv3**; never assume NAS supports NFSv4.1/4.2 just because the Linux client has those flags. SMB supports compatible versions such as SMB 2.1 and 3.0 per product specs. NFS typically fits Linux and containers; SMB fits Windows.

**Design principle:** If multiple instances **concurrently write or lock the same file**, prefer evaluating **NFSv4.0** and test lock behavior across clients. Never mount the same filesystem via both NFSv3 and NFSv4.0 expecting the two protocols to share lock state awareness. Never assume two NAS filesystems using different protocols automatically share content.

### 2.1. Three independent concerns frequently confused

1. **Path visibility:** ECS-A and ECS-B mount the same NAS so both can locate a file.
2. **Access permissions:** Is the client IP, UID/GID, ACL, or AD identity allowed to open/read/write/delete the file?
3. **Update coordination:** If two processes modify a file concurrently, who writes first and which version does the other read?

A spotless permission model **does not solve race conditions**. Nor does a valid lock **grant permissions** to a process lacking write rights; they are separate layers.

## 3. Four Layers of Access Control on NAS

~~~mermaid
flowchart TD
    REQ["Client needs to open /shared/report.csv"] --> NET{"VPC, route, SG, firewall allow?"}
    NET -- "No" --> BLOCK1["Timeout / mount failure"]
    NET -- "Yes" --> GROUP{"NAS mount target permission group allows?"}
    GROUP -- "No" --> BLOCK2["Mount/access denied"]
    GROUP -- "Yes" --> ID["Resolve UID/GID or AD identity"]
    ID --> FILE{"File/directory mode / ACL allows?"}
    FILE -- "No" --> BLOCK3["Permission denied / Access denied"]
    FILE -- "Yes" --> OPEN["Perform file operation"]
    OPEN --> LOCK["If needed: lock and synchronize data"]
~~~

### 3.1. Layer 1 – Network and mount target

NAS exposes a **mount target** inside a VPC for compute access. Confirm Region, mount target address, reachability, and permission group. The standard scenario mounts NAS from ECS in the **same VPC as the mount target**; cross-VPC/Region architectures over CEN, VPN, or Express Connect are supported under specific configs/limits, yet **routes alone do not imply connectivity works by default**.

Network ports to check depend on protocol: NFSv4 commonly uses **TCP 2049**, NFSv3 may involve **2049/111** and auxiliary RPC services per mount setup, and SMB uses **TCP 445**. Check security group outbound rules, network ACLs, OS firewalls, and mount target settings. Never open `0.0.0.0/0` when only a handful of ECS instances need access.

### 3.2. Layer 2 – NAS permission group

A **permission group** on Alibaba Cloud NAS is a network whitelist attached to a mount target, defining **source CIDR/IP**, **Read-only or Read/Write**, NFS user-mapping rules, and **priority**. Per docs dated 08/10/2026, the default VPC permission group grants read/write access to all internal VPC IPs within scope without restricting Linux users. It is **not a secure production default** when a VPC hosts multiple workload groups.

Create a **custom permission group** permitting only valid node IPs or application vSwitches.

| Field | Example | Rationale |
| --- | --- | --- |
| Authorized IP/CIDR | `10.64.16.0/24` | Only app ECS in AZ A |
| Authorized IP/CIDR | `10.64.17.0/24` | App ECS in AZ B |
| Read/write | `RDWR` | Upload and file-updating apps |
| Read-only | `RDONLY` | Read-only workers or analytics services |
| User permissions | `root_squash` | Prevent client root from acting as root on NAS |
| Priority | `1–100`, smaller number = higher priority | Precedence when multiple CIDRs match |

NFS **`UserAccessType`**:

- **`no_squash` (No Anonymity):** client UID 0/root retains root privileges on NAS; apply only when necessary and sources are trusted.
- **`root_squash` (Root User Anonymity):** maps client root to **`nobody`**, reducing the risk of root on one host altering all files.
- **`all_squash` (General Anonymity):** maps **all** client users to `nobody`; unsuitable when distinguishing per-user UID/GID permissions on NAS.

Depending on protocol, these user-mapping fields **have no effect on SMB**. Each mount target binds **one permission group**, while a permission group can bind multiple mount targets. When CIDR rules overlap, higher priority (smaller number) wins; avoid duplicate priorities for predictable behavior.

**Never confuse `root_squash` with `chmod`.** `root_squash` determines which identity the NFS server sees when client root connects; `chmod` or ACLs still decide which files that identity may open.

### 3.3. Layer 3 – UID/GID, file, and directory permissions on Linux

NFS does not automatically synchronize usernames across Linux ECS instances. Permissions are evaluated by **numeric UID/GID**, while displayed usernames depend on local user databases like `/etc/passwd`. Two hosts may both have an **`appuser`** account yet differ:

~~~text
ECS-A: appuser  UID=1001  GID=2001
ECS-B: appuser  UID=1007  GID=2001

NAS file: owner UID=1001, group GID=2001, mode=0640

ECS-A appuser: is owner, can read and write.
ECS-B appuser: is not owner; only has group read access.
~~~

Therefore, before mounting shared NAS, standardize **numeric UID/GID** for service accounts and groups across all ECS instances and containers. Use an identity provisioning tool or baked image definitions; **never** compare only account name strings.

Verification commands:

~~~bash
id appuser
id
stat -c '%n %u:%g %a' /mnt/nas/shared/report.csv
ls -ldn /mnt/nas/shared
namei -l /mnt/nas/shared/report.csv
~~~

**`r/w/x`** behaves differently for directories vs. files:

| Permission | File | Directory |
| --- | --- | --- |
| **`r`** | Read file contents | List filenames inside the directory |
| **`w`** | Modify file contents | Create/delete/rename entries when traverse permission exists |
| **`x`** | Execute file if applicable | Traverse into the directory to access entries |

To open `/shared/project/report.csv`, a user needs **`x` on every parent directory**. Delete/rename rights generally depend on the **containing directory**, not just the `w` bit on the file itself. NAS NFS has specific POSIX nuances/limits, so never assume all special mode bits match local filesystems.

Lab example of group-based permissions:

~~~bash
# Run only on a LAB directory you own with approved permissions.
sudo groupadd -g 2001 shopfiles
sudo useradd -u 1001 -g 2001 -M -s /usr/sbin/nologin shopapp

sudo mkdir -p /mnt/nas/lab-shop
sudo chown 1001:2001 /mnt/nas/lab-shop
sudo chmod 0770 /mnt/nas/lab-shop

stat -c '%n %u:%g %a' /mnt/nas/lab-shop
~~~

**Note:** UID/GID `1001`/`2001` are **illustrative numbers**; verify they are unused and standardized across all clients. When `root_squash` is enabled, running `chown` as client root may return **`Operation not permitted`**; use proper owners, identities, or mount rules rather than disabling safeguards by default.

### 3.4. Layer 4 – Per-file/directory ACLs

An **Access Control List (ACL)** enables finer-grained permissions beyond owner/group/other. NAS currently supports **POSIX ACLs for NFSv3** and **NFSv4 ACLs for NFSv4.0** when NFS ACL is enabled on the file system. Both models handle inheritance and permissions differently and must not be mixed.

To enable: **NAS console → File System List → select file system → Access Control → Enable NFS ACL**, or use the corresponding admin API. Turning off NFS ACLs after using them deletes extended ACEs per product behavior, potentially altering permissions across many files. Back up ACL listings and assess impact first.

## 4. POSIX Modes and POSIX ACLs on NFSv3

### 4.1. Basic permission structure

A file with mode **`0640`**:

~~~text
 -rw-r-----
  ^^^ ^^^ ^^^
 owner group other
  rw-  r--  ---
~~~

Over NFS, owner/group are **numeric UID/GID**; displayed names can differ across ECS instances. Inspect modes with **`ls -ln`** and **`stat`**; never use `chmod 777` to silence permission errors as it over-exposes data.

### 4.2. POSIX ACLs for additional groups

Suppose group **`shopapp`** needs read/write while group **`audit`** only reads reports. With **General-purpose NAS mounted via NFSv3** and **NFS ACL enabled**, an authorized admin can set ACLs:

~~~bash
# Example assumes these groups already exist across all clients.
getfacl /mnt/nas/lab-shop

sudo setfacl -m g:shopapp:rwx /mnt/nas/lab-shop
sudo setfacl -m g:audit:r-x /mnt/nas/lab-shop
sudo setfacl -m o::--- /mnt/nas/lab-shop

# Default inherited permissions for new files/subdirs created inside.
sudo setfacl -d -m g:shopapp:rwx /mnt/nas/lab-shop
sudo setfacl -d -m g:audit:r-x /mnt/nas/lab-shop
sudo setfacl -d -m o::--- /mnt/nas/lab-shop

getfacl /mnt/nas/lab-shop
~~~

**Directory subtlety:** A group with **`r-x` on a directory** can list and enter it, yet read access to **newly created file contents** still depends on inherited ACLs and file creation mode. Always test on a real newly created file as an unprivileged user rather than looking only at default ACLs.

Management commands:

| Command | Purpose |
| --- | --- |
| **`getfacl file`** | Inspect POSIX ACLs and default ACLs |
| **`setfacl -m g:team:rwx path`** | Add/modify group permissions |
| **`setfacl -d -m ... directory`** | Set inherited default ACLs |
| **`setfacl -x g:team path`** | Remove a group's ACE |
| **`setfacl -b path`** | Strip extended ACEs; use extreme caution |

Per 2026 NAS docs, POSIX ACL **`mask`** is automatically computed from applied permissions; do not assume `mask` can be edited identically to local filesystems. NAS also differs regarding **other** vs. **everyone** and how `chmod` interacts with ACLs. For folders with sensitive data, restrict **other** tightly and stick to a single consistent permission model.

### 4.3. Why should recursive ACLs not be applied blindly?

Running **`setfacl -R`** across millions of files triggers massive metadata operations, hurting latency and taking a long time. It is usually better to:

1. Plan groups/UIDs up front.
2. Apply ACLs cleanly on top-level directories.
3. Set default ACLs for newly created files.
4. Migrate ACLs on legacy files only in inventoried batches.

After changes, test both **allow and deny** using real identities, and record ACL baselines to roll back if errors occur.

## 5. NFSv4 ACLs: Fine-Grained Rights and Alibaba Cloud Limits

NFSv4.0 is a stateful protocol supporting file locking and **NFSv4 ACLs**, which differ from POSIX ACLs. An ACE takes the form **`type:flags:principal:permissions`**. NAS currently supports only **Allow ACEs** for NFSv4 ACLs; **Deny, Audit, and Alarm** have no effect unlike some other NFS implementations.

| Component | Example | Notes |
| --- | --- | --- |
| Principal | `OWNER@`, `GROUP@`, `EVERYONE@`, numeric UID/GID | Standardize UID/GID across ECS instances |
| Type | `A` = Allow | Do not assume Deny ACEs work |
| Flags | File/directory inheritance, group flag | Differs from POSIX default ACLs |
| Permissions | Read, write, append, delete children... | Some rights require combining bits to take effect |

Inspect permissions on **NFSv4.0** using appropriate tools:

~~~bash
nfs4_getfacl /mnt/nas/lab-shop
stat /mnt/nas/lab-shop
~~~

Illustrative numeric UID command (run only in a lab after confirming `nfs4-acl-tools`):

~~~bash
# Grant group or UID after understanding flags and policies; e.g. UID 1001.
# Read and save original nfs4_getfacl output before changing.
sudo nfs4_setfacl -a A::1001:RWX /mnt/nas/lab-shop
nfs4_getfacl /mnt/nas/lab-shop
~~~

Shorthands **`R/W/X`** are documented by Alibaba Cloud NAS to map to corresponding NFSv4 permission sets. **Never copy Linux ext4 ACL habits mechanically onto NFSv4**; write/append rights have dependencies, `delete_child` sits on the directory, and inheritance works differently from POSIX ACLs.

**Avoid mixing:** once choosing NFSv4 ACLs, never manage permissions simultaneously via NFSv3 POSIX ACLs and bulk `chmod`. Conversion between the two ACE models is limited, loses semantics, and disrupts inheritance. Pick **one primary NFS protocol/ACL model** per filesystem and document it in architecture records.

## 6. SMB ACLs for Windows: AD Identity and Share Permissions

For Windows ECS, Alibaba Cloud NAS SMB supports file sharing over SMB. **SMB ACLs** integrate with **Active Directory (AD)** to use domain user/group identities and Windows/NTFS-style rights (Security tab, inheritance). If **not joined to AD**, ACLs cannot enforce granular domain identities; access behaves as anonymous/Everyone under the product model.

### 6.1. Two usage modes

| Mode | User Identity | Permissions and Notes |
| --- | --- | --- |
| **Not AD-joined** | Anonymous/Everyone | No per-AD-user authorization; avoid for protected data |
| **SMB with AD and ACLs** | AD user/group (SID) | Set ACLs by groups such as `finance-ro`, `finance-rw` |
| **SMB super admin** | Principal configured via console | Recovers files locked by bad ACLs; control strictly |

Per Alibaba Cloud SMB ACL docs updated October 2026, the default SMB ACL root directory contains ACEs such as **SYSTEM, Administrators, Everyone (root directory only), and CREATOR OWNER** with specific inheritance scopes. Never treat default **Everyone** as a secure data policy. You can disable **Allow Anonymous Access** and permit only valid domain identities.

### 6.2. Mounting Windows over SMB

The address below is a placeholder; copy the real mount target from the NAS console. In Windows ECS Command Prompt within an authorized network:

~~~bat
net use Z: \\file-system-id.region.nas.aliyuncs.com\myshare
net use
~~~

On Windows Server 2019+, consider **`New-SmbGlobalMapping`** when shares must appear across multiple sessions per documentation. With AD, use authorized identities and secure credential handling. **Never embed plaintext passwords in batch scripts** or command logs.

### 6.3. Designing SMB folder permissions by AD group

Suppose folder **`Z:\finance`** stores reports:

- Group **`FinanceWriters`**: Modify/Write as needed.
- Group **`FinanceReaders`**: Read & Execute.
- Other groups: no permissions granted; restrict Everyone and unwanted inheritance.
- Controlled admin group: recovery path for ACLs in case of misconfiguration.

Edit via Windows **Properties → Security**, PowerShell ACLs, or Alibaba Cloud-supported tools. For NAS SMB with AD, docs note editing ACLs via File Explorer directly on UNC paths can encounter AD verification issues; in that case, use a **local symbolic link** per product guidance and proper admin paths instead of widening Everyone permissions.

**Within a single Windows session**, NAS SMB restricts mounting the same share simultaneously with two different identities. If re-mapping with another credential fails, disconnect the old mapping before reconnecting with the right identity.

### 6.4. SMB is not POSIX ACL

SMB ACLs use **Windows SID/AD** identities and NTFS-style inheritance, which do not map 1:1 to NFS UID/GID/umask. Linux can mount SMB via CIFS, yet faces compatibility limits around `chmod`/`chown`, caching, and locking; Alibaba Cloud recommends **Linux → NFS**, **Windows → SMB**. Never build mixed NFS/SMB setups modifying the same data without explicit verified locking and permission testing.

## 7. Concurrent Access: Seeing the Same File Does Not Mean Concurrent Writes Are Safe

### 7.1. Distinguishing two concurrency patterns

**Multiple readers reading a rarely changing file** is straightforward: multiple ECS instances open shared images/templates/reports without changing contents. **Multiple writers editing the same file** is much harder because each process holds separate buffers, file descriptors, offsets, and flush timings.

~~~mermaid
sequenceDiagram
    participant A as ECS-A writer
    participant NAS as NAS shared file
    participant B as ECS-B writer
    A->>NAS: Open shared.log; seek EOF = 100
    B->>NAS: Open shared.log; seek EOF = 100
    A->>NAS: Write 20 bytes at offset 100
    B->>NAS: Write 30 bytes at offset 100
    NAS-->>A: Write acknowledged
    NAS-->>B: Write acknowledged
    Note over NAS: File content can be overwritten / interleaved
~~~

**NFS does not guarantee atomic appends equivalent to a transactional logging system.** Multiple processes opening a file in append mode can still overwrite or interleave writes; Alibaba Cloud NAS publishes dedicated guidance warning of this pitfall.

| Access Pattern | Risk | Preferred Design |
| --- | --- | --- |
| Many ECS reading immutable files | Client caching and files altered mid-read | Versioned filenames, reopen as needed |
| One producer writes, many consumers read | Consumers may see incomplete files | Write temp file, close/flush, then publish |
| Many producers writing **different** files | Metadata contention if file count explodes | Dedicated path per job/file |
| Many producers appending **the same file** | Lost updates, interleaving, offset races | Single writer, or tested lock + seek |
| Many workers picking up the same job | Duplicate processing, double writes | Queue/DB job leases and idempotency |
| Multiple users editing a Windows doc | Save conflicts, share modes, oplocks | SMB/app file locking, revisions/conflicts |

**Alibaba Cloud recommended pattern:** When multiple processes log output, have **each host/process write to its own separate file**, then collect via Log Service, a collector, or a downstream aggregation step. Avoid forcing NAS to handle contention on a single inode.

### 7.2. NFS consistency and client-side caching

NFS shares one namespace, yet **client caches** affect when other ECS instances see changes. Alibaba Cloud NAS docs distinguish:

- **Timeout-based eventual consistency:** Clients can cache metadata, content, and directory listings for a window. Default metadata revalidation intervals typically adapt around **1–60 seconds** depending on NFS/Linux settings.
- **Close-to-open (CTO) consistency:** Producer executes **open → write → close**, after which a consumer performing a **fresh open** reads the published version per NFS rules. A consumer holding an already-open file descriptor may continue seeing stale or unsynchronized data.

~~~mermaid
sequenceDiagram
    participant P as ECS-A producer
    participant NAS as NFS NAS
    participant C as ECS-B consumer
    P->>NAS: Open file
    P->>NAS: Write updated content
    P->>NAS: Close file
    P-->>C: Publish FileReady message
    C->>NAS: Open fresh file handle
    NAS-->>C: Read published content
~~~

For file-processing pipelines:

1. Producer finishes writing, flushes/closes the file, and ensures data commits per app semantics.
2. Producer emits an event (Message Queue/EventBridge or DB record) **after** the file is ready.
3. Consumer **opens a fresh handle** upon receiving the event instead of reusing an old open descriptor.
4. Use **unique versioned filenames** to prevent consumers from serving cached older versions.
5. If a consumer does not immediately see the new file in directory listings, apply bounded retry/backoff rather than assuming creation failed on the first listing.

Do not treat this as a **multi-file transaction**. Single-path rename atomicity, file locks, and database transactions provide different guarantees.

### 7.3. Metadata caching creates surprising symptoms

A worker on ECS-A creates `/jobs/output/abc.json`, yet ECS-B running **`ls`** does not see the filename immediately. Or ECS-A updates content while ECS-B holds an old read handle. This is often **caching**, not necessarily data loss.

To inspect:

~~~bash
# Run only on mounted NAS paths authorized on your lab host.
findmnt -T /mnt/nas
mount | grep -F /mnt/nas
stat /mnt/nas/jobs/output/abc.json
date -u
~~~

Never blindly disable all mount caching, as that sharply increases metadata RPCs, latency, and NAS load. When strict consistency is required, prefer close-then-open workflows, versioned publishing, and real tests; adjust mount cache options only with product documentation and dedicated benchmarks.

## 8. File Locking: Advisory Locks, NFSv3, and NFSv4.0

### 8.1. What problem do locks solve?

**File locks** allow cooperating processes to avoid conflicting edits over a window:

- **Shared/read lock:** Multiple readers can hold locks together per supported semantics; writers wait or receive busy status.
- **Exclusive/write lock:** One writer holds the lock; cooperating writers/readers wait their turn.
- **Blocking:** Waits until the lock is acquired.
- **Non-blocking:** Immediately returns **`EAGAIN`/`EWOULDBLOCK`** on conflict so the app can retry/backoff.

**Locks over NFS are typically advisory for processes obeying the lock protocol.** They do not stop an uncooperative process writing directly without locking, or an app using an incompatible client/protocol. Test on your exact OS/kernel and mount options.

### 8.2. Differences between NFSv3 and NFSv4.0

| Criterion | **NFSv3** | **NFSv4.0** |
| --- | --- | --- |
| Stateful? | Core NFS is mostly stateless | Stateful for open/lock |
| File locking | Not built into core NFSv3; standard requires external **NLM/`lockd`** | Locking is built into NFSv4 |
| Alibaba Cloud NAS guidance | Prefer when machines do not edit the same file concurrently | Prefer when multiple ECS edit the same file concurrently |
| Extended ACLs | POSIX ACL when NFS ACL enabled | NFSv4 ACL |
| Risks | Clients mounted with **`nolock`**, inconsistent or unsupported NLM | Lock state can be disrupted/lost during client/server recovery |
| Feature limits | Per NAS NFSv3 | NAS supports **NFSv4.0** only, not 4.1/4.2 by default |

**Crucial:** In Alibaba Cloud NAS, documentation warns **NFSv3 does not recognize NFSv4 lock state**. If the same file system is mounted via both NFSv3 and NFSv4.0, an NFSv3 writer can overwrite edits locked by an NFSv4 writer. Therefore **never design two process groups locking the same file if one mounts v3 and the other v4**.

Many Alibaba Cloud NFSv3 sample mount commands include **`nolock`**. This suits lock-free workloads yet is **unsuitable** for coordinated concurrent writes. On NFSv4.0, **never add `nolock`** to work around lock errors when the app needs file locking.

### 8.3. A lock is not a transaction

~~~mermaid
flowchart TD
    START["Process wants to update file"] --> LOCK{"Acquire exclusive lock?"}
    LOCK -- "No" --> WAIT["Retry/backoff or return Busy"]
    WAIT --> LOCK
    LOCK -- "Yes" --> READ["Read current state"]
    READ --> WRITE["Write changes"]
    WRITE --> SYNC["Flush/fsync as needed"]
    SYNC --> UNLOCK["Release lock"]
    UNLOCK --> DONE["Complete"]
~~~

If a process crashes between `write` and `fsync`, holding a lock does not ensure the file contains a valid version. If one process holds a lock too long, peers stall. Robust designs need **timeouts**, **backoff retries**, **idempotency**, post-network-fault lock re-verification, and corrupt-file recovery.

### 8.4. Locking example with `flock` on NFSv4.0

Assume General-purpose NAS is mounted via **NFSv4.0** on both ECS instances and every process obeys the same locking discipline:

~~~bash
# Test across both ECS-A/ECS-B in lab.
findmnt -T /mnt/nas -o SOURCE,FSTYPE,OPTIONS

# Only one process may execute the critical section at a time
# if locking truly coordinates across NAS.
flock -x /mnt/nas/lab-shop/job.lock \
  -c 'echo "critical section on $(hostname)"; sleep 5'
~~~

**Mandatory verification:** Open two terminals on **two different ECS instances**, run the command nearly simultaneously, and observe whether the second terminal blocks waiting for the lock. If both run concurrently, **stop relying on that lock for data protection** and inspect NFS protocol/mount options, `flock` tooling, lock path filesystem match, and client behavior.

Never place **`flock` lock files on local `/tmp`** expecting it to coordinate separate ECS instances. The lock file must sit on the **shared lock-capable filesystem**; matching local filenames alone coordinates nothing.

### 8.5. Python example illustrating locked append

This example **teaches the mechanics**, not a production library or guarantee of atomic append across all NFS/kernel setups. All writers must share NFSv4.0, the exact path, and the same lock mechanism:

~~~python
import fcntl
import os
import time

PATH = "/mnt/nas/lab-shop/shared.log"

def append_with_lock(message: str) -> None:
    with open(PATH, "a+", encoding="utf-8") as stream:
        try:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            stream.seek(0, os.SEEK_END)
            stream.write(f"{int(time.time())}: {message}\n")
            stream.flush()
            os.fsync(stream.fileno())
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

append_with_lock("writer-A completed")
~~~

**Critical limitation:** Over NFS, **`O_APPEND` is not guaranteed atomic across clients**. Alibaba Cloud docs describe **`O_APPEND + O_DIRECT + flock + lseek(SEEK_END) + write`** to reduce overwrite risk when forced to append a shared file; `O_DIRECT` imposes alignment/buffer constraints that must be implemented and tested at the OS layer. The Python sample above does not use `O_DIRECT` and **should not be treated as guaranteeing atomic NFS appends under real load**. Whenever possible, let each worker write its own file or send logs to **SLS**.

### 8.6. Locks when a process crashes or networking drops

NFSv4 maintains lock state on both server and client per protocol. When a client loses networking, reboots, or interrupts its session, a process might believe it still holds a lock even after server recovery resets state. Applications must:

1. Handle **`EAGAIN`, `EIO`, `ETIMEDOUT`, `ESTALE`** according to their semantics.
2. Never blindly retry **non-idempotent** writes when previous outcome is unknown.
3. Enforce timeouts and alert on long-held locks; maintain a recovery runbook.
4. Re-verify state after reconnecting before resuming writes.
5. For strict correctness, use **leases/fencing tokens** from a reliable coordinator or DB/queue rather than relying solely on file locks.

**Never delete a `.lock` file to break a held lock** without understanding the lock type. With `flock`/`fcntl`, locks bind to open file/inode state in the OS and protocol; unlinking a filename lets a new process lock a **different inode**, allowing two writers into the critical section simultaneously.

## 9. Writing Temp Files, Publishing via Rename, and Avoiding Partial Reads

When a producer generates a report or image:

**Poor approach:** open the target file and write incrementally while consumers might already read it.

**Better approach:** create a **unique** temporary file in the same NAS directory, finish writing, flush/`fsync`/close as needed, and then **rename** to the target name; consumers receive events only after publishing completes.

~~~mermaid
sequenceDiagram
    participant P as Producer ECS-A
    participant NAS as NAS
    participant Q as Queue / DB
    participant C as Consumer ECS-B
    P->>NAS: Create report.json.tmp.unique
    P->>NAS: Write + flush/fsync + close
    P->>NAS: Rename temp -> report-v23.json
    P->>Q: Publish report-v23.json ready
    Q-->>C: Receive event
    C->>NAS: Freshly open report-v23.json
    NAS-->>C: Read complete published file
~~~

### 9.1. Python: publishing files with unique names

~~~python
from pathlib import Path
import os
import uuid

directory = Path("/mnt/nas/lab-shop/reports")
directory.mkdir(parents=True, exist_ok=True)

final_path = directory / "report-v23.json"
tmp_path = directory / (".report-v23." + uuid.uuid4().hex + ".tmp")
payload = b'{"version":23,"status":"ready"}\n'

with open(tmp_path, "xb") as stream:
    stream.write(payload)
    stream.flush()
    os.fsync(stream.fileno())

# Rename only within the SAME filesystem; this is a lab example.
os.replace(tmp_path, final_path)
print(final_path)
~~~

In real environments, make sure to:

- Create temp and final files on the **same NAS filesystem**; never rename across local disk and NAS (not atomic across two filesystems).
- Publish **versioned filenames** like `report-v23.json` when multiple producers exist; avoid overwriting `report.json` while legacy readers hold open handles.
- Implement cleanup for abandoned temp files left after crashes **without deleting files of active jobs**.
- Where high durability is needed, consider directory `fsync` per OS/protocol support and test recovery.
- Prevent two producers from picking the same final filename via job IDs, DB compare-and-swap, or locks.

Same-filesystem rename publishes a complete file under supported semantics, yet **does not create a multi-file transaction** and does not force clients holding old open handles to immediately see the new version. NFS caching and close-to-open rules still apply.

### 9.2. When should metadata live in RDS or a job queue?

Suppose 50 workers try to claim job **JOB-42**. Using a **`job-42.lock`** file on NAS as a queue can cause duplicate execution during client crashes or network blips. A far more reliable architecture:

- **RDS** stores job status, version, owner, state transitions, and transactional/unique constraints.
- **Message Queue** distributes work; consumers implement idempotency.
- **NAS** holds authorized input/output payload files.
- An **output ready** record is published only after the file publish finishes.

This separates **business coordination** from **file storage**, reducing lock contention and improving observability/auditing.

## 10. Mounting NAS for ECS and ACK Without Breaking Locking

### 10.1. Pre-mount checklist

1. Create a **General-purpose NAS file system** in the target Region.
2. Choose **NFS** for Linux ECS/ACK, **SMB** for Windows.
3. Create a mount target in an authorized VPC; record the **mount target address** from the NAS console.
4. Create a **custom permission group** with rules scoped to source private IPs/vSwitches.
5. Verify ECS/ACK nodes have network routes/DNS to the mount target and security groups/firewalls allow required ports.
6. Standardize UID/GID and group permissions before apps begin writing.
7. Decide the NFS version **before relying on ACLs and locks**; never casually mix NFSv3 and NFSv4.0.

### 10.2. Example NFSv4.0 mount on Linux

Illustrative command—replace mount target address with the live console address and run only on an authorized lab ECS:

~~~bash
# Some distros require installing nfs-utils or nfs-common from repo.
sudo mkdir -p /mnt/nas

sudo mount -t nfs \
  -o vers=4.0,hard,proto=tcp,rsize=1048576,wsize=1048576,timeo=600,retrans=2,noresvport \
  file-system-id.region.nas.aliyuncs.com:/ /mnt/nas

findmnt -T /mnt/nas
mount | grep /mnt/nas
df -hT /mnt/nas
~~~

**Explanation of key mount options:**

| Parameter | Purpose / Effect |
| --- | --- |
| **`vers=4.0`** | Pin NFSv4.0 rather than relying on auto-negotiation |
| **`hard`** | When NAS temporarily stops responding, the NFS client keeps retrying; prevents certain silent data errors from soft timeouts |
| **`proto=tcp`** | TCP transport protocol |
| **`rsize`/`wsize`** | Read/write block size; e.g., 1 MiB per common recommendations |
| **`timeo`/`retrans`** | Client timeout and retry count settings |
| **`noresvport`** | Permits non-privileged source ports, aligning with Alibaba Cloud guidance |

**Never use `soft` mounts for data needing consistency** just to make apps fail fast when NAS slows. Alibaba Cloud docs emphasize **`hard`**; `soft` can cause unexpected I/O failures or inconsistent files. Because `hard` mounts wait when NAS is unreachable, build proper application timeouts, thread pools, and monitoring.

If using NFSv3 for lock-free read/independent-write scenarios, mount per that NAS type's docs; many default examples specify **`vers=3,nolock`**. **Never mount with `vers=3,nolock`** for workloads requiring multi-machine locking.

### 10.3. Automatic mounts and post-reboot checks

Configure **`/etc/fstab`** or systemd mount/automount units only after verifying manual mounts work. Avoid putting credentials in `fstab`. With `fstab`, address **`network-online` dependencies**, boot ordering, and unavailable NAS behavior; options like **`_netdev`** help.

Illustrative `fstab` layout (do not apply verbatim before testing your environment):

~~~text
file-system-id.region.nas.aliyuncs.com:/ /mnt/nas nfs4 vers=4.0,hard,noresvport,_netdev 0 0
~~~

Verify syntax and test mounting in a lab before rebooting. Bad entries can stall boot waiting on networking or hang startup. Never delete a mount target while ECS instances are still using it; unmount properly first.

### 10.4. ACK: PersistentVolume and ReadWriteMany

In Container Service for Kubernetes (ACK), NAS can be consumed via a **CSI driver**, PersistentVolume/PersistentVolumeClaim, and StorageClass per ACK docs. NAS often fits multi-pod shared access via **ReadWriteMany (RWX)**, yet RWX only grants **multi-node mountability**—it does not guarantee:

- Every pod runs with matching numeric UID/GID.
- Every process can write/`chown`.
- Multiple pods appending to one file will be atomic.
- File locking works if the NFS mount uses incompatible options.

Example Pod running non-root:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: nas-reader-lab
spec:
  securityContext:
    runAsUser: 1001
    runAsGroup: 2001
    fsGroup: 2001
  containers:
    - name: reader
      image: busybox:1.36
      command: ["sh", "-c", "id; ls -ln /shared; sleep 3600"]
      volumeMounts:
        - name: nas
          mountPath: /shared
  volumes:
    - name: nas
      persistentVolumeClaim:
        claimName: nas-pvc-lab
~~~

**Conditions:** This is an **illustrative manifest** requiring an existing PVC backed by NAS. **`fsGroup`** is not guaranteed to rewrite ownership if NAS enforces **`root_squash`** or the CSI driver/volume skips permission changes. If pods fail with **`chown: Operation not permitted`**, inspect `runAsUser`, `fsGroup`, ACLs, UID/GID, mount permission groups, and `UserAccessType` before disabling `root_squash`.

For dynamic PVCs, inspect **`reclaimPolicy`** and **`archiveOnDelete`** options: deleting a PVC/PV can impact backend folders/data depending on config. For data to preserve, prefer **`Retain`** and back up before deletion.

### 10.5. NFS access points and extra security

Alibaba Cloud offers **NAS access points** on supported General-purpose NFS file systems to isolate access per application/user using scoped root directories and identities. Per docs, NAS access points require **encryption in transit** when mounted from ECS and do not permit unencrypted NFS mounts.

Access points, mount permission groups, and ACLs govern separate layers; never assume creating an access point removes the need to manage UID/GID or app-level authorization. Check availability by Region and filesystem type before adopting.

## 11. Data Security and Permission Governance

### 11.1. RAM permissions differ from reading files over NFS

**Resource Access Management (RAM)** controls who calls NAS APIs: creating/deleting filesystems, mount targets, permission groups, snapshot/backup configurations. A RAM role attached to ECS **does not equal** a Linux UID/GID permitted to open NFS files.

| Layer | Control Example | What It Blocks |
| --- | --- | --- |
| **RAM/Console/API** | Only platform team holds `nas:ModifyAccessRule` | Cloud users arbitrarily altering permission groups |
| **VPC/mount target** | Private network, routes, SGs, NACLs | Unauthorized network hosts reaching the mount target |
| **NAS permission group** | Source CIDRs, RW/RO, squash | Unauthorized hosts mounting or writing via protocol |
| **NFS POSIX/NFSv4 ACLs** | UID/GID, directory/file rights | Unauthorized OS users/processes opening/editing files |
| **SMB ACLs/AD** | Domain groups, NTFS-like ACLs | Unauthorized Windows users acting on files |
| **Application authorization** | Logged-in/paying user checks | End users downloading someone else's files |

For example, a Spring Boot API holding OS rights to read **`/mnt/nas/invoices/`** does not mean any API caller should read every invoice. **Business authorization** must verify invoice ownership/account status before serving files. Never substitute NAS group permissions for end-user authorization.

### 11.2. Restricting root and anonymous access

- On NFS, prefer **`root_squash`** when workloads do not need NAS root; use `no_squash` only with explicit justification and approval.
- Standardize numeric UID/GID for service accounts so apps run non-root.
- Minimize `other`/`everyone` rights and grant access via role-based groups.
- On SMB, prefer **AD + SMB ACLs**, disabling anonymous access where supported and required by data sensitivity.
- Never open a permission group to **`0.0.0.0/0`** just to bypass errors; that exposes the share across the VPC.

### 11.3. Encryption and backups

NAS supports **at-rest** and **in-transit** encryption depending on filesystem/protocol, Region, and product features. **A private VPC does not automatically encrypt NFS/SMB traffic end-to-end.** When transport confidentiality is required, configure NFS encryption in transit, SMB encryption, or access points per guides and test client compatibility.

For data protection:

- Use **Cloud Backup** or suitable NAS backups to recover deleted/corrupted files or logical errors.
- Track **RPO/RTO** based on backup schedules, restore speed, and file counts.
- Distinguish NAS's internal **replication/HA** from **independent point-in-time backups**.
- Protect backups with RAM scoping, retention, and restore drills on lab data.
- If storing customer data, apply data classification, auditing, and least-privilege controls.

## 12. Operating Shared NAS: Performance, Monitoring, and Cost

### 12.1. Avoiding metadata bottlenecks and lock contention

Workloads with many small files or frequent `scan`/`readdir`/`stat` calls generate heavy metadata load despite small total capacity. Opening/closing files repeatedly over NFS incurs network overhead compared to local disks. NAS docs note requests can add roughly **100 microseconds to 1 millisecond** of network overhead under documented conditions; actual measurements depend on networking, clients, file sizes, and NAS tier.

Ways to reduce contention:

1. Separate outputs by **job ID, date, tenant** instead of having all workers append one file.
2. Use **versioned immutable files** to minimize contention and cache invalidation.
3. Use a DB/queue for job state and NAS for payload files.
4. Avoid recursive `chmod`/`chown`/`setfacl` over trees with millions of entries.
5. Avoid high-frequency directory polling; use events or manifests where practical.
6. Monitor throughput, IOPS, latency, network retransmissions, and lock/connection counts.

**Limits to watch:** NAS docs note per-NFS-client limits on General-purpose NAS such as **128 concurrent requests**, **32,768 open files**, and per-mount lock limits (**8,192 locks across up to 256 files or processes** in the documented model). These are point-in-time documented limits rather than universal constants across all NAS types; check current product specs before designing massive workloads.

### 12.2. Health and logs to monitor

| Signal | Where to Check | Meaning |
| --- | --- | --- |
| NAS mount status | `findmnt`, `mount`, `df`, client logs | Mounted to right filesystem/version? |
| Mount errors and timeouts | `dmesg`, `journalctl`, NAS troubleshooting | Unreachable NFS, wrong DNS/network |
| Permission denied | App logs, `getfacl`/`stat`, permission group | Blocked at network or file ACL layer? |
| Lock waits/latency | App metrics, tracing | Contention or stale locks |
| NFS client cache / close-open behavior | NFS stats, multi-client tests | Are fresh writes visible promptly? |
| Open file count | OS processes/`lsof`, NAS limits | Risk of hitting handle limits |
| NAS read/write throughput | CloudMonitor and NAS metrics | Capacity planning and cost |
| Backup status | Cloud Backup | Recoverability from accidental deletion |
| Access changes | ActionTrail/console/audits | Who modified permission groups? |
| App 5xx/timeouts | ALB/SLS/APM | Are NAS faults breaking business requests? |

NAS hiccups can block app threads in I/O wait; design bounded thread pools, business timeouts, capped retries, and circuit breakers. Never infinitely retry non-idempotent writes.

### 12.3. Costs to budget

NAS spans General-purpose/Extreme, Performance/Capacity tiers, storage classes, lifecycles, and pricing varying by Region/type/tier. Realistic budgeting considers:

- GB/month stored, growth rate, and file retention duration.
- Purchased performance/throughput or usage-based billing model.
- Infrequent Access/Archive lifecycle transitions if enabled; retrieval/restore fees.
- NAS backups, retention, file counts, and restore times.
- Cross-VPC/Region traffic over CEN/VPN if data transfer applies.
- CloudMonitor/SLS log retention and ECS/ACK compute processing files.

Never choose NAS solely for a familiar mount path. If files are large public objects mostly downloaded, **OSS + CDN** may fit better. If transactional record synchronization is required, **RDS** beats file locks on NAS.

## 13. Common Error Diagnostics

| Symptom | Possible Cause | Proper Verification |
| --- | --- | --- |
| ECS NAS mount times out | Mount target in wrong VPC, blocked DNS/route/SG | Endpoint, TCP 2049/111 or 445, permission group |
| NAS mounts yet writes fail | `RDONLY` permission group or file ACLs | Check `RDWR`/`RO`, UID/GID, `chmod`/`getfacl` |
| `chmod`/`chown` returns Operation not permitted | `root_squash`/`all_squash`, lacking perms | Check user mapping, owner, and permission group |
| ECS-A creates file, ECS-B doesn't see it immediately | NFS metadata/directory cache | Close/reopen, CTO, retry/backoff |
| Two workers appending log lose lines | NFS lacks atomic appends | Split log files or use tested NFSv4 locks |
| `flock` fails to lock across two ECS | `v3/nolock`, local lock file, incompatible client | Check mount protocol and run simultaneous test |
| Lock hangs forever | Process crashed without releasing, network fault | Trace PID/lock, retry timeouts, recovery runbook |
| NFS returns `EAGAIN` or `EBUSY` | Resource temporarily locked/busy | Backoff retry; avoid busy-wait CPU loops |
| NFS returns `ETIMEDOUT` or `EIO` | Network/server/I/O failure | Check routes, NAS metrics, client logs |
| NFS returns `ESTALE` after delete/rename | Stale file handle or replaced object | Reopen exact path; avoid blind retries on deleted files |
| `ls` on directory returns Unknown error 523 | Concurrent renames on NFS directory | Bounded retries; open ticket if persistent |
| Windows SMB reports Access denied | AD identity/ACL or wrong mapped session | Security tab, current user, permission group |
| Windows SMB mapping conflicts across accounts | One session cannot mount same share with multiple identities | Disconnect old mapping, reconnect with new identity |
| Linux SMB mount hangs ~35s under concurrency | CIFS client/oplock bug on certain SMB versions | Check kernel/driver and documented workaround |
| ACK Pod cannot `chown` NAS | `fsGroup`/UID mismatch, `root_squash` | Pod `securityContext`, PV mount options, NAS rules |
| Deleting PVC loses data | Wrong `reclaimPolicy` and `archiveOnDelete` | Backups, `Retain` policy, CSI settings |

### 13.1. Linux SMB and oplock quirk

Alibaba Cloud warns that some **Linux SMB/CIFS kernel drivers** using SMB 2.1 or 3.0 can fail to send **`BreakAck`** properly under concurrent multi-client access, stalling the server for roughly **35 seconds**. Docs cover checking SMB versions and disabling oplocks on affected clients.

**Never blindly disable oplocks across all production SMB systems.** Oplocks aid caching and performance; disabling them can raise latency. Only apply after reproducing the exact bug, checking kernel/driver versions, lab testing, and confirming data integrity.

### 13.2. Separating permission, lock, and cache errors

When an app cannot read a file:

1. **Mount/network layer:** `findmnt`, DNS, ports, permission group.
2. **Identity/permission layer:** `id`, numeric UID/GID, `stat`, POSIX/NFSv4 ACLs, or AD ACLs.
3. **Lock layer:** another process holding lock, NFS protocol, `EAGAIN`/timeouts.
4. **Consistency layer:** client holding old handle or metadata cache; producer hasn't closed.
5. **Data layer:** partial write, overwrite, truncation, or deletion.

Never immediately run **`chmod -R 777`** or **`chown -R root`** across an entire NAS—doing so exposes data and floods metadata operations. Collect evidence, test on one lab file, and fix only the failing layer.

## 14. Lab: Two ECS Instances Sharing NAS, Checking Permissions and Locks

**Context:** An e-commerce dev team has:

- One **General-purpose NFS NAS** in VPC **`10.64.0.0/16`** with a scoped mount target.
- **ECS-A `10.64.16.10`** as upload API, **ECS-B `10.64.17.10`** as document worker.
- Both run Linux and **mount the same NAS via NFSv4.0** at **`/mnt/nas`**.
- Linux app account **`shopapp` `UID=1001`, `GID=2001`** on both hosts.
- Requirement: only the app writes `/lab-shop/input`; worker reads completed files and never overwrites another job's logs or outputs.

This exercise can be completed on paper/diagrams if no cloud lab account is available. **No paid NAS needs to be provisioned** for the design portion. In a live lab, restrict all permission edits strictly to authorized directories you own.

### Task A – Design the permission matrix

Fill in or verify the table:

| Resource | Principal | Desired Permission | Enforcement Layer |
| --- | --- | --- | --- |
| NAS mount target | ECS-A `10.64.16.10` | RW | Permission group |
| NAS mount target | ECS-B `10.64.17.10` | RW or RO per role | Permission group |
| NAS mount target | Other ECS in VPC | Deny | No matching CIDR rule |
| `/lab-shop/input` | Group `shopapp` | Create/read/update per role | UID/GID and NFSv4 ACL |
| `/lab-shop/output` | Worker | Create one file per job | Directory permission/ACL |
| `/lab-shop/output` | API | Read | ACL or group |
| `job.lock` | Process A/B | Single exclusive lock | NFSv4 lock |
| Invoice download API | Authenticated end user | Own invoices only | Application authorization |

**Question:** If the permission group sets ECS-B to **`RDONLY`** while file ACLs grant **`rwx`**, can ECS-B write a file? **No**, because access must pass **every** layer. If ECS-A has `RDWR` in the permission group yet its UID lacks ACL rights, writes are still denied.

### Task B – Mount and verify identity

On both hosts:

~~~bash
findmnt -T /mnt/nas -o TARGET,SOURCE,FSTYPE,OPTIONS
id shopapp
id
stat -c '%n %u:%g %a' /mnt/nas
~~~

Compare three items:

1. Are **`FSTYPE` and `vers=4.0`** set for locking?
2. Does the mount target address point to the **exact same filesystem**?
3. Do **`shopapp` UID/GID** values match across both ECS instances?

Create a test file on ECS-A using an authorized account and read it on ECS-B after the producer **closes the file**. If testing cache under NFSv3 in the lab, adjust the locking approach accordingly; never treat an NFSv3 mount test as proof of NFSv4 locking.

### Task C – Create ACLs and test allow/deny

Inside an approved directory **`/mnt/nas/lab-shop`** that you own:

1. Read initial **`nfs4_getfacl`** and save a backup of the policy.
2. Grant appropriate rights to numeric UID/GID via NFSv4 ACLs.
3. Verify service user **`shopapp`** can create/read files per policy.
4. Verify an unauthorized user is denied.
5. Verify newly created files inherit expected ACLs.
6. Simulate a mismatched UID for the same username on one host and explain why matching usernames alone is insufficient.

**Warning:** On NAS, POSIX setuid/setgid/sticky bits have limited support per docs, so do not rely on **`chmod g+s`** or sticky directories as a mandatory foundation for inheritance/anti-delete like local ext4. Use supported default ACLs / NFSv4 inheritance and test with real UIDs/GIDs.

### Task D – Test concurrent locking

Run on ECS-A:

~~~bash
flock -x /mnt/nas/lab-shop/job.lock -c 'echo "A locked"; sleep 15'
~~~

Meanwhile on ECS-B:

~~~bash
flock -x -w 3 /mnt/nas/lab-shop/job.lock -c 'echo "B got lock"'
echo "ECS-B command exit status: $?"
~~~

Expected result if network locking works:

- A holds the exclusive lock for the duration.
- B cannot acquire the lock within **3 seconds**, so `util-linux` `flock` exits with a timeout/non-zero status.
- Once A releases, re-running on B acquires the lock.
- If both A and B "acquire" the lock simultaneously, the test **failed**—never use this setup to protect production data.

Record mount options, NFS version, timestamps, exit codes, and logs. **Never conclude locks work across hosts by testing `flock` on a single machine**, since the goal is **cross-ECS coordination**.

### Task E – Verify complete file publishing

1. On ECS-A create **`report-v1.json.tmp.unique`**, write full payload, and close.
2. Rename to **`report-v1.json`** within the same NAS filesystem.
3. After renaming, emit an event or log "ready".
4. On ECS-B **freshly open** `report-v1.json` and read contents; never reuse an old handle.
5. Simulate the producer stopping before rename in the lab: consumers must never treat temp files as finished reports.
6. With multiple producers, generate **unique filenames per job ID** rather than overwriting one fixed final path.

Analyze why this is safer than multiple workers appending directly to one log file, and explain its limitations when atomicity across **multiple files or database records** is required.

### Task F – Error handling and operational sizing

Suppose ECS-B encounters:

~~~text
touch: cannot touch '/mnt/nas/lab-shop/output/new.json': Permission denied
~~~

Investigate in order:

1. Does the mount target/permission group allow writes from ECS-B's IP?
2. Did ECS-B mount **Read-only**?
3. What UID/GID is the process running as compared against owner/ACLs?
4. Does directory **`output`** have create/execute permissions?
5. Is `root_squash`/`all_squash` or a pod `securityContext` altering identity?
6. Is this genuinely permission denied, or an underlying NFS I/O, lock, or network error?

Propose monitoring for throughput, p95 I/O latency, timeouts, file count, backups, data growth, and NAS costs. Pick a cleanup method for stale temp files that avoids deleting files of active jobs.

### Completion criteria

A lab passes when it includes a NAS/mount target diagram; IP/permission group table; UID/GID and ACL tables; **allow/deny** test evidence; proof two ECS instances share files; cross-client lock test; temp→rename publish test; runbooks for permission/cache/lock issues; and a metrics/cost checklist.

## 15. Summary of Architectural Decisions

| Question | Recommended Approach | What to Avoid |
| --- | --- | --- |
| Multiple Linux ECS only read shared files? | General-purpose NAS NFS, matching version; proper ACLs | Assuming mount automatically grants file access |
| Multiple Linux ECS edit the same file? | Evaluate NFSv4.0, locking, and multi-client tests | Using NFSv3 `nolock` or mixing v3/v4 |
| Multiple processes write logs? | Separate file per worker/process, aggregate via SLS | Concurrent uncoordinated appends to one file |
| File must be published whole? | Write temp + flush/close + rename + event | Consumers opening files mid-write |
| Windows users with AD? | SMB file system + group-based AD ACLs | Leaving anonymous Everyone on private data |
| Linux users share names but differ in UID? | Standardize numeric UID/GID | Assuming username strings represent NAS identity |
| `root_squash` enabled yet `chown` needed? | Design ownership/ACLs and groups properly from the start | Broadly disabling protection with `no_squash` |
| Multiple ACK Pods mount NAS RWX? | Consistent CSI/PV/PVC, UID/GID, mount options | Assuming RWX guarantees atomic writes |
| Need transactional job state transitions? | DB/queue + idempotency; NAS holds files | Using file locks as a DB transaction |
| Only storing images/videos for download? | Consider OSS/CDN | Using NAS when object APIs fit better |

## 16. Self-Check Questions

**1. How do a NAS permission group and a file ACL differ?**

A permission group controls **client IP/CIDR, RW/RO, and user mapping** at the mount target; an ACL controls **user/group permissions on individual files and directories**. Both must permit access.

**2. Two ECS instances both have user `appuser` with UID=1001 and UID=1007, and a file is owned by UID=1001. Do they share the same permissions?**

No. NAS NFS evaluates permissions using numeric UID/GID; usernames are only local display strings.

**3. How do NFSv3 and NFSv4.0 differ regarding file locking?**

Core NFSv3 lacks built-in locks and relies on external NLM; Alibaba Cloud NAS recommends NFSv4.0 when multiple machines edit the same file because NFSv4.0 manages stateful locks. Never mix both versions across cooperating writers.

**4. When mounting with `vers=3,nolock`, should `flock` be used as a shared lock across ECS instances?**

No. `nolock` disables cross-client lock synchronization; choose a supported locking protocol/behavior and test across multiple hosts.

**5. What does NFS close-to-open consistency mean?**

A writer performs **open → write → close**, after which a reader opening the file fresh observes the published data per NFS rules. A reader holding an existing file descriptor open from before the writer closed may not see updates right away.

**6. Why can multiple processes using `O_APPEND` on the same NAS file still lose data?**

NFS does not guarantee atomic appends identical to local filesystems across multiple clients; each process tracks independent offsets and caches. Split files or use tested locking/seek patterns.

**7. Can a file lock replace a database transaction?**

No. File locks do not provide multi-file/DB transactions, rollbacks, exactly-once job execution, or protection against all network faults. Use a DB/queue for business state.

**8. Why should NFSv4 ACLs not be mixed with POSIX ACLs?**

The two models differ in ACEs, inheritance, and `chmod`/mode interactions, so mixing/converting can unintentionally alter permissions. Pick one protocol/ACL model and stick to it.

**9. Can an SMB NAS not joined to AD enforce granular per-user permissions like domain SMB ACLs?**

No. Per NAS docs, non-AD SMB primarily uses anonymous/Everyone; per-user/group AD ACLs require AD integration and proper ACL config.

**10. An ACK Pod reports `chown: Operation not permitted`; why?**

The pod may lack rights, have mismatched UID/GID, `fsGroup` may not work as expected, or the NAS permission group enforces `root_squash`/`all_squash`. Diagnose before relaxing policies.

**11. If a permission group is `RDONLY` while the file ACL grants write, will writes succeed?**

No. Restrictions at the mount target block writes regardless of file ACLs.

**12. Does renaming a temp file on NAS make all clients holding old handles see the new content instantly?**

No. Rename atomically updates the filename entry under filesystem rules, yet NFS caching/CTO and already-open handles must still be handled. Readers should open the new file fresh after an event.

**13. What does `root_squash` do?**

Maps client root to an anonymous/`nobody` identity when accessing NAS, limiting the ability of a root user on one host to alter every file on the filesystem.

**14. Why should you never run `chmod -R 777` on a multi-user NAS?**

It grants overly broad access and triggers huge metadata operation storms, creating security risks, performance degradation, and violating least privilege.

**15. Why can NAS replication/HA not replace backups?**

Replication maintains service availability or data copies by design, yet also replicates accidental deletions or bad writes. Independent backups are needed to restore earlier states.

## 17. Key Terminology

| Term | Explanation |
| --- | --- |
| **NAS** | Network Attached Storage; shared filesystem over the network |
| **NFSv3** | Mostly stateless Network File System version; locking needs external mechanisms |
| **NFSv4.0** | Stateful NFS supporting integrated file locking and richer ACLs |
| **SMB** | Server Message Block, common Windows file sharing protocol |
| **Mount target** | Network endpoint for ECS/ACK to access NAS |
| **Permission group** | IP/CIDR, RO/RW, and user-mapping whitelist on NAS |
| **UID/GID** | Numeric User ID / Group ID used for NFS permissions |
| **POSIX mode** | Owner/group/other and `r/w/x` permission bits |
| **POSIX ACL** | Extended user/group permissions on NFSv3 |
| **NFSv4 ACL** | ACE/permission model of NFSv4 |
| **AD / SID** | Windows Active Directory / Security Identifier |
| **`root_squash`** | Maps client root to `nobody` |
| **`all_squash`** | Maps all client users to `nobody` |
| **`no_squash`** | Preserves client root privileges per rule |
| **RWX / Read-only** | Read/write/execute vs. read-only access |
| **ReadWriteMany (RWX)** | Kubernetes access mode allowing multi-node volume mounting |
| **Advisory lock** | Lock effective only among cooperating processes honoring the protocol |
| **Shared/exclusive lock** | Shared read lock vs. exclusive write lock |
| **`flock`/`fcntl`** | Common Linux APIs for managing file locks |
| **NLM** | Network Lock Manager, standard auxiliary locking mechanism for NFSv3 |
| **`O_APPEND`** | Append open flag; not guaranteed atomic over NFS |
| **Close-to-open (CTO)** | Consistency model showing updates after writer closes and reader opens fresh |
| **Opportunistic lock (oplock)** | SMB mechanism allowing client caching with server coordination |
| **`ESTALE`** | Stale file handle; underlying path/file was moved or deleted |
| **Atomic rename** | Filename replacement within the same filesystem per supported semantics |
| **CSI / PV / PVC** | Kubernetes storage attachment interface and volume objects |
| **Cloud Backup** | Managed data backup service per retention policy |

## Official References

The Alibaba Cloud documents below were referenced for this lesson, many updated **between August and November 2026**. In live operations, always check current NAS type, Region, NFS/SMB version, kernel/driver, and quotas:

1. [File Storage NAS – Concepts, mount targets and permission groups](https://www.alibabacloud.com/help/en/nas/product-overview/terms).
2. [File Storage NAS – Features and shared access](https://www.alibabacloud.com/help/en/nas/product-overview/features).
3. [NAS – NFS protocol versions and consistency models](https://www.alibabacloud.com/help/en/nas/product-overview/nfs).
4. [NAS – Mount scenarios and decision](https://www.alibabacloud.com/help/en/nas/user-guide/usage-notes).
5. [NAS – Mount NFS on ECS by using the console](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-file-system-on-an-ecs-instance-by-using-the-nas-console).
6. [NAS – Manage permission groups](https://www.alibabacloud.com/help/en/nas/security-and-compliance/manage-a-permission-group).
7. [NAS – NFS ACL overview](https://www.alibabacloud.com/help/en/nas/security-and-compliance/overview).
8. [NAS – POSIX ACL on NFSv3](https://www.alibabacloud.com/help/en/nas/security-and-compliance/use-posix-acls-to-control-access).
9. [NAS – NFSv4 ACL and POSIX ACL features](https://www.alibabacloud.com/help/en/nas/security-and-compliance/features-1).
10. [NAS – SMB ACL overview and default permissions](https://www.alibabacloud.com/help/en/nas/security-and-compliance/overview-of-the-smb-acl-feature).
11. [NAS – Mount an SMB file system on Windows](https://www.alibabacloud.com/help/en/nas/user-guide/mount-smb-protocol-file-system-on-windows-system).
12. [NAS – Use SMB ACL with AD users](https://www.alibabacloud.com/help/en/nas/security-and-compliance/mount-and-use-an-smb-file-system-on-a-windows-client-as-an-ad-domain-user).
13. [NAS – File read/write and concurrency troubleshooting](https://www.alibabacloud.com/help/en/nas/user-guide/cross-mount-compatibility-faq).
14. [NAS – Mount and network issues](https://www.alibabacloud.com/help/en/nas/user-guide/other-issues).
15. [NAS – Limits of NAS file systems](https://www.alibabacloud.com/help/en/nas/product-overview/limits/).
16. [ACK – NAS volumes and permission FAQs](https://www.alibabacloud.com/help/en/nas/user-guide/faq-about-nas-volumes).
17. [ACK – Dynamically provisioned NAS volumes](https://www.alibabacloud.com/help/en/nas/user-guide/mount-a-dynamically-provisioned-nas-volume-by-using-nfs).
18. [Alibaba Cloud – NFS file lock consistency design](https://www.alibabacloud.com/blog/597359).

**Remember:** safe NAS sharing requires **proper network permissions at the mount target**, **consistent identities and ACLs per file**, **safe concurrent read/write patterns**, and the **right locking protocol**. Prefer **separate files per producer**, use **temp file + publish after close** when exchanging data, verify locks across **multiple NFSv4.0 clients**, and set up logging, backups, and recovery before going to production.
