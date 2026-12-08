# Distinguishing Block Storage, File Storage, and Object Storage

When deploying an application on Alibaba Cloud, the question "where should data be placed?" cannot be answered merely by how much capacity to buy. An **ECS** server needs a disk to boot the operating system and run a database; multiple ECS instances/Pods may need a **shared directory**; while product images, uploaded documents, videos, and backups often need to be accessed via **APIs and URLs** from multiple services. These requirements correspond to three fundamental models: **block storage**, **file storage**, and **object storage**.

On Alibaba Cloud, representative services include **Elastic Block Storage (EBS)** with cloud disks such as **Enterprise SSD (ESSD)**, **File Storage NAS** (and **Cloud Parallel File Storage — CPFS** for specialized workloads), and **Object Storage Service (OSS)**. These storage types are not three equivalent alternatives. They differ in **access interface**, **data unit**, **consistency and sharing**, **latency**, **deployment limits**, **data protection**, and **billing model**.

This lesson belongs to the **Block and File Storage** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, where learners build Alibaba Cloud applications from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, event integration, monitoring, and cost control. The running example uses an e-commerce backend: **PostgreSQL on ECS**, **two document-processing machines sharing files**, and **product images served via OSS/CDN**.

## 1. Learning Objectives

After this lesson, learners can:

1. Define block, file, and object storage from an **application perspective**: reading/writing a block device, POSIX/SMB file system calls, and REST/SDK operations on objects.
2. Distinguish Alibaba Cloud's **EBS/ESSD**, **NAS/CPFS**, and **OSS** products, and state their practical strengths and limitations.
3. Choose storage based on workload: operating system, database, file sharing, container PV, user uploads, static assets, and long-term archiving.
4. Explain why **EBS multi-attach does not automatically become a shared file system** and why OSS is not a conventional POSIX file system.
5. Compare **IOPS, throughput, latency, concurrency, durability, availability, RPO/RTO** without conflating the concepts.
6. Design RAM, VPC, mount targets, file permissions, bucket policies, encryption, backups, and lifecycle policies within the proper boundaries.
7. Build a total cost breakdown covering capacity, performance, snapshots/backups, requests, retrieval, traffic, and operational services.
8. Verify the storage type in use through a **non-destructive** lab, propose a migration plan, and perform post-deployment checks.

## 2. The Nature of the Three Storage Models

### 2.1. Block storage: byte blocks of a disk drive

Block storage appears to the operating system as a **storage device** consisting of addressable data blocks. The operating system or software using the disk decides the data structure on top of it: partitions, a filesystem such as `ext4`, `XFS`, `NTFS`, or a database's specialized block layout.

An EBS disk attached to an ECS instance can appear in Linux under a device name such as `/dev/vdb` or `/dev/nvme...`, depending on the instance/driver. If it is a new disk, the administrator must **initialize partitions/filesystems if needed**, mount it, and configure appropriate data protection mechanisms.

**Applications usually do not communicate directly with raw blocks**: they write files through a filesystem or database engine, and the filesystem/database engine maps those operations to block I/O.

### 2.2. File storage: shared directory and file namespace

File storage provides a **file system** with paths such as `/shared/reports/2026-11.csv`, directories, attributes, permissions, and open/read/write/rename operations. A client can mount the filesystem over **NFS** on Linux or **SMB** on Windows.

With **File Storage NAS**, multiple ECS instances or ACK Pods can share a directory from a managed service. The application team does not have to build and run an NFS server on ECS themselves to share data.

Because different clients can update files concurrently, attention must be paid to **file locking, permissions, metadata, cache coherence, and how the application handles concurrent writes**. A successful mount does not mean two processes writing to the same file will always produce the expected result.

### 2.3. Object storage: API by bucket and key

Object storage manages **objects** inside a **bucket**. An object consists of a **key**, data, and metadata; clients use **REST APIs, SDKs, or dedicated tools** for PUT/GET/DELETE/LIST operations.

For example, the bucket `shop-assets-lab` contains the object key `products/2026/item-101.webp`. The `/` character in the key only makes it **look like a directory path**; OSS does not have a native POSIX directory tree like NAS.

Objects are typically updated via object-level operations: uploading a new version or replacing the object. Do not assume you can randomly modify 4 KiB in the middle of an object like a block write, or use `rename()`/`flock()` with local filesystem semantics. OSS has advanced APIs such as **multipart upload, ranged GET, and appendable objects** under specific conditions, but they **do not turn OSS into POSIX file storage**.

### 2.4. Diagrammatic Overview

~~~mermaid
flowchart TB
  APP["ECS / ACK / Serverless Application"]
  APP -->|"mount block device"| EB["EBS / ESSD"]
  APP -->|"NFS or SMB"| NAS["NAS / CPFS"]
  APP -->|"HTTPS REST / SDK"| OSS["OSS bucket"]
  EB --> FS["OS filesystem or database engine"]
  NAS --> NF["Files + directories + permissions"]
  OSS --> OB["Object key + data + metadata"]
  FS --> A["Local files / database pages"]
  NF --> B["Multi-client shared files"]
  OB --> C["Assets / backups / data lake"]
~~~

## 3. Quick Comparison Table: EBS, NAS, and OSS

| Criterion | Block — EBS/ESSD | File — NAS/CPFS | Object — OSS |
|---|---|---|---|
| **Logical unit** | Block device / volume | Files and directories | Object in a bucket |
| **Application access** | Through OS/filesystem/database after attach | Mount NFS/SMB or corresponding protocol | REST API, SDK, CLI, HTTPS |
| **Namespace** | Created by OS, e.g., local filesystem | Shared directory tree | Bucket + object key, directories simulated via prefix |
| **Random read/write** | Good, suitable for database block I/O | Supports file updates/random I/O per protocol | Not a raw random-write filesystem; object/API operations |
| **Typical latency** | Usually low, microseconds/milliseconds depending on disk/ECS | Typically over network/protocol path, must be measured | API/HTTP and network; not optimized like raw block I/O |
| **Multi-machine sharing** | Attached to one ECS by default; multi-attach is conditional | Designed for multiple clients mounting concurrently | Multiple independent clients calling APIs |
| **Concurrent write synchronization** | Managed by filesystem/database/cluster software | NFS/SMB file locking and semantics; app must still coordinate | Object-level conditional writes/versioning; app handles conflicts |
| **Network scope** | Attached to ECS, usually same zone; exceptions for regional disks | Mount target in VPC, extendable via supported connectivity | Regional endpoint over internal/public network depending on configuration |
| **Typical scale** | Volumes GiB–TiB; quotas and performance by disk type | Shared filesystem, scales by NAS/CPFS type | Very large object scale, buckets, and API requests |
| **Permission management** | RAM to create/attach disk + OS/filesystem permissions | RAM to manage NAS + permission group + POSIX/SMB ACL | RAM/bucket policy/ACL + STS/signature |
| **Primary costs** | Disk capacity, IOPS/AutoPL, snapshots | Capacity/class, backups, and performance capabilities by product | Storage GB/class, requests, retrieval, traffic, replication |
| **Good examples** | OS disk, database on ECS, transaction logs | Shared workspace, user home, shared files for ACK | Images/videos, data lake, object backups, static content |

