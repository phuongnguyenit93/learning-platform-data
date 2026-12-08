# Choosing CPFS for Workloads Needing a Parallel Filesystem

An ordinary web application can store files on **NAS** or **Object Storage Service (OSS)** without worrying much about distributed I/O architecture. However, in **AI training, genomics, scientific simulation, video rendering, Electronic Design Automation (EDA)**, or large-scale image-processing pipelines, dozens to thousands of compute machines may read and write **the same file namespace** within short bursts. When workers simultaneously open dataset files, read different blocks, write checkpoints, and update metadata, **the system bottleneck can be storage rather than CPU/GPU**.

Alibaba Cloud's **Cloud Parallel File Storage (CPFS)** is built for workloads requiring **high throughput, high IOPS, heavy metadata operations, and concurrent filesystem access from many clients**. This lesson does not advocate CPFS for every application; instead, it teaches how to decide **when CPFS truly fits**, select editions, protocols, capacity, scaling, OSS connectivity, data protection models, and budgets.

This lesson belongs to the **Block and File Storage** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Learners explore how to build and operate Alibaba Cloud applications from accounts/RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration, emphasizing security, scalability, monitoring, and cost control. The running scenario features a cluster of **16 ECS instances processing an image dataset** with parallel jobs: inputs reside in OSS, hot working data is read/written on CPFS, and outputs return to OSS.

> **Example boundaries:** all filenames, IP addresses, regions, capacities, and benchmark numbers in this lesson are **hypothetical**. CPFS support changes by edition, region, version, instance type, and date. Production configurations must verify current documentation, quotas, pricing, and application needs; never create/modify/delete real filesystems based solely on academic examples.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe **parallel filesystem** needs, distinguishing file-level concurrency from block devices or object APIs.
2. Compare **CPFS General-purpose Edition**, **CPFS for Lingjun**, **General-purpose/Extreme NAS**, **EBS/ESSD**, and **OSS** by access pattern.
3. Choose **CPFS-POSIX client**, **CPFS-NFS client/protocol service**, or ACK CSI/PV based on I/O requirements and compatibility.
4. Estimate **throughput from capacity/specs**, and identify effects of file size, metadata IOPS, concurrency, and network bandwidth.
5. Design **VPC/vSwitch**, mount targets, filesets, export directories, security groups, permissions, and availability.
6. Use **CPFS DataFlow** to connect **OSS buckets** into compute environments and export results while understanding sync limits.
7. Distinguish **LRS/ZRS, replication, and backups**, and set appropriate RPO/RTO targets.
8. Budget **configured capacity**, DataFlow bandwidth, protocol services, POSIX management ECS nodes, OSS, backups, and networking.
9. Build a deployment checklist, monitor operations, and practice **read-only** verification to avoid data loss.

## 2. When Does a Workload Need a Parallel Filesystem?

### 2.1. One filesystem, many clients, many I/O streams

A parallel filesystem exposes a **shared namespace** while distributing data and metadata handling across storage infrastructure. Many compute nodes perform I/O concurrently instead of funneling through a single self-managed NFS server on ECS.

For example, during an AI training run:

- 16 workers concurrently access hundreds of thousands of image files or data shards.
- Each worker reads files in its own order, generating hundreds of concurrent I/Os.
- Jobs periodically write large checkpoints and export models.
- Pipelines share directory structures and metadata with Linux tools calling `open`, `read`, `write`, `stat`, and sometimes MPI-IO.

~~~mermaid
flowchart LR
  subgraph C["Compute layer"]
    E1["ECS Worker 1"]
    E2["ECS Worker 2"]
    E3["ECS Worker ..."]
    E4["ECS Worker 16"]
  end
  E1 -->|"POSIX / NFS"| P["CPFS client / protocol layer"]
  E2 -->|"POSIX / NFS"| P
  E3 -->|"POSIX / NFS"| P
  E4 -->|"POSIX / NFS"| P
  P --> FS["CPFS: single namespace / multiple data nodes"]
  FS --> OUT["Datasets, workspace, checkpoints"]
  FS <-. "DataFlow import / export" .-> OSS["OSS: source and long-term storage"]
~~~

Such systems can require **aggregate throughput** far exceeding a single disk or self-managed NFS server while each client retains a familiar file interface.

### 2.2. Multi-machine file access alone is not enough to pick CPFS

If only two ECS instances share a few document folders, **NAS** is usually simpler and more economical. If jobs simply download an object from OSS, process it, and write a new object without needing shared folders or locks, calling the **OSS SDK directly** with EBS/local scratch suffices.

Choose CPFS when **measured evidence** shows one or more of:

- Massive concurrent read/write aggregate volume across many nodes.
- Workloads sensitive to metadata operations: `open`, `stat`, `readdir`, `create`, `unlink`.
- Applications or libraries requiring **POSIX/MPI-IO** interfaces over one shared namespace.
- High concurrent file access, large files processed in parallel, or huge file counts.
- Need to pair **high-performance file I/O during compute** with **OSS object storage** for datasets and results.

**Never choose CPFS simply because it sounds "the fastest."** Single-threaded app I/O, small network links, or CPU-bound workloads will not see value proportional to the cost.

## 3. Distinguishing CPFS From EBS, NAS, and OSS

| Criterion | EBS/ESSD | General-Purpose / Extreme NAS | CPFS | OSS |
|---|---|---|---|---|
| **Interface** | Block device for ECS; OS creates filesystem | NFS/SMB depending on product | POSIX client or NFSv3 protocol service by edition | REST/SDK over HTTP(S) |
| **Multi-machine sharing** | Single ECS by default; conditional multi-attach needing cluster FS | Many clients share files | Many clients access shared namespace with parallel I/O | Many clients GET/PUT objects |
| **Strengths** | Low-latency random I/O, OS/database disks | Enterprise file sharing, simple operations | High throughput/IOPS/metadata concurrency at HPC/AI scale | Massive object storage, APIs, classes/lifecycles |
| **App tooling** | Local filesystems or database engines | POSIX/SMB/NFS | POSIX, MPI-IO, or NFS per client | OSS SDK, CLI, presigned URLs |
| **Primary billing** | GiB, IOPS/performance tier, snapshots | Class/capacity/backups | Configured capacity, DataFlow/protocol bandwidth, management nodes if used | GB-month, requests, retrieval, egress |
| **Good examples** | PostgreSQL data disk | CMS/CI apps and home directories | AI training, EDA, rendering, HPC | Source datasets, backups, static assets/CDN |
| **Notes** | Not an RWX filesystem by default | May lack metadata/throughput for thousands of workers | Requires capacity, client, and network planning | Does not natively support POSIX file locking/random writes |

All products span multiple configuration tiers. **Do not benchmark the smallest NAS against a large CPFS and conclude CPFS always wins on latency across all operations.** Hold workload, concurrency, data, region, and test methodology constant during comparisons.

### Initial decision tree

