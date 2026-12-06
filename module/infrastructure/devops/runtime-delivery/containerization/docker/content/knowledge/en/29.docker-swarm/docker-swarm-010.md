# Persistent Data When a Task Moves to Another Machine

## Goal and context

In the **Docker Swarm** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, we have covered how Docker Engine manages images, containers, networks, volumes, and packaging with Dockerfile/BuildKit/Compose. When deploying a **Swarm service** across multiple Docker Engines, operators must answer a critical question: **What happens to data when a service task is replaced and runs on another node?**

Swarm maintains a service's **desired state**: if a task stops or a node becomes unreachable, the orchestrator can launch a replacement task on an eligible node. However, **recreating a container does not move disks or data from the old node**. A service can return to `Running` while users see an empty database, missing uploads, or stale state. If state resided in a local volume on the old machine, Swarm does not copy it to the new machine automatically.

This lesson focuses on designing **data durability** and **post-failover service continuity (availability/failover)**. Those two goals are related, yet distinct.

### Learning outcomes

After this lesson, you will be able to:

1. Explain `service`, `task`, `container`, `node`, `slot`, and `desired state`, and why a new task gets a new container ID and potentially a different node.
2. Separate Swarm **task rescheduling** from **data replication/migration**.
3. Accurately trace the fate of the **container writable layer**, **local named volumes**, **bind mounts**, **tmpfs**, **network/distributed volumes**, and **external databases/object storage** across node moves.
4. Explain why Swarm managers use **Raft** for cluster metadata without using that Raft log to replicate PostgreSQL rows, database files, or upload directories.
5. Inspect `docker service ps`, `docker service inspect`, `docker node ls`, `docker volume inspect`, and container `.Mounts` on the **right node** to identify actual backing storage.
6. Apply **placement constraints** to pin tasks to data-holding nodes when appropriate while recognizing this **does not provide HA**.
7. Compare options: external managed DBs/object stores, application-level replication, shared/network filesystems, volume drivers/plugins, and Swarm cluster volumes where supported.
8. Identify corruption risks when multiple replicas write to **one local volume on one node** or **shared storage** lacking concurrency/locking/leader election.
9. Plan **backup/restore, RPO/RTO, failover, fencing, and disaster recovery** rather than merely increasing replicas.
10. Complete labs with synthetic data proving tasks recreated on the same node keep local volume data, whereas tasks moving to another node see **a same-named volume with different contents**.

> **Principle:** Swarm manages **where tasks run**; data durability and consistency depend on **where bytes are stored, how they replicate, access controls, and recovery workflows**. An identical volume name on two Docker hosts **never proves** both hosts share the same storage.

## 1. Swarm service, task, and node: understanding the relocated unit

A **Swarm service** declares image, command, mounts, networks, resources, placement, update/restart policies, and desired replica count. A **task** is an orchestrator-assigned unit of work implemented by a container. When a task fails, Swarm **does not repair the old task and transfer the live container** to another node; it creates a replacement task with a fresh container to satisfy desired state.

```mermaid
flowchart LR
  M["Swarm manager<br/>service spec + desired replicas"] --> S["Scheduler / orchestrator"]
  S --> A["Node A<br/>initial task, container A"]
  A -. "Task/node failure or drain" .-> S
  S --> B["Node B<br/>replacement task, container B"]
  V1[("Node A: local volume X<br/>version A data")] --- A
  V2[("Node B: local volume X<br/>different data or empty")] --- B
```

In this diagram, both volumes are named `X` yet are **two separate storage objects owned by two different Docker daemons**. The diagram does not claim Swarm always picks B: replacement tasks may reschedule onto A or any eligible node per cluster state.

### 1.1. Easily confused concepts

| Concept | What it manages | Automatically moves app state? |
| --- | --- | --- |
| **Service** | Desired-state declaration and service endpoints | No |
| **Replica/slot** | Logical slot maintained by the service | Holds no default data copy |
| **Task** | Scheduled execution attempt | Replacement tasks lose old writable layers |
| **Container** | Process running image and mounts on a node | Writable layer stays bound to that container |
| **Node** | Docker Engine host/VM in Swarm | Owns independent local filesystem/storage |
| **Overlay network** | Network connectivity across tasks/services | Not a distributed filesystem |
| **Service DNS/VIP/routing mesh** | Routes traffic to tasks | Does not sync files or DBs |
| **Raft manager state** | Swarm cluster control metadata | Never stores application data by default |

### 1.2. Sequence when a task is replaced

```text
t0: Service notes-api, replicas=1
    Task #1 → node-a, container abc, mounts /data

t1: node-a is drained, loses connectivity, or task crashes

t2: Swarm manager enforces replicas=1
    Task #1 is no longer desired Running
    Task #2 → node-b, container xyz (if node-b is eligible)

t3: node-b mounts storage per service spec
    If source is local volume "notes-data":
    Docker on node-b creates/uses node-b's local volume "notes-data"

t4: New container starts; app reads /data
    /data contents come from node-b's volume,
    not bytes previously written on node-a.
```

Swarm creates replacement tasks for many reasons: failures, node drains, updates, scaling, constraint edits, or spec changes. **Never build data durability assuming a task stays on one node forever** unless you explicitly constrain placement and accept the availability trade-off.

### 1.3. `Running` ≠ `ready` ≠ `data intact`

`docker service ps` reports scheduling state history. A `Running` container might be:

- Running on a **different node** against an empty database volume.
- Running a process that cannot connect to its database.
- Using a freshly initialized named volume lacking old records.
- Serving stale content or missing user uploads.
- Receiving traffic via the routing mesh while failing business requirements.

**Proof of durable data** requires **verified read/write checks** against the right storage backend plus tested recovery—not just seeing a running container.

## 2. Different data locations face different fates on node moves

Before asking “will Swarm lose my data?”, classify where bytes live.

| Storage location | Survives recreate on **same node**? | Automatically available on **other node**? | Suitable for |
| --- | --- | --- | --- |
| Container writable layer | **No**; old container's layer is discarded | **No** | Disposable scratch/temp state |
| `tmpfs` | **No** after mount lifecycle ends | **No** | Ephemeral scratch/in-memory secrets per backend |
| Image read-only layers | Pullable again via same digest | Pullable, **contains zero runtime writes** | Immutable code and static assets |
| Named volume (`local` driver) | **Yes**, if volume remains intact | **No automatic old-node data** | Single-node state, node-local cache |
| Host path bind mount | Yes, if host source persists | **No**, unless path is provisioned identically on target node | Host-specific config/data |
| Named volume via shared/network driver | Depends on driver and lifecycle | **Possible** if all nodes share the backend per policy | Multi-node shared data needs |
| Swarm cluster volume (supported driver) | Depends on plugin/access semantics | **Conditionally**, not replicated by Swarm itself | Storage orchestrated via cluster volume plugins |
| External managed database | DB lives outside web/API tasks | **Yes**, if endpoint/network/auth work | Transactional/HA state managed by DB tier |
| Object storage / remote API | Data lives outside task nodes | **Yes**, per external consistency/availability | Uploads, artifacts, blobs |
| Application/DB replication | Depends on DB cluster and failover | **Conditionally**, per replication lag/quorum | Multi-node stateful topologies |

**Note:** “Possible” above does not promise RPO=0, automatic failover, or safe concurrent multi-writer access. Each backend defines its own contract for ownership, replication, latency, consistency, quorum, fencing, locking, backups, and disaster recovery.

### 2.1. Container writable layers are never durable storage

If a service writes uploads to `/app/uploads` with **no mount** there, bytes land in the task container's writable layer. When Swarm creates a replacement task, the old layer never re-attaches; once removed, those uploads vanish from supported paths.

Therefore **never** rely on `docker commit` or `docker export` to back up uploads or databases as an HA pattern. Mount proper storage beforehand.

### 2.2. Identical container paths do not prove shared storage

Consider two nodes:

```text
node-a: local volume "shop-data" -> container /data
node-b: local volume "shop-data" -> container /data
```

Both containers see `/data`. Yet Docker daemons on `node-a` and `node-b` maintain **independent volume stores**. Matching container paths, matching volume names, and even identical host mountpoints like `/var/lib/docker/volumes/shop-data/_data` **do not make them the same filesystem**.

Never treat `/data`, volume names, or local `Mountpoint` paths alone as proof of **same backing storage**.

### 2.3. Networking and storage are separate planes

Swarm overlay networking connects tasks across hosts with DNS discovery and routing. It never supplies NFS, block replication, or cluster filesystems. A task on `node-b` can reach a task on `node-a` over TCP, yet **cannot directly read** `/srv/data/order.db` off `node-a`'s disk.

```mermaid
flowchart TB
  O["Overlay network<br/>service discovery + packets"] --> A["Task on node-a"]
  O --> B["Task on node-b"]
  A --> L1[("node-a local disk")]
  B --> L2[("node-b local disk")]
  A -. "Overlay network never creates<br/>automatic storage replication" .- L2
```

Consequence: **load balancing** API replicas helps stateless tiers; **data durability** must be engineered at the storage/DB/object-store tier.

## 3. Local named volumes: same name, different node, different data

Docker's `local` volume driver is the common default when declaring `--mount type=volume` without specifying another driver. When a Swarm task schedules onto a node, Docker Engine **on that node** fulfills the mount. If no local volume of that name exists there yet, Docker creates a fresh empty one per spec.

### 3.1. Simple example

```bash
# CONFIG ILLUSTRATION ONLY - do not run directly on a production swarm.
docker service create \
  --name demo-state \
  --replicas 1 \
  --mount type=volume,source=demo-state-data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'
```

First task runs on `node-a`:

```text
node-a:
  Docker daemon A
  local volume "demo-state-data"
      /data/record.txt = "data-from-a"

node-b:
  Docker daemon B
  no volume "demo-state-data" yet
```

If replaced onto `node-b`, daemon B creates a **brand-new empty `demo-state-data` volume** lacking `record.txt`. If `node-b` **already held** a volume with that name, the task sees **node-b's pre-existing contents**, potentially stale, divergent, or sensitive if ownership was mismanaged.

### 3.2. Why doesn't Swarm “copy volumes” with tasks?

The scheduler knows service specs, nodes, and desired replicas, yet **has no built-in mechanism** to quiesce writes on local volume A, take a consistent snapshot, stream bytes to B, validate transactions, and mount before starting the replacement task. The `local` driver is strictly host/daemon-scoped.

Stateful data replication must address:

- **Snapshot consistency:** are transactions or WALs actively flushing?
- **Sync model:** snapshot copy, block replication, app replication, or object store?
- **RPO:** how much data loss is tolerable?
- **RTO:** how fast must recovery finish?
- **Split-brain/fencing:** can two nodes both believe they are the primary writer?
- **Identity:** who may read/write volumes and hold encryption keys?
- **Placement:** can the target node reach backing storage with plugins, networks, and ACLs ready?

Swarm cannot infer the consistency rules of PostgreSQL, MySQL, SQLite, Redis, Elasticsearch, or custom app filesystems.

### 3.3. Single-replica vs. multi-replica scenarios

| Service config | What actually happens with local volume `data` |
| --- | --- |
| `replicas=1`, task on `node-a` | One task accesses `node-a`'s local volume `data` |
| Task recreates **on `node-a`** | Re-attaches `node-a`'s `data` volume and sees previous writes |
| Task recreates **on `node-b`** | Attaches/creates `node-b`'s `data` volume; **never receives `node-a`'s bytes** |
| `replicas=3` across 3 nodes | Spawns **three separate local volumes** sharing one name |
| `replicas=3`, 2 tasks on `node-a` | Both tasks mount **the same local volume `data`** on `node-a` |
| `node-a` returns after outage | Volume A may still sit intact; **never auto-merges** with B's writes |

Two tasks writing concurrently into one local volume on the same host risk **race conditions and corruption** unless the app explicitly supports multi-writer locking. Conversely, tasks on separate hosts writing separate volumes cause **data divergence**. Raising replicas solves neither.