This is an **architectural table**, not a commitment to a fixed performance level. Within each category there are multiple tiers; **EBS cloud disks differ from ECS local disks**, **General-purpose NAS differs from CPFS**, and **OSS Standard differs from Archive/Cold Archive**.

**Quick selection tip:** if the application requires a **local device/filesystem and database-page-style I/O**, start with EBS; if the application needs a **shared directory with file semantics**, consider NAS/CPFS; if the data consists of **independent objects managed by APIs and versions**, consider OSS.

## 4. Block Storage on Alibaba Cloud: EBS and ESSD

### 4.1. System disk, data disk, and local disk

In ECS:

- **System disk** stores the OS and instance boot files.
- **Data disk** holds application data, databases, or volumes that should be separated from the OS.
- **Elastic Block Storage (EBS)** is the family of cloud disks that can be attached to ECS.
- **Local disks** belong to certain ECS instance families and are tied to the machine's lifecycle/hardware; they do not by default have the durability and detachability of cloud disks.

**Do not treat "hard drive" as synonymous with EBS.** If a workload stores critical data on a local disk, you must review its protection policy and recovery model, which differ from cloud disks. For production databases, consider the managed service **ApsaraDB RDS** instead of self-managing a database on ECS/EBS.

### 4.2. Cloud disk categories

**Enterprise SSD (ESSD)** is the high-performance cloud disk family. Several variants and criteria:

| Series/Capability | Key Points | When to Consider |
|---|---|---|
| **ESSD PL0–PL3** | Different performance levels with different max IOPS/throughput | Choose when I/O load, disk size, and ECS/zone support are known |
| **ESSD AutoPL** | Baseline, provisioned performance, and configurable burst | Need to tune IOPS independently of capacity or handle I/O spikes |
| **ESSD Entry / legacy SSD / Ultra Disk** | Different price/performance tiers and limits | Labs, low-I/O environments, or legacy workloads; verify ongoing support |
| **Regional/zone-redundant ESSD** | Certain products support distribution different from standard zonal disks | Need RPO/RTO and multi-zone architecture per feature specifications |
| **Elastic ephemeral/local disk** | Own semantics and lifecycle, optimized for certain load types | Temporary/cache data; data loss risk must be evaluated |

According to ESSD documentation, **higher PL offers higher maximum IOPS/throughput**, but actual IOPS is still constrained by capacity, disk specification, instance family, I/O size, and the OS/application layer. There is no guarantee that `PL3` is always faster for an application that only needs a few hundred IOPS.

**Important note on AutoPL:** the service may bill **capacity**, **provisioned IOPS**, and **burst performance** separately. To optimize cost, measure baseline IOPS, peak load, and burst duration rather than looking only at disk size.

### 4.3. Attach, filesystem, mount, and lifecycle

Typical flow for **a new data disk**:

~~~mermaid
flowchart LR
  C["Create EBS data disk in appropriate zone"] --> A["Attach to ECS"]
  A --> D["ECS sees block device"]
  D --> I["Only for a new disk: initialize partition/filesystem"]
  I --> M["Mount to /data"]
  M --> W["Application reads/writes files or database"]
  W --> S["Backup/snapshot, monitoring, and restore testing"]
~~~

**Data loss warning:** commands like `mkfs`, `parted`, `wipefs`, `dd`, or formatting in the Console can **irreversibly erase data**. Never run them merely because a device appears; always verify the disk ID, disk type, data state, and confirm it is truly an empty disk.

### 4.4. Zone limits and multi-attach

Most standard cloud disks can only be attached to an ECS instance in the **same zone**, except for regional/zone-redundant series that support otherwise. Do not assume moving an ECS instance to another zone and re-attaching the same disk will always succeed. Plan snapshots/backups, copies, or supported storage types according to the DR architecture.

**By default, one EBS data disk attaches to one ECS instance.** Alibaba Cloud offers a **multi-attach** feature for certain **ESSD, ESSD AutoPL, and Regional ESSD** disks, requiring instances with **NVMe** support, eligible data disk types/regions, and a limit on the number of ECS instances. According to 2026 documentation, the maximum number of instances for this feature can be **16**, depending on conditions.

**Multi-attach does not mean you can immediately use `ext4`/`XFS` from multiple ECS instances simultaneously.** Single-host filesystems do not automatically synchronize metadata/caches across OS instances. Mounting the same ext4 volume read-write on two ECS instances risks **severe corruption**. You need a **cluster-aware filesystem** such as GFS2/OCFS2 or a properly deployed specialized cluster/database system; if the requirement is simply a shared directory, **NAS is usually simpler**.

### 4.5. EBS snapshots and backups

A **cloud disk snapshot** captures the data state at a point in time, supporting recovery/copying/creating new disks per product capabilities. However:

- A snapshot taken while a database is actively writing may only be **crash-consistent**; **application-consistent** backups require database/filesystem coordination, flush/quiesce, or backup tools.
- Snapshots of a disk attached to ECS do not replace **application-level backups** or restore testing.
- **Snapshots do not automatically provide multi-region DR**; you must verify storage/copy location, backup policies, and restore permissions.
- Deleting an instance and deleting a disk can affect snapshots depending on policy, so check the **Release Disk with Instance** and **Delete Automatic Snapshots While Releasing Disk** flags.