~~~mermaid
flowchart TD
  S{"Does the app strictly require file paths?"}
  S -->|"No; PUT/GET objects only"| O["OSS + SDK / DataLake"]
  S -->|"Yes"| Q{"Share filesystem across many compute nodes?"}
  Q -->|"No"| E["EBS/ESSD or local scratch"]
  Q -->|"Yes"| H{"Severe throughput / metadata bottleneck?"}
  H -->|"No evidence yet"| N["Start by evaluating NAS"]
  H -->|"Yes, benchmarked"| P["Evaluate CPFS by edition/client"]
  P --> A{"Need MPI-IO or very high metadata IOPS?"}
  A -->|"Yes"| PX["CPFS-POSIX client if supported"]
  A -->|"No / ACK / large files"| NF["CPFS-NFS protocol service"]
~~~

This model is an **evaluation guide**, not a rigid rule. A workflow can combine **OSS + CPFS + EBS**: OSS holds long-term data, CPFS serves as the shared compute workspace, and EBS/local disks act as per-node scratch caches.

## 4. Two Product Branches: CPFS General-Purpose vs. CPFS for Lingjun

Alibaba Cloud offers two distinct CPFS branches, and **limits from one branch must never be applied to the other**.

### 4.1. CPFS General-purpose Edition

Designed for **ECS, selected container workloads, and HPC** needing high throughput/IOPS. Documentation describes:

- Unified namespace with parallel data and metadata.
- Access via **CPFS-POSIX client** and **CPFS-NFS (NFSv3) protocol service**.
- Performance scaling with **configured capacity** and **100 or 200 MB/s/TiB baseline** tiers.
- **Filesets**, **DataFlow with OSS**, monitoring, backups, and security features depending on version/tier.
- Maximum limits and **LRS/ZRS** support depend on edition/region/allowlist.

This branch is used for most of the exercises below unless otherwise stated.

### 4.2. CPFS for Lingjun

CPFS for Lingjun targets specialized AI/HPC infrastructure with parallel architecture and high-speed networking such as **RDMA over Converged Ethernet (RoCE)** per product design. It serves large-model training, autonomous driving, AIGC, and accelerator clusters.

Product docs publish very high throughput/IOPS capabilities **under specific scales and conditions**, yet never treat peak headline numbers as default speed for a small instance. **Compatible compute resources, ACK/PAI/ECS volume mounting, and CSI modes differ across sub-products.** Check exact "CPFS for Lingjun" and "ACK Lingjun storage volume" documentation for your cluster rather than assuming every ECS or ACK cluster can mount it.

### 4.3. Comparing the two branches

| Comparison Point | General-Purpose Edition | CPFS for Lingjun |
|---|---|---|
| Common workloads | HPC on ECS, shared data, rendering, selected ACK | Large-scale AI training/accelerators and ultra-high-perf compute |
| Protocols | CPFS-POSIX and NFSv3 protocol service | Protocols/clients supported by Lingjun edition |
| Planning focus | Capacity/baseline, POSIX/NFS, filesets/DataFlow | Compute compatibility, network fabric, POSIX/CSI, throughput |
| Bottlenecks to measure | Per-client network, small-file metadata, aggregate I/O | GPU data-loading, interconnect, distributed storage performance |
| Cost drivers | Capacity, optional features, POSIX management ECS | Dedicated pricing, specialized compute, data movement |
| Constraints | Region/version, NFS/POSIX prerequisites | Invitational preview/allowlist or account/region availability |

**Always confirm the exact edition in the Console and docs before deploying.** A generic "CPFS" spec sheet without edition/version is insufficient for SLA commitments or budgeting.

## 5. Choosing an Access Protocol: CPFS-POSIX vs. CPFS-NFS?

This decision strongly impacts performance, complexity, and operational cost.

### 5.1. CPFS-POSIX client

The **CPFS-POSIX client** installs on eligible Linux hosts, offering a standard POSIX file interface and supporting features like **MPI-IO** per product capabilities. Clients connect directly to multiple data nodes concurrently and usually shine when ultra-high metadata IOPS or many small files dominate.

Per 2026 guides, creating a **POSIX mount target** automatically creates **three pay-as-you-go ECS instances** acting as **client management/quorum nodes** inside the user's account. This is a **real ongoing cost** beyond CPFS capacity charges. Also verify:

- Linux distribution, kernel, and client version are on the supported list.
- CPU architecture and minimum CPU/RAM requirements on compute nodes.
- VPC/vSwitch, IP availability, and quota to launch the management instances.
- Service-managed Security Groups: **never manually stop, delete, or alter** these control-plane nodes/rules, or you risk breaking I/O.
- Provisioning time for the mount target; do not expect instant readiness upon submission.

### 5.2. CPFS-NFS protocol service

With **CPFS General-purpose Edition**, the protocol service supports **NFSv3**. It exposes **export directories/filesets** as mount targets; ECS clients use the CPFS-NFS client and `mount` per instructions. **No POSIX mount target or three management ECS nodes are needed** when using NFS alone.

Documentation describes two protocol service types:

- **General-purpose protocol service:** provides NFS with bandwidth tied to CPFS, **charging no separate service fee** in standard setups.
- **Cache-accelerated protocol service:** adds server-side memory caching, boosting throughput on cache HITs while **incurring bandwidth/service charges** subject to availability, rules, and region.

NFS suits many ECS/ACK setups and applications needing file compatibility without extreme metadata IOPS demands.

### 5.3. Client selection table

| Requirement | CPFS-POSIX | CPFS-NFS |
|---|---|---|
| Interface | POSIX/MPI-IO per client capabilities | NFSv3 via protocol service |
| Setup | Client cluster, POSIX mount target, management nodes | Protocol service, export directory, and NFS client |
| Shared namespace | Entire mounted filesystem tree | Subtree under export directory |
| Many small files `< 100 KiB` | Often stronger metadata/data IOPS | Can be constrained by NFS |
| Files `≥ 100 KiB` | Suitable | Frequently recommended, especially in containers |
| ACK/Kubernetes | Depends on hostpath CSI and environment | Supports CSI NFS and static PVs per docs |
| Control-plane cost | **Three management ECS nodes** | None |
| Dedicated cache service | Not NFS-cache style | Optional billed cache-accelerated mode |
| Prerequisites | Compatible OS/instance/client/VPC | Compatible protocol service version, VPC/network, NFS client |

**File size thresholds are product guidelines**, not absolute filters. For instance, if a dataset has many 64 KiB files yet nodes read sequentially, benchmark both paths rather than forcing POSIX on file size alone.

### 5.4. Can NFS and POSIX concurrently access the same data?

Yes—for supported General-purpose CPFS features, **CPFS-POSIX and CPFS-NFS clients can access files in the same namespace**, with changes made by one client visible to the other per service semantics.

However, **visibility does not mean concurrent writes from two apps are automatically business-correct**. File locking, POSIX semantics, NFS caching, metadata refreshes, and application consistency still require careful design and testing. Never let multiple workers write to the same checkpoint filename without coordination.

## 6. Performance Metrics to Measure: Throughput, IOPS, Metadata OPS, and Latency

### 6.1. Throughput differs from IOPS

- **Throughput**: MB/s or GiB/s read/written.
- **IOPS**: read/write operations per second, depending on request size, queue depth, and client.
- **Metadata operations (OPS)**: `create`, `open`, `stat`, `lookup`, `readdir`, `unlink`, and attribute updates.
- **Latency**: time to complete one operation; inspect p50/p95/p99 in benchmarks.
- **Concurrency**: number of clients/processes/I/O depth driving storage.