### 3.4. Volumes outlive `service rm`, yet aren't immortal

Docker volumes outlive tasks and services. `docker service rm` removes the service and its tasks, **leaving node-local named volumes intact**. Data can still be lost via:

- Operators running `docker volume rm` or `docker volume prune` on the data-holding node.
- Disk, host, or VM failure.
- Storage backend corruption without valid backups.
- Application logic bugs, accidental deletes, ransomware, or bad migrations.
- Colliding volume names mounted by unrelated workloads.

Named volumes **decouple data from container lifecycles**, not from host or cluster failures.

### 3.5. Separating volume names from storage owners

In Docker Stack, volume names may receive stack prefixes depending on `external`/`name` fields and Engine version, yet the **daemon and volume driver** still decide placement. Never guess volume names solely from stack names; inspect `.Mounts.Name`/`Source` on the container on the **executing node** alongside `docker volume inspect` there.

Questions to verify:

```text
Which node runs the task?
What is the actual volume name?
What is the volume driver and scope?
Is backing storage local to the host or shared?
Does any other instance mount the same resource?
Where did the previous task run, and does its volume still exist?
Does the new volume genuinely hold the right dataset/version/transactions?
```

Never declare data “permanently wiped” merely because a new task on B sees an empty volume. Volume A **may still exist intact on A**, simply unmounted or un-restored.

## 4. Bind mounts: the host path must exist on the selected node

A **bind mount** maps a specific host path into a container:

```bash
# Architectural illustration - do not run on nodes lacking prepared source paths.
docker service create \
  --name demo-files \
  --mount type=bind,source=/srv/app/files,target=/data \
  --replicas 1 \
  busybox:1.36 sh -c 'sleep 3600'
```

`source=/srv/app/files` resolves on the **host where the scheduler places the task**, not on the laptop running `docker service create` against a remote daemon. The target node must have that directory pre-created with proper ownership/permissions. Per Docker Docs, Swarm service bind-mount sources must exist on every eligible node; otherwise tasks **fail to start** due to missing or unmountable paths.

### 4.1. Same absolute path across two hosts, different data

```text
node-a: /srv/app/files -> disk A -> invoices/2026-11.csv
node-b: /srv/app/files -> disk B -> invoices/2026-10.csv
```

Identical `/srv/app/files` path strings **never prove** shared storage. If backed by separate local disks, rescheduling onto `node-b` serves stale files.

Conversely, if `/srv/app/files` on both hosts mounts the **same verified NFS export**, both see the same bytes—thanks to **NFS/storage infrastructure**, not Swarm. Evaluate consistency, partitions, mount errors, performance, locking, ACLs, backups, and NFS HA separately.

### 4.2. Why never auto-create empty host directories on failover?

For a database, if `node-b` lacks `/srv/db/data`, silently running `mkdir -p` and starting PostgreSQL initializes a **brand-new empty database cluster**. The service shows `Running` while returning missing data.

Safer services implement:

- **Storage readiness gate:** confirm dataset identity/UUID before starting.
- **Node eligibility:** permit scheduling only on nodes with verified storage provisioning.
- **Liveness/readiness:** validate DB/application state rather than directory existence alone.
- **Recovery plan:** fail closed (stay unready) when data is missing rather than silently accepting new writes.

`test -d /srv/db/data` **never proves** a database restored properly—the directory could be empty or stale.

### 4.3. Host mount security

Bind sources depend on permissions, ACLs, SELinux labels, rootless/userns mappings, NFS root-squash, and mount options. Moving nodes can trigger `permission denied` even with identical images and `USER` settings. Check ownership on the **new node**, rather than chmodding Docker data-root or running `--privileged`.

When multiple nodes share bind-mount conventions, enforce **IaC provisioning and conformance checks** across all eligible nodes—verifying filesystem identity, owner/mode, mount status, encryption, and backups. Never bind-mount `/` or the Docker socket to “share data.”

## 5. What Swarm Raft actually stores: cluster state, not data volumes

Swarm managers use **Raft consensus** to replicate cluster control metadata: node membership, desired services/tasks, and Swarm configuration objects. Raft lets surviving managers keep orchestrating when a leader fails **if quorum holds**. It **never creates a distributed filesystem** or replicates worker database volumes.

```mermaid
flowchart TB
  M1["Manager 1"] <-->|"Raft cluster metadata"| M2["Manager 2"]
  M2 <-->|"Raft cluster metadata"| M3["Manager 3"]
  M1 <--> M3
  M2 --> S["Scheduler: enforces desired tasks"]
  S --> W1["Worker A<br/>app task + local data A"]
  S --> W2["Worker B<br/>app task + local data B"]
  W1 -. "No automatic app data replication<br/>from manager Raft" .- W2
```

### 5.1. Manager quorum vs. application data quorum

Three managers can lose one manager and retain **orchestration quorum**, yet if a database sits solely on `worker-a` and its local disk dies, **Raft manager quorum cannot recover a single database row**.

Conversely, a 3-node replicated database cluster keeps application data quorum even if Swarm managers lose quorum—though scheduling new updates pauses while existing containers continue serving.

| Aspect | Swarm managers / Raft | Database / storage cluster |
| --- | --- | --- |
| Consistent state | Cluster control-plane metadata | App records, files, transactions |
| What is replicated? | Manager Raft log/state | Data replicas, WALs, blocks, files |
| What does quorum protect? | Raft leader & management decisions | Data writes / leader election per DB engine |
| Guarantees task data on new node? | **No** | Only if replication/failover is designed and working |
| Backup requirements | Swarm manager state recovery per Docker Docs | Dedicated app/DB-consistent backups |

### 5.2. Secrets and configs never replace persistent app data

Swarm **secrets** and **configs** deliver configuration files to authorized service tasks. Never store database files, uploads, user content, or WALs in them—they have size limits, immutability, rotation, and permission models built for config, not databases or volume replication.

Seeing a replacement task receive its secret again never proves it retained previous **business state**. Keep **control plane** and **data plane** distinct.

## 6. Shared storage and volume drivers in Swarm

For a replacement task on `node-b` to access state previously written on `node-a`, nodes need a **valid storage path** to the same dataset or an up-to-date replica. Docker Engine never provides that automatically just because a service declares a `volume`.

### 6.1. Local driver vs. shared volume drivers

| Option | Where data lives | Accessible from another node? | Risks to engineer around |
| --- | --- | --- | --- |
| Default `local` driver per host | Each Docker daemon's local disk | No (not automatically) | Per-node fragmentation; failover hits blank volume |
| `local` driver configured with NFS/CIFS mount options | Network filesystem on file server | Yes, if pointing to **same export/share** | Network FS HA, ACLs, locking, consistency, root-squash |
| External Docker volume plugin | Provided by storage plugin/backend | Depends on driver and per-node setup | Plugin availability, credentials, attach/mount semantics |
| Swarm **cluster volume** via supported driver | Volume managed by Swarm + plugin backend | Conditionally per scope/sharing/driver | Provisioning, access modes, attach/fencing, plugin maturity |
| Replicated database | DB nodes manage log/data copies | Yes, while DB replication works | Leader election, WAL/sync, split-brain, latency |
| Managed DB / object storage | External service outside Swarm | Per network/identity/backend availability | Vendor/zone dependencies, RPO/RTO, API semantics |

Note: **even a volume driver reporting `Scope=global` or multi-host access never proves replication, transactional consistency, or safe concurrent writes.** Both the driver interface and backing storage must honor the application's contract.

### 6.2. Docker volume plugins

Swarm services can specify a volume driver and options; whichever node schedules the task **must have that plugin/driver installed and authorized**:

```bash
# ILLUSTRATIVE SYNTAX; driver and options are placeholders.
# Never run without verifying the real plugin and storage backend.
docker service create \
  --name example-state \
  --replicas 1 \
  --mount type=volume,source=shared-state,target=/data,volume-driver=VENDOR_DRIVER \
  example/app:1.0
```

If `node-b` lacks the plugin or backend credentials, tasks fail at mount/provisioning. If misconfigured so the plugin provisions a **separate** dataset per node, you suffer the same split-data problem despite using a plugin.

Plugin checklist:

- Plugin installed and enabled on **every eligible node**?
- Driver supports node OS, CPU arch, storage backend, and Engine version?
- Does volume name/ID map to **one shared backend dataset** rather than per-host?
- Are `ReadWriteOnce`, `ReadWriteMany`, sharing, and fencing enforced genuinely?
- On abrupt node crash, does the backend detach/reattach safely before writer B starts?
- Are plugin credentials, secret rotation, network access, and audit logs secured?
- What are backup, snapshot, consistency, encryption, disaster recovery, and failure-domain boundaries?
- How many workloads break during plugin upgrades/outages, and can you roll back?

**Never hardcode raw volume-driver credentials into images, Compose Git repos, or Docker logs.** Driver options often surface in service/volume inspect metadata; manage credentials via supported secure backends.

### 6.3. Swarm cluster volumes are conditional, not magic

Supported Docker Engine versions expose **cluster volume options** (`scope`, `sharing`, `availability`, `group`, capacity requirements) via `docker volume create`, including `--sharing` modes `none`, `readonly`, `onewriter`, `all`, and `single`/`multi` scopes.

**However:** running `docker volume create --scope=multi --sharing=onewriter` against the standard `local` driver will not create distributed storage across hosts. You need a **compatible cluster volume driver/plugin** implementing those semantics; the flags declare access contracts, never conjuring networked disks or DB replication.

Key terms:

- `onewriter`: backend enforces single-writer access per contract; **does not provide** transaction-consistent DB failover by itself.
- `readonly`: multiple readers per driver/semantics; unsuitable for writable workloads.
- `all`: permits multi-writer storage mounts, yet apps still require **explicit concurrency/locking coordination**.
- `single`/`multi`: cluster volume scope specs; never infer data sync guarantees from the keyword alone.

Before production, test **attach on A then B, node crash, fencing, stale attachments, consistency, recovery time, and plugin restarts**. If plugins lack maturity or support on your Swarm/OS version, prefer external DBs or native DB replication.

### 6.4. NFS/SMB shares files, yet needs an HA backend

NFS/SMB/CIFS provide networked file access when configured cleanly across nodes mounting the **same export/share**. Still ask:

- Is the NFS server or NAS itself HA/replicated, or a **single point of failure**?
- How are UID/GID mapping, NFS root-squash, SMB credentials, ACLs, and SELinux handled?
- Do network drops or stalled I/O cause hung tasks or stale file handles?
- Do filesystem locking, client caching, close-to-open semantics, and `fsync` durability match app needs?
- Do multiple writers edit concurrently, and does the app support that?
- Are storage snapshots/backups **consistent with active DB writes**?
- Is data encrypted in transit and at rest with strict network ACLs?

**Specifically:** never host PostgreSQL data directories or write-heavy SQLite databases on NFS merely because “both nodes see `/data`” without verifying exact DB and NFS implementation guarantees. Concurrent independent DB servers writing to one data directory corrupt data.

### 6.5. Block storage reattach is not replication

Managed block volumes typically attach to **one node at a time**, detaching/reattaching when tasks relocate. That works for single-writer apps when supported, yet:

- Detach/reattach takes time and depends on storage APIs, networking, and availability zones.
- A partitioned old node may still hold buffered writes; **fencing** must finish before a new writer starts.
- Cross-AZ attachment is often unsupported, capping availability within one zone.
- Replication, snapshots, and backups belong to the **storage backend**, not Swarm task relocation.

For databases, reattaching a block volume never replaces transaction crash recovery or leader election. Ensure **right dataset identity and zero dual-writers**.

## 7. Proven architectural patterns

Design storage around **data durability and availability requirements**, never by guessing “how many `replicas` to set.”

### 7.1. Pattern A — Stateless services with state outside Swarm