For critical databases, you need **PITR, replication, restore-tested backups**, and RPO/RTO tracking; a single disk snapshot alone does not guarantee application-consistent recovery.

## 5. File Storage: Apsara File Storage NAS

### 5.1. NAS works with files and directories

**File Storage NAS** is a managed distributed filesystem accessed via **NFS and/or SMB** depending on the file system type. A Linux ECS instance can mount NAS at `/mnt/shared`; two ECS instances in different zones can access the same data if the network/mount target and NAS type support it.

~~~mermaid
flowchart LR
    A["ECS A / ACK Pod A"] -->|"NFS / SMB"| MT["NAS Mount Target in VPC"]
    B["ECS B / ACK Pod B"] -->|"NFS / SMB"| MT
    MT --> N["NAS File System"]
    N --> F["/projects/report.csv"]
~~~

Compared to self-hosting an **NFS server on ECS**, NAS reduces the operational work of managing storage servers, replicating data, and scaling capacity. However, the team still manages mount targets, permission groups, OS permissions, quotas, backups, latency, and access control.

### 5.2. Mount targets, permission groups, and file permissions

To use NAS with ECS, you typically need to:

1. Create a NAS file system in the appropriate region/type.
2. Create a **mount target** bound to the VPC/VSwitch as required by the service.
3. Configure a **permission group** for client CIDRs/IPs allowed to mount.
4. Ensure VPC connectivity/security groups/network ACLs and appropriate ports/protocols.
5. Mount on ECS/ACK via **NFS** or **SMB** and verify actual file permissions.

**A RAM policy allowing NAS creation does not automatically grant permission to read files from Linux.** Access control involves at least the **cloud management layer**, **network permissions at the mount target**, **filesystem permissions/ACLs**, and protocol-specific credentials.

With NFS, UID/GID and mount options affect read/write permissions. With SMB, identities/ACLs per the NAS model may be required. Just because a machine in a subnet is allowed to mount does not mean an application user inside that machine has permission to modify every file.

### 5.3. NFS/SMB is an access contract, not HTTP

A POSIX application can use:

~~~python
from pathlib import Path

# Illustrative example only: this path must be a validly mounted NAS.
shared = Path("/mnt/shared/reports/daily.csv")

# Assumes the file has already been created and granted read permissions.
content = shared.read_text(encoding="utf-8")
print("Character count:", len(content))
~~~

Application code may look like local file operations, but latency, throughput, and concurrency semantics are affected by the NFS/SMB network path. You must explicitly handle timeouts, stale mounts, retries, locking, and multiple writers.

**Do not assume concurrent rename/append operations from multiple clients are always atomic across all protocols, versions, and environments.** When strong business guarantees are needed, design locks/idempotency/transactions or use a dedicated data management system.

### 5.4. NAS categories and CPFS

Alibaba Cloud offers **General-purpose NAS** with multiple classes/tiers, **Extreme NAS**, and options depending on region/product version. **Cloud Parallel File Storage (CPFS)** is a high-performance parallel filesystem for HPC/AI training, media rendering, scientific data, and high client concurrency.

| Type | Suitable Scenarios | Do Not Infer |
|---|---|---|
| **General-purpose NAS** | Shared files for ECS/ACK, user homes, CMS, CI/CD, logs, or workspaces | Do not assume it replaces EBS for every transactional database |
| **Extreme NAS** | High-performance / low-latency file workloads per product tier | Do not assume the same mount/multi-zone scope as every NAS type |
| **CPFS** | HPC/AI with high throughput, IOPS, and many nodes/files | Do not assume it is cheap or deployed like General-purpose NAS |
| **OSS** | Objects/data lake and API-accessed assets | Does not have filesystem semantics when called only via REST |

Some CPFS modes have a **POSIX client** or **NFS protocol service**; ACK CSI/PV/PVC support and architecture/zone options depend on the edition. When choosing CPFS, always check the exact **edition/region/client protocol** to avoid confusion.

### 5.5. NAS and shared file costs

NAS can be billed by used capacity or other units/fee components depending on tier, backups, transfers, and subscription/resource plans. Do not calculate NAS cost as `number of ECS × filesystem capacity` as if each machine kept a separate copy: a NAS filesystem is a shared data source. Conversely, do not overlook cross-VPC/region connectivity, backup, or performance class charges.

If data changes infrequently and is shared primarily for downloads, **OSS** may be more economical in some scenarios; however, factor in the cost of refactoring code from POSIX to API calls and request volume.

## 6. Object Storage: Alibaba Cloud OSS

### 6.1. Buckets, objects, keys, and prefixes

A **bucket** contains **objects**. Each object consists of data, metadata, and a **key** unique within the bucket.

~~~text
Bucket: shop-assets-lab
  Object key: products/2026/item-101.webp
  Object key: products/2026/item-102.webp
  Object key: invoices/2026/11/INV-001.pdf
  Object key: backups/db/2026-11-29.dump.gz
~~~

Although keys contain `/` characters, they are **prefixes** rather than necessarily real filesystem directories. "Renaming a directory" containing millions of objects is not equivalent to an atomic `mv` command: it may require bulk copy/delete operations, affecting cost and application-level consistency.

OSS provides a **RESTful API** and SDKs. According to 2026 OSS documentation, object operations follow **atomic** and **strong consistency** guarantees as specified by the service; distinguish this from multi-object transactions or file locks. **Strong consistency does not automatically create multi-file transactions.**

### 6.2. Read/write path from the application

~~~mermaid
sequenceDiagram
    participant App as ECS/ACK Backend
    participant IAM as RAM/STS
    participant OSS as OSS bucket
    participant CDN as CDN (if used)
    participant User as Client
    App->>IAM: Obtain temporary credentials via instance role / RRSA
    IAM-->>App: STS credentials
    App->>OSS: PutObject(products/item-101.webp)
    OSS-->>App: Success + object metadata
    User->>CDN: GET /products/item-101.webp
    CDN->>OSS: Fetch on cache MISS when authorized
    OSS-->>CDN: Object bytes
    CDN-->>User: Cached response
~~~

**Recommendation:** backends should call OSS using a **RAM role + STS**, or issue time- and scope-limited **presigned URLs** to clients when direct upload/download is needed. Never embed an AccessKey Secret in APKs, JavaScript, frontend code, or container images.