Data-loading pipelines can become **metadata-bound**: millions of small files opened/closed constantly yield low bytes/s while GPUs sit idle. For 4 GiB video files, throughput becomes the dominant limit.

Simple estimation:

\[
\text{Throughput (MiB/s)} \approx
\frac{\text{IOPS}\times \text{Average I/O size (KiB)}}{1024}
\]

For example, 40,000 IOPS × 16 KiB ≈ **625 MiB/s**. This arithmetic relationship holds for fixed I/O sizes and **does not guarantee** CPFS or clients hit both figures simultaneously.

### 6.2. CPFS performance scales with provisioned capacity

For **CPFS General-purpose Edition**, 2026 specs publish **100 MB/s/TiB** and **200 MB/s/TiB** baselines (subject to tier/version ceilings). For **rough estimation**:

\[
B_{\mathrm{theoretical}} \approx
\min(\text{Capacity (TiB)} \times \text{Baseline (MB/s/TiB)}, B_{\mathrm{cap}})
\]

Suppose a filesystem has **3,600 GiB** configured:

\[
3600\ \mathrm{GiB} / 1024 = 3.515625\ \mathrm{TiB}
\]

At the **100 MB/s/TiB** tier, estimated baseline is **351.6 MB/s**. At **200 MB/s/TiB**, estimated baseline is **703.1 MB/s**, before product caps and environment limits.

| Hypothetical Config | Theoretical Baseline | Why Actual Rate May Be Lower |
|---|---:|---|
| 3,600 GiB, 100 MB/s/TiB | ≈ 351.6 MB/s | Node network, protocol/client, low job concurrency |
| 3,600 GiB, 200 MB/s/TiB | ≈ 703.1 MB/s | CPU, filesystem contention, caching, service cap |
| 7,200 GiB, 100 MB/s/TiB | ≈ 703.1 MB/s | Per-client bandwidth, node count, metadata |
| 7,200 GiB, 200 MB/s/TiB | ≈ 1,406.3 MB/s | Network configuration and edition performance cap |

**Do not confuse units:** MB/s is megabytes per second; Mbps is megabits per second (roughly 1 byte = 8 bits ignoring overhead). A filesystem theoretically delivering 703 MB/s requires at least **≈5.6 Gbps payload** across network links, plus protocol overhead.

### 6.3. Aggregate throughput does not equal single-client speed

If storage supports 1,400 MB/s aggregate while a single ECS only has ~250 MB/s network/processing capacity, a single process on that ECS **cannot reach 1,400 MB/s by default**. Multiple nodes/threads, distributed file layout, and concurrency are required.

Testing methodology:

1. Measure **single-node** throughput on large files.
2. Measure **multi-node parallel** throughput across distributed data.
3. Measure metadata-intensive workloads with many small files.
4. Compare cache-cold vs. cache-warm runs on realistic datasets.
5. Monitor client networking, CPU, storage metrics, and latency simultaneously.

A benchmark reading files cached in **Linux page cache** measures RAM rather than CPFS. Measuring backend storage requires avoiding cache distortion—yet operations like dropping caches or generating massive write load **must never run in production** solely for benchmarking.

### 6.4. Metadata and application bottlenecks

In AI workloads, a common design flaw is storing **millions of tiny files**, opening thousands per minibatch. Even with high CPFS throughput, metadata can still bottleneck. Consider:

- Packing datasets into **shards**/archives/indexes suited to your ML framework.
- Running parallel data-loader workers while bounding open-file concurrency to resources.
- Asynchronous prefetching/buffering so GPUs don't stall on each `open`.
- Measuring preprocessing time and cache behavior on real datasets.

If the bottleneck sits in Python preprocessing, augmentation, GPU scheduling, or database RPCs, growing CPFS capacity will not speed up jobs.

## 7. Capacity, Scaling, and Boundaries of LRS/ZRS

### 7.1. Capacity rules by edition

Per CPFS General-purpose documentation (updated 2026):

| Type | Documented Starting Capacity | Expansion Step | Notes |
|---|---:|---:|---|
| **LRS General-purpose** | **3,600 GiB** | **1,200 GiB** | Upper limit varies by spec/region |
| **ZRS General-purpose** | **500 GiB** | **100 GiB** | Select accounts/regions/allowlist only; 100 MB/s/TiB baseline |
| **CPFS for Lingjun** | Separate edition/spec rules | Per Lingjun guidelines | Never apply General-purpose min/max |

**Configured capacity is not used data volume.** If you provision 3,600 GiB and store only 400 GiB, billing capacity is still based on **3,600 GiB provisioned**.

### 7.2. Expansion is typically one-way

CPFS General-purpose docs describe **manual capacity expansion** with **no direct capacity shrink** under current rules. Over-sizing CPFS initially can lock operations into paying for unused capacity.

Before expanding:

- Check used capacity, growth rate, and retention.
- Verify whether target throughput genuinely demands larger capacity.
- Verify mounted clients have sufficient network bandwidth to utilize added speed.
- Budget long-term cost; avoid inflating capacity just to retain intermediate files suited for OSS.
- To reduce footprint, plan a **migration to a new filesystem** and verify data before deleting the old one; never treat shrink as an available action.

### 7.3. LRS, ZRS, and disaster recovery

**LRS — Locally Redundant Storage**: replicates data across multiple devices within **one Availability Zone**. Protects against hardware faults, yet an **entire zone outage** remains a failure domain.

**ZRS — Zone-Redundant Storage**: synchronously stores data across **multiple zones in the same region**, maintaining access during a single-zone failure under supported conditions. Per September 2026 updates, ZRS General-purpose requires an **allowlist**, has distinct configurations/tiers, and **does not support DataFlow** in its spec table.

| Question | LRS | ZRS |
|---|---|---|
| Protects against hardware faults inside one zone | Yes, via redundancy | Yes |
| Outage risk if an entire zone fails | Yes | Reduced per ZRS design |
| Automatically gives cross-region DR? | No | No, stays inside the same region |
| Can use DataFlow with OSS? | Per supported version/tier | **No**, per 2026 product specifications |
| Replaces backups against accidental deletion? | No | No |

**Never equate ZRS with backups.** Accidental deletions or corrupt application writes sync across replicas. Recovering past states still requires **proper backups/versioning/history**, restore verification, and retention policies.

## 8. Network Design: VPC, vSwitch, Mount Targets, and Clients

### 8.1. Basic connectivity flow

CPFS is accessed over the network from compute. Before creating, determine:

- **Region and zone** of the filesystem, ECS/ACK nodes, and associated OSS bucket.
- **VPC/vSwitch**, subnet IP capacity, routes, and security rules.
- Mount mode: **POSIX** or **NFS protocol service**.
- OS/CPU architecture and client compatibility.
- Latency and throughput between clients and CPFS, not just to the Internet.
- Resource ownership: RAM roles, tags, project accounts, and environments.