```mermaid
flowchart LR
  LB["Swarm VIP / routing mesh"] --> API1["API task, node-a"]
  LB --> API2["API task, node-b"]
  LB --> API3["API task, node-c"]
  API1 --> DB[("Managed/replicated DB")]
  API2 --> DB
  API3 --> DB
  API1 --> OBJ[("Object storage / blob API")]
  API2 --> OBJ
  API3 --> OBJ
```

Usually the cleanest architecture for web/API tiers:

- API tasks keep **zero durable business state in writable layers**.
- Uploads go to object storage; records live in a DB tier with dedicated HA/backups.
- Ephemeral caches or temp files stay in node-local volumes/`tmpfs` **only if disposable**.
- Endpoints, IAM, TLS, egress, retries/backoff, and pooling work identically across nodes.
- When a task moves to a new node, it **connects to the same backends** without copying local volumes.

**Limitation:** external DBs and object stores still face outages; design RPO/RTO, consistency, backups, and network segmentation. Stateless apps make task relocation easy without magically making backends HA.

### 7.2. Pattern B — Single-node state pinned by placement constraint

A small stateful service can be **pinned** to the node holding its local volume, accepting downtime until that node or data recovers if it fails.

```text
Node-a: original data volume
  ↑
Swarm service replicas=1
  placement constraint strictly for node-a (or verified storage node)
```

Pros: simple and prevents booting a blank DB on another node. Cons: **zero automatic failover** if storage isn't reachable elsewhere. Draining `node-a` keeps the task `Pending` safely rather than serving empty state.

**This is a controlled trade-off**, never multi-node HA. Maintain off-host backups and a tested recovery procedure to restore onto another node.

### 7.3. Pattern C — Shared storage with a single writer

A workload can use a network/cluster volume enforcing **single-writer attach, detach/reattach, and fencing**, allowing replacement tasks to resume on another node.

```text
Node A task (writer) ── mount ──┐
                                ├── Single dataset managed by storage backend
Node B task (replacement) ─────┘

Condition: A and B never write concurrently;
storage/cluster must enforce ownership and fencing.
```

If the backend fails to block concurrent writes during partitions, **split-brain** occurs. Node crashes still trigger filesystem/app recovery rather than guaranteed zero downtime.

### 7.4. Pattern D — Database/application-level replication

A database cluster runs primary/replicas or consensus replication natively. Each DB node keeps its **own separate data volume**, syncing via WAL/replication protocol—never two PostgreSQL masters sharing one directory:

```mermaid
flowchart LR
  APP["API tasks on Swarm"] --> PROXY["DB proxy / stable endpoint"]
  PROXY --> P[("DB primary<br/>volume A")]
  P -->|"WAL / app replication"| R1[("DB replica B<br/>volume B")]
  P -->|"WAL / app replication"| R2[("DB replica C<br/>volume C")]
```

Requires leader election, fencing, promotion, WAL/slot retention, role health checks, RPO planning, and read/write routing. Swarm can launch the containers, yet **cannot tell which container is DB primary** just from `replicas=3`. For critical workloads, managed DBs or specialized DB orchestration reduce risk substantially.

### 7.5. Pattern E — Backup/restore recovery instead of instant failover

When hours of RTO and daily RPO are acceptable, run local storage on one node backed by **application-consistent off-host backups**, restoring cleanly onto a new node on failure. This is **disaster recovery**, not automatic HA.

Restore plans must include data + image digest + secrets + network/IAM + schemas + validation. Backups saved on the same disk/host offer zero protection against host loss.

### 7.6. Strategy selection matrix

| Use case | Preferred approach | Avoid |
| --- | --- | --- |
| Stateless API + DB | Managed/replicated DB + object storage | Storing uploads in API writable layers |
| File uploads/binary artifacts | Object storage or contracted shared FS | Identical `local` volumes expecting auto-sync |
| Single-node dev/test DB | Local volume + constraint, backups if needed | Claiming HA when the node fails |
| Production transactional DB | DB-native replication/managed HA + backup/PITR | Scaling `postgres` to 3 replicas over one dir |
| Rebuildable cache | `tmpfs`/node-local cache with graceful warmup | Over-engineering replicated storage unnecessarily |
| Single-writer app moving hosts | Cluster/shared volume with fencing/reattach + DR drill | Mounting shared block RW on two hosts at once |
| High-availability shared files | HA shared filesystem/backend with locking/consistency | Single unbacked-up NFS server claiming HA |
| Stateless batch workers | External queue/object store, idempotency/dedup | Saving job progress only in task layer |

## 8. Scheduling, node availability, and placement limits

Swarm managers place tasks using availability, resource reservations, placement constraints/preferences, and cluster health. Still, **the scheduler never verifies the dataset on a node is valid**. Combine placement with **storage preflight and app readiness**.

### 8.1. Placement constraints are mandatory rules

Suppose `node-a` has a dedicated local lab volume and gets labeled:

```bash
# EXAMPLE ONLY - replace LAB_NODE_A with an approved real node.
# node update edits cluster metadata; never run on production just to study.
docker node update --label-add storage.demo=local LAB_NODE_A
```

Restrict the service:

```bash
docker service create \
  --name demo-pinned \
  --constraint 'node.labels.storage.demo==local' \
  --replicas 1 \
  --mount type=volume,source=demo-pinned-data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'
```

**Critical warning:** if **multiple nodes** share `storage.demo=local`, this constraint **does not pin** the task strictly to `node-a`. Labels must reflect **true dataset availability**, not merely “has local disk.” For unshared local volumes owned by one host, bind via `node.hostname==NODE_A` or a unique controlled dataset-owner label.

**Node pinning prevents mounting the wrong node's volume**, without moving data across nodes. If that node drops, the service waits `Pending` until the node returns or data is restored elsewhere and constraints update.

### 8.2. Placement preferences are soft hints only

`placement.preferences` like `spread` distribute tasks across label values. This is a **soft preference**, never guaranteeing each task lands where its dataset lives. Nodes even lacking the spread label can still receive tasks per scheduler logic.

Illustrative YAML:

```yaml
deploy:
  placement:
    preferences:
      - spread: node.labels.zone
```

Great for spreading stateless apps across zones, **insufficient** for single-writer local-volume DBs. Pair hard constraints with storage readiness for stateful rules.

### 8.3. `Active`, `Pause`, `Drain` control tasks, never disks

| Node availability | General scheduling behavior | Moves local data? |
| --- | --- | --- |
| `Active` | Can accept new service tasks | No |
| `Pause` | Rejects new tasks; existing tasks continue | No |
| `Drain` | Stops Swarm service tasks on node and reschedules on eligible nodes | **No** |

During maintenance, `docker node update --availability drain NODE_A` stops stateful tasks on A and may recreate them on B if constraints allow—leaving local volume data behind on A.

**Never run `drain` in production to test data resilience** without backups, app quiescing, storage migration, or verified shared backends. It impacts all Swarm tasks on that node.

### 8.4. When an old node returns, Swarm doesn't necessarily rebalance

Docker Docs note Swarm **never forces running tasks back onto newly rejoined nodes** solely to balance counts:

```text
node-a disconnects → replacement task starts on node-b
node-a recovers    → task on node-b keeps running on node-b
```

If A holds stale data while B accepted new writes, **two datasets have diverged**. Never blindly “move the task back to A” or `rsync` live directories. Reconcile using backups/replication/app recovery after establishing the **source of truth**.

### 8.5. `docker service update --force` is not a data migration tool

`docker service update --force SERVICE` forces task replacement even without spec changes, typically for forced restarts/rolling updates. It **can disrupt service** and places new tasks per scheduler/constraints without copying old volume data.

Use only in **dedicated synthetic-data labs** or approved runbooks after confirming storage sources—never to “fix an empty DB” without knowing where tasks live.

## 9. Configuring Swarm services and Docker Stacks with data-aware placement

### 9.1. `docker service create --mount`: volume names are not cluster-wide

Host-scoped **local volume** example:

```bash
# Lab or post-storage-plan use only.
docker service create \
  --name notes_state \
  --replicas 1 \
  --constraint 'node.hostname==LAB_NODE_A' \
  --mount type=volume,source=notes_state_data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'
```

`node.hostname==LAB_NODE_A` is a placeholder; **do not run** before substituting a real name from `docker node ls` and confirming your daemon. If `LAB_NODE_A` doesn't exist or is drained, tasks stay `Pending`—that is **not a lost-volume bug**.

Changing the constraint to B while keeping `source=notes_state_data` creates a separate volume of the same name on B. Inspect on **each node** rather than inferring from the service spec.

### 9.2. Docker Stack/Compose: `deploy` governs scheduling

`stack.yml` example **for analysis**, using placeholder image and synthetic node label:

```yaml
version: "3.8"

services:
  file-worker:
    image: example/file-worker:1.0
    volumes:
      - filedata:/var/lib/worker
    deploy:
      replicas: 1
      placement:
        constraints:
          - node.labels.dataset.worker==ready
      restart_policy:
        condition: on-failure

volumes:
  filedata:
    driver: local
```

`dataset.worker==ready` narrows eligible nodes for the scheduler, yet if multiple nodes share that label with the **`local` driver**, data **is not shared**. `ready` must reflect **true backend dataset identity**, never a vague HA wish.

CLI deploy:

```bash
# ILLUSTRATIVE SYNTAX ONLY; never run on production or placeholder images.
docker stack deploy -c stack.yml labstack
```

`docker stack deploy` is a cluster management command executed on a manager (or manager context). Per Docker Docs, **Stack deploy uses a legacy Compose file v3 subset**, lacking full compatibility with modern Compose Specification features. Unsupported keys may be ignored—**check warnings and inspect live service specs** rather than assuming `docker compose up` parity.

### 9.3. `docker compose up` does not deploy Swarm services

`docker compose up` manages containers on the targeted Docker daemon/context. It **does not schedule tasks across Swarm** just because Swarm mode is active.

| Command | Primary target | Storage implication |
| --- | --- | --- |
| `docker run` | Standalone container on one Engine | Local mounts on chosen daemon |
| `docker compose up` | Local Compose project on chosen Engine | Containers/volumes on one daemon; no Swarm scheduling |
| `docker service create` | Swarm service/task scheduling | Mounts resolve on the **task-executing node** |
| `docker stack deploy` | Group of Swarm services from stack file | Mounts/resources follow Swarm stack semantics |

Audit **paths, volumes, secrets, networks, image registries/digests, health/updates, and data lifecycles** before moving single-host Compose apps to multi-host Swarm.

### 9.4. `deploy.replicas` does not turn a database into a cluster

```yaml
# ANTI-PATTERN: not a valid PostgreSQL HA configuration.
services:
  db:
    image: postgres:17-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data
    deploy:
      replicas: 3
volumes:
  dbdata: {}
```

Three PostgreSQL replicas can end up:

- Across three nodes with **three independent local `dbdata` directories** lacking logical replication.
- Co-located on one node writing into **one local data directory**, corrupting files.
- Writing concurrently into a shared volume driver without ownership/fencing.

**Never deploy this anti-pattern.** DB HA requires a DB-native topology/controller/managed service with **independent data directories**, primary/replica coordination, and split-brain protection.

### 9.5. Stack volume naming does not equal a shared dataset

Stack-created volumes often carry stack prefixes depending on `external`/`name` and Engine version, yet even when every node displays `labstack_filedata`, driver `local` remains **node-scoped**. Declaring:

```yaml
volumes:
  filedata:
    driver: local
```

never means “Swarm creates one cluster-replicated volume.” Shared storage requires an explicit **multi-node driver/backend** verified across nodes.

### 9.6. Images/registries and data are separate concerns

When tasks relocate, the target node must pull the matching image digest. Missing registry access fails tasks before volume mounts happen. Conversely, successful image pulls and running containers can still attach **empty data**.