### 6.3. Writing objects and updating data

An object can be uploaded or overwritten via API. Depending on application requirements:

- **Save a new image:** use a new key or versioned key.
- **Keep document history:** enable **versioning** based on requirements and cost policy.
- **Access a portion of a file:** use HTTP `Range`/OSS ranged GET where appropriate.
- **Upload large files:** use **multipart upload** and manage incomplete uploads via lifecycle rules.
- **Optimize camera/log append uploads:** consider **appendable object** mode subject to API/product restrictions; do not assume every object can be appended to.
- **Prevent race overwrites:** use conditional requests/ETag/version IDs and supported application mechanisms.

Do not treat OSS as a volume for SQLite/PostgreSQL directly over FUSE when reliable POSIX locks, fsync, and random writes are required. **ossfs/FUSE** or a gateway can help with path-style access in some scenarios, but it has limitations in API semantics, performance, and filesystem consistency; read the specific documentation.

### 6.4. OSS storage classes

Key storage class groups to distinguish:

| Class/Group | Access Frequency | Additional Considerations |
|---|---|---|
| **Standard** | Frequently accessed data, website assets, applications | Capacity, requests, egress |
| **Infrequent Access (IA)** | Infrequently accessed but still needs relatively fast retrieval | Retrieval fee, minimum storage duration, and minimum object size if applicable |
| **Archive** | Long-term storage, rarely accessed | Restore/retrieval time, fees, and retention duration |
| **Cold Archive** | Deeper cold archiving | Retrieval latency, retrieval fees/minimum duration |
| **Deep Cold Archive** | Long-term archival, least frequently accessed | Slow restore and retrieval costs/conditions |

**Transitioning data to a colder class does not only change the GB/month rate.** It can incur read/restore fees, minimum storage duration limits, and loss of immediate access. Choose based on **access pattern, RTO, and total cost**.

### 6.5. What is object storage a good choice for?

- Images/videos, user uploads, software build artifacts, static websites, and **CDN origins**.
- Data lakes: logs, Parquet/JSON/CSV, analytics datasets, and AI training via API pipelines.
- Backups/snapshot exports/archives via supported tools and retention policies.
- Storing multiple document versions, metadata, and asynchronous processing events.
- Documents that must be shared via API or signed URLs with partners.

However, when a workload requires **opening a file repeatedly to modify small blocks**, multiple processes sharing **POSIX locking**, or an OS mounting a root filesystem, OSS is not an equivalent substitute for EBS/NAS.

## 7. Shared Data and Consistency

This is the area most likely to cause data loss if the wrong storage type is chosen.

| Scenario | Standard EBS | NAS | OSS |
|---|---|---|---|
| One ECS updates a local file | Suitable | Suitable if mounted | Requires object API, not direct local file |
| Two ECS instances read the same file | Each ECS needs its own access method or conditional multi-attach | Mount the same NAS | Call GET on the same key |
| Two ECS instances write the same file around the same time | Multi-attach + cluster FS/app coordination; ext4/XFS RW on multiple nodes is unsafe | Protocol file locking + consistency; app handles contention | Write/replace object by key/version, conditional writes; no shared POSIX lock |
| A request modifies 4 KiB inside a 2 GB file | Block write via OS | Random file write may be suitable | Usually requires a different object API approach; not a raw block write |
| Renaming a directory | Local filesystem | Remote filesystem supported per protocol | Usually renaming keys / copying & deleting many objects |
| Data must be served via public URL/CDN | Needs an upper-layer web server | Needs a web server/gateway | OSS directly or OSS + CDN |

### 7.1. Application consistency is not storage consistency

For example, three workers concurrently updating `report.csv`:

- NAS may guarantee the filesystem receives writes according to NFS/SMB semantics, but the application must still ensure **records are not interleaved or data overwritten**.
- OSS may provide strong consistency when GETting an object after a successful PUT, but **PUTs from two workers to the same key** do not preserve a valid business history without versioning/conditional updates.
- Safe block writes on EBS on a single machine do not automatically make multiple SQL transactions atomic; the database engine needs WAL/transactions and crash recovery.

**Lesson:** storage provides certain primitives, while **business data correctness** is the responsibility of the application/database.

### 7.2. Durability, availability, and consistency differ

- **Durability:** probability that data is not lost over a given period. A high-durability service still needs backups against accidental deletion.
- **Availability:** ability to access data when needed. A high-durability service can still be unavailable if VPC/endpoint connectivity is lost.
- **Consistency:** read/write outcomes across multiple clients under the service's rules.
- **RPO:** how much data loss (measured in time) is acceptable after a disaster.
- **RTO:** maximum acceptable time to restore the application after an outage.

Simply buying high-durability storage **does not automatically meet RTO/RPO**. Architecture must account for backups, replication, permissions, restore runbooks, and network failover.

## 8. Performance: IOPS, Throughput, Latency, and Workload Shape

### 8.1. Three non-interchangeable metrics

- **IOPS:** number of I/O read/write operations per second.
- **Throughput:** MB/GiB transferred per second.
- **Latency:** time taken for a single I/O operation to complete, typically evaluated at p95/p99 rather than average alone.

In the simple case:

\[
\text{Throughput (MiB/s)}
\approx
\frac{\text{IOPS}\times\text{I/O size (KiB)}}{1024}
\]

For example, **20,000 IOPS with an 8 KiB block size** yields about **156.25 MiB/s** throughput. The same throughput can be achieved with fewer large requests or many small requests. For EBS, you must also check **instance IOPS/bandwidth limits**, queue depth, and disk product specifications.

### 8.2. Choosing by access pattern

| Workload | Access Pattern | Initial Choice |
|---|---|---|
| Self-managed PostgreSQL/MySQL on ECS | Small random I/O, fsync/WAL, latency-sensitive | EBS ESSD or managed RDS service |
| Build server checking out source and compiling | Very many small files, metadata operations | Local EBS for a single machine; NAS/CPFS when shared or HPC |
| Web CMS with two ECS instances reading media | File sharing, metadata, file edits | NAS if POSIX is needed; OSS if the app switches to API |
| App receiving image/video uploads | Creating new objects, heavy reads via CDN | OSS |
| Append-only file ledger | Sequential writes and durability | Database/EBS or suitable filesystem, not object storage by default |
| Batch AI across many GPU nodes | High throughput, thousands of jobs reading files | CPFS or pipeline staged from OSS depending on workload |
| Cold logs, long-term backups | Write once, read rarely | Cold OSS class matching RTO |
| Cache/temporary scratch | Can be regenerated from source | Local/ephemeral disk or EBS depending on RTO |