~~~mermaid
flowchart LR
  subgraph VPC["VPC project-hpc"]
    A["ECS Worker Zone A"]
    B["ECS Worker Zone A"]
    C["ACK Node / x86 if supported"]
    PS["CPFS-POSIX mount target"]
    NS["CPFS NFS protocol service / export"]
    FS["CPFS General-purpose file system"]
    A -->|"POSIX client"| PS
    B -->|"POSIX client"| PS
    C -->|"NFS client / CSI"| NS
    PS --> FS
    NS --> FS
  end
  FS -. "DataFlow when edition supports" .-> OSS["OSS bucket in same supported region"]
~~~

The diagram illustrates **two optional access paths**. Never deploy both POSIX and NFS if workloads only need one. Specific communication paths and permissions must follow service configs.

### 8.2. IP capacity and POSIX management nodes

A POSIX mount target requires a vSwitch with ample IP headroom. Guides note CPFS consumes internal IPs proportionally to capacity—**potentially hundreds of IPs** at large scale—alongside **three client-management ECS nodes**. Therefore:

- Never pick a tiny vSwitch just because your compute worker count is small.
- Pick a vSwitch in the matching CPFS zone sized for future growth.
- Tag/track the POSIX management ECS instances separately; **never manually stop or delete them**.
- If NFS suffices, use the protocol service to avoid these management nodes.

### 8.3. Permissions and protocols

**RAM** governs CPFS resource APIs—creating filesystems, mount targets, filesets, and DataFlows. Actual **file read/write rights** depend on clients, VPC/allowlists, UID/GID, ACLs, and file modes.

Having RAM `AdministratorAccess` does not let a Linux process with the wrong UID write into a mounted CPFS directory. Conversely, an ECS allowed to mount a shared namespace can read data operators never meant to share if export directories are scoped too broadly.

Enforce **least privilege** across both cloud and filesystem layers.

## 9. Creating CPFS General-Purpose: Recommended Workflow

**Prerequisite:** the lab account is authorized to create CPFS and cover charges. **Only provision CPFS after budget approval**, since capacity billing starts immediately at creation even before mounting or writing data.

### Step 1 — Define requirements

Record dataset size, worker count, file-size histogram, read/write mix, aggregate throughput target, metadata OPS target, RPO/RTO targets, OS/ACK versions, region, and budget.

### Step 2 — Verify feature availability

In **File Storage NAS / CPFS Console**, select edition/region and verify quotas, minimum capacity, LRS/ZRS, client support, protocol versions, and DataFlow support. For instance, **NFS protocol service requires CPFS version 2.3.0+** per 2026 docs.

### Step 3 — Create the filesystem

Choose General-purpose CPFS, **region/zone/VPC/vSwitch**, capacity, baseline throughput (100 or 200 MB/s/TiB), redundancy, and encryption. Apply cost-tracking tags.

Never assume encryption, redundancy, or region can be changed later; several options are **create-time choices**.

### Step 4 — Choose the mount path

**If using NFS (recommended for many ECS/ACK use cases):**

1. Enable a General-purpose **Protocol Service**.
2. Create an **export directory** or fileset and restrict client VPC/CIDR/permissions.
3. Copy the **mount target** from the Console.
4. Install the compatible CPFS-NFS client on authorized hosts.
5. Mount using the **exact command provided by Console/docs for that instance and region**.
6. Run `findmnt` and read checks to confirm mount; verify from a second node.

**If using POSIX:**

1. Confirm OS/client compatibility, VPC conditions, and quota for three management ECS nodes.
2. Create the **POSIX mount target** and wait for `Active` status.
3. Install the CPFS-POSIX client per edition/OS docs and join the client cluster.
4. Mount and test file semantics; leave control-plane nodes untouched.
5. Track charges for the management ECS nodes alongside CPFS costs.

### Step 5 — Verify multi-client access and workloads

Run read/write checks **inside a dedicated test folder**, confirming files created on node A appear properly on node B with valid UID/GID, locks, and post-sync data. Never test writes inside production checkpoint folders.

### Step 6 — Enable DataFlow if integrating with OSS

Proceed only after confirming edition support for DataFlow and properly configured datasets/OSS buckets. This option is unavailable on **ZRS General-purpose** per current specs.

### Step 7 — Establish operations

Enable CloudMonitor, capacity/throughput/error alerts, backups, IAM controls, cost tags, and DataFlow/OSS consistency verification runbooks.

## 10. CPFS With ACK and CSI: Watch Access Modes

On **Container Service for Kubernetes (ACK)**, workloads mount storage via **PersistentVolumes (PV)** and **PersistentVolumeClaims (PVC)**. CPFS General-purpose can serve as shared volumes, yet the support matrix is strict:

- **CPFS General-purpose volumes** docs updated 09/2026 specify using **NFS protocol**, not POSIX, for that volume type.
- **Only statically provisioned volumes** are supported in that documented ACK General-purpose scenario; **dynamic provisioning is not supported** per those docs.
- Nodes typically must be **x86** in the **same VPC** as CPFS; **ContainerOS** is unsupported in that documented setup.
- For **CPFS for Lingjun**, volume creation, CSI, and cluster compatibility differ from General-purpose: consult dedicated ACK Lingjun docs.

### Logical PV/PVC diagram

~~~mermaid
flowchart LR
  D["DevOps creates CPFS + NFS export"] --> PV["Static PV / CSI driver"]
  PV --> PVC["PVC in namespace ai-training"]
  PVC --> POD1["Worker Pod 1"]
  PVC --> POD2["Worker Pod 2"]
  POD1 --> FS["CPFS shared directory"]
  POD2 --> FS
~~~

**Illustrative manifest example**—DO NOT apply verbatim:

~~~yaml
# Illustrates how a workload requests an admin-provisioned shared PVC.
# PVC name, StorageClass, PV, CSI driver, and endpoint are configured by cluster admins.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: image-worker-demo
  namespace: ai-training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: image-worker-demo
  template:
    metadata:
      labels:
        app: image-worker-demo
    spec:
      containers:
        - name: worker
          image: registry.example.invalid/demo/image-worker:1.0
          volumeMounts:
            - name: shared-data
              mountPath: /data
      volumes:
        - name: shared-data
          persistentVolumeClaim:
            claimName: cpfs-shared-pvc
~~~

For real labs, inspect `kubectl get storageclass`, `kubectl describe pv <PV>`, `kubectl describe pvc <PVC> -n ai-training`, and installed CSI docs. Having `ReadWriteMany` on a PVC does not automatically mean the application handles concurrent writes to the same file safely.

**Never deploy the placeholder image** in that manifest as production code. Replace images and commands with approved internal artifacts.

## 11. CPFS DataFlow With OSS: Hot During Compute, Cheaper Long-Term

**DataFlow** links a **CPFS fileset** to an **OSS bucket**, handling imports, exports, and metadata/data movement between both systems. This matters because many pipelines hold huge source datasets yet only need high-speed file I/O **for a few hours or days of active compute**.

### 11.1. Recommended data lifecycle

~~~mermaid
sequenceDiagram
  participant OSS as OSS bucket (source/long term)
  participant DF as CPFS DataFlow
  participant FS as CPFS fileset
  participant JOB as ECS/ACK compute
  OSS->>DF: Dataset objects
  DF->>FS: Import metadata / data
  JOB->>FS: Read datasets via POSIX/NFS
  JOB->>FS: Write derived outputs and checkpoints
  FS->>DF: Export task
  DF->>OSS: Derived objects + metadata
  JOB->>OSS: Optional object verification via SDK