Preflight **image provenance/digest**, node platform, volume identity, secrets/IAM, networking, and readiness together. Avoid floating `latest` tags on stateful DB workloads where accidental major-version bumps break existing data directories.

## 10. Inspecting task placement and actual storage sources

Run these commands only on **Swarm clusters you are permitted to inspect**. `docker service`/`docker node` normally require manager privileges. Full inspect outputs can leak endpoints, env credentials, and mount paths—filter strictly to needed fields.

### 10.1. Start from a manager

```bash
docker context show
docker info --format 'Swarm={{.Swarm.LocalNodeState}}'
docker node ls
docker service ls
docker service ps --no-trunc SERVICE_NAME
```

In `docker service ps`, read `NAME`/slot, `NODE`, `DESIRED STATE`, `CURRENT STATE`, `ERROR`, and historical replaced tasks. Task IDs change on recreation even while slots keep logical names.

### 10.2. Read the service spec before explaining data behavior

```bash
docker service inspect SERVICE_NAME --pretty

docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Mounts}}'

docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.Placement}}'
```

These show **desired** mounts and placement, not actual data on disk. JSON shape varies by version or stays empty if no mounts exist.

### 10.3. Connect to the node actually running the task

After identifying `NODE` from `service ps`, connect to **that node's Docker daemon via authorized channels**. Never assume `docker ps` on a manager lists containers across remote workers.

```bash
# Run on the verified NODE daemon:
docker ps --filter label=com.docker.swarm.service.name=SERVICE_NAME

docker container inspect CONTAINER_ID \
  --format '{{json .Mounts}}'

docker volume ls
docker volume inspect ACTUAL_VOLUME_NAME
```

In container `.Mounts`, `Type`, `Name`, `Driver`, `Source`, `Destination`, and `RW` identify exact mounts. For `local` volumes, `Source` points to a **node-local directory**; matching paths on two hosts never prove shared storage.

### 10.4. Inspect `node-b` separately

If a task moved from A to B, inventory **both nodes** where accessible and authorized:

| Check | Node A (previous) | Node B (new) |
| --- | --- | --- |
| Matching volume name exists? | Yes/no | Yes/no |
| Volume driver/scope | `local` or plugin | `local` or plugin |
| Mountpoint/backend ID | A | B |
| Data fingerprint/version | Check via app/DB tool | Check via app/DB tool |
| Last write timestamp / tx ID | Per app/DB | Per app/DB |
| Other services mounting it? | Inspect mounts | Inspect mounts |
| Backup/restore record | Yes/no | Yes/no |

Never run `ls -la /var/lib/docker/volumes/...` assuming permission to edit/delete Docker-managed directories directly. Use Docker volume APIs and **application-level checks**—system identifiers, cluster IDs, schema versions, and transaction checkpoints rather than raw byte sizes.

### 10.5. Limitations of `docker service logs`

```bash
docker service logs --tail 100 SERVICE_NAME
```

Works when supported by the logging driver and mode. It **does not replace** storage plugin logs, node Docker daemon logs, NFS server logs, cloud disk API events, or database WALs. Mount failures hint via `docker service ps --no-trunc`, yet often need node/driver logs to pinpoint.

## 11. Lab A — Task recreated on the same node retains local volume data

This first lab **requires only one node**. It proves a `local` named volume outlives container/task recreation when the replacement task lands **on the same Docker host**. All files are **synthetic data**; no databases, host bind mounts, or privileged containers are used.

### 11.1. Prerequisites

- A dedicated **lab Swarm** (a single authorized manager suffices). Never run `docker swarm init`/`leave` on production nodes to practice.
- Linux Docker Engine/worker able to pull `busybox:1.36`. Avoid unauthorized production Docker Desktop profiles or remote contexts.
- Ensure volume `swarm10_a_data` and service `swarm10_a` do not already exist.
- Run `docker service ...` via **manager context**; run `docker ps`/`docker exec` on the **task-executing node**.

Manager preflight:

```bash
docker context show
docker info --format 'Swarm={{.Swarm.LocalNodeState}}'
docker node ls
docker service ls
```

Pick an **eligible lab node** and record its exact hostname:

```bash
# Replace with an actual hostname from your lab's docker node ls.
LAB_NODE_A=lab-worker-a
```

Do not leave `lab-worker-a` literal if that node doesn't exist. On node A, run `docker volume ls --filter name=swarm10_a_data` to confirm the volume name is unclaimed, and check `docker service ls` on the manager for `swarm10_a`.

### 11.2. Create a service eligible solely on node A

On manager:

```bash
docker service create \
  --name swarm10_a \
  --replicas 1 \
  --constraint "node.hostname==$LAB_NODE_A" \
  --mount type=volume,source=swarm10_a_data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'
```

Verify placement:

```bash
docker service ps --no-trunc swarm10_a
docker service inspect swarm10_a \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Mounts}}'
```

**Proceed only** once one task is `Running` on node A. If `Pending`, inspect `service ps --no-trunc` for pull, constraint, or capacity errors instead of loosening constraints blindly.

### 11.3. Write a marker to the volume on A

On **node A's daemon**, find the service container:

```bash
docker ps --filter label=com.docker.swarm.service.name=swarm10_a
```

Substitute the real ID for `CONTAINER_ID_A`:

```bash
docker exec CONTAINER_ID_A sh -c \
  'printf "persisted-on-node-a\n" > /data/marker.txt; cat /data/marker.txt'

docker container inspect CONTAINER_ID_A \
  --format '{{json .Mounts}}'

docker volume inspect swarm10_a_data \
  --format 'Name={{.Name}} Driver={{.Driver}} Scope={{.Scope}}'
```

Expect `.Mounts` to list `Type=volume`, `Destination=/data`, and `Name=swarm10_a_data` under the local driver; the marker is purely synthetic text.

### 11.4. Force recreation of the lab service

On the manager, **targeting only this lab service**:

```bash
docker service update --force swarm10_a
docker service ps --no-trunc swarm10_a
```

`--force` forces task recreation; **never use it to validate production volumes**. Wait for the replacement task to reach `Running` on node A and note its **new task/container IDs**. On node A, grab the new container ID:

```bash
docker ps --filter label=com.docker.swarm.service.name=swarm10_a
```

Substitute `NEW_CONTAINER_ID_A`:

```bash
docker exec NEW_CONTAINER_ID_A cat /data/marker.txt
```

**Expected output:** `persisted-on-node-a`. Data survived because **local named volume `swarm10_a_data` stayed on the same node**, not because Swarm copied the old container's writable layer.

### 11.5. Why isn't this HA yet?

Lab A used a **hard constraint** pinning the task to node A. That kept the local volume attached across replacements while tying availability to node A's survival. If node A fails, the service stays `Pending` with zero spare node holding the **same data**.

You proved **persistence across task replacement on one node**, not cross-node data mobility, host-failure recovery, or zero data loss.

### 11.6. Safe cleanup

On manager, after confirming service ownership:

```bash
docker service inspect swarm10_a --pretty

# Remove strictly the lab service you created.
docker service rm swarm10_a
```

Named volume `swarm10_a_data` **remains** on node A. Verify with `docker volume inspect` on A rather than running `volume prune`. If ready to delete the dummy volume:

```bash
# Final step only after verifying owner/backups:
# docker volume rm swarm10_a_data
```

Leaving the volume for later inspection is fine too. Never run `docker system prune` to remove unscoped test resources.

## 12. Lab B — Task moves A → B, local volume does not follow

Lab B requires **at least two Linux Swarm nodes** A and B inside an **isolated test Swarm**. The goal isn't building an HA cluster, but demonstrating two nodes can hold **same-named local volumes with different bytes**.

### 12.1. Strict safety prerequisites

- Never use production or staging clusters with real state; never drain nodes running other workloads.
- Both nodes must be `Ready` and `Active`, able to pull `busybox:1.36`, with proper Docker CLI access.
- Neither node already has local volume `swarm10_b_data`, and the manager has no `swarm10_b` service.
- Use the default **local driver**—no preconfigured NFS mounts or shared plugins.
- Have manager access to change constraints and **per-node access** for `docker exec`/inspect.

On manager:

```bash
docker context show
docker node ls
docker service ls
```

On **both nodes A and B independently** (not just the manager):

```bash
docker volume ls --filter name=swarm10_b_data
```

If that volume already exists, **never continue with that name** or delete it; pick a fresh prefix for the whole lab. If B lacks capacity/eligibility, diagnose node availability first.

### 12.2. Start the task on A first

On manager, set real node hostnames:

```bash
LAB_NODE_A=lab-worker-a
LAB_NODE_B=lab-worker-b
```

Verify against `docker node ls`, then run:

```bash
docker service create \
  --name swarm10_b \
  --replicas 1 \
  --constraint "node.hostname==$LAB_NODE_A" \
  --mount type=volume,source=swarm10_b_data,target=/data \
  busybox:1.36 sh -c 'sleep 3600'

docker service ps --no-trunc swarm10_b
```

Confirm `Running` on **A**. On A, fetch the new container ID:

```bash
docker ps --filter label=com.docker.swarm.service.name=swarm10_b
```

Replace `CONTAINER_ID_A` with the real ID:

```bash
docker exec CONTAINER_ID_A sh -c \
  'printf "this-file-was-written-on-node-a\n" > /data/node-origin.txt'

docker exec CONTAINER_ID_A cat /data/node-origin.txt
docker volume inspect swarm10_b_data
```

If writing the marker fails, debug on A before moving nodes—**do not** move nodes prematurely and blame data loss.

### 12.3. Switch placement constraint to node B (lab service only)

On manager:

```bash
# Triggers task replacement; NEVER run against a production DB.
docker service update \
  --constraint-rm "node.hostname==$LAB_NODE_A" \
  --constraint-add "node.hostname==$LAB_NODE_B" \
  swarm10_b

docker service ps --no-trunc swarm10_b
```

Wait for the replacement task to hit `Running` on **node B**. This is an **explicit placement constraint update**, not Swarm “copying storage” to B. If unscheduled, read `ERROR` and check images, permissions, and capacity without adding `--privileged` or broad host mounts.

### 12.4. Inspect the dataset on B

On **node B's daemon**:

```bash
docker ps --filter label=com.docker.swarm.service.name=swarm10_b
docker volume ls --filter name=swarm10_b_data
docker volume inspect swarm10_b_data
```

Replace `CONTAINER_ID_B` with the running container ID on B:

```bash
docker exec CONTAINER_ID_B sh -c '
  if test -f /data/node-origin.txt; then
    echo "UNEXPECTED: inspect storage; do not assume local isolation"
    cat /data/node-origin.txt
  else
    echo "EXPECTED: node-b local volume has no marker from node-a"
  fi
'
```

**Expected on a fresh local volume on B:** zero marker from A. B holds an **independent volume instance with the same name**. That is the lab's core proof.

If the marker appears on B, **do not claim Swarm replicated it**: you may actually be using shared storage, pre-existing test files, the wrong node/context, or an accidental shared remote mount. Inspect `.Mounts`, drivers, node identity, and sources carefully.

### 12.5. Verify volume A still retains the original marker

Although the old task on A stopped, its named volume remains. On **node A's daemon**:

```bash
docker volume inspect swarm10_b_data

# Read volume A safely with a temporary READ-ONLY container.
docker run --rm \
  --mount type=volume,source=swarm10_b_data,target=/data,readonly \
  busybox:1.36 cat /data/node-origin.txt
```

Expected: `this-file-was-written-on-node-a`. Data on A **did not vanish** when the task moved to B; it simply **was never attached on B**. That separates **data loss** from **data unreachable from the new placement**.

Production systems must confirm which dataset is authoritative before restoring or replicating—never blindly copy live files while a DB writes.

### 12.6. What if you also write on B?

On node B inside the running lab container, using dummy text only:

```bash
docker exec CONTAINER_ID_B sh -c \
  'printf "this-file-was-written-on-node-b\n" > /data/node-origin.txt'
```