**Do not make rigid choices based on statements like "OSS has tens of milliseconds latency, EBS has microseconds"**: actual latency is governed by request size, network, SDK concurrency, storage class, and access pattern. Always run load tests from an environment equivalent to production.

### 8.3. Safe performance testing

- **EBS:** use CloudMonitor/CloudLens for EBS or benchmarking tools on a **dedicated test disk**, specifying I/O size, queue depth, and capturing p95/p99 results.
- **NAS:** measure NFS operation latency, throughput, metadata ops, open/read/write patterns, and client count.
- **OSS:** measure API GET/PUT throughput, request latency, retries, error/throttle rates, and regional transfer costs.
- **Never run `fio` in destructive write mode on production volumes**, and do not run heavy load benchmarks without approval.

## 9. Security and Network Access

### 9.1. EBS: controls at both cloud and OS layers

**RAM** permissions allow operators to create, attach, snapshot, or delete disks; file permissions inside ECS are managed by **Linux/Windows/filesystem/DB**. A user without permission to call `AttachDisk` can still read data if the application and OS grant access inside the instance.

Controls to enforce:

- RAM roles/users for disk management operations following the principle of least privilege.
- Encryption at rest as supported by the disk type and KMS key management.
- OS access controls, mount options, filesystem ACLs, and application locks.
- Snapshot access, backup copy, and recovery permissions.
- **Release with Instance** setting to prevent accidental deletion during ECS scale-in.

### 9.2. NAS: VPC network + permission group + file ACLs

A NAS mount target must reside in a network that clients can reach per documentation. Verify:

- Correct **VPC, vSwitch, and mount target**; some cross-VPC scenarios require CEN/peering and supported connectivity policies.
- **Permission group** allows only real source CIDRs, not the entire VPC unnecessarily.
- Security groups/network ACLs/firewalls allow the proper NFS/SMB ports.
- Proper UID/GID, Linux file permissions, or SMB ACLs/identities.
- Encryption at rest/in transit per product capabilities and compliance requirements.

**Do not treat a NAS mount target like a public OSS endpoint.** Typically, NAS is a filesystem for compute nodes inside connected, authorized networks.

### 9.3. OSS: IAM by bucket/object and API

A bucket may be accessed from backends, mobile apps, or partners via APIs. Controls:

1. **Private buckets by default** unless there is a reason to be public; allow public static assets only through approved mechanisms.
2. RAM roles + **STS temporary credentials** for ECS/ACK; never hardcode AccessKeys.
3. Restrict actions/resources such as `oss:GetObject`, `oss:PutObject` and exact prefixes.
4. Use **bucket policies/ACLs** and explicit deny per design; verify cross-account access.
5. Time-limited, narrowly scoped **presigned URLs** for clients when direct upload/download is required.
6. Server-side encryption, KMS, and HTTPS transport.
7. Versioning, lifecycle rules, and access logging/ActionTrail data events when auditing is needed.
8. When pairing with CDN, grant origin fetch access via supported private-bucket access mechanisms rather than making the bucket public just for CDN caching.

An OSS URL can be constructed from the bucket name, regional endpoint, and key, but **knowing the URL does not grant permission to read a private object**.

## 10. Backup, Replication, and Recovery

| Goal | EBS | NAS/CPFS | OSS |
|---|---|---|---|
| Accidental deletion protection | Snapshots/backups and administrative permissions | Backups/snapshots/recycle bin if product supports | Versioning/retention, bucket policy |
| Application recovery | Create/restore disk, mount, recover DB and services | Mount/restore filesystem and verify permissions | GET/version restore or recreate objects from backup |
| Cross-region DR | Snapshot copy/backup and supported topology | Cross-region backup/replication per specific feature | Configured cross-region replication or backup/copy |
| App-consistent backup | Database/FS quiesce, appropriate tools | Data checkpoint/lock/snapshot per workload | Logical snapshot of an object set requires a version manifest; no native multi-object transaction |
| Periodic testing | Test boot/mount/read/DB restore | Test mount and file/permission restore | Test GET object/version and verify hashes |

**Do not confuse replication with backup.** If an application accidentally deletes data and the delete command is replicated, the replica can be lost at the same time. Backups require independent retention and restore capability as needed.

### RPO/RTO example

For orders:

- **RPO = 5 minutes**: maximum acceptable loss of 5 minutes of transactions in a disaster.
- **RTO = 30 minutes**: system must resume serving within 30 minutes.

An accidentally deleted product image may tolerate restoring from an older version within a few hours; a transactional database cannot rely solely on a snapshot every 24 hours if the RPO is 5 minutes. Choose protection tools suited to the **data and business requirements**, not just the storage tier.

## 11. Kubernetes/ACK: PersistentVolumes Differ from Object APIs

On **Container Service for Kubernetes (ACK)**, Pods can use **PersistentVolumes (PV)** and **PersistentVolumeClaims (PVC)** managed by CSI provisioners. However, access modes carry specific meanings:

| Need on ACK | Potentially Suitable Choice | Notes |
|---|---|---|
| A StatefulSet database Pod with a data dir | EBS/cloud disk CSI | Usually ReadWriteOnce/zone binding semantics; requires DB backups |
| Multiple Pods needing the same RW directory | NAS NFS CSI / suitable file storage | RWX access mode if driver/edition supports; verify concurrency/locks |
| Multi-node HPC training | CPFS PV per supported edition | Check CSI/region/architecture and static/dynamic provisioning |
| Pod processing uploaded images | Call OSS API via SDK/RRSA RAM role | No need to turn OSS into a filesystem when only reading/writing objects |
| Pod temporary cache | `emptyDir` or suitable ephemeral storage | Data is lost when the Pod is replaced depending on type |

**RWO does not mean a volume can only be mounted by a single Pod in every circumstance**; Kubernetes semantics also depend on node and CSI behavior. **RWX does not prove an application has proper concurrency control.** Read the StorageClass, provisioner, and mount/access semantics of your deployed ACK version.