~~~

**Never assume CPFS and OSS are instant synchronous mirrors.** DataFlow uses configured metadata-update modes and import/export tasks. Once a task completes, **reconcile data at the destination** (file counts, sizes, checksums/manifests where appropriate).

### 11.2. What are filesets and export directories?

A **fileset** is a managed data namespace inside CPFS that can bind to an OSS bucket for DataFlow. An **export directory** is a path exposed by the NFS protocol service to clients; exports can target filesets or directories per capabilities.

An NFS client mounts only the **exported subtree**, while POSIX clients can access the filesystem tree per permissions. Both serve distinct roles:

- **Fileset:** scope for managing datasets, DataFlow, quotas, and related tasks.
- **NFS export directory:** path visible to clients and access policies over NFS.

### 11.3. DataFlow modes

| Action | Expected Outcome | What to Verify |
|---|---|---|
| **Import metadata** | Populates object metadata in namespace without necessarily fetching all data | First read triggers lazy loading, adding latency |
| **Import metadata + data** | Pre-stages data before jobs start | Transfer time, configured bandwidth, and CPFS capacity |
| **On-demand / lazy loading** | Fetches data only when accessed | First-read latency and OSS request load |
| **Export** | Copies files/metadata from CPFS back to OSS | Task status and destination objects |
| **Evict** | Releases cached data blocks per feature | Never evict until confirming OSS holds complete copies |
| **Auto metadata update** | Pulls OSS changes via periodic/event mechanisms | Eventual consistency and EventBridge billing |

**Warning:** DataFlow with OSS may provide only **eventual consistency for metadata changes** under auto-update modes. If multiple jobs modify the **same object/key** from both sides, enforce versioning, single-writer ownership, and conflict checks. Never treat DataFlow as a distributed multi-system transaction log.

### 11.4. Key configuration prerequisites

Per official 2026 documentation:

1. **DataFlow supports CPFS 2.2.0+** for General-purpose Edition.
2. The linked fileset must be in an eligible state, and initial setup may require an **empty fileset**.
3. The source OSS bucket may require the tag **`cpfs-dataflow=true`** to authorize CPFS service access; do not remove this tag while DataFlow is active.
4. When multiple DataFlows access one bucket, docs require **enabling OSS versioning** to reduce conflicts.
5. CPFS writes custom metadata onto objects, e.g., prefix **`x-oss-meta-afm-...`**; **never alter or delete** these fields casually.
6. Quotas apply to fileset counts, DataFlow counts, directory sizes, and task records; check your product version.
7. **DataFlow does not support ZRS General-purpose** in current specification tables.

Verify exact requirements for bucket region, ownership, policies, SSL, and DataFlow bandwidth in the Console. Never set a bucket to public-read just to let DataFlow access it.

### 11.5. Verifying data after transfer

When importing 100,000 files from OSS:

- Count files/paths against a manifest, not just a single `ls`.
- Compare total bytes and sample checksums/hashes where dataset formats allow.
- Check transferred file permissions; objects lacking POSIX metadata may receive default UID/GID/mode upon import.
- Measure prefetch/lazy-load times and real throughput.
- Export results into a **new versioned prefix** rather than overwriting source datasets directly.
- Delete temporary CPFS data only after destination OSS objects are verified and backups/retention satisfy RPO.

## 12. LRS/ZRS, Backups, Availability, and RPO/RTO

**Replication is not backup.** LRS and ZRS protect against hardware/zone faults within specific boundaries, whereas backups protect against human error, accidental deletion, ransomware, or bad application writes.

### Example business requirements

| Data Type | RPO | RTO | Suggested Architecture |
|---|---|---|---|
| Source dataset already in versioned OSS | Regenerable | Depends on import time | OSS as long-term source, CPFS as workspace |
| Critical training checkpoints | 15 minutes (example) | 1 hour (example) | Periodic export/checkpoints, restore-tested |
| Unexported outputs | As low as feasible | Job-dependent | Incremental exports and appropriate backups |
| Regenerable temp files | No recovery needed | Rerun time | Lifecycle cleanup to save costs |
| Job metadata and orchestration state | Per pipeline SLA | Per pipeline SLA | Dedicated DB/control-plane, not just CPFS files |

A 15-minute RPO **does not mean scheduling a 15-minute backup is automatically enough**. Measure flush/checkpoint time, transfer/export time, task completion, and restore validation.

### DR testing

1. Identify the authoritative source: OSS or CPFS.
2. Configure backup/export schedules and retention per dataset.
3. Simulate a client loss (without deleting the filesystem) and observe job retries.
4. Restore a dataset subset into an **isolated test environment**.
5. Measure time until data is readable and jobs complete against RTO.
6. Verify ACLs, UID/GID, links, object metadata, and checksums post-restore.

**Never delete a production CPFS filesystem to test disaster recovery.** Drills belong in isolated test accounts/resources with dummy data.

## 13. Security: RAM, VPC, ACLs, Encryption, and Auditing

### 13.1. Three distinct permission layers

| Layer | Controls | Example |
|---|---|---|
| **Cloud API control plane** | RAM roles/policies | Who can create, resize, delete CPFS; edit DataFlows/mount targets? |
| **Network/mount access** | VPC, subnets, IP/CIDR allowlists, SGs/NACLs, client identity | Which ECS instances can connect to the NFS export? |
| **File/data permissions** | UID/GID, POSIX modes, ACLs, ownership, app locking | Which workers can read/write `/datasets/private`? |

**RAM API permissions do not turn into POSIX file write rights.** Conversely, an NFS export with `0777` permissions over a wide subnet lets unauthorized machine users access files even without Console privileges.

### 13.2. Encryption and edition constraints

Some General-purpose tiers support **server-side encryption and encryption in transit**, yet not all editions/tiers use identical mechanics. ZRS exposes encryption-at-rest options at creation that may be immutable afterward. CPFS for Lingjun has separate encryption/control mechanisms.

Evaluate every segment individually:

- Client ↔ protocol service / CPFS data nodes.
- CPFS ↔ OSS during DataFlow transfers (e.g., HTTPS/SSL where supported).
- OSS objects at rest and KMS keys if used.
- Application control-plane/API TLS/mTLS.

Never claim "CPFS always encrypts end-to-end" without confirming **protocol, cipher, client support, edition**, and configuration evidence.

### 13.3. Auditing and safe operational principles

- Separate RAM roles for CPFS admins, DataFlow pipelines, and read-only operators.
- Enable **ActionTrail** for admin actions where supported by API/event coverage.
- Enable logging/monitoring per features; restrict access to logs containing sensitive filenames.
- Keep source dataset OSS buckets private.
- Enforce owner/environment/cost-center tags and change reviews for create/resize/delete.
- Manage **secret keys** via dedicated services; never hardcode AccessKeys in scripts or ECS user data.
- Use filesystem ACLs to isolate tenants/project teams; review cross-project access on shared filesystems.

## 14. Operations: Monitoring Performance and Isolating Bottlenecks

### 14.1. Minimum dashboard