Now both local volumes share **identical filenames** with **divergent contents**. This models **split datasets** after failover when both nodes accept independent writes. In production databases, such divergence rarely auto-merges cleanly.

### 12.7. Cleanup

On manager, after verifying owner:

```bash
docker service inspect swarm10_b --pretty
docker service rm swarm10_b
```

`swarm10_b_data` may now exist **on both nodes**. Each daemon manages its own volumes; `service rm` **never deletes cluster-wide volumes**. Clean dummy lab volumes independently on A and B once verified, never using `volume prune`:

```bash
# On node A, after confirming no needed data remains:
# docker volume rm swarm10_b_data
#
# On node B, after confirming no needed data remains:
# docker volume rm swarm10_b_data
```

Never run `docker swarm leave`, `node drain`, or broader cluster commands just to clean up a lab.

### 12.8. Comparing both labs

| Criterion | Lab A: recreate on same node | Lab B: move A → B |
| --- | --- | --- |
| New task placement | Node A | Node B |
| Docker local volume | Same instance on A | Separate instance on B |
| Marker written on A | **Still readable** | **Absent** on B |
| Old volume on A | Preserved | Preserved even after task left A |
| Proves data HA? | No | No; highlights Swarm's boundary |
| Next architectural step | Backups and redundancy per SLA | Shared/replicated storage or external DB |

## 13. Lab C — Designing failover for a stateful application

This is an **analytical design exercise** requiring no live Swarm cluster, database mutations, or node removals. It trains separating **task availability** from **data availability**.

### 13.1. Scenario

An invoicing system runs:

```text
Swarm: manager-1, manager-2, manager-3
Workers: worker-a, worker-b
Service: invoice-api (replicas=2)
Service: invoice-db (replicas=1)
Database: PostgreSQL 17
Mount: dbdata:/var/lib/postgresql/data
Volume driver: local (default)
```

Invoice `INV-100` is committed while the DB task runs on `worker-a`. `worker-a` loses power. With manager quorum intact, Swarm spawns a new DB task on `worker-b`, whose local `dbdata` volume lacks `INV-100`.

### 13.2. Design questions

1. Why couldn't manager quorum recover `INV-100`?
2. With `invoice-db` reporting `Running` on B, what data errors can the API hit?
3. If B bootstraps an empty database using identical database name, user, and password, why is the failure extra insidious?
4. Should the service stay `Pending` rather than booting a fresh empty DB cluster? Under what conditions?
5. When `worker-a` recovers holding `INV-100` while B accepted `INV-101`, how do you establish **source of truth**?
6. Propose three alternative architectures: managed DB; DB replication; backup/restore sized to RPO/RTO.
7. If using a single-writer shared block volume, what fencing and recovery steps are mandatory?
8. Which positive and negative tests prove database integrity after failover?

### 13.3. A recommended design

For transactional invoices, move `invoice-db` to **managed PostgreSQL or a dedicated PostgreSQL cluster with native replication/failover**. Keep `invoice-api` stateless on Swarm, connecting via TLS with least-privilege roles. The database tier owns WAL replication, PITR backups, and failover; Swarm schedules API tasks.

If forced to **run the DB inside Swarm**, build a proper DB failover controller/proxy, quorum/fencing, per-node data volumes, WAL/PITR backups, monitoring, and identity validation. `docker service scale invoice-db=3` **never replaces** that architecture.

### 13.4. Evaluation rubric

| Level | Evidence |
| --- | --- |
| Unsatisfactory | “Swarm saves data on every node via manager Raft” |
| Basic | Separates local volumes on A and B; refuses to equate `Running` with valid data |
| Proficient | Proposes pinning constraints or shared backends with backups and RPO/RTO |
| Strong | Chooses DB replication or managed storage with fencing and failover verification |
| Exemplary | Covers network partitions, stale writes, promotion, recovery, and negative tests |

## 14. Consistency, writer ownership, and split-brain

Worse than “the new node lacks files” is **two nodes accepting independent writes** or **two processes writing concurrently to one data directory**. Both tasks can report `healthy` while silently corrupting business state.

### 14.1. Separating three distinct failures

| Failure | Example | Consequence |
| --- | --- | --- |
| **Data unavailable** | Node B cannot reach volume A | Service fails/pends or needs restore |
| **Data divergence** | Node A and B hold separate local volumes both accepting writes | Forked datasets difficult to reconcile |
| **Concurrent corruption** | Two DB servers open one shared PostgreSQL data dir | File/metadata corruption |

A system can appear **available** yet **serve corrupted or split data** if healthchecks test only TCP ports or process liveness.

### 14.2. Network partitions complicate failover

If node A loses contact with Swarm managers, the DB process on A **may still be running**. The scheduler treats A as down and spawns a replacement task on B. If both writers reach **shared storage** or still serve clients, **split-brain** happens.

Single-writer stateful storage therefore requires:

- **Fencing / STONITH / leases** or backend-enforced exclusive attach—never merely “hoping A died.”
- **Leader election** at the DB/app/storage layer verifying write authority.
- **Quorum and generation/epoch/term** tokens rejecting stale leaders' writes.
- **Write barriers and crash recovery** per DB/filesystem semantics.
- **Idempotency/deduplication** on client retries after uncertain timeouts.
- **Stable endpoints** routing writes strictly to the active primary.

Swarm manager quorum never proves the old DB primary was fenced. Those consensus domains are **completely separate**.

### 14.3. Storage may permit multi-writer even when the app cannot

NFS, cluster filesystems, or `sharing=all` plugins can mount read-write across multiple containers simultaneously. Yet single-process file logic will shatter atomicity and locking guarantees.

Examples:

- Two API tasks writing one JSON file without locking overwrite each other.
- Concurrent SQLite writers require checking file locking, WAL mode, and network FS guarantees.
- Two PostgreSQL primaries **must never** open one shared data directory as “replication.”
- Concurrent queue workers need leases, ACKs, and idempotency—not a shared local progress file.

**Concurrent RW mount capability ≠ application multi-writer safety.**

### 14.4. RPO/RTO are measurable targets

- **RPO (Recovery Point Objective):** maximum tolerable data loss window (e.g., 5 minutes).
- **RTO (Recovery Time Objective):** maximum tolerable recovery downtime (e.g., 30 minutes).
- **Consistency target:** must every acknowledged `COMMIT` survive failover (strict read-after-write)?
- **Durability target:** must the system survive losing a process, a node, a disk, an AZ, or a region?

Swarm replicas answer none of these; storage, DB architecture, and tested backups provide the proof.

### 14.5. Never use `node.hostname` as leader election

Pinning a primary task to a data-holding node provides **placement safety** for single-node setups. Yet `node.hostname==node-a` cannot answer:

- Is `node-a` still the valid DB primary per replication state?
- Does it hold the latest committed transactions?
- Does `node-a` suffer disk corruption or split-brain?
- Were committed writes held exclusively on another replica?
- Did the replica catch up before promotion?

Real HA requires state-aware DB consensus/controllers, never static node labels standing in for term/epoch/replication quorums.

## 15. Backups, restores, RPO/RTO, and disaster recovery in Swarm

**Local volumes surviving task recreation** only cover **container-lifecycle durability**, not backups. Worker disks still die, and Swarm managers carry zero volume copies. Backups and tested restores are mandatory for stateful apps.

### 15.1. Backup plans must separate layers

| Layer | What to save and restore | What never to confuse |
| --- | --- | --- |
| Swarm cluster manager state | Manager Raft backups and cluster config per Docker procedures | Holds zero worker local DB rows |
| Service specifications | Image digests, mounts, placement, secret/config refs, rollout settings | Specs carry zero storage bytes |
| Image artifacts | Registry digests/provenance, multi-arch manifests | Images carry zero runtime DB records |
| Local named volumes | App-consistent data on the **exact worker node** | Same volume name on B is not a backup of A |
| Bind mounts | Host paths, data, and permissions on each eligible node | Copying path strings copies zero bytes |
| Shared/cluster volumes | Consistent snapshots/backups per vendor/driver | Storage replication doesn't prevent logical deletes |
| Databases | Logical/physical backups, WAL/PITR, roles/grants/extensions, restore tests | `docker volume inspect` is not a backup |
| Object storage | Versioning, replication, retention, encryption/IAM, recovery | Durable stores still suffer accidental deletions |
| Secrets/credentials | Secret manager/rotation/reprovisioning without leaking backups | Never put private keys in images/markdown |

### 15.2. Why copying raw live database directories is dangerous

Databases update multiple files, WAL segments, and metadata pages transactionally. Running `tar` or `cp -a` across a live DB directory **does not produce a transaction-consistent backup**. Even storage snapshots require **application consistency** or DB-verified crash consistency.

For PostgreSQL, use `pg_dump` for logical backups or `pg_basebackup` + WAL archiving/PITR for physical time-based recovery per your **PostgreSQL version** and role permissions. Never attach two PostgreSQL primaries to one volume just to simplify backups.

### 15.3. Backups must leave the failure domain

If backups of node A's local volume sit **on node A's disk**, losing that disk destroys both source and backup. Even cross-node storage replication sharing one rack or AZ fails during a rack/AZ outage.

Plan explicitly for:

- **Fault domains:** disk, host, rack, zone, region, credential compromise.
- **Off-host/off-site copies:** stored in an isolated failure domain with matching retention.
- **Encryption/IAM:** protect backups and access keys.
- **Immutable/versioned backups:** defend against accidental deletion and ransomware.
- **Restore rehearsals:** restore into isolated environments, validate records, and time recovery.
- **RPO/RTO monitoring:** alert on backup age, WAL lag, replication lag, and restore duration.

### 15.4. Recovering from A onto B is a controlled migration

When A dies, a structured recovery onto B follows:

```text
1. Triage: did A truly stop writing? Is a network partition active?
2. Assess storage backend, latest snapshot/WAL, and valid RPO.
3. Fence/revoke A's write access to prevent dual writers.
4. Provision clean storage on B with right backend and permissions.
5. Restore/migrate data using consistency-preserving DB/storage tools.
6. Verify schema, database identity, checksums/counts, and transaction state.
7. Update placement constraints, secrets, and endpoints per change plan.
8. Start the task on B; verify business readiness, reads/writes, and routing.
9. Monitor errors, replication/WAL, disk, and latency post-cutover.
10. Retain old artifacts/evidence for audit/rollback until safe cleanup.
```

Never copy files out of an actively written DB directory casually. Never delete volume A before proving B recovered completely; and when A returns, **never auto-merge** two independently written databases.

### 15.5. A backup is unproven until a restore drill passes

Sample restore rehearsal checklist:

```text
Backup ID / timestamp / source node / data generation
DB major version + image digest + schema migration version
Can the DR environment decrypt and pull the backup?
Are restore roles, keys, CA, and storage permissions sufficient?
Did restoring onto an isolated host/volume succeed cleanly?
Do app read/write tests and business invariants pass?
Measured RPO: how much data was lost vs. simulated outage?
Measured RTO: how long until serving live traffic?
How are temporary restore credentials revoked afterward?
```

File sizes, `.tar` filenames, or a `backup successful` log line never prove recoverability by themselves.

## 16. Diagnosing tasks running on a new node with wrong data

A service showing `Running` while missing data requires inspecting **task placement and storage identity**, not repeating blind scales or re-deploys.

### 16.1. Symptom-to-cause matrix