### Example PVC for block storage (academic template)

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: db-data
  namespace: orders
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: alicloud-disk-essd
  resources:
    requests:
      storage: 100Gi
~~~

The name `alicloud-disk-essd` is an **illustrative placeholder**; the real StorageClass must be checked using `kubectl get storageclass` on the configured cluster. Do not apply manifests verbatim without knowing the provisioner, zone, encryption, and reclaim policy.

When a Pod moves to a node in another zone, a block PV can cause scheduling constraints. NAS/OSS have different reachability characteristics, though permissions and network paths must still be valid.

## 12. Choosing Storage for an E-Commerce Application

An illustrative e-commerce system includes:

- Spring Boot API running on ECS or ACK.
- PostgreSQL storing orders and transactions.
- Users uploading product images.
- Operations team sharing a report repository processed by multiple machines.
- Event data and logs for long-term analytics.

### Selection map

~~~mermaid
flowchart TB
    Q{"What interface does the application need?"}
    Q -->|"Raw block / database filesystem"| E["EBS ESSD or managed RDS"]
    Q -->|"File + directory + shared POSIX/SMB"| N["NAS, or CPFS for HPC"]
    Q -->|"Object key / SDK / REST"| O["OSS"]
    E --> EB["Transactions/WAL, latency"]
    N --> NB["Multi-client file access, locking"]
    O --> OB["Images, data lake, archive, CDN"]
    EB --> SEC["Evaluate encryption, backup, SLA, and cost"]
    NB --> SEC
    OB --> SEC
~~~

| System Component | Recommended Storage | Explanation |
|---|---|---|
| ECS API system disk | EBS cloud disk | ECS needs a boot volume |
| Self-managed PostgreSQL database | Appropriate ESSD or **preferentially consider RDS** | Random I/O, transaction consistency |
| User-uploaded product images | OSS Standard + CDN if needed | Object API, many clients, large scale |
| Report workspace shared by 5 ECS instances | NAS | Shared filesystem, NFS/SMB suitable |
| 100-node AI training files, billions of files | CPFS after benchmarking | Parallel FS, high throughput and metadata-intensive |
| ZIP/tar build artifacts and CSV exports | OSS | Write once, download many times |
| Short-term logs on nodes | EBS or local disk per policy | Should ship logs to SLS or OSS to avoid loss on scale-in |
| Long-term data backups | Appropriate cold OSS class | Retention and RTO/retrieval cost considered |

### 12.1. Avoiding bad architectures

**Mistake 1:** uploading images to `/var/www/uploads` on one ECS instance, then Auto Scaling launches three more ECS instances. Requests routed to other machines will not find the images. Solution: store images in **OSS**, or use **NAS** if a legacy app strictly requires POSIX shared files; place CDN in front of OSS for static content.

**Mistake 2:** two database ECS instances mounting one ext4 data disk read-write via multi-attach. This can corrupt the filesystem. Solution: use a properly designed **cluster-aware FS/DB** or standard managed database/replication.

**Mistake 3:** placing a file-based SQLite database directly on OSS FUSE and expecting locking/fsync like ext4. Semantics are not guaranteed; choose EBS or a managed DB.

**Mistake 4:** moving 30-day archives to Deep Cold immediately while the team must retrieve data hourly. This lowers storage cost but increases retrieval cost and slows RTO.

## 13. Total Cost Calculation

### 13.1. Different billing units

| Service | Billable Items to Estimate |
|---|---|
| **EBS** | Capacity, disk category, ESSD AutoPL provisioned/burst, snapshots/backups, cross-region copy, related configs |
| **NAS** | Capacity and tier, backups/snapshots, throughput/performance components, and network if applicable |
| **CPFS** | Capacity/performance by edition, dataflow, and auxiliary services depending on setup |
| **OSS** | Storage GB-month by class, GET/PUT/LIST/API requests, retrieval/restore, outbound traffic, replication, data processing, and archive retention |
| **Application layer** | ECS/ACK/RDS, NAT/EIP, CDN, logging/SLS, KMS, operations, and migration |

**Do not compare GiB/month rates while ignoring access fees.** A cold object class may have a low storage unit price, yet retrieving large amounts of data frequently will be expensive or miss SLOs; a higher-tier ESSD may cost more than a lower disk type yet save total cost if it eliminates workload timeouts.

### 13.2. Illustrative comparison formula

\[
C_{\text{month}} \approx C_{\text{capacity}}
+ C_{\text{performance}}
+ C_{\text{operations}}
+ C_{\text{network}}
+ C_{\text{backup/replication}}
+ C_{\text{security/monitoring}}
\]

Suppose a hypothetical system uses:

- 500 GiB ESSD for database.
- 300 GiB NAS for shared workspace.
- 2 TiB OSS Standard for product images and exports.
- 40 million GETs per month and 3 TiB served to the Internet/CDN.

You must look up **pricing by region, billing type, and data transfer direction** before calculating monetary totals. There is no single fixed Alibaba Cloud unit price for all accounts. If placing CDN in front of OSS, include **CDN outbound, OSS origin fetch, and request fees** per configuration; do not assume CDN makes OSS fees zero.

### 13.3. TCO includes application refactoring

A legacy application using POSIX paths like `open("/shared/image.jpg")` may move to NAS faster, but incurs different storage/network fees than OSS. Moving to OSS may require modifying upload/download APIs, signed URLs, object metadata, retries, event processing, and permissions. **Migration and testing costs** must be included in the 12–36 month TCO decision.

### 13.4. Cost guardrails

- Tag storage by **application, owner, environment, cost center**.
- Alert on NAS capacity, cloud disk capacity, and unusual OSS object/request counts.
- Clean up **unattached disks**, unnecessary snapshots, incomplete multipart uploads, and data in the wrong class.
- Establish reviewed retention/lifecycle policies to avoid accidental deletion or transitioning classes earlier than business RTO allows.
- Check for resources still incurring charges after ECS release or Kubernetes PVC deletion: depends on **reclaim policy** and disk configuration.
- Reconcile Billing/Usage and the resource list; do not rely on a "stopped instance" to assume disk charges have stopped.

## 14. Safe Storage Inspection Lab