| Observation Group | Metrics to Track | Problem Signals |
|---|---|---|
| **Capacity** | Provisioned/used/remaining capacity | Dataset growing toward ceiling |
| **Data throughput** | Read/Write MB/s; peak/average | Saturation at tier or client level |
| **IOPS** | Read/Write IOPS, I/O size | Excessive small random I/O |
| **Metadata** | Metadata OPS, open/create/stat latency | Small-file pipeline stalling |
| **Latency** | Average/p95 from clients/benchmarks | Spiking despite low bytes/s |
| **Client network** | ECS NIC bandwidth, packet drops, retransmits | Bottleneck inside VM/VPC |
| **DataFlow** | Import/export status, backlog, failures, transfer rate | Dataset unready before job start |
| **Workload** | GPU utilization, job throughput, epoch time, CPU, queues | Is storage leaving compute idle? |
| **Billing** | CPFS capacity, POSIX management ECS, optional bandwidth | Costs exceeding baseline |

Use **CPFS Console, CloudMonitor, and application metrics**. Alibaba Cloud supports CloudMonitor alert rules on CPFS resources. Never assume dashboard metrics are instant real-time; inspect **granularity and ingestion delay**.

### 14.2. Diagnosing low GPU utilization

When GPU training sits at only 30% utilization:

1. Check batch size, data-loader worker count, and CPU preprocessing.
2. Measure **file read time**, decode/augmentation time, and GPU compute time separately.
3. Compare CPU/IO speed reading from RAM cache vs. reading from CPFS.
4. Inspect data bytes/s and metadata OPS; small-file opens may dominate.
5. Inspect ECS/ACK node network NICs.
6. If throughput genuinely falls short, compare CPFS capacity/tier against targets and per-client limits.
7. Test sharding/prefetching before deciding to expand capacity.

**If the workload does not generate enough parallel I/O, faster storage will still sit idle.**

### 14.3. Diagnosing mount failures

| Symptom | Primary Hypothesis | Verification Steps |
|---|---|---|
| Mount target missing | Wrong edition, protocol service not created, not `Active` | Console, CPFS version, mount/export config |
| NFS `Connection timed out` | Wrong VPC/CIDR, route, SG/NACL, protocol nodes unreachable | Network reachability and firewalls |
| `Permission denied` on mount | Export allowlist or mount ACL | Export directory, CIDRs, identity |
| `Permission denied` writing file | POSIX permissions/UID/GID/ACL | `id`, `stat`, group mappings |
| POSIX mount target creation fails | Missing quota/ECS type, vSwitch IPs, or zone inventory | State of 3 management nodes, quotas/console errors |
| Mounted yet throughput is low | Client network/CPU, NFS vs. POSIX, I/O size/depth | Measure single node + aggregate, storage metrics |
| Stale NFS mount | Network/endpoint/metadata drop, remount policy | Logs, client mount options, service health |
| DataFlow import finished yet files mismatch | DataFlow metadata/consistency, OSS keys, incomplete transfers | Task reports and actual object/file checks |
| Costs rise before writing data | Billed by provisioned capacity from creation | Capacity/time billing, not used bytes alone |

**Never force-unmount unstable production mounts with `umount -f`** before evaluating apps holding open descriptors and uncheckpointed jobs.

## 15. Complete Cost Estimation Before Creating a Filesystem

Per **CPFS General-purpose Billing 2026**, the service bills **configured capacity hourly**, plus optional enabled features.

| Component | When Incurred | How to Budget |
|---|---|---|
| **CPFS provisioned capacity** | From filesystem creation, even unmounted/empty | Configured GiB × hourly rate × hours |
| **POSIX client management ECS** | When creating a POSIX mount target | Three pay-as-you-go ECS instances + attached resources |
| **General-purpose NFS protocol service** | When enabling standard NFS service | **No separate service fee** under current billing |
| **Cache-accelerated NFS service** | When using cache mode | Configured bandwidth/service fee per current rates |
| **CPFS DataFlow bandwidth** | When enabling/configuring bandwidth per billing rules | Configured bandwidth and applicable quota credits |
| **OSS** | Source datasets, GET/PUT, storage, egress, lifecycles | Storage class, requests, transfers, retrievals |
| **EventBridge** | Auto metadata updates via events per integration | Check current fees and free/preview quotas |
| **Cloud Backup** | Backup policies/snapshots | Storage, backup tasks, cross-region if used |
| **Network/compute** | ECS/ACK/PAI, NAT/CEN, monitoring/SLS if used | Separate compute/network/logging bills |

### 15.1. Illustrative formula

\[
C_{\text{CPFS}} \approx
\underbrace{G_{\text{configured}}\cdot P_{\text{GiB-hour}}\cdot H}_{\text{capacity}}
+\underbrace{C_{\text{DataFlow}}+C_{\text{ProtocolCache}}}_{\text{optional bandwidth}}
+\underbrace{C_{\text{POSIX nodes}}+C_{\text{backup}}}_{\text{related}}
\]

Then:

\[
C_{\text{workflow}} \approx C_{\text{CPFS}}+C_{\text{ECS/ACK}}+
C_{\text{OSS}}+C_{\text{network}}+C_{\text{monitoring}}
\]

**Never calculate cost by used bytes when the product bills provisioned capacity.** Provisioning a 3,600 GiB CPFS to hold 10 GiB still bills 3,600 GiB provisioned per billing cycle.

### 15.2. Cost sizing example without fake unit prices

Suppose a lab runs for 14 days:

- 3,600 GiB CPFS General-purpose LRS.
- POSIX client selected, creating 3 billable management ECS nodes.
- DataFlow enabled to import/export from OSS.
- 16 compute ECS instances, powered on 6 hours/day.
- 10 TiB source dataset kept in OSS; CPFS holds the active working set.

**Billing durations differ across resources**:

- **CPFS capacity:** existing across all 14 days bills **336 hours**.
- **POSIX control-plane ECS:** while the mount target exists over 14 days, they bill for that full duration too.
- **16 compute ECS:** 16 × 6 × 14 = **1,344 instance-hours** if genuinely stopped outside the 6-hour daily window per supported billing method.
- **DataFlow bandwidth/OSS:** depends on config and import/export runs, unaffected by stopping compute.

If testing an NFS scenario, **choosing general-purpose NFS** avoids the three management ECS charges. Never spin up a POSIX mount target "just in case" and leave it idle.

### 15.3. Decisions creating hard-to-reverse costs

- Over-provisioning capacity with **no direct shrink**.
- Enabling a POSIX mount target and forgetting the three management ECS nodes.
- Picking cache-accelerated protocol when the workload lacks a meaningful hot set.
- Setting high DataFlow bandwidth 24/7 when importing only once daily.
- Failing to purge temp job outputs, retaining duplicate datasets across both CPFS and OSS.
- Creating backups/cross-region copies with no retention or owner.
- Deleting compute while leaving the filesystem running and billing.

**Deleting a CPFS filesystem causes irreversible data loss.** Cleanup may occur only after verified backups/exports, formal approval, and double-checking the exact `FileSystemId`.

## 16. Workload-Driven CPFS Selection Process

Instead of choosing by product name, use this **condition table** in architecture reviews:

| Question | If "Yes" | Direction |
|---|---|---|
| Strictly require filesystem paths and POSIX tools? | Yes | NAS or CPFS instead of OSS API alone |
| Many nodes concurrently read/write one namespace? | Yes | Evaluate NAS/CPFS |
| NAS fails benchmark on throughput/metadata OPS? | With evidence | Lean toward CPFS |
| Dataset consists mainly of independent, easily sharded objects? | Yes | OSS SDK + local scratch may be simpler/cheaper |
| Workload dominated by tiny files / MPI-IO? | Yes | Evaluate CPFS-POSIX |
| Workload is ACK shared volume or large video files? | Yes | Evaluate CPFS-NFS and CSI static PV |
| Data retained for years yet processed in batches? | Yes | OSS as authoritative, hot CPFS via DataFlow |
| Availability must survive a full zone outage? | Yes | Evaluate ZRS/other DR; check DataFlow compatibility |
| Tight budget, light load, few clients? | Yes | NAS/EBS/OSS likely more economical than CPFS |
| Backup/restore, monitoring, owner, and cost center ready? | Not yet | Not ready for production |

### Documenting evidence in design reviews

**Example:** a team requests 900 MB/s aggregate throughput, 32 ECS instances, and many 200 MiB files. A 3,600 GiB CPFS General-purpose at 100 MB/s/TiB gives ~351.6 MB/s estimated baseline; at 200 MB/s/TiB it gives ~703.1 MB/s. **Neither hits 900 MB/s by baseline math** at that capacity. Possible paths:

1. Expand capacity in valid increments until baseline bandwidth suffices.
2. Check eligible specs/editions and bandwidth caps.
3. Verify the 32 ECS instances, NICs, protocol, and workload can saturate aggregate speed.
4. Benchmark with realistic data/metadata mixes before committing to 900 MB/s.
5. Check whether sharding jobs onto local disks/OSS reduces CPFS requirements.

Never assume you can "set CPFS to 900 MB/s" independently of capacity when the edition couples them.

## 17. Practical Exercise: Evaluating a 16-Worker AI Pipeline

**Context:** a team has 16 ECS instances in one Alibaba Cloud VPC; source data is **8 TiB of images** in OSS; each training batch needs **2 TiB of hot data**, exporting 300 GiB of new outputs afterward. The app reads files via POSIX paths, though NFS mounts are acceptable. Target aggregate throughput is around **500 MB/s** to cut GPU I/O wait time.

**Two paths:** (A) **design/simulated-metrics lab** at zero cost; (B) **live CPFS deployment** only if the account has approved budget and permissions. This lesson can be completed fully via Path A.

### Part A — Analyze workload before picking a product

Record:

| Attribute | Hypothetical Lab Data | Question |
|---|---|---|
| Node count | 16 ECS | Same VPC/zone? Sufficient NIC bandwidth? |
| Source dataset | OSS 8 TiB | Versioning, permissions, and bucket in right region? |
| Working set | 2 TiB | What is CPFS minimum capacity? |
| File sizes | 70% 1 MiB files, 30% 40 KiB files | Which metadata profile does this lean toward? |
| Target throughput | 500 MB/s aggregate | What capacity/tier/clients can meet it? |
| Output | 300 GiB | When to export via DataFlow, and how to verify? |
| Checkpoint RPO | 30 minutes | What export/backup schedule is required? |
| Compute activity | 6 hours/day | Does CPFS still bill if left provisioned all day? |

### Part B — Compare two General-purpose configurations

Using 3,600 GiB LRS starting capacity:

| Config | Estimated Baseline | vs. 500 MB/s Target | Assessment |
|---|---:|---|---|
| 100 MB/s/TiB | ≈351.6 MB/s | **Below target** | Must increase capacity/tier or revise pipeline |
| 200 MB/s/TiB | ≈703.1 MB/s | **Theoretical headroom** | Still must measure clients/protocol/metadata |
| 100 MB/s/TiB at 4,800 GiB | ≈468.75 MB/s | **Still below** | Step size is 1,200 GiB |
| 100 MB/s/TiB at 6,000 GiB | ≈585.94 MB/s | **Theoretical headroom** | Costs extra capacity and needs benchmarking |

**This is a sizing formula**, not a throughput SLA. List at least three factors that can pull real throughput below baseline.

### Part C — Choose NFS or POSIX

Based on dataset traits:

- If **simple mounting, ACK/CSI support, and mostly large files** fit, test NFS protocol service.
- If massive small-file metadata or MPI-IO is a proven bottleneck, test POSIX, **adding costs for three management ECS nodes**.
- Compare throughput and latency with identical worker count, dataset, VPC, and cache state.

Build a comparison table (simulated if unprovisioned):

| Metric | NFS | POSIX | Decision |
|---|---|---|---|
| Time to mount/configure | … | … | … |
| Aggregate read MB/s | … | … | … |
| Metadata OPS | … | … | … |
| p95 read latency | … | … | … |
| GPU idle time (%) | … | … | … |
| Management ECS cost | 0 nodes | 3 nodes | … |
| Operational complexity | … | … | … |

### Part D — Read-only filesystem inspection

If your organization has already provisioned and validly mounted a CPFS filesystem:

~~~bash
# Metadata read-only commands; make no filesystem changes.
findmnt -T /mnt/cpfs
df -hT /mnt/cpfs
stat /mnt/cpfs
ls -ld /mnt/cpfs

# If using NFS, inspect client mount options.
nfsstat -m
~~~

Run only after verifying the exact mount path. **Never run `mkfs`, `rm -rf`, `fio --rw=write`, or data-deleting operations on production.** Recursive `du` across billions of files can also trigger heavy metadata load; check Console metrics first.

### Part E — Analyze a DataFlow scenario

Suppose the team links a fileset to OSS bucket `ai-datasets-lab`, imports metadata, and lazy-loads on demand. Answer:

1. Why might the very first read of a file be slower than subsequent reads?
2. Why must destination objects/manifests still be verified after the task finishes?
3. When someone updates the same object key in OSS, does DataFlow auto-update guarantee instant synchronization?
4. If ZRS is desired for zone DR, can DataFlow remain unchanged?
5. Under what conditions does the bucket need tags/permissions and versioning?
6. How should export prefixes be chosen to avoid overwriting source datasets?

### Part F — Design monitoring and cost reporting

Report template:

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Topic: Choosing CPFS for workloads needing a parallel filesystem
Account / Region / VPC:
Edition / CPFS version:
Capacity (GiB) / Baseline (MB/s/TiB) / Redundancy:
Client type: CPFS-NFS or CPFS-POSIX
Number of clients / OS:
DataFlow enabled: Yes / No
OSS bucket and versioning:
Read/write mix / file-size distribution:
Target vs observed throughput:
Metadata OPS and p95 latency:
Compute/GPU utilization:
RPO / RTO and backup validation:
Provisioned capacity fee:
POSIX management ECS or protocol service fee:
DataFlow bandwidth / OSS / EventBridge fees:
Security/ACL review:
Decision: choose CPFS / NAS / OSS + scratch
Risks, owner, follow-up:
~~~