| Symptom | Hypothesis to check | Safe evidence / fix |
| --- | --- | --- |
| App boots on B with empty `/data` | B created a fresh local volume | `service ps`, `.Mounts`, `volume inspect` on B and A |
| App boots on B seeing stale data | B already held an older same-named local volume | Check dataset ID/fingerprint/last tx; never blind-merge |
| Task `Rejected`: `invalid mount config` | Bind source path missing on target node | `service ps --no-trunc`, check source path on B |
| Task `Pending` after node drain | Constraint pinned node A or resources scarce | Service constraints, node availability |
| Task `Preparing`/`Rejected` on volume driver | Plugin missing or backend auth/network broken | Node logs/plugin health, driver reachability |
| App hits `permission denied` on volume | UID/GID/ACL/SELinux/rootless differs on B | Inspect mount + runtime user, storage metadata |
| Multiple replicas write one DB dir | Single-writer contract violated | Stop extra writers per incident plan; recover DB |
| Node A returns with different data than B | Divergent local datasets / split-brain | Pick source of truth via DB/app recovery plan |
| `docker service logs` hides mount errors | Errors belong to daemon/plugin/storage tier | `service ps --no-trunc`, node-local logs |
| Quorum intact yet DB data lost | Raft never replicates application volumes | Restore DB/storage from valid backup/replica |
| Overlay works yet files are missing | Networking ≠ storage | Verify remote mount/dataset identity |
| `docker stack deploy` skipped expected option | Unsupported/ignored key in legacy stack parser | Read CLI warnings; inspect effective service spec |
| Volume persists on A after app moved to B | Local data never relocated | Back up/recover/reattach per backend; don't prune A |
| NFS hits `stale file handle`/I/O errors | Server/remount/network/consistency issue | Storage logs, mount options, HA/ACLs |
| Disk A died taking backup with it | Backup lived in same failure domain | Implement off-host backup/restore |
| Duplicate jobs after failover | At-least-once retries / ACK gap | Idempotency keys, outbox/inbox, queue semantics |
| Container on B runs right image yet schema fails | Incompatible DB major/migrations/dataset | DB identity/schema history, pinned digests |
| Service update restarts lose user sessions | State kept in container RAM/local layer | External session store / stateless API |
| DB task `healthy` yet data wrong | Overly shallow healthcheck | Business query and generation/checkpoint checks |
| Adding replicas didn't increase data HA | Replicas lack data replication | Separate DB replication and persistent storage design |

### 16.2. Layered diagnostic flow

```mermaid
flowchart TD
  A["Service on new node lacks/corrupts data"] --> B{"Which node runs the task?"}
  B --> C["docker service ps --no-trunc<br/>Service placement + history"]
  C --> D{"Storage mount type?"}
  D -- "local volume" --> E["Compare volumes on A and B<br/>not shared automatically"]
  D -- "bind" --> F["Check host source path<br/>files/owner/data identity"]
  D -- "network/cluster volume" --> G["Driver, backend ID, attach,<br/>ACLs, fencing, consistency"]
  D -- "no mount" --> H["Container writable layer<br/>state lost on recreate"]
  E --> I["Establish source of truth + RPO"]
  F --> I
  G --> I
  H --> I
  I --> J["Prevent dual-writers; restore/recover<br/>via app/storage tools"]
  J --> K["Verify live data, readiness,<br/>rollback, and monitoring"]
```

### 16.3. **Read-only** investigation sequence on manager

```bash
docker context show
docker node ls
docker service ls
docker service ps --no-trunc SERVICE_NAME

docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.Placement}}'

docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Mounts}}'
```

Replace `SERVICE_NAME` with the investigated service and sanitize sensitive outputs before sharing publicly.

### 16.4. Per-node investigation

Once the active node is verified from the manager:

```bash
# Run on the verified worker node's Docker daemon:
docker ps --filter label=com.docker.swarm.service.name=SERVICE_NAME
docker container inspect CONTAINER_ID \
  --format '{{json .Mounts}}'
docker volume inspect ACTUAL_VOLUME_NAME
```

If node A is offline, never look for volume A on the manager **as if manager disks held worker volumes**. Access storage backends or recovery images per runbook. If worker B already holds a same-named volume tied to a different dataset, **never overwrite** unverified business data.

### 16.5. Compare data identity, not just paths

A database might share:

- Identical DB name/user/schema yet be a **newly bootstrapped cluster**.
- Identical table names with mismatched row counts or WAL checkpoints.
- Identical volume names across different nodes, drivers, or backends.
- Different schema versions after a new task ran migrations on another dataset.

Verify identity via pre-designed system/app metadata (dataset UUID, schema migration version, generation ID, writer epoch, last verified backup/transaction checkpoint). **Never dump credentials or full sensitive records into logs.**

### 16.6. Mount errors aren't always Swarm bugs

Relocation mount failures frequently trace to:

- Missing volume plugin on B or firewall blocking storage endpoints.
- Mismatched NFS ownership or SELinux labels.
- Worker B lacking IAM/certs to decrypt or attach storage.
- Different image versions or missing secrets/configs.
- Apps writing into writable layers from the start without mounts.
- Full disks or filesystem faults on B causing post-start write errors.

Isolating by **node, driver, mount, and application** solves issues faster than tweaking the cluster scheduler.

## 17. Runbook for controlled maintenance or stateful task relocation

This is a **conceptual runbook**, never a copy-paste production script. Local-volume services and replicated/managed PostgreSQL require different procedures.

### 17.1. Preflight

1. **Confirm scope:** service owner, nodes A/B, environment, and maintenance window.
2. **Capture baseline:** service spec/digest, task placement, mounts, volume names, drivers/backends, data identity, and health.
3. **Verify single-writer/replication contract:** who holds write authority and how promotion works?
4. **Protect data:** off-host app-consistent backup/snapshot, tested restore, RPO/RTO.
5. **Prepare target B:** accessible storage backend, plugins/credentials, permissions, capacity, networking, filesystem support.
6. **Fence/quiesce:** ensure zero concurrent writers during detach/reattach or restore.
7. **Pick transition method:** external DB, shared single-writer volume, DB replication promotion, or backup/restore.
8. **Define rollback:** exact conditions to revert to A, checking for data divergence and valid writer epochs.

### 17.2. Execute transition per architecture

| Architecture | Core transition step |
| --- | --- |
| Stateless app + managed DB | Redeploy task; verify network/TLS/IAM and app readiness |
| Pinned local volume | Restore data onto B **before** relaxing constraints; stop writes on A first |
| Shared one-writer volume | Detach/fence A, attach B per storage backend; verify crash recovery |
| DB replication | Promote valid replica; fence old primary; update DB routing |
| Object storage | Preserve endpoints/credentials; verify consistency/permissions on new node |
| Shared multi-writer FS | Verify app locking/concurrency contracts and backend health |

Never use `docker service update --force` as a “migration” before moving data cleanly. Never scale a single-writer DB to `scale=2` expecting Swarm to arbitrate.

### 17.3. Post-move validation

- Replacement task reaches `Running` on the **intended node** with zero mount/plugin errors.
- `.Mounts`/volume driver/backend ID match the intended dataset with proper permissions.
- Application healthchecks confirm **real business operations**, beyond TCP/process checks.
- Pre-move records read cleanly; new test writes commit and read back accurately.
- **Old writer** is confirmed fenced and receiving zero writes.
- Error rates, latency, replication lag/WAL, disk, inodes, and storage I/O stay normal.
- Backup jobs, IAM/TLS, and logging/auditing continue working.
- Client reconnects/retries behave cleanly without duplicate transactions.

### 17.4. When validation fails

Never automatically bounce back to A after B failed if both nodes accepted writes—blind rollback causes **data loss**. Determine first:

```text
Did B accept writes?
Can A still accept writes?
Which dataset holds the last valid commit / leader epoch?
Does a consistent replica or backup exist?
Is the rollback app version compatible with mutated schema/data?
```

If divergence occurred, declare a data-consistency incident and follow DB/app reconciliation procedures—never `rsync` two live DB directories together.

### 17.5. Never test casually with cluster-mutating commands

Commands with real side effects:

```text
docker node update --availability drain ...
docker service update --force ...
docker service scale ...
docker service rm ...
docker volume rm ...
docker volume prune ...
```

All carry **operational side effects** requiring owners, change plans, and backups—never treat them as harmless read commands. Use uniquely prefixed lab resources and avoid draining nodes on shared clusters.

## 18. Data security and access control across multi-node storage

Even when a storage backend lets node B read node A's data, letting every worker **mount or administer every dataset** creates a massive blast radius if one worker is compromised.

### 18.1. Node- and workload-level permissions

- Restrict which **node IAM/instance identities** can attach or decrypt volumes.
- Restrict which **application identities** can read/write DBs, object stores, or shares.
- Separate read-only analytics tasks from primary writers; deny write privileges where unnecessary.
- Never embed storage credentials in Docker images, registries, or plaintext Compose files.
- Enforce TLS, certificate verification, and encryption at rest for DBs and remote storage.
- For local volumes/bind mounts, verify Unix UID/GID, ACLs, SELinux, and rootless/userns mappings on **every node**.
- Enforce key rotation/expiration, auditing, and offboarding when removing nodes from Swarm.

### 18.2. Never mount the Docker socket or host `/` to “recover data”

If an app on B misses A's local data, mounting rootful `/var/run/docker.sock` or host `/` into the container **never turns A's local volume into shared storage**. It only hands away control-plane and host-filesystem root privileges, exposing other tenants and datasets.

Run backups/restores through trusted storage/backup operators—never grant Docker admin access to Internet-facing apps.

### 18.3. Shared storage widens blast radius

Overly permissive NFS/shared volumes let tasks on any node read or wipe other services' files. Enforce:

- Dataset/namespace isolation per team, project, and service.
- Least-privilege service accounts and volume grants.
- Encryption, IAM/ACL policies, and audit logging.
- Storage quotas, rate limits, snapshots, and immutable backups.
- Negative tests proving unauthorized tasks/nodes are denied access.
- Deletion lifecycles when stacks/services are removed.

**Shared volumes** provide reachability, never automatic multi-tenant isolation.

### 18.4. Protect backup and recovery credentials too

A backup job holding cluster-wide read access is a **high-value target**. Scope backup credentials tightly, protect KMS keys, audit runs, and keep private keys out of labels, inspect metadata, and CI logs.

Never mistake Swarm's encrypted manager Raft secrets for encryption or backups of **mounted volume data**—they protect entirely different layers.

## 19. Operational scenarios: locate data before intervening

### 19.1. Case A — API uploads “vanish” after an update

**Symptom:** Web API ran on node A writing uploads to `/app/uploads` with no mount. After `docker service update`, the new task runs on B and uploads are gone.

**Analysis:** `/app/uploads` lived in the old container's writable layer. The replacement task starts with a clean writable layer and immutable image contents.

**Design fix:** move uploads to object storage or managed shared storage with backups. Never use `docker commit` to sync uploads. If container A still exists on disk and policy allows, extract data via forensic/recovery procedures before cleanup—Swarm has no “auto-restore layer” command.

### 19.2. Case B — PostgreSQL moves nodes and starts an empty database

**Symptom:** `postgres:17-alpine` (`replicas=1`) mounts local volume `dbdata`. After A fails, a replacement task starts on B reporting `healthy`, yet queries return zero rows.

**Cause:** Docker Engine B spun up an empty local `dbdata` volume, and PostgreSQL initialized a blank database using identical DB name/user credentials—looking **healthy on the surface while serving the wrong dataset**.

**Investigation:** check `docker service ps`, `.Mounts`, `volume inspect` on A and B, DB logs, system/cluster IDs, migration history, and backup records. **Never delete volumes on A or B, and never run multiple primaries over a shared directory.** Move to managed DBs or DB-native replication/PITR.

### 19.3. Case C — Bind-mount path exists on both hosts with different files

**Symptom:** `/srv/app/data` exists on both A and B; moving to B shows different files. Operator insists “both mount the exact same absolute path.”

**Analysis:** matching path strings do not make two host disks the same storage. Verify filesystem mount identity, storage backend, dataset UUIDs, checksums/versions, and change records on each host. Shared access requires a shared backend, not running `mkdir -p /srv/app/data` on B.

### 19.4. Case D — Shared filesystem with two concurrent writers