**Objective:** distinguish devices, filesystem mounts, and object endpoints in a running system **without modifying or formatting data**. Use only organization-provided lab accounts/resources; if unavailable, the analysis can be completed entirely on the simulated command outputs.

### Part A — Inspecting EBS from ECS (read-only)

On an authorized Linux ECS instance:

~~~bash
# List block devices and filesystem types.
lsblk -f

# Check mounted filesystem capacity.
df -hT

# Inspect a specific mount point.
findmnt -T /data

# View block device types and related mount locations.
lsblk -o NAME,SIZE,FSTYPE,TYPE,MOUNTPOINTS
~~~

**Do not run `mkfs`, `parted`, `wipefs`, `dd`, or partition-modifying commands.** Then open the ECS Console and cross-check **Disk ID**, zone, disk category, **Release with Instance**, snapshot policy, encryption, and metrics. Note why the OS only sees a device and does not know all cloud disk SLA/billing metadata.

### Part B — Inspecting NAS (read-only)

On an ECS instance with NAS mounted with proper network and permissions:

~~~bash
# List NFS/SMB mounts on Linux.
findmnt -t nfs,nfs4,cifs

# Inspect the mounted directory, permissions, and filesystem type.
findmnt -T /mnt/shared
ls -ld /mnt/shared

# Check read access without modifying contents:
test -r /mnt/shared && echo "Mount path readable"
~~~

In the NAS Console, cross-check **file system ID, type, mount target, VPC, and permission group**. If the local `/mnt/shared` directory already contained files before mounting, local contents may be **temporarily hidden** while NAS is mounted; do not mistake this for deleted data.

**Do not perform mount/unmount on production** without authorization, as doing so can break paths currently used by applications.

### Part C — Observing OSS objects (no write permission needed)

In the OSS Console, inspect a **test/private** bucket:

1. Record the bucket region, storage class, encryption, versioning, and lifecycle rules.
2. Locate an object key such as `products/2026/item-101.webp`.
3. Read metadata (size, content type, ETag, storage class, last modified) via Console or a read-only SDK role.
4. Inspect RAM/bucket policies and the application's access sources.
5. Explain why an object key **is not a `/dev` path, filesystem, or file descriptor**.
6. Do not make the bucket public to test GET; if temporary client access is required, use a **presigned URL** scoped and time-limited per lab policy.

### Part D — Connecting the scenario data

Simulated output as follows:

~~~text
ECS:
  /dev/nvme1n1  200G  ext4  mounted at /data
  Disk type in Console: ESSD
  Release with instance: No

NAS:
  <mount-target>:/  mounted at /mnt/shared
  NFS version: 4.x
  Clients: ECS A and ECS B

OSS:
  Bucket: shop-assets-lab (Private)
  Object key: images/logo.v2.webp
  Storage class: Standard
~~~

Answer:

1. Does `/dev/nvme1n1` belong to block or file storage? Why does it still have `ext4`?
2. Under what conditions can ECS A and ECS B mounting NAS read shared files?
3. Why cannot the object `images/logo.v2.webp` be used as a random-access database disk?
4. If the ECS instance is released and the disk has **Release with instance: No**, can the disk still exist and incur charges?
5. If the business needs to store 1 TB of public images heavily downloaded over the Internet, should it use NAS or OSS? What additional service helps reduce latency/origin egress?
6. When are versioning, snapshots, or independent backups needed?
7. If legacy software requires POSIX file locking across multiple ECS instances, which option is easier to integrate?

### Part E — End-of-lab decision matrix

| Workload | Required Interface | Sharing Requirement | Chosen Storage | Data Protection | Cost Groups to Watch |
|---|---|---|---|---|---|
| Self-managed database | Block/filesystem | Single writer node | EBS ESSD | DB backups + snapshots/replication | Capacity, IOPS, snapshots |
| Multi-ECS reports | POSIX/NFS | Multiple readers/writers | NAS | Backups, ACLs, locks | Storage, backup/performance |
| Web images | Object/HTTP | Many reading clients | OSS + CDN | Versioning/policy | Storage, requests, traffic/CDN |
| Multi-node AI training | Parallel files | Many nodes | CPFS or staged OSS | Checkpoints/backups | Throughput, capacity, dataflow |

**Pass criteria:** accurately identify the storage type from its access path and operations; state at least two major risks for each choice; explain why **pricing and quotas cannot be compared by GB/month unit price alone**; and execute no commands that risk deleting real data.

## 15. Troubleshooting by Storage Type

| Symptom | Suspected Cause | Next Checks |
|---|---|---|
| ECS has a new disk but `/data` does not appear | Not initialized/mounted, wrong device, or `fstab` | `lsblk -f`, `findmnt`, Console disk ID; **do not format if data exists** |
| Disk cannot attach to ECS | Different zone, wrong instance/driver type, quota/attach limit | Region/zone, ESSD type, multi-attach flag, API error |
| Database slow despite low CPU | IOPS, disk latency, queue depth, DB locks, network, or instance limits | EBS metrics, database APM, controlled I/O tests |
| Two ECS instances using multi-attach ext4 have data corruption | Single-node filesystem on shared block | Stop writes, assess recovery; deploy proper cluster FS |
| NAS mount timeout | VPC unreachable, wrong mount target/CIDR permission group, NFS/SMB ports | Network/route/ACL, mount target DNS, permissions |
| NAS file write gets permission denied | UID/GID, NFS root squash, file ACL, SMB credentials | Check identity, mount options, permission group, and OS ACLs |
| Shared file reads return stale data | App cache, NFS metadata cache, concurrency/flush | Check locks, file close/sync, and application behavior |
| OSS returns 403 | RAM/bucket policy, expired token, wrong signed URL, or endpoint | Request ID, STS role, policy, signature/region |
| OSS returns 404 after upload | Wrong bucket/key/prefix, version/delete marker, or failed request | Confirm PUT success, ObjectKey/version, correct endpoint |
| OSS Archive cannot be read immediately | Object not restored or restore incomplete | Check storage class/restore status, RTO |
| Charges keep increasing after deleting ECS | EBS data disk/snapshot still exists; NAS/OSS still holds data | Billing by resource ID, retention, and reclaim policy |
| Data lost when Pod restarts | Using `emptyDir`/local ephemeral instead of PV or OSS | Check PV/PVC, mount, startup, backups |