**Completion criteria:** solid comparison of CPFS vs. NAS/OSS/EBS, right client choice, accurate unit-consistent baseline capacity calculation, awareness of CPFS charges before writing data, and complete checklists for DataFlow/backups/permissions.

## 18. Common Misconceptions

| Misconception | Reality |
|---|---|
| "CPFS is always faster than NAS for every app." | Gains depend on concurrency, file size, metadata, and client; always benchmark. |
| "CPFS is an EBS disk attached to multiple ECS." | CPFS is a distributed parallel filesystem with a shared namespace, not a block device. |
| "CPFS-NFS and CPFS-POSIX are the same protocol." | POSIX client and NFSv3 protocol service differ in prerequisites, performance, and fees. |
| "NFS requires three management ECS nodes." | The three nodes apply to POSIX mount targets; NFS service normally does not need them. |
| "Once CPFS is bought, any ACK Pod can mount it." | Requires CSI/PV/PVC, NFS support, same VPC, matching OS/architecture, and static provisioning per use case. |
| "Every client achieves the filesystem's max throughput." | Aggregate throughput is bounded per client by NICs, protocol, concurrency, and real data layout. |
| "Over-buy capacity today and shrink tomorrow." | General-purpose expands in fixed steps and does not support direct shrinking per docs. |
| "ZRS protects against regional loss and replaces backups." | ZRS stays within one region and cannot replace backups; separate DR is needed. |
| "With ZRS enabled, DataFlow works with OSS just like LRS." | DataFlow does not support ZRS General-purpose under current specs. |
| "DataFlow syncs instantly and atomically like a database." | Uses lazy loading, import/export tasks, and eventual consistency depending on mode. |
| "Because OSS and CPFS both hold data, they stay consistent automatically." | Requires DataFlow tasks, metadata handling, versioning, and verification. |
| "CPFS bills only by GiB actually written." | General-purpose bills **provisioned capacity** from creation. |
| "Enabling NFS cache acceleration is free." | Standard protocol service is free; cache-accelerated incurs separate charges. |
| "Auto Scaling down ECS shrinks the CPFS bill." | CPFS persists and provisioned capacity continues billing. |
| "Replicated data needs no backups." | Accidental deletes and bad writes replicate; recovery points are still mandatory. |

## 19. Self-Assessment Questions

1. Name three traits making **CPFS** a better fit than NAS for a multi-node HPC workflow, and one counter-example where NAS fits better.
2. Why can a dataset of millions of 10 KiB files bottleneck on metadata despite low bytes/s?
3. Distinguish **CPFS-POSIX client** from **CPFS-NFS protocol service** regarding protocol, mounting, and the three management ECS nodes.
4. Roughly what throughput (MB/s) does a 3,600 GiB filesystem at 200 MB/s/TiB baseline provide?
5. When should you DataFlow-import metadata first and lazy-load vs. prefetch the whole working set?
6. Why are a fileset and an NFS export directory not the same concept?
7. Why is **LRS** insufficient if operations must keep reading/writing through an entire AZ failure?
8. If a team picks **ZRS General-purpose** yet plans to use DataFlow, which compatibility constraint must be revisited?
9. A checkpoint file was just updated on CPFS: why can you not assume OSS immediately holds the new version?
10. How can a single ECS's network limit cause a benchmark to fall short of CPFS's advertised throughput?
11. Why does creating a POSIX mount target incur ECS fees even when the team launches no new compute workers?
12. Why does RAM Admin not grant a Linux app write permissions to every folder inside CPFS?
13. Can an over-provisioned CPFS capacity be shrunk directly? If not, what is the replacement plan?
14. When using CPFS with ACK, why must you check static provisioning, OS, CPU architecture, and same-VPC rules?
15. Calculate total **compute instance-hours** in the 16 ECS × 6 hours/day × 14 days lab, and explain why CPFS may still bill **336 hours**.

## 20. Official Documentation and Application Guidance

The Alibaba Cloud links below were referenced for architecture/features as of 2026. **Specs, limits, billing, and support can change by version/region/edition**; before production, verify features on your actual account and official docs:

1. [CPFS — Product introduction](https://www.alibabacloud.com/help/en/cpfs/cpfs-product-introduction): comparing General-purpose and CPFS for Lingjun, throughput/IOPS, redundancy.
2. [CPFS General-purpose — Product overview](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/product-overview/what-is-cpfs): high throughput/IOPS, namespace, and HPC scenarios.
3. [CPFS General-purpose — Specifications](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/product-overview/product-specifications): 100/200 MB/s/TiB baseline, min capacity, steps, LRS/ZRS, and DataFlow support.
4. [NAS/CPFS — Selection guide](https://www.alibabacloud.com/help/en/nas/product-overview/how-do-i-select-file-systems): deciding NAS vs. CPFS by workload and pricing.
5. [CPFS — Protocol services](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/protocol-service-overview/): NFSv3, general-purpose/cache-accelerated, prerequisites, and limits.
6. [CPFS — Protocol service FAQ](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/protocol-service-faq): POSIX vs. NFS, costs, and file-size guidelines.
7. [CPFS — POSIX quick start](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/getting-started/getting-started-cpfs-posix): client, mount target, and three management ECS nodes.
8. [CPFS — NFS quick start](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/getting-started/getting-started-cpfs-nfs-recommended): protocol service, export directories, and mounting.
9. [CPFS — POSIX mount target management](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/mount-targets-for-posix-clients): VPC, quotas, client control-plane nodes.
10. [CPFS — DataFlow](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/data-flow-overview/): import/export/lazy load/metadata and OSS.
11. [CPFS — DataFlow management](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/manage-data-flows): filesets, OSS tags, versioning, and creation prerequisites.
12. [CPFS — Storage redundancy](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/storage-redundancy): LRS/ZRS and deployment zones.
13. [CPFS — Billing overview](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/product-overview/cpfs-billing-overview): provisioned capacity, DataFlow, protocol service, and POSIX nodes.
14. [CPFS — Billable items](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/product-overview/billable-items): billing formulas and free items.
15. [CPFS — Monitor and alerts](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/configure-a-basic-alert-rule): CloudMonitor alert rules.
16. [ACK — CPFS General-purpose volumes](https://www.alibabacloud.com/help/en/cpfs/cpfsonecs/user-guide/cpfs-volume-overview): CSI/static PVs, NFS, node architecture, and limits.
17. [CPFS for Lingjun — Product overview](https://www.alibabacloud.com/help/en/cpfs/bmcpfs/product-overview/what-is-cpfs-for-lingjun): compute compatibility, AI training, and performance.
18. [ACK Lingjun — CPFS volume](https://www.alibabacloud.com/help/en/ack/ack-lingjun-managed-clusters/user-guide/cpfs-for-lingjun-storage-volume/): CPFS for Lingjun with ACK Lingjun.

**Conclusion:** CPFS is worth considering when a system needs a **shared filesystem with parallel I/O**, particularly for AI/HPC and multi-node data processing. Deployment decisions must start from **workload measurement**, followed by selecting **edition and client**, calculating **capacity-to-throughput**, designing **VPC/access/backups**, deciding on **DataFlow with OSS** if supported, and verifying **total lifecycle costs**. For small-node apps, object data, or simple I/O, **NAS, OSS, or EBS may be better options**.