**Symptom:** two DB replicas mount the same NFS export read-write and both start cleanly. A week later, database corruption strikes.

**Analysis:** shared filesystems let both containers touch the same bytes, yet single-primary DB engines prohibit two instances opening the same data directory simultaneously. That is not replication. Use the DB's **native replication protocol** over separate data directories, or single-writer storage with fencing.

### 19.5. Case E — Node A recovers holding old data while B took new writes

**Symptom:** after an outage, B accepted new writes. Hours later A returns with pre-outage transactions still in its local volume. Two divergent datasets now exist.

**Risk:** moving the task back to A makes B's writes “disappear” while risking further divergence. Merging raw directories corrupts databases.

**Fix:** pick the authoritative source of truth per recovery policy, last valid transaction/epoch, WAL/backups, and business invariants; run controlled reconciliation. **Never `rsync` two live DB directories.**

### 19.6. Case F — Manager Raft is healthy yet a worker volume fails

**Symptom:** `docker node ls` shows `Leader/Reachable` managers, yet the DB on `worker-A` hits I/O errors and fails.

**Analysis:** manager quorum governs the control plane, never copying app data. Swarm can launch a replacement container on B, which still lacks DB files. Recover via backend replication or backups, and inspect disk health, storage drivers, and node failure domains.

### 19.7. Case G — Task stays `Pending` after draining a node

**Symptom:** stateful service pinned with `node.hostname==node-a`; operator drains A for maintenance, leaving the new task `Pending`.

**Often the right behavior:** the constraint prevented mounting an empty local volume on B. Next steps depend on availability SLOs and recovery plans—never drop the constraint just to see `Running`.

**Fix:** provision/migrate/fence storage on B first, then update constraints per change plan. Without verified data on B, staying unavailable is safer than serving wrong data.

### 19.8. Case H — Shared volume plugin fails after moving to B

**Symptom:** service uses a volume plugin; runs cleanly on A, yet hits `Rejected` on mount after moving to B because B lacks a matching plugin version or storage IAM permissions.

**Investigation:** inspect service `ERROR`, node plugin/backend health, credential scope, network/storage endpoints, access modes, and volume/group IDs. **Never switch driver to `local`** just to get tasks running—that spins up an empty volume.

### 19.9. Case I — `docker compose up` works while `docker stack deploy` misses files

**Symptom:** project uses `./uploads:/app/uploads`, works locally via Compose on a laptop, yet tasks on `worker-b` lack files after `docker stack deploy`.

**Analysis:** local Compose and Swarm scheduling are separate workflows; bind sources resolve on **whichever daemon host executes the task**, not copied from the laptop. Stack parsers also follow legacy Compose support rules.

**Fix:** bake immutable code into registry images, offload uploads to external storage or provision every eligible node, and inspect stack warnings and service specs—never fix by adding Docker socket or `--privileged`.

### 19.10. Case J — Scaling replicas causes duplicate job processing

**Symptom:** a worker reads jobs from a local file queue; scaling from 1 to 3 gives each replica separate queues or concurrent corruption on one file, causing duplicate or dropped jobs.

**Fix:** use an external durable queue (ACK/retry/leases), idempotency keys, transactional outbox/inbox, or app-level coordination. `replicas=3` adds worker processes without providing queue protocols or data consistency.

### 19.11. Case K — Storage mounts read-only during failover

**Symptom:** a cluster volume permits one writer. Moving the task to B gets writes rejected because A still holds the lease/attachment after a network partition.

**Analysis:** this is likely **protective fencing**. Never disable exclusivity or force multi-writer mounts blindly.

**Fix:** confirm A is fenced, check backend detach/reattach grace periods, storage I/O recovery, and app crash recovery. Until A's writes are confirmed halted, protect consistency first.

### 19.12. Case L — Shared volume backed by a single NFS server

**Symptom:** tasks move cleanly between A and B reading NFS files, yet an NFS server outage takes down the entire cluster's data access.

**Analysis:** you solved **task portability** without solving **storage backend HA**. Engineer NFS server replication/failover, offsite backups/restores, or fault-tolerant storage backends while monitoring latency, mount health, filesystem semantics, and RPO/RTO.

### 19.13. Case M — Upgrading DB major version alongside moving nodes

**Symptom:** operator bumps `postgres:17` to `postgres:18` while moving to B holding a restored v17 directory; DB fails to start.

**Analysis:** moving nodes and upgrading DB major versions are **two distinct operations**. Data formats and `PGDATA`/mount conventions can differ across major versions; follow DB-native upgrade guides and image docs rather than treating `docker service update --image` as an automated DB upgrader.

### 19.14. Case N — Healthy tasks return inconsistent data across requests

**Symptom:** a read API load-balances across A and B; the same user gets differing upload lists on back-to-back requests.

**Cause:** each replica reads node-local files or a local cache treated as source of truth. Routing mesh/VIP balances connections without pinning every call or replicating files.

**Fix:** move business state to shared/replicated backends and treat caches strictly as derived state with invalidation/warmup. Sticky sessions never replace durability or DB consistency.

## 20. Checklist before moving a stateful task to a new node

| Category | Mandatory question | Evidence |
| --- | --- | --- |
| Cluster identity | Does `docker context show` target the right manager and swarm? | Manager/context info |
| Service identity | Exact service/stack, owner, image digest, and major version? | `service inspect`, release manifest |
| Task placement | Which nodes ran old/new tasks and when did they change? | `service ps --no-trunc` |
| Storage type | Writable layer, local volume, bind, remote/plugin, or external DB? | Service spec + container `.Mounts` |
| Volume ownership | Do same-named volumes on A and B really point to one backend? | Driver/scope/volume ID/backend metadata |
| Dataset identity | UUID, schema, last transaction, and backup generation match? | App/DB verified metadata |
| Replication | RPO, lag, consistency model, and quorum verified? | DB/storage metrics |
| Writer exclusivity | Old writer stopped/fenced; new writer holds valid lease/epoch? | Controller/backend proof |
| Node eligibility | Does B have resources, plugins, creds, network/storage access? | Node/driver preflight |
| Bind source | Host path exists on B with right owner/SELinux? | Host filesystem metadata |
| Access modes | Read-only/single-writer/multi-writer match app contract? | Driver + application contract |
| Backups | Off-host app-consistent backup and restore drill passed? | Backup ID, report |
| RPO/RTO | Measured against explicit targets? | Recovery test |
| Startup gate | App refuses to bootstrap an empty dataset silently? | Readiness + dataset ID checks |
| Security | Storage credentials/IAM/TLS/secret rotation intact? | Access policy & negative tests |
| Rollout | Drain/update/constraint changes approved? | Change plan & rollback |
| DB compatibility | Schema, image, and DB major versions compatible? | Migration state/compat matrix |
| Monitoring | Disk, WAL, lag, I/O, mount errors, and API error rates tracked? | Alerts/dashboards |
| Recovery owner | Who is authorized to promote/restore/fence old nodes? | DR runbook & approval |
| Cleanup safety | Old volume preserved until data accuracy confirmed? | Storage inventory & sign-off |

### 20.1. Commands to know, never run recklessly

**Read-only** on manager:

```bash
docker context show
docker node ls
docker service ls
docker service ps --no-trunc SERVICE_NAME
docker service inspect SERVICE_NAME --pretty
docker service inspect SERVICE_NAME \
  --format '{{json .Spec.TaskTemplate.ContainerSpec.Mounts}}'
```

**Read-only** on the node actually executing the task:

```bash
docker ps --filter label=com.docker.swarm.service.name=SERVICE_NAME
docker container inspect CONTAINER_ID --format '{{json .Mounts}}'
docker volume inspect VOLUME_NAME
```

**State/lifecycle-mutating commands** (know by name, **never run experimentally in production**): `docker node update`, `docker service update`, `docker service scale`, `docker service rm`, `docker volume rm`, `docker volume prune`. A command succeeding never proves data stayed safe.

### 20.2. Defining a successful node transition

Never stop at:

```text
docker service ps -> Running
```

Require:

```text
Task Running on an eligible node
    + exact image/spec/secrets/networking
    + attached to verified storage dataset/version
    + zero dual-writers
    + business reads/writes pass
    + RPO/RTO within SLO
    + valid backup/rollback and audit trail
```

Without verifying data identity, a service can happily run a **fresh empty or stale database** while every container and port looks healthy.

## 21. Applied exercises and self-assessment

### Exercise A — Task changes node, volume name stays identical

Swarm service `uploads` (`replicas=1`) mounts `type=volume,source=appdata,target=/data` with driver `local`. Initially on `node-a`, after failure the task recreates on `node-b`.

Explain:

1. Does `appdata` automatically share data between A and B?
2. What does Docker on B do if no local `appdata` volume exists yet?
3. If volume A still exists while B is empty, was the data actually deleted?
4. Which read-only commands check node/volume/backend identity without deleting data?
5. When A returns, does Swarm force the task back to A and merge data?

**Guided answer:** No automatic replication occurs. Docker B creates an independent local volume of the same name; volume A remains intact on A. Inspect each node separately—never blind-merge or prune.

### Exercise B — Raft vs. database replication

A cluster has 3 managers and 2 workers. One manager dies, keeping quorum intact. Yet the DB on `worker-a` loses its disk and local volume.

Explain why Swarm can still orchestrate services while **failing to recover database rows**. Distinguish what manager Raft keeps consistent vs. what PostgreSQL/app backups must handle. Why don't Docker secret/config replications substitute for DB storage?

### Exercise C — `docker service scale db=3`

A team has a PostgreSQL image and volume `dbdata`, proposing `replicas=3` believing Swarm keeps three consistent copies. Analyze two cases:

- Three tasks across three nodes using local volumes.
- Two or three tasks on one node or shared volume.

Compare **independent clusters** vs. **concurrent corruption** risks. Design an alternative using primary/replicas with separate data directories, WAL replication, election, and failover.

### Exercise D — What do placement constraints guarantee?

Service declares:

```yaml
deploy:
  replicas: 1
  placement:
    constraints:
      - node.hostname==worker-a
```

When `worker-a` is drained, what happens? Why can staying `Pending` be safer than launching onto an empty volume on B? If moving to B is required, what storage/backup/fencing evidence is needed before loosening the constraint?

### Exercise E — `spread` preference is not data placement

A team adds:

```yaml
deploy:
  placement:
    preferences:
      - spread: node.labels.zone
```

claiming it ensures tasks run where the right database copy sits. Refute this by distinguishing **soft preferences**, **hard constraints**, and **application replication**. When can a node lacking that label still be chosen?

### Exercise F — `docker compose up` vs. `docker stack deploy`

A local Compose app mounts `./uploads:/app/uploads`. Deployed via Docker Stack, the task lands on `worker-b`.

Explain:

1. Why `./uploads` on the laptop/manager doesn't auto-copy to `worker-b`.
2. Differences between local Compose containers and Swarm services.
3. Why `docker stack deploy` doesn't support every modern Compose Specification feature.
4. How to handle uploads via object stores, shared FSs, or node provisioning.
5. Which warnings and service spec fields to verify post-deploy.

### Exercise G — NFS: same path, different guarantees

Two nodes mount the same NFS export at `/data`. You're asked to put SQLite or PostgreSQL data directories on NFS for “HA.”

Evaluate NFS server single points of failure, locking, filesystem cache semantics, `fsync`, root-squash, network partitions, encryption, backups, and DB compatibility. Why doesn't a shared directory **create primary election or database HA**?

### Exercise H — `onewriter` storage access and fencing

A cluster volume plugin advertises `onewriter`. Node A loses network contact with managers while retaining storage attachment. Node B tries attaching the volume.

Explain:

- Why the backend rejecting B can be a **data-safety safeguard**.
- Whether you must confirm A actually stopped writing.
- What fencing/leases/epochs mean.
- What breaks if an admin bypasses exclusivity to let B mount read-write concurrently.
- What DB crash recovery and transaction checks are needed after reattach.