**Layer-by-layer analysis:** identify the *API/protocol*, resource ID, network path, permissions, durability/restore, and billing. An OSS 403 error cannot be fixed by increasing EBS IOPS; an NFS permission denied error will not be resolved by granting RAM admin on ECS.

## 16. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| "EBS and NAS both store files, so they work the same way." | EBS provides a block device; NAS provides a shared filesystem over a protocol. |
| "An EBS data disk can be mounted RW by multiple ECS instances by default." | Not by default; multi-attach is only available under specific conditions and requires a cluster-aware FS. |
| "OSS keys contain `/`, so it is a real filesystem." | Prefixes are a logical object namespace, not an inode/POSIX tree. |
| "Putting an object in OSS lets you read/write bytes mid-file like a disk." | Object APIs have distinct semantics and do not replace raw block file editing. |
| "EBS snapshots are sufficient for database backups." | You need app-consistent backups, restore tests, RPO/RTO alignment, and DR planning. |
| "OSS Standard and Deep Cold only differ in GiB price." | Retrieval latency, minimum duration, and access costs differ. |
| "Once NAS is created, every ECS instance can read it." | Requires a mount target, network connectivity, and file/ACL permissions. |
| "RAM admin in the Console means an NFS user has write permissions." | Cloud API permissions do not automatically grant POSIX/SMB permissions. |
| "CDN HITs mean zero OSS costs." | Origin requests, storage, replication, and other charges may still apply. |
| "Enabling Multi-AZ for ECS means all EBS disks have multi-zone DR." | Zonal disks, regional disks, and backups differ; check product specifications. |
| "High storage durability removes the need for versioning/backups." | Accidental deletion, application bugs, ransomware, and DR still require recovery plans. |
| "High IOPS guarantees maximum throughput for every I/O size." | Throughput limits also depend on block size, instance limits, and workload. |

## 17. Self-Assessment Questions

1. A PostgreSQL application writes WAL with many 4–16 KiB random operations. Why is EBS/managed RDS more suitable than OSS?
2. If two ECS instances share a requirement to read/write files and lock files, do you choose EBS multi-attach or NAS? What conditions would change that choice?
3. In what semantics does OSS object key `reports/2026/a.csv` differ from `/mnt/shared/reports/2026/a.csv`?
4. When an ACK Pod requires a shared RWX volume, what requirements must the StorageClass/access mode and CSI driver satisfy?
5. Why can an EBS disk not be moved to an ECS instance in another zone by default?
6. The VPC security group allows NFS, yet mounting NAS still fails with permission denied: what other layers must be checked?
7. Why must OSS GET/PUT volume and egress be included in TCO even when storage pricing is low?
8. A Deep Cold object is requested to be restored within 1 second. How would you change the design?
9. What is the difference between snapshots, replication, and independent backups when a user accidentally deletes data?
10. Why does OSS strong consistency not mean atomic multi-object transactions?
11. If two Auto Scaling backends store uploads on their system disks, what failure occurs when a request hits another instance or an ECS instance is released?
12. A disk reaches 20,000 IOPS with 8 KiB I/O. Roughly how many MiB/s is the theoretical throughput?
13. What procedure should be performed to verify that a snapshot/database backup can be restored before production cutover?
14. Why must you not run `mkfs` just because a disk appears as `/dev/nvme1n1` after attaching?

## 18. Official Documentation and Next Steps

The Alibaba Cloud documentation below is used to verify architecture and feature limits; during deployment, always check the **region, instance family, tier, edition, quota, policy, pricing, and current documentation**:

1. [NAS — How to choose between NAS, OSS, and EBS](https://www.alibabacloud.com/help/en/nas/product-overview/comparison-of-nas-oss-and-ebs): comparison of semantics and workloads, updated 09/2026.
2. [ECS — Get started with cloud disks](https://www.alibabacloud.com/help/en/ecs/user-guide/quickly-create-and-use-disks/): system disk, data disk, attach/initialize.
3. [ECS — Attach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-a-data-disk): zone conditions, disk status, lifecycle, and multi-attach limits.
4. [ECS — Use multi-attach](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-multi-attach): ESSD/AutoPL/Regional ESSD, up to 16 NVMe instances under conditions, cluster filesystems.
5. [ECS — ESSD](https://www.alibabacloud.com/help/en/ecs/user-guide/essds): PL0–PL3, IOPS/throughput, and use cases.
6. [ECS — ESSD AutoPL](https://www.alibabacloud.com/help/en/ecs/user-guide/essd-autopl-disks): baseline/provisioned/burst performance and billing.
7. [NAS — What is File Storage NAS](https://www.alibabacloud.com/help/en/nas/product-overview/what-is-nas): NAS NFS/SMB, file sharing, and tiers.
8. [NAS — Mount scenarios and decisions](https://www.alibabacloud.com/help/en/nas/user-guide/usage-notes): VPC, mount targets, permission groups, and ECS/ACK scenarios.
9. [NAS — Features](https://www.alibabacloud.com/help/en/nas/product-overview/features): sharing, access permissions, encryption, backups, and lifecycle.
10. [CPFS — Product overview](https://www.alibabacloud.com/help/en/cpfs/cpfs-product-introduction): parallel filesystem for HPC/AI and editions.
11. [OSS — What is OSS](https://www.alibabacloud.com/help/en/oss/user-guide/what-is-oss): bucket/object/key, REST, strong consistency, classes, and durability.
12. [OSS — Objects](https://www.alibabacloud.com/help/en/oss/user-guide/object-overview): metadata, key, version ID, and object operations.
13. [ECS — Block storage performance](https://www.alibabacloud.com/help/en/ecs/user-guide/block-storage-performance): IOPS, throughput, instance limits, and metrics.
14. [NAS — Getting started](https://www.alibabacloud.com/help/en/nas/getting-started/getting-started-overview): mount, billing, and NAS operations.

**Conclusion:** choose storage by the **semantics the application requires**, not merely by file type or price per GiB. **EBS** is suited for block I/O, local filesystems, and databases; **NAS/CPFS** for shared file access; and **OSS** for API-accessed object data at large scale. After selecting the right type, you still must design **permissions, networking, encryption, backup/restore, performance monitoring, and total lifecycle cost** before bringing the system into production.