### Exercise I — RPO/RTO for orders

Operations commits to **5-minute RPO and 30-minute RTO**. Currently the DB lives on `worker-a`'s local volume with 24-hour full backups stored on the same disk.

Explain why this **fails both targets** if A is lost. Propose WAL archiving/PITR, DB replication or managed DBs, off-host copies, and restore drills. How do you measure real RPO/RTO in a drill?

### Exercise J — Divergent datasets

During an outage, `node-b` spins up a fresh local DB and takes 100 orders. When `node-a` returns, volume A still holds 200 prior orders; colliding IDs may hold different contents.

Draft an **incident/data reconciliation plan** without `rsync`ing live directories. How do you pick source of truth, reconcile transactions, business events, and idempotency, and decide rollbacks/replays? Who holds authority to approve a plan risking data loss?

### Exercise K — Which commands locate actual data sources?

Given only:

```text
Service: reports
Task: reports.1 Running on worker-b
Volume source name: reports-data
Container target: /var/lib/reports
```

Write the **read-only command sequence** to:

1. Identify task node and service mounts/placement from the manager.
2. Find the container ID of `reports` on `worker-b`.
3. Inspect `.Mounts` and volume driver/identity.
4. Check whether `worker-a` also holds a same-named volume.
5. Separate two independent local datasets from one shared remote backend.

Explain why running `docker volume inspect reports-data` on the manager does not prove what task `reports.1` mounts on B.

### Exercise L — Which state can be lost?

Classify:

| Data | Recommended storage choice |
| --- | --- |
| Rebuildable frontend file cache | Node-local cache or `tmpfs` |
| Order PostgreSQL database | DB-native HA/backup/managed tier |
| Login sessions shared across API replicas | External session store / stateless token design |
| User uploads | Object storage or managed shared FS |
| Compiled application binary | Image registry / digest |
| One-time temporary downloaded file | Scratch / `tmpfs` |
| Payment transaction event | Durable event log / DB / outbox with idempotency |
| Docker Swarm service specification | Cluster manager state / IaC |

Explain **lifecycle, availability, data-loss tolerance, and security** for each choice.

### Exercise M — Is `service update --force` a migration?

An admin believes running `docker service update --force` forces Swarm onto a lighter-loaded node while pulling the data volume along.

Explain what task recreation actually does, rescheduling limits, and local volume behavior. When is `--force` appropriate, and why can it cause downtime or lose dataset access?

### Exercise N — Docker Stack with an `external` volume

Stack declares:

```yaml
version: "3.8"
services:
  worker:
    image: example/worker:1.0
    volumes:
      - shareddata:/data
    deploy:
      replicas: 2
volumes:
  shareddata:
    external: true
```

Contrast:

- A local volume of the same name **existing separately** on every eligible node.
- An external storage plugin backed by **one shared dataset** with multi-node access.
- A shared volume enforcing **single-writer restrictions** when `replicas: 2`.

Does `external: true` auto-sync volumes or guarantee shared storage? When is `replicas=2` valid vs. broken?

### Exercise O — Storage backend fails after moving hosts

A task on B hits `Rejected`: volume plugin missing or credentials denied. The team suggests switching to `volume-driver=local` to get the service `Running`.

Explain why that **creates blank data** and breaks continuity. Outline restoring plugins/network/IAM/storage reachability, validating data identity, and when keeping the service `Pending` protects correctness.

### Exercise P — Stateful node maintenance

Plan migrating a single-writer DB service off `node-a` to upgrade the host. Cover:

1. Data source and volume backend.
2. Node B compatibility/access and target storage.
3. Backup/restore and write-quiesce timing.
4. Fencing/leases preventing dual writers.
5. Sequence for updating service placement or failing over DB.
6. RPO/RTO and monitoring.
7. Data verification and rollback logic.
8. When cleaning up volume A becomes safe.

**Never** run `docker node update --availability drain` first only to discover storage wasn't shared.

### Exercise Q — True/false assessment

| Statement | Assessment |
| --- | --- |
| “Swarm can spawn replacement tasks on other nodes.” | **True** |
| “Local volumes with identical names on two Docker hosts always form one dataset.” | **False** |
| “Manager Raft replicates all PostgreSQL rows across worker tasks.” | **False** |
| “A `Running` task proves application data is accurate.” | **False** |
| “Placement constraints restrict nodes, yet never replicate data.” | **True** |
| “Swarm overlay networks also function as a distributed filesystem.” | **False** |
| “Named volumes typically outlive containers.” | **True** |
| “`docker compose up` orchestrates tasks across Swarm workers.” | **False** |
| “`docker stack deploy` omits certain features of the latest Compose Specification.” | **True** |
| “Shared storage permitting RW mounts guarantees app multi-writer safety.” | **False** |
| “`onewriter` still requires verifying fencing and storage backend semantics.” | **True** |
| “`docker service update --force` copies local volumes between nodes.” | **False** |
| “Returning nodes automatically merge divergent datasets between A and B.” | **False** |
| “A local volume plus backups on the same disk survives disk loss.” | **False** |
| “RPO, RTO, and restore drills belong in durability/DR design.” | **True** |
| “DB HA requires DB-layer replication/failover or suitable backends.” | **True** |
| “`docker volume prune` safely recovers lost failover data.” | **False** |
| “Distributing Swarm secrets to replacement tasks syncs database data too.” | **False** |

### Self-assessment rubric

| Competency | Evidence of mastery |
| --- | --- |
| Swarm semantics | Distinguishes service, task, container, node, and desired state |
| Storage layers | Separates writable layer, named volume, bind mount, shared volume, and DB |
| Node-local data | Explains why identical volume names ≠ shared bytes across nodes |
| Raft | Separates cluster control-plane metadata from app data |
| Placement | Applies constraints cleanly without mistaking `spread` for data safety |
| Stack | Distinguishes local Compose from Docker Stack Swarm deployments |
| Multi-writer | Understands corruption, split-brain, fencing, and DB replication |
| Drivers | Knows cluster volumes/plugins require verified backend semantics |
| Recovery | Designs backups, RPO/RTO, restore drills, and source-of-truth plans |
| Evidence | Reads `service ps`, container `.Mounts`, and node-local volume metadata |
| Labs | Demonstrates single-node persistence and lack of auto-migration A → B |
| Security | Refuses broad Docker socket/`--privileged`/ACL workarounds |
| Operations | Uses change plans, readiness, writer checks, and rollbacks |

## 22. Conclusion

**Swarm orchestrates tasks; it never automatically relocates task-local data.** When a task stops responding, Swarm can spawn a replacement task on another node to preserve `desired state`. The new container starts with a new writable layer; a same-named local volume on another node is normally an **independent storage object**. Identical host bind-mount paths across two nodes do not make them the same physical directory either. Overlay networking, service DNS/VIP, and manager Raft coordinate clusters and network traffic—**never replicating or backing up application data**.

Seeing a service `Running` verifies only runtime liveness. Confirming data integrity requires inspecting **task placement, mount drivers/backend identities, data generations/transactions, writer ownership, business readiness, and RPO/RTO**. A replacement node can boot an empty or stale dataset while reporting every process healthy.

For **stateless** apps, offload uploads to object storage and transactions to managed/replicated databases so Swarm can schedule API tasks freely. For **single-writer stateful** workloads needing local disk, pin tasks to their data-holding node to prevent starting against blank volumes—accepting downtime or implementing backup/restore. True automatic failover requires shared/cluster storage drivers with verified **attach/fencing/consistency** or native DB replication/managed DBs with independent data copies and leader election.

Never scale a DB to multiple replicas writing one shared directory. Never use `docker node drain` or `service update --force` as data-copy tools. And never delete node A's old volume when a replacement task on B misses files: **your data likely still sits safely on A**, awaiting proper migration or restoration. Protect sources of truth, backups, audits, and rollbacks before every change.

A dependable workflow for stateful Swarm workloads:

```text
Identify running service, task, and node
    ↓
Verify live volumes, binds, and backends on each node
    ↓
Engineer durability + replication/backups + RPO/RTO
    ↓
Enforce writer ownership and fencing
    ↓
Relocate tasks or promote/restore data per backend rules
    ↓
Validate transactions, data identity, readiness, and security
    ↓
Monitor, rehearse restores, and preserve rollback evidence
```

That is the difference between **“Swarm restarted the service”** and **“the application continues serving accurate data after its task moved to another machine.”**

## Official references

Use these resources to check exact behavior for your **Docker Engine/Swarm/volume driver version**. For volume plugins, cluster volumes, or shared filesystems, also consult **specific vendor/storage backend docs** and test in isolated labs—Docker Docs do not guarantee uniform semantics across third-party drivers.

- [Docker Docs — How services work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/services/): desired state, task/container lifecycle, and replicated/global services.
- [Docker Docs — Deploy services to a swarm](https://docs.docker.com/engine/swarm/services/): placement constraints/preferences, service `--mount`, local volume and bind mount caveats.
- [Docker Docs — Raft consensus in swarm mode](https://docs.docker.com/engine/swarm/raft/): quorum and manager cluster state, not application volume data.
- [Docker Docs — Administer and maintain a swarm](https://docs.docker.com/engine/swarm/admin_guide/): manager quorum, node health, drain, rebalancing, and Swarm operations.
- [Docker Docs — How nodes work](https://docs.docker.com/engine/swarm/how-swarm-mode-works/nodes/): manager/worker responsibilities and node lifecycle.
- [Docker Docs — Drain a node on the swarm](https://docs.docker.com/engine/swarm/swarm-tutorial/drain-node/): draining reschedules service tasks without moving disks.
- [Docker Docs — Manage nodes in a swarm](https://docs.docker.com/engine/swarm/manage-nodes/): node labels, plugin availability, and operational constraints.
- [Docker Docs — docker service create](https://docs.docker.com/reference/cli/docker/service/create/): service volume mounts, default local driver, node-local sharing, and data-corruption warnings.
- [Docker Docs — docker service update](https://docs.docker.com/reference/cli/docker/service/update/): updating constraints, force updates, and rollout semantics.
- [Docker Docs — docker service ps](https://docs.docker.com/reference/cli/docker/service/ps/): task history, node placement, and error diagnostics.
- [Docker Docs — docker node update](https://docs.docker.com/reference/cli/docker/node/update/): placement labels and node availability.
- [Docker Docs — docker stack deploy](https://docs.docker.com/reference/cli/docker/stack/deploy/): deploying stacks from Compose-format files to Swarm.
- [Docker Docs — Deploy a stack to a swarm](https://docs.docker.com/engine/swarm/stack-deploy/): distinguishing legacy Compose stack support from `docker compose up`.
- [Docker Docs — Compose Deploy Specification](https://docs.docker.com/reference/compose-file/deploy/): `placement`, `replicas`, constraints, and resource limits.
- [Docker Docs — Compose Volumes Specification](https://docs.docker.com/reference/compose-file/volumes/): volume names, drivers, and external resources.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): container-independent lifetimes, volume drivers, and Swarm service local-volume behavior.
- [Docker Docs — docker volume create](https://docs.docker.com/reference/cli/docker/volume/create/): driver options and cluster volume flags (`scope`, `sharing`, `availability`).
- [Docker Docs — docker volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/): volume identity, driver, mountpoint, and scope.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source paths, remote daemon semantics, and permissions.
- [Docker Docs — Docker Swarm secrets](https://docs.docker.com/engine/swarm/secrets/): sensitive config storage and delivery to service tasks.
- [Docker Docs — Docker Swarm configs](https://docs.docker.com/engine/swarm/configs/): config objects and limits compared to persistent app data.
- [Docker Docs — Docker Engine storage](https://docs.docker.com/engine/storage/): separating image layers, writable layers, volumes, and mounts.
- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): logical/physical backups and application-consistent recovery.
- [PostgreSQL Documentation — High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html): primary/replica and WAL-based replication semantics.
